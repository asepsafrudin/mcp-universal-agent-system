"""Paritas server Rust `mcp-rust-hub` modul `document` (2 tool) vs Python.

Kontrak TASK-370 (370-C, GATE 1 E1–E4 disetujui 2026-12-30):
1. `tools/list` stdio identik baseline `baselines/document.json`; `serverInfo.name`
   = `mcp-document-server`.
2. Error path kedua tool identik dengan golden Python (`INVALID_MODE`,
   `MISSING_PARAMETERS`, `UNSAFE_PATH`, `UNSUPPORTED_FILE_TYPE`, `FILE_NOT_FOUND`).
3. Payload sukses `ocr_extract_text` (mode `fast`, `vision`, `handwriting`,
   `image_base64`) dan `ocr_parse_document` (termasuk `include_geometry`) identik
   dengan golden Python pada fixture PDF digital + gambar (kecuali `elapsed_seconds`
   yang dinamik).
4. Fallback teks lokal saat OCR tidak tersedia: struktur payload &
   `degraded_reason` identik; teks PDF berasal dari `pdf-extract` (Rust) vs
   `pdfplumber` (Python) sehingga dibandingkan pada token setelah normalisasi
   spasi (keputusan GATE 1 E1: kualitas kata setara 100%).
5. VLM Ollama: endpoint `/api/tags` + `/api/generate` (mock server lokal),
   kegagalan `vlm_failed`/`vlm_unavailable`.
6. Transport HTTP: `/health`, `/tools`, `/tools/call` (termasuk `context`),
   `/messages/`.

Test di-skip bila binary `target/release/mcp-rust-hub` belum dibangun:
    cargo build -p mcp-rust-hub --release
"""
from __future__ import annotations

import asyncio
import base64
import json
import os
import re
import socket
import subprocess
import sys
import threading
import time
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Dict, List, Tuple

import pytest
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

ROOT = Path(__file__).resolve().parents[2]
BIN = ROOT / "target" / "release" / "mcp-rust-hub"
BASELINE = json.loads(
    (Path(__file__).resolve().parent / "baselines" / "document.json").read_text(encoding="utf-8")
)

pytestmark = pytest.mark.skipif(
    not BIN.is_file(),
    reason="binary mcp-rust-hub belum dibangun (cargo build -p mcp-rust-hub --release)",
)

CALL_TIMEOUT = 240.0
OAR_BIN = ROOT / "target" / "release" / "ocr-worker"
OAR_MODEL_DIR = ROOT / "storage" / "models" / "oar-ocr"


def _env(extra: Dict[str, str] | None = None) -> Dict[str, str]:
    env = dict(os.environ)
    env["MCP_WORKSPACE_ROOT"] = str(ROOT)
    env["OCR_LOCAL_BACKEND"] = "oar"
    env["OCR_ALLOW_DOCTR_FALLBACK"] = "false"
    env["OAR_WORKER_BIN"] = str(OAR_BIN)
    env["OAR_OCR_MODEL_DIR"] = str(OAR_MODEL_DIR)
    env.pop("ORT_DYLIB_PATH", None)
    if extra:
        env.update(extra)
    return env


def _parse(result: Any) -> Dict[str, Any]:
    text = result.content[0].text
    if getattr(result, "isError", False):
        return {"__error__": text}
    return json.loads(text)


def _strip_dynamic(value: Any) -> Any:
    if isinstance(value, dict):
        return {k: _strip_dynamic(v) for k, v in value.items() if k != "elapsed_seconds"}
    if isinstance(value, list):
        return [_strip_dynamic(item) for item in value]
    return value


def _tokens(text: str) -> List[str]:
    return re.findall(r"[A-Za-z0-9]+", text.lower())


def _prepare_fixtures(base: Path) -> Tuple[Path, Path]:
    """Fixture PDF digital 1 halaman + PNG hasil render (memakai PyMuPDF)."""
    import fitz

    base.mkdir(parents=True, exist_ok=True)
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((72, 100), "PARITAS DOKUMEN 370", fontsize=22)
    page.insert_text((72, 140), "Nomor 123 Tahun 2026", fontsize=16)
    pdf_path = base / "digital-1p.pdf"
    doc.save(str(pdf_path))
    pix = page.get_pixmap(matrix=fitz.Matrix(150 / 72.0, 150 / 72.0))
    png_path = base / "image-1p.png"
    pix.save(str(png_path))
    doc.close()
    return pdf_path, png_path


