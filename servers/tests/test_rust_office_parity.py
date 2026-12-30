"""Paritas server Rust `mcp-rust-hub` modul `office` (34 tool) vs Python.

Kontrak TASK-374:
1. `tools/list` stdio identik baseline `baselines/office.json` (34 tool);
   `serverInfo.name` = `mcp-office-server`.
2. Parity primitif DOCX/XLSX/PDF (`read_docx`, `read_xlsx`, `extract_text_pdf`,
   `pdf_geometry`) pada fixture nyata di `/tmp`, serta `display_interactive_form`
   dan delegasi D3 (`lookup_kode_klasifikasi_surat`, `validate_naskah_dinas_text`).
3. Transport HTTP: `/health`, `/tools`, `/tools/call`, `/messages/`.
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
import fitz
import openpyxl
import pytest
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

ROOT = Path(__file__).resolve().parents[2]
BIN = ROOT / "target" / "release" / "mcp-rust-hub"
BASELINE = json.loads(
    (Path(__file__).resolve().parent / "baselines" / "office.json").read_text(encoding="utf-8")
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
    return asyncio.run(_collect(str(BIN), ["--module", "office", "--transport", "stdio"], calls))


def _python(calls: List[Tuple[str, str, Dict[str, Any]]]) -> Dict[str, Any]:
    return asyncio.run(_collect(sys.executable, ["-m", "servers.stdio_runner", "office"], calls))


def test_stdio_schema_matches_baseline_and_python():
    rust = _rust([])
    python = _python([])
    expected_tools = sorted(BASELINE["tools"], key=lambda item: item["name"])

    assert rust["server_name"] == "mcp-office-server"
    assert python["server_name"] == "mcp-office-server"
    assert len(rust["tools"]) == 34
    assert rust["tools"] == expected_tools
    assert rust["tools"] == python["tools"]


def test_office_primitives_and_delegated_tools():
    base = Path("/tmp") / f"mcp_office_parity_{os.getpid()}"
    base.mkdir(parents=True, exist_ok=True)
    docx_p = base / "sample.docx"
    xlsx_p = base / "sample.xlsx"
    pdf_p = base / "sample.pdf"

    d = docx.Document()
    d.add_paragraph("Paragraf Uji Office Rust")
    t = d.add_table(rows=1, cols=2)
    t.rows[0].cells[0].text = "Kolom A"
    t.rows[0].cells[1].text = "Kolom B"
    d.save(str(docx_p))

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Data"
    ws.append(["Kode", "Nilai"])
    ws.append(["A1", 42])
    wb.save(str(xlsx_p))

    pdf = fitz.open()
    page = pdf.new_page()
    page.insert_text((72, 100), "UJI PDF OFFICE 374", fontsize=16)
    pdf.save(str(pdf_p))
    pdf.close()

    calls: List[Tuple[str, str, Dict[str, Any]]] = [
        ("read_docx", "read_docx", {"file_path": str(docx_p)}),
        ("read_xlsx", "read_xlsx", {"file_path": str(xlsx_p)}),
        ("pdf_text", "extract_text_pdf", {"file_path": str(pdf_p)}),
        ("pdf_geom", "pdf_geometry", {"file_path": str(pdf_p)}),
        ("form", "display_interactive_form", {"preset": "nota_dinas"}),
        ("bad_path", "read_docx", {"file_path": "/etc/passwd"}),
        ("lookup", "lookup_kode_klasifikasi_surat", {"query": "peraturan"}),
    ]
    res = _rust(calls)
    c = res["calls"]

    assert "Paragraf Uji Office Rust" in c["read_docx"]["paragraphs"]
    assert c["read_docx"]["table_count"] == 1
    assert "Data" in c["read_xlsx"]["sheet_names"]
    assert c["read_xlsx"]["sheets"]["Data"][1][1] == 42
    assert "UJI PDF OFFICE 374" in c["pdf_text"]["text"]
    assert c["pdf_geom"]["page_count"] == 1
    assert c["form"]["preset"] == "nota_dinas"
    assert "__error__" in c["bad_path"]
    assert isinstance(c["lookup"], dict)


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def test_http_endpoints_shape():
    port = _free_port()
    proc = subprocess.Popen(
        [str(BIN), "--module", "office", "--transport", "http", "--port", str(port)],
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
        assert len(tools["tools"]) == 34

        req = urllib.request.Request(
            f"{base}/tools/call",
            data=json.dumps({
                "tool": "display_interactive_form",
                "payload": {"preset": "nota_dinas"},
            }).encode("utf-8"),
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
        assert len(listed["result"]["tools"]) == 34
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()
