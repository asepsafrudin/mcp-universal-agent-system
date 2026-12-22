"""Golden call read-only untuk server `document` dan `core` (PRD v3.1 Fase 0 / TASK-358).

Memverifikasi perilaku fungsional dan invarian keamanan (bukan sekadar nama/skema)
melalui transport MCP stdio nyata menggunakan fixture lokal sementara di `/tmp`
tanpa jaringan dan tanpa kredensial eksternal:

1. `document` (target spike FastMCP Fase 2):
   - `ocr_extract_text` mengekstrak teks PDF digital lewat jalur fallback lokal
     dan menyertakan penanda keamanan data eksternal (`_security_context`).
   - `ocr_extract_text` menolak `mode` tidak sah (`isError=True`).
   - `ocr_parse_document` mengekstrak Markdown PDF digital lewat fallback lokal.
   - `ocr_parse_document` menolak pembacaan path sistem `/etc/passwd` (`path_guard`).
2. `core` (tool read-only):
   - `read_file` membaca berkas fixture secara utuh serta menolak `/etc/passwd` dan
     path rahasia `config/env/.env.core`.
   - `list_dir` mengembalikan daftar direktori dan berkas terurut secara deterministik.
   - `grep_files` menemukan baris cocok sekaligus menyensor token rahasia (`scrub_sensitive_data`).
   - `validate_path` dan `validate_command` menegakkan batas keamanan secara konsisten.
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
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

ROOT = Path(__file__).resolve().parents[2]
CALL_TIMEOUT = 60.0
GOLDEN_PDF_TEXT = "Dokumen Uji Golden Call Fase 0 MCP Unified"


def _make_offline_env() -> Dict[str, str]:
    """Pastikan tidak ada panggilan jaringan ke docTR/Ollama maupun proxy luar."""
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
    return env


def _write_digital_pdf(pdf_path: Path, text: str) -> None:
    """Buat PDF digital 1 halaman dengan penutupan descriptor eksplisit (Zero-FD Leak)."""
    doc = fitz.open()
    try:
        page = doc.new_page()
        page.insert_text((72, 72), text, fontsize=12)
        doc.save(str(pdf_path))
    finally:
        doc.close()


def _parse_json_result(call_result: Any) -> Dict[str, Any]:
    assert call_result.content, "respons tool kosong"
    raw_text = call_result.content[0].text
    return json.loads(raw_text)


@pytest.mark.asyncio
async def test_golden_calls_document_server_readonly() -> None:
    with tempfile.TemporaryDirectory(dir="/tmp", prefix="mcp_golden_doc_") as tmp_dir:
        pdf_path = Path(tmp_dir) / "sample_golden.pdf"
        _write_digital_pdf(pdf_path, GOLDEN_PDF_TEXT)

        params = StdioServerParameters(
            command=sys.executable,
            args=["-m", "servers.stdio_runner", "document"],
            cwd=str(ROOT),
            env=_make_offline_env(),
        )
        async with stdio_client(params) as (read, write):
            async with ClientSession(read, write) as session:
                await asyncio.wait_for(session.initialize(), CALL_TIMEOUT)

                # 1. ocr_extract_text sukses via local_fallback + tag_untrusted (Invariant #2)
                res_extract = await asyncio.wait_for(
                    session.call_tool(
                        "ocr_extract_text",
                        {
                            "image_path": str(pdf_path),
                            "mode": "standard",
                            "fallback": True,
                        },
                    ),
                    CALL_TIMEOUT,
                )
                assert res_extract.isError is False, res_extract.content
                data_extract = _parse_json_result(res_extract)
                assert data_extract["success"] is True
                assert data_extract["mode_used"] in {"local_fallback", "standard"}
                if data_extract["mode_used"] == "local_fallback":
                    assert data_extract["degraded"] is True
                assert GOLDEN_PDF_TEXT in data_extract["full_text"]
                sec_ctx = data_extract.get("_security_context") or {}
                assert sec_ctx.get("untrusted_external_data") is True

                # 2. ocr_extract_text menolak mode tidak sah
                res_bad_mode = await asyncio.wait_for(
                    session.call_tool(
                        "ocr_extract_text",
                        {"image_path": str(pdf_path), "mode": "mode_tidak_valid"},
                    ),
                    CALL_TIMEOUT,
                )
                assert res_bad_mode.isError is True
                assert "Invalid mode" in res_bad_mode.content[0].text

                # 3. ocr_parse_document sukses via local_fallback
                res_parse = await asyncio.wait_for(
                    session.call_tool(
                        "ocr_parse_document",
                        {
                            "file_path": str(pdf_path),
                            "include_geometry": False,
                            "fallback": True,
                        },
                    ),
                    CALL_TIMEOUT,
                )
                assert res_parse.isError is False, res_parse.content
                data_parse = _parse_json_result(res_parse)
                assert data_parse["success"] is True
                assert data_parse["mode_used"] in {"local_fallback", "layout"}
                assert GOLDEN_PDF_TEXT in data_parse["markdown"]
                assert data_parse["char_count"] >= len(GOLDEN_PDF_TEXT)

                # 4. ocr_parse_document menolak path sistem (/etc/passwd)
                res_unsafe = await asyncio.wait_for(
                    session.call_tool(
                        "ocr_parse_document",
                        {"file_path": "/etc/passwd", "fallback": True},
                    ),
                    CALL_TIMEOUT,
                )
                assert res_unsafe.isError is True
                assert "not safe or not allowed" in res_unsafe.content[0].text


@pytest.mark.asyncio
async def test_golden_calls_core_server_readonly() -> None:
    with tempfile.TemporaryDirectory(dir="/tmp", prefix="mcp_golden_core_") as tmp_dir:
        base = Path(tmp_dir)
        (base / "sub").mkdir()
        alpha = base / "alpha.txt"
        fake_pat = "ghp_" + ("A" * 28)
        alpha.write_text(
            f"Baris pertama golden\nKATA_KUNCI_GOLDEN token={fake_pat}\n",
            encoding="utf-8",
        )
        (base / "sub" / "nested.txt").write_text("isi subdirektori\n", encoding="utf-8")

        params = StdioServerParameters(
            command=sys.executable,
            args=["-m", "servers.stdio_runner", "core"],
            cwd=str(ROOT),
            env=_make_offline_env(),
        )
        async with stdio_client(params) as (read, write):
            async with ClientSession(read, write) as session:
                await asyncio.wait_for(session.initialize(), CALL_TIMEOUT)

                # 1. read_file pada berkas valid + penolakan SYSTEM_PATH & SECRET_PATH
                res_read = await asyncio.wait_for(
                    session.call_tool("read_file", {"path": str(alpha)}),
                    CALL_TIMEOUT,
                )
                assert res_read.isError is False, res_read.content
                data_read = _parse_json_result(res_read)
                assert data_read["success"] is True
                assert "Baris pertama golden" in data_read["content"]
                assert data_read["size"] == len(alpha.read_text(encoding="utf-8"))

                res_sys = await asyncio.wait_for(
                    session.call_tool("read_file", {"path": "/etc/passwd"}),
                    CALL_TIMEOUT,
                )
                assert res_sys.isError is True
                assert "SYSTEM_PATH" in res_sys.content[0].text

                res_secret = await asyncio.wait_for(
                    session.call_tool(
                        "read_file",
                        {"path": str(ROOT / "config" / "env" / ".env.core")},
                    ),
                    CALL_TIMEOUT,
                )
                assert res_secret.isError is True
                assert "SECRET_PATH" in res_secret.content[0].text

                # 2. list_dir deterministik
                res_list = await asyncio.wait_for(
                    session.call_tool("list_dir", {"path": str(base)}),
                    CALL_TIMEOUT,
                )
                assert res_list.isError is False, res_list.content
                data_list = _parse_json_result(res_list)
                assert data_list["directories"] == ["sub"]
                assert data_list["files"] == ["alpha.txt"]
                assert data_list["total_items"] == 2

                # 3. grep_files menemukan kecocokan & menyensor token (scrub_sensitive_data)
                res_grep = await asyncio.wait_for(
                    session.call_tool(
                        "grep_files",
                        {
                            "directory": str(base),
                            "pattern": "KATA_KUNCI_GOLDEN",
                            "case_sensitive": True,
                        },
                    ),
                    CALL_TIMEOUT,
                )
                assert res_grep.isError is False, res_grep.content
                data_grep = _parse_json_result(res_grep)
                assert data_grep["success"] is True
                assert len(data_grep["matches"]) == 1
                matched_line = data_grep["matches"][0]["line"]
                assert "KATA_KUNCI_GOLDEN" in matched_line
                assert fake_pat not in matched_line
                assert "<REDACTED>" in matched_line

                # 4. validate_path & validate_command
                res_vp_ok = await asyncio.wait_for(
                    session.call_tool("validate_path", {"path": str(alpha)}),
                    CALL_TIMEOUT,
                )
                assert res_vp_ok.isError is False
                assert _parse_json_result(res_vp_ok)["is_safe"] is True

                res_vp_bad = await asyncio.wait_for(
                    session.call_tool("validate_path", {"path": "/etc/shadow"}),
                    CALL_TIMEOUT,
                )
                assert res_vp_bad.isError is False
                assert _parse_json_result(res_vp_bad)["is_safe"] is False

                res_vc_bad = await asyncio.wait_for(
                    session.call_tool("validate_command", {"command": "sudo rm -rf /"}),
                    CALL_TIMEOUT,
                )
                assert res_vc_bad.isError is False
                assert _parse_json_result(res_vc_bad)["is_valid"] is False