async def _collect(
    command: str,
    args: List[str],
    env: Dict[str, str],
    calls: List[Tuple[str, str, Dict[str, Any]]],
) -> Dict[str, Any]:
    params = StdioServerParameters(command=command, args=args, cwd=str(ROOT), env=env)
    out: Dict[str, Any] = {"server_name": None, "tools": None, "calls": {}}
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            init = await asyncio.wait_for(session.initialize(), CALL_TIMEOUT)
            listed = await asyncio.wait_for(session.list_tools(), CALL_TIMEOUT)
            out["server_name"] = init.serverInfo.name
            out["tools"] = sorted(
                [
                    {
                        "name": tool.name,
                        "description": tool.description,
                        "inputSchema": tool.inputSchema,
                    }
                    for tool in listed.tools
                ],
                key=lambda item: item["name"],
            )
            for label, name, payload in calls:
                result = await asyncio.wait_for(
                    session.call_tool(name, payload), CALL_TIMEOUT
                )
                out["calls"][label] = _parse(result)
    return out


def _both(
    calls: List[Tuple[str, str, Dict[str, Any]]],
    extra_env: Dict[str, str] | None = None,
) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    env = _env(extra_env)
    python = asyncio.run(
        _collect(sys.executable, ["-m", "servers.stdio_runner", "document"], env, calls)
    )
    rust = asyncio.run(
        _collect(
            str(BIN), ["--module", "document", "--transport", "stdio"], env, calls
        )
    )
    return python, rust


def test_tools_list_dan_error_path_identik(tmp_path):
    pdf_path, _ = _prepare_fixtures(tmp_path / "fixtures")
    secret = ROOT / "config" / "env" / ".env.core"
    calls = [
        ("invalid_mode", "ocr_extract_text", {"mode": "bogus"}),
        ("missing", "ocr_extract_text", {}),
        ("relative", "ocr_extract_text", {"image_path": "rel.pdf"}),
        ("system", "ocr_extract_text", {"image_path": "/etc/x.pdf"}),
        ("unsupported", "ocr_extract_text", {"image_path": "/tmp/x.txt"}),
        ("not_found", "ocr_extract_text", {"image_path": "/tmp/not-there-370.pdf"}),
        ("secret", "ocr_extract_text", {"image_path": str(secret)}),
        ("parse_missing", "ocr_parse_document", {}),
        ("parse_unsupported", "ocr_parse_document", {"file_path": "/tmp/x.txt"}),
        ("parse_not_found", "ocr_parse_document", {"file_path": "/tmp/not-there-370.pdf"}),
        ("parse_ok_path_invalid_ext", "ocr_parse_document", {"file_path": str(pdf_path) + ".txt"}),
    ]
    python, rust = _both(calls)

    assert rust["server_name"] == "mcp-document-server"
    assert rust["tools"] == sorted(BASELINE["tools"], key=lambda item: item["name"])

    for label, _, _ in calls:
        assert rust["calls"][label] == python["calls"][label], (
            f"error parity {label} berbeda:\nrust={rust['calls'][label]}\n"
            f"py={python['calls'][label]}"
        )


