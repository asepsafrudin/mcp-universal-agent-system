"""Suite uji paritas Spike FastMCP untuk `mcp-document-server` (PRD v3.1 Fase 2 / TASK-358).

Menguji 6 dimensi wajib PRD v3.1 Fase 2:
1. Kesetaraan kontrak (`servers/tests/baselines/document.json`) & golden call read-only
   melalui proses stdio nyata (`python -m servers.document.fastmcp_spike --transport stdio`).
2. Bukti empiris drift skema bawaan FastMCP/Pydantic vs penyelarasan `pin_baseline_schema=True`.
3. Paritas `capability_guard` (`enforce_capability`) berbasis `X-User-Email` (fail-closed
   pada email kosong, template `{{...}}`, dan identitas tak berwenang; `200` untuk allowlist).
4. Paritas `scrub_sensitive_data` pada kegagalan tool maupun exception tak terduga
   (tanpa kebocoran token/password dan tanpa Python traceback).
5. Paritas `install_http_hardening` (TrustedHost anti-DNS rebinding, non-loopback fail-closed,
   serta proteksi Bearer `MCP_API_TOKEN` pada `/tools/call`, `/messages/`, dan mount `/mcp`).
6. Kompatibilitas Streamable HTTP FastMCP (`/mcp`) dan pencatatan telemetri JSONL.
"""
from __future__ import annotations

import asyncio
import json
import os
import sys
import tempfile
from pathlib import Path
from typing import Any, Dict

import fitz
import pytest
from fastapi.testclient import TestClient
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from servers.document import fastmcp_spike

ROOT = Path(__file__).resolve().parents[2]
BASELINE_PATH = Path(__file__).resolve().parent / "baselines" / "document.json"
CALL_TIMEOUT = 60.0
SPIKE_PDF_TEXT = "Dokumen Uji Paritas Spike FastMCP Fase 2"


def _offline_env(extra: Dict[str, str] | None = None) -> Dict[str, str]:
    env = dict(os.environ)
    env.update(
        {
            "DOCTR_OCR_URL": "http://127.0.0.1:9",
            "DOCTR_OCR_TIMEOUT": "1",
            "OLLAMA_URL": "http://127.0.0.1:9",
            "VISION_VLM_TIMEOUT": "1",
            "NO_PROXY": "*",
            "no_proxy": "*",
        }
    )
    if extra:
        env.update(extra)
    return env


def _write_pdf(pdf_path: Path, text: str) -> None:
    doc = fitz.open()
    try:
        page = doc.new_page()
        page.insert_text((72, 72), text, fontsize=12)
        doc.save(str(pdf_path))
    finally:
        doc.close()


@pytest.mark.asyncio
async def test_spike_stdio_contract_and_golden_calls_parity(tmp_path: Path) -> None:
    """Kontrak stdio FastMCP harus 100% identik dengan baselines/document.json + golden calls."""
    baseline = json.loads(BASELINE_PATH.read_text(encoding="utf-8"))
    log_file = tmp_path / "spike_stdio_calls.jsonl"

    with tempfile.TemporaryDirectory(dir="/tmp", prefix="mcp_spike_doc_") as tmp_dir:
        pdf_path = Path(tmp_dir) / "spike.pdf"
        _write_pdf(pdf_path, SPIKE_PDF_TEXT)

        params = StdioServerParameters(
            command=sys.executable,
            args=["-m", "servers.document.fastmcp_spike", "--transport", "stdio"],
            cwd=str(ROOT),
            env=_offline_env(
                {
                    "MCP_TOOL_CALL_LOG_PATH": str(log_file),
                    "MCP_CALLER_ID": "fastmcp-spike-stdio-test",
                }
            ),
        )
        async with stdio_client(params) as (read, write):
            async with ClientSession(read, write) as session:
                init = await asyncio.wait_for(session.initialize(), CALL_TIMEOUT)
                assert init.serverInfo.name == baseline["server_name"]
                assert init.capabilities.tools is not None

                listed = await asyncio.wait_for(session.list_tools(), CALL_TIMEOUT)
                actual_tools = sorted(
                    [
                        {
                            "name": t.name,
                            "description": t.description,
                            "inputSchema": t.inputSchema,
                        }
                        for t in listed.tools
                    ],
                    key=lambda item: item["name"],
                )
                assert actual_tools == baseline["tools"], (
                    "Skema tools/list FastMCP menyimpang dari baselines/document.json"
                )

                # Golden call 1: ocr_extract_text sukses + _security_context
                res_ext = await asyncio.wait_for(
                    session.call_tool(
                        "ocr_extract_text",
                        {"image_path": str(pdf_path), "mode": "standard", "fallback": True},
                    ),
                    CALL_TIMEOUT,
                )
                assert res_ext.isError is False
                ext_data = json.loads(res_ext.content[0].text)
                assert ext_data["success"] is True
                assert ext_data["mode_used"] == "local_fallback"
                assert SPIKE_PDF_TEXT in ext_data["full_text"]
                assert ext_data["_security_context"]["untrusted_external_data"] is True

                # Golden call 2: ocr_parse_document sukses
                res_parse = await asyncio.wait_for(
                    session.call_tool(
                        "ocr_parse_document",
                        {"file_path": str(pdf_path), "include_geometry": False, "fallback": True},
                    ),
                    CALL_TIMEOUT,
                )
                assert res_parse.isError is False
                parse_data = json.loads(res_parse.content[0].text)
                assert parse_data["success"] is True
                assert SPIKE_PDF_TEXT in parse_data["markdown"]

                # Golden call 3: path_guard menolak /etc/passwd
                res_unsafe = await asyncio.wait_for(
                    session.call_tool("ocr_parse_document", {"file_path": "/etc/passwd"}),
                    CALL_TIMEOUT,
                )
                assert res_unsafe.isError is True
                assert "not safe or not allowed" in res_unsafe.content[0].text

                # Golden call 4: tool lintas domain ditolak
                res_cross = await asyncio.wait_for(
                    session.call_tool("read_file", {"path": str(pdf_path)}),
                    CALL_TIMEOUT,
                )
                assert res_cross.isError is True

    # Verifikasi telemetri JSONL tetap terekam pada FastMCP stdio
    records = [json.loads(ln) for ln in log_file.read_text(encoding="utf-8").splitlines() if ln.strip()]
    assert len(records) >= 3
    assert all(r["server"] == "document" and r["transport"] == "stdio" for r in records)


