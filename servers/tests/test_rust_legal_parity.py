"""Paritas server Rust `mcp-rust-hub` modul `legal` (12 tool) vs Python.

Kontrak TASK-372:
1. `tools/list` stdio identik baseline `baselines/legal.json` (12 tool);
   `serverInfo.name` = `mcp-legal-server`.
2. Parity verification tools (`legal_verify_jurisdiction`, `legal_verify_hierarchy`,
   `legal_harmonization_matrix`, `legal_opinion_irac`).
3. Parity DOCX DIM tools (`legal_audit_dim_docx`, `legal_compare_dim_versions`)
   pada fixture `.docx` nyata.
4. Validasi parameter & error shape `legal_evaluate_bphn_6d` dan `vane_*`.
5. Transport HTTP: `/health`, `/tools`, `/tools/call`, `/messages/`.
"""
from __future__ import annotations

import asyncio
import json
import os
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Tuple

import docx
import pytest
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

ROOT = Path(__file__).resolve().parents[2]
BIN = ROOT / "target" / "release" / "mcp-rust-hub"
BASELINE = json.loads(
    (Path(__file__).resolve().parent / "baselines" / "legal.json").read_text(encoding="utf-8")
)

pytestmark = pytest.mark.skipif(
    not BIN.is_file(),
    reason="binary mcp-rust-hub belum dibangun (cargo build -p mcp-rust-hub --release)",
)

CALL_TIMEOUT = 60.0


def _env() -> Dict[str, str]:
    env = dict(os.environ)
    env["MCP_WORKSPACE_ROOT"] = str(ROOT)
    return env


def _parse(result: Any) -> Dict[str, Any]:
    text = result.content[0].text
    if getattr(result, "isError", False):
        return {"__error__": text}
    return json.loads(text)


async def _collect(
    command: str,
    args: List[str],
    calls: List[Tuple[str, str, Dict[str, Any]]],
) -> Dict[str, Any]:
    params = StdioServerParameters(command=command, args=args, cwd=str(ROOT), env=_env())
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


def _rust(calls: List[Tuple[str, str, Dict[str, Any]]]) -> Dict[str, Any]:
    return asyncio.run(_collect(str(BIN), ["--module", "legal", "--transport", "stdio"], calls))


def _python(calls: List[Tuple[str, str, Dict[str, Any]]]) -> Dict[str, Any]:
    return asyncio.run(_collect(sys.executable, ["-m", "servers.stdio_runner", "legal"], calls))


def test_stdio_schema_matches_baseline_and_python():
    rust = _rust([])
    python = _python([])
    expected_tools = sorted(BASELINE["tools"], key=lambda item: item["name"])

    assert rust["server_name"] == "mcp-legal-server"
    assert python["server_name"] == "mcp-legal-server"
    assert len(rust["tools"]) == 12
    assert rust["tools"] == expected_tools
    assert rust["tools"] == python["tools"]