def test_parity_ocr_gambar_dan_pdf_digital(tmp_path):
    if not OAR_BIN.is_file() or not OAR_MODEL_DIR.is_dir():
        pytest.skip("oar-worker/models tidak tersedia")
    pdf_path, png_path = _prepare_fixtures(tmp_path / "fixtures")
    image_b64 = base64.b64encode(png_path.read_bytes()).decode("ascii")
    calls = [
        ("extract_image_fast", "ocr_extract_text", {"image_path": str(png_path), "mode": "fast"}),
        (
            "extract_image_base64",
            "ocr_extract_text",
            {"image_base64": image_b64, "mode": "standard"},
        ),
        (
            "extract_pdf",
            "ocr_extract_text",
            {"image_path": str(pdf_path), "mode": "standard"},
        ),
        ("parse_image", "ocr_parse_document", {"file_path": str(png_path)}),
        (
            "parse_image_geo",
            "ocr_parse_document",
            {"file_path": str(png_path), "include_geometry": True},
        ),
    ]
    python, rust = _both(calls)

    for label, _, _ in calls:
        py_payload = python["calls"][label]
        rs_payload = rust["calls"][label]
        assert "__error__" not in py_payload, py_payload
        assert "__error__" not in rs_payload, rs_payload
        assert _strip_dynamic(rs_payload) == _strip_dynamic(py_payload), (
            f"parity {label} berbeda:\nrust={rs_payload}\npy={py_payload}"
        )

    extract = rust["calls"]["extract_image_fast"]
    assert extract["success"] is True
    assert extract["engine"].startswith("oar-ocr:")
    assert extract["_security_context"] == {
        "untrusted_external_data": True,
        "invariant_2_notice": "PASSIVE_DATA_ONLY",
        "prompt_injection_suspected": False,
    }
    parsed = rust["calls"]["parse_image"]
    assert parsed["success"] is True
    assert "_security_context" not in parsed
    assert "geometry" in rust["calls"]["parse_image_geo"]


def test_fallback_lokal_pdf_paritas_struktur_dan_token(tmp_path):
    pdf_path, _ = _prepare_fixtures(tmp_path / "fixtures")
    calls = [
        ("fallback_extract", "ocr_extract_text", {"image_path": str(pdf_path), "mode": "standard"}),
        (
            "no_fallback_extract",
            "ocr_extract_text",
            {"image_path": str(pdf_path), "mode": "standard", "fallback": False},
        ),
        ("fallback_parse", "ocr_parse_document", {"file_path": str(pdf_path)}),
        (
            "no_fallback_parse",
            "ocr_parse_document",
            {"file_path": str(pdf_path), "fallback": False},
        ),
    ]
    python, rust = _both(calls, {"OAR_WORKER_BIN": str(tmp_path / "missing-ocr-worker")})

    for label in ("no_fallback_extract", "no_fallback_parse"):
        assert rust["calls"][label] == python["calls"][label], label

    py_extract = _strip_dynamic(python["calls"]["fallback_extract"])
    rs_extract = _strip_dynamic(rust["calls"]["fallback_extract"])
    for key in (
        "success",
        "mode_requested",
        "mode_used",
        "engine",
        "degraded",
        "degraded_reason",
        "note",
        "_security_context",
    ):
        assert rs_extract.get(key) == py_extract.get(key), (key, rs_extract.get(key), py_extract.get(key))
    assert rs_extract["mode_used"] == "local_fallback"
    assert rs_extract["degraded"] is True
    assert _tokens(rs_extract["full_text"]) == _tokens(py_extract["full_text"])

    py_parse = _strip_dynamic(python["calls"]["fallback_parse"])
    rs_parse = _strip_dynamic(rust["calls"]["fallback_parse"])
    for key in (
        "success",
        "engine",
        "mode_used",
        "degraded",
        "degraded_reason",
        "note",
    ):
        assert rs_parse.get(key) == py_parse.get(key), (key, rs_parse.get(key), py_parse.get(key))
    assert _tokens(rs_parse["markdown"]) == _tokens(py_parse["markdown"])
    assert rs_parse["char_count"] == len(rs_parse["markdown"])
    assert py_parse["char_count"] == len(py_parse["markdown"])


def test_fallback_lokal_pdf_nyata_token_set_sama():
    fixture = ROOT / "storage" / "documents" / "peraturan_goid" / "permenkum-no-5-tahun-2026.pdf"
    if not fixture.is_file():
        pytest.skip("fixture PDF nyata tidak tersedia (storage gitignored)")
    calls = [
        ("fallback_extract", "ocr_extract_text", {"image_path": str(fixture), "mode": "standard"})
    ]
    python, rust = _both(calls, {"OAR_WORKER_BIN": "/nonexistent/ocr-worker"})
    py_tokens = set(_tokens(python["calls"]["fallback_extract"]["full_text"]))
    rs_tokens = set(_tokens(rust["calls"]["fallback_extract"]["full_text"]))
    assert py_tokens, "golden Python kosong"
    overlap_recall = len(py_tokens & rs_tokens) / len(py_tokens)
    overlap_precision = len(py_tokens & rs_tokens) / len(rs_tokens)
    # Bukti PoC 2026-12-30: pdf-extract vs pdfplumber = recall 1.000 / precision 1.000
    assert overlap_recall >= 0.99, overlap_recall
    assert overlap_precision >= 0.99, overlap_precision