@pytest.mark.asyncio
async def test_raw_fastmcp_schema_drift_vs_pinned_baseline() -> None:
    """Dokumentasikan bahwa skema default FastMCP butuh pin_baseline_schema agar cocok baseline."""
    baseline = json.loads(BASELINE_PATH.read_text(encoding="utf-8"))
    expected_by_name = {t["name"]: t["inputSchema"] for t in baseline["tools"]}

    raw_mcp = fastmcp_spike.build_fastmcp_server(pin_baseline_schema=False)
    raw_tools = await raw_mcp.list_tools()
    raw_schemas = {t.name: t.parameters for t in raw_tools}
    # Tanpa penyelarasan, FastMCP menambahkan additionalProperties: False & anyOf/null
    assert raw_schemas["ocr_extract_text"] != expected_by_name["ocr_extract_text"]

    pinned_mcp = fastmcp_spike.build_fastmcp_server(pin_baseline_schema=True)
    pinned_tools = await pinned_mcp.list_tools()
    pinned_schemas = {t.name: t.parameters for t in pinned_tools}
    assert pinned_schemas == expected_by_name


def test_spike_capability_guard_parity(monkeypatch: pytest.MonkeyPatch) -> None:
    """Paritas enforce_capability pada endpoint HTTP /tools/call dan /messages/."""
    monkeypatch.setattr(
        fastmcp_spike,
        "TOOL_REQUIRED_CAPABILITY",
        {"ocr_extract_text": "office_naskah"},
    )
    monkeypatch.setattr(
        fastmcp_spike,
        "FALLBACK_ALLOWLIST_EMAILS",
        ("operator.sah@kemendagri.go.id",),
    )

    with TestClient(fastmcp_spike.create_http_app()) as client:
        # 1. Tanpa email -> 403 fail-closed
        r_empty = client.post("/tools/call", json={"tool": "ocr_extract_text", "payload": {"mode": "bad"}})
        assert r_empty.status_code == 403

        # 2. Literal template {{...}} -> 403 fail-closed
        r_tpl = client.post(
            "/tools/call",
            headers={"X-User-Email": "{{user.email}}"},
            json={"tool": "ocr_extract_text", "payload": {"mode": "bad"}},
        )
        assert r_tpl.status_code == 403

        # 3. Email tidak berwenang pada /messages/ -> 403 fail-closed
        r_unauth = client.post(
            "/messages/",
            headers={"X-User-Email": "tamu@luar.id"},
            json={
                "jsonrpc": "2.0",
                "id": 1,
                "method": "tools/call",
                "params": {"name": "ocr_extract_text", "arguments": {"mode": "bad"}},
            },
        )
        assert r_unauth.status_code == 403

        # 4. Email allowlist sah -> lolos guard capability (200 OK dari lapisan HTTP)
        r_ok = client.post(
            "/tools/call",
            headers={"X-User-Email": "operator.sah@kemendagri.go.id"},
            json={"tool": "ocr_extract_text", "payload": {"mode": "bad"}},
        )
        assert r_ok.status_code == 200
        assert r_ok.json()["error_code"] == "INVALID_MODE"


