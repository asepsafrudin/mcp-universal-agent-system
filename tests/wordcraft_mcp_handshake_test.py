import subprocess
import json
import os
import sys

def test_mcp_sandbox_and_tools():
    read_root = os.path.abspath("storage")
    write_root = os.path.abspath("storage/temp")
    
    cmd = [
        os.path.abspath("storage/bin/wordcraft-cli"),
        "mcp",
        "--automation-read-root", read_root,
        "--automation-write-root", write_root
    ]
    
    proc = subprocess.Popen(
        cmd,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        bufsize=1
    )

    def send_rpc(method, params=None, msg_id=1):
        payload = {"jsonrpc": "2.0", "id": msg_id, "method": method}
        if params is not None:
            payload["params"] = params
        proc.stdin.write(json.dumps(payload) + "\n")
        proc.stdin.flush()
        line = proc.stdout.readline()
        return json.loads(line)

    # 1. Init
    init_res = send_rpc("initialize", {
        "protocolVersion": "2024-11-05",
        "capabilities": {},
        "clientInfo": {"name": "test-client", "version": "1.0"}
    }, msg_id=1)
    assert init_res.get("id") == 1

    proc.stdin.write(json.dumps({"jsonrpc": "2.0", "method": "notifications/initialized"}) + "\n")
    proc.stdin.flush()

    # 2. Test open_document inside storage
    sample_doc = os.path.abspath("storage/generated_docs/Surat_Undangan_Harlah_KPU_RI_dan_Arisan_IKN_2.docx")
    open_res = send_rpc("tools/call", {
        "name": "open_document",
        "arguments": {"path": sample_doc}
    }, msg_id=2)
    print("Open allowed doc result:", json.dumps(open_res, indent=2))
    assert not open_res.get("result", {}).get("isError", False), "Failed to open allowed document"

    # 3. Test inspect_document
    inspect_res = send_rpc("tools/call", {
        "name": "inspect_document",
        "arguments": {}
    }, msg_id=3)
    content_text = inspect_res.get("result", {}).get("content", [{}])[0].get("text", "")
    print(f"Inspect document snippet (length: {len(content_text)}): {content_text[:200]}...")

    # 4. Test security sandboxing: attempt to read file outside read_root (e.g. /etc/passwd)
    sandbox_read_res = send_rpc("tools/call", {
        "name": "open_document",
        "arguments": {"path": "/etc/passwd"}
    }, msg_id=4)
    print("Sandbox read outside root response:", json.dumps(sandbox_read_res))
    # It should return error or fail to open
    is_err = sandbox_read_res.get("result", {}).get("isError", False) or "error" in sandbox_read_res
    print(f"Sandbox violation prevented: {is_err}")
    assert is_err, "Expected security error when accessing path outside --automation-read-root"

    # Cleanup
    proc.stdin.close()
    proc.terminate()
    proc.wait(timeout=2)
    print("All Phase 2 handshake & sandboxing tests PASSED!")

if __name__ == "__main__":
    test_mcp_sandbox_and_tools()