# --- VLM Ollama mock server --------------------------------------------------


class _MockOllama:
    def __init__(self, response_text: str):
        self.response_text = response_text
        self.requests: List[Tuple[str, Dict[str, Any]]] = []
        outer = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
                return

            def _send_json(self, payload: Dict[str, Any]) -> None:
                body = json.dumps(payload).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def do_GET(self) -> None:  # noqa: N802
                if self.path == "/api/tags":
                    self._send_json({"models": [{"name": "minicpm-v:8b"}]})
                else:
                    self.send_response(404)
                    self.end_headers()

            def do_POST(self) -> None:  # noqa: N802
                length = int(self.headers.get("Content-Length", "0"))
                raw = self.rfile.read(length) if length else b"{}"
                if self.path == "/api/generate":
                    body = json.loads(raw.decode("utf-8"))
                    outer.requests.append((self.path, body))
                    self._send_json({"response": outer.response_text})
                else:
                    self.send_response(404)
                    self.end_headers()

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.port = int(self.server.server_address[1])
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)

    def __enter__(self) -> "_MockOllama":
        self.thread.start()
        return self

    def __exit__(self, *exc: Any) -> None:
        self.server.shutdown()
        self.server.server_close()


def test_parity_vlm_vision_dan_handwriting(tmp_path):
    _, png_path = _prepare_fixtures(tmp_path / "fixtures")
    with _MockOllama("Hasil VLM 370") as mock:
        extra = {
            "OLLAMA_URL": f"http://127.0.0.1:{mock.port}",
            "VISION_VLM_MODEL": "minicpm-v:8b",
        }
        calls = [
            ("vision", "ocr_extract_text", {"image_path": str(png_path), "mode": "vision"}),
            (
                "handwriting",
                "ocr_extract_text",
                {"image_path": str(png_path), "mode": "handwriting"},
            ),
        ]
        python, rust = _both(calls, extra)

        for label, _, _ in calls:
            assert "__error__" not in python["calls"][label]
            assert _strip_dynamic(rust["calls"][label]) == _strip_dynamic(
                python["calls"][label]
            ), (label, rust["calls"][label], python["calls"][label])
            assert rust["calls"][label]["full_text"] == "Hasil VLM 370"
            assert rust["calls"][label]["engine"] == "vlm:minicpm-v:8b"

        payloads = [body for _, body in mock.requests]
        assert len(payloads) == 4
        for body in payloads:
            assert body["model"] == "minicpm-v:8b"
            assert body["stream"] is False
            assert isinstance(body["images"], list) and body["images"]
            assert base64.b64decode(body["images"][0])
        prompts = {body["prompt"] for body in payloads}
        assert len(prompts) == 2, prompts


def test_parity_vlm_gagal_dan_unavailable(tmp_path):
    _, png_path = _prepare_fixtures(tmp_path / "fixtures")

    with _MockOllama("") as mock:
        extra = {
            "OLLAMA_URL": f"http://127.0.0.1:{mock.port}",
            "VISION_VLM_MODEL": "minicpm-v:8b",
        }
        calls = [
            (
                "empty_response",
                "ocr_extract_text",
                {"image_path": str(png_path), "mode": "vision"},
            )
        ]
        python, rust = _both(calls, extra)
        assert rust["calls"]["empty_response"] == python["calls"]["empty_response"]
        assert "VLM returned an empty response" in rust["calls"]["empty_response"]["__error__"]

    # OLLAMA_URL tidak dapat dijangkau → vlm_unavailable dengan daftar kosong.
    closed_port = _free_port()
    calls = [
        ("unavailable", "ocr_extract_text", {"image_path": str(png_path), "mode": "vision"})
    ]
    python, rust = _both(
        calls,
        {"OLLAMA_URL": f"http://127.0.0.1:{closed_port}", "VISION_VLM_MODEL": "minicpm-v:8b"},
    )
    assert rust["calls"]["unavailable"] == python["calls"]["unavailable"]
    assert "Installed models: none." in rust["calls"]["unavailable"]["__error__"]