def test_verification_and_dim_docx_tools():
    base = Path("/tmp") / f"mcp_legal_parity_{os.getpid()}"
    base.mkdir(parents=True, exist_ok=True)
    doc_a = base / "dim_a.docx"
    doc_b = base / "dim_b.docx"

    def _make_dim(path: Path, row2_tanggapan: str, row2_usul: str) -> None:
        d = docx.Document()
        d.core_properties.author = "Tester"
        tbl = d.add_table(rows=3, cols=6)
        headers = ["NO", "NASKAH RUU", "TANGGAPAN", "USUL PERUBAHAN", "KETERANGAN", "KONFIRMASI"]
        for i, h in enumerate(headers):
            tbl.rows[0].cells[i].text = h
        row1 = ["1", "BAB I KETENTUAN UMUM", "TETAP", "", "", "SETUJU"]
        for i, v in enumerate(row1):
            tbl.rows[1].cells[i].text = v
        row2 = ["2", "Pasal 1 Ayat (1)", row2_tanggapan, row2_usul, "PUU: Catatan sinkronisasi", "PENDING"]
        for i, v in enumerate(row2):
            tbl.rows[2].cells[i].text = v
        d.save(str(path))

    _make_dim(doc_a, "TETAP", "KP: Usulan perubahan Daerah Berciri Kepulauan")
    _make_dim(doc_b, "PERUBAHAN REDAKSIONAL", "KP: Usulan perubahan Daerah Berciri Kepulauan")

    calls: List[Tuple[str, str, Dict[str, Any]]] = [
        ("jur", "legal_verify_jurisdiction", {"text": "Pengaturan urusan kesehatan daerah", "primary_kl": "KEMENDAGRI", "instrument_type": "PERDA_KABKOTA", "generate_skb": False}),
        ("hier", "legal_verify_hierarchy", {"text": "Pasal 1 mengatur urusan pertahanan", "jenis_peraturan": "PERDA", "instrument_type": "PERDA_KABKOTA", "level_hierarki": 7, "title": "Raperda"}),
        ("harm", "legal_harmonization_matrix", {"rancangan_text": "Pasal 1 Pemerintah Daerah wajib melayani masyarakat.", "jenis_peraturan": "PERDA"}),
        ("irac", "legal_opinion_irac", {"case_summary": "Penggunaan APBD untuk pengadaan layanan.", "pemohon": "Pemda", "nomor_memo": "MEMO-01", "jenjang": "Ahli Madya"}),
        ("audit_dim", "legal_audit_dim_docx", {"file_path": str(doc_a), "include_rows": True}),
        ("cmp_dim", "legal_compare_dim_versions", {"file_path_a": str(doc_a), "file_path_b": str(doc_b)}),
        ("bphn_bad", "legal_evaluate_bphn_6d", {"text": "", "title": "Test"}),
        ("vane_search_bad", "vane_search", {"query": "", "num_results": 5, "mode": "balanced"}),
        ("vane_legal_bad", "vane_legal_search", {"query": "", "regulation": "UU 23/2014", "num_results": 5}),
        ("vane_deep_bad", "vane_deep_research", {"query": "", "namespace": "puu:regulasi:pencari", "save_to_kb": False}),
        ("vane_scrape_bad", "vane_scrape_url", {"url": "ftp://invalid", "timeout": 10}),
        ("vane_7p_bad", "vane_7pillars_analyze", {"title": "", "draft_content": "", "save_to_kb": False, "namespace": "puu:regulasi:pencari"}),
    ]
    res = _rust(calls)
    c = res["calls"]

    assert c["jur"]["portfolio_analysis"]["has_overlap"] is True
    assert c["hier"]["hierarchy_audit"]["overall_valid"] is False
    assert c["harm"]["is_cleared"] is True
    assert "markdown_document" in c["irac"]
    assert c["audit_dim"]["active_rows_count"] == 2
    assert c["audit_dim"]["anomaly_rows_count"] >= 1
    assert c["cmp_dim"]["identical_table_content"] is False
    assert c["cmp_dim"]["summary"]["aligned_rows_with_cell_diffs"] == 1
    assert "__error__" in c["bphn_bad"]
    assert "__error__" in c["vane_search_bad"]
    assert "__error__" in c["vane_legal_bad"]
    assert "__error__" in c["vane_deep_bad"]
    assert "__error__" in c["vane_scrape_bad"]
    assert "__error__" in c["vane_7p_bad"]


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def test_http_endpoints_shape():
    port = _free_port()
    proc = subprocess.Popen(
        [str(BIN), "--module", "legal", "--transport", "http", "--port", str(port)],
        cwd=str(ROOT),
        env=_env(),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    try:
        base = f"http://127.0.0.1:{port}"
        deadline = time.monotonic() + 10.0
        while time.monotonic() < deadline:
            try:
                with urllib.request.urlopen(f"{base}/health", timeout=1.0) as resp:
                    if resp.status == 200:
                        break
            except Exception:
                time.sleep(0.1)

        with urllib.request.urlopen(f"{base}/health", timeout=2.0) as resp:
            health = json.loads(resp.read().decode("utf-8"))
        assert health["status"] in ("ok", "healthy")

        with urllib.request.urlopen(f"{base}/tools", timeout=2.0) as resp:
            tools = json.loads(resp.read().decode("utf-8"))
        assert len(tools["tools"]) == 12

        req = urllib.request.Request(
            f"{base}/tools/call",
            data=json.dumps({"tool": "legal_verify_hierarchy", "payload": {"text": "Pasal 1 wajib patuh UU 23/2014", "jenis_peraturan": "PERDA"}}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=2.0) as resp:
            called = json.loads(resp.read().decode("utf-8"))
        assert called["success"] is True

        rpc = urllib.request.Request(
            f"{base}/messages/",
            data=json.dumps({"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(rpc, timeout=2.0) as resp:
            listed = json.loads(resp.read().decode("utf-8"))
        assert len(listed["result"]["tools"]) == 12
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()