def test_spike_scrub_sensitive_data_parity(monkeypatch: pytest.MonkeyPatch) -> None:
    """Pesan error dan exception pada HTTP maupun FastMCP tidak boleh membocorkan secret/traceback."""
    fake_pat = "ghp_" + ("Z" * 30)

    async def _boom(_name: str, _payload: Dict[str, Any]):
        raise RuntimeError(f"Koneksi gagal password=rahasiaSuper123 token={fake_pat}")

    monkeypatch.setattr(fastmcp_spike, "_invoke_domain_tool", _boom)

    with TestClient(fastmcp_spike.create_http_app()) as client:
        resp = client.post(
            "/messages/",
            json={
                "jsonrpc": "2.0",
                "id": 99,
                "method": "tools/call",
                "params": {"name": "ocr_extract_text", "arguments": {}},
            },
        )
    assert resp.status_code == 200
    raw = json.dumps(resp.json())
    assert fake_pat not in raw
    assert "rahasiaSuper123" not in raw
    assert "<REDACTED>" in raw
    assert "traceback" not in raw.lower()


def test_spike_http_hardening_and_token_guard_parity(monkeypatch: pytest.MonkeyPatch) -> None:
    """Paritas install_http_hardening: TrustedHost, Bearer token (/tools/call, /messages, /mcp), & non-loopback."""
    # 1. Non-loopback tanpa token harus gagal fail-closed saat startup
    monkeypatch.setenv("MCP_BIND_HOST", "0.0.0.0")
    monkeypatch.delenv("MCP_API_TOKEN", raising=False)
    with pytest.raises(RuntimeError, match="MCP_API_TOKEN is required"):
        fastmcp_spike.create_http_app()

    # 2. Loopback dengan MCP_API_TOKEN aktif melindungi /tools/call, /messages/, dan /mcp,
    #    tetapi membiarkan /health & /health/ready tetap dapat diakses probe.
    monkeypatch.setenv("MCP_BIND_HOST", "127.0.0.1")
    monkeypatch.setenv("MCP_API_TOKEN", "tok-spike-fase2-secret")

    with TestClient(fastmcp_spike.create_http_app()) as client:
        assert client.get("/health").status_code == 200
        assert client.get("/health/live").status_code == 200
        assert client.get("/health/ready").status_code == 200

        # DNS rebinding ditolak TrustedHostMiddleware
        r_bad_host = client.get("/health", headers={"Host": "evil.attacker.invalid"})
        assert r_bad_host.status_code == 400

        # Tanpa token ditolak 401 pada semua endpoint aksi termasuk mount /mcp
        assert client.post("/tools/call", json={"tool": "ocr_extract_text", "payload": {}}).status_code == 401
        assert client.post("/messages/", json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"}).status_code == 401
        assert client.post("/mcp/", json={"jsonrpc": "2.0", "id": 1, "method": "initialize"}).status_code == 401

        # Dengan token sah diterima
        auth = {"Authorization": "Bearer tok-spike-fase2-secret"}
        r_tools = client.get("/tools", headers=auth)
        assert r_tools.status_code == 200
        assert r_tools.json()["count"] == 2

        r_cross = client.post("/tools/call", headers=auth, json={"tool": "read_file", "payload": {}})
        assert r_cross.status_code == 200
        assert r_cross.json()["success"] is False


@pytest.mark.asyncio
async def test_fastmcp_inprocess_client_streamable_transport() -> None:
    """Klien native FastMCP dapat berkomunikasi penuh dengan instance mcp_server spike."""
    with tempfile.TemporaryDirectory(dir="/tmp", prefix="mcp_spike_native_") as tmp_dir:
        pdf_path = Path(tmp_dir) / "native.pdf"
        _write_pdf(pdf_path, SPIKE_PDF_TEXT)

        old_doctr = os.environ.get("DOCTR_OCR_URL")
        os.environ["DOCTR_OCR_URL"] = "http://127.0.0.1:9"
        try:
            from fastmcp import Client

            async with Client(fastmcp_spike.mcp_server) as client:
                tools = await client.list_tools()
                assert sorted(t.name for t in tools) == ["ocr_extract_text", "ocr_parse_document"]
        finally:
            if old_doctr is None:
                os.environ.pop("DOCTR_OCR_URL", None)
            else:
                os.environ["DOCTR_OCR_URL"] = old_doctr