# --- HTTP --------------------------------------------------------------------


def _free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def _http_json(url: str, payload: Dict[str, Any] | None = None) -> Any:
    data = None if payload is None else json.dumps(payload).encode("utf-8")
    request = urllib.request.Request(
        url,
        data=data,
        headers={"Content-Type": "application/json"} if data else {},
        method="POST" if data else "GET",
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.loads(response.read().decode("utf-8"))


def test_http_endpoints_shape(tmp_path):
    pdf_path, _ = _prepare_fixtures(tmp_path / "fixtures")
    port = _free_port()
    env = _env({"OAR_WORKER_BIN": str(tmp_path / "missing-ocr-worker")})
    proc = subprocess.Popen(
        [str(BIN), "--module", "document", "--transport", "http", "--port", str(port)],
        cwd=str(ROOT),
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    try:
        health: Dict[str, Any] = {}
        deadline = time.time() + 15
        while time.time() < deadline:
            try:
                health = _http_json(f"http://127.0.0.1:{port}/health")
                break
            except Exception:  # noqa: BLE001
                time.sleep(0.1)
        assert health == {
            "status": "ok",
            "server": "document",
            "tools_available": 2,
            "tools": ["ocr_extract_text", "ocr_parse_document"],
        }

        ready = _http_json(f"http://127.0.0.1:{port}/health/ready")
        assert ready == {"status": "ready"}

        tools = _http_json(f"http://127.0.0.1:{port}/tools")
        assert tools["count"] == 2
        assert {tool["name"] for tool in tools["tools"]} == {
            "ocr_extract_text",
            "ocr_parse_document",
        }
        assert tools["tools"][0]["returns"] == (
            "Dict with full_text, mode_requested, mode_used, engine, elapsed_seconds"
        )

        invalid = _http_json(
            f"http://127.0.0.1:{port}/tools/call",
            {"tool": "ocr_extract_text", "payload": {"mode": "bogus"}},
        )
        assert invalid["success"] is False
        assert invalid["error_code"] == "INVALID_MODE"
        assert invalid["context"] == {}

        fallback = _http_json(
            f"http://127.0.0.1:{port}/tools/call",
            {
                "tool": "ocr_extract_text",
                "payload": {"image_path": str(pdf_path), "mode": "standard"},
            },
        )
        assert fallback["success"] is True
        assert fallback["data"]["mode_used"] == "local_fallback"
        assert "PARITAS DOKUMEN 370" in fallback["data"]["full_text"]

        unavailable = _http_json(
            f"http://127.0.0.1:{port}/tools/call",
            {
                "tool": "ocr_extract_text",
                "payload": {
                    "image_path": str(pdf_path),
                    "mode": "standard",
                    "fallback": False,
                },
            },
        )
        assert unavailable["success"] is False
        assert unavailable["error_code"] == "ocr_service_unavailable"
        assert unavailable["context"] == {"mode_requested": "standard"}

        cross = _http_json(
            f"http://127.0.0.1:{port}/tools/call",
            {"tool": "read_file", "payload": {}},
        )
        assert cross["success"] is False
        assert cross["error_code"] == "TOOL_NOT_FOUND"

        messages = _http_json(
            f"http://127.0.0.1:{port}/messages/",
            {"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}},
        )
        assert len(messages["result"]["tools"]) == 2

        rpc_error = _http_json(
            f"http://127.0.0.1:{port}/messages/",
            {
                "jsonrpc": "2.0",
                "id": 2,
                "method": "tools/call",
                "params": {"name": "ocr_extract_text", "arguments": {"mode": "bogus"}},
            },
        )
        assert rpc_error["error"]["code"] == -32603
        assert rpc_error["error"]["data"] == {"error_code": "INVALID_MODE"}
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()
