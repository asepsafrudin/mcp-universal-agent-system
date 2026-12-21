"""Tes unit dan kontrak untuk batch OCR dan pencarian fuzzy indeks GDrive."""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path
import sys

import fitz
import pytest

from servers import security_primitives
from servers.base import tool_registry
from servers.core import main as core_main
from servers.core.tools import gdrive_ocr

ROOT = Path(__file__).resolve().parents[2]


def _load_app_module(name: str, rel_path: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / rel_path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def test_ocr_scan_extracts_digital_and_skips_unchanged(tmp_path):
    ocr_mod = _load_app_module("ocr_scan_pdfs_test", "apps/gdrive-index/ocr_scan_pdfs.py")
    files_dir = tmp_path / "files"
    out_dir = tmp_path / "ocr_text"
    files_dir.mkdir()

    pdf_path = files_dir / "1TestFileId123.pdf"
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((72, 72), "KEPUTUSAN MENTERI DALAM NEGERI NOMOR 100 TAHUN 2026 TENTANG TIM KERJA")
    doc.save(pdf_path)
    doc.close()

    res1 = ocr_mod.process_directory(files_dir, out_dir)
    assert res1["success"] is True
    assert res1["processed"] == 1
    assert res1["skipped"] == 0
    assert res1["ocr_pages_total"] == 0

    out_json = json.loads((out_dir / "1TestFileId123.json").read_text(encoding="utf-8"))
    assert out_json["pages"][0]["source"] == "digital"
    assert "KEPUTUSAN MENTERI" in out_json["pages"][0]["text"]

    # Idempoten: panggilan kedua harus melewati berkas yang sama
    res2 = ocr_mod.process_directory(files_dir, out_dir)
    assert res2["processed"] == 0
    assert res2["skipped"] == 1


def test_search_index_fuzzy_matches_maderemeng_to_maddaremmeng(tmp_path):
    search_mod = _load_app_module("search_index_text_test", "apps/gdrive-index/search_index_text.py")
    ocr_dir = tmp_path / "ocr_text"
    ocr_dir.mkdir()

    (ocr_dir / "1Nel4xbN4Test.json").write_text(
        json.dumps(
            {
                "file_id": "1Nel4xbN4Test",
                "pages": [
                    {
                        "page": 4,
                        "source": "ocr",
                        "text": "KUASA PENGGUNA ANGGARAN\nDrs. MADDAREMMENG, M.Si\nPembina Utama Madya",
                    }
                ],
            }
        ),
        encoding="utf-8",
    )

    hits = search_mod.search_documents(
        "maderemeng",
        ocr_dir=ocr_dir,
        cache_file=tmp_path / "missing_cache.json",
        readme_path=tmp_path / "missing_readme.md",
        fuzzy_threshold=0.80,
    )
    assert len(hits) == 1
    assert hits[0]["file_id"] == "1Nel4xbN4Test"
    assert hits[0]["page"] == 4
    assert hits[0]["match_type"] == "fuzzy"
    assert hits[0]["score"] >= 0.80


@pytest.fixture
def gdrive_ocr_tool_env(tmp_path, monkeypatch):
    app_dir = tmp_path / "apps" / "gdrive-index"
    app_dir.mkdir(parents=True)
    (app_dir / "ocr_scan_pdfs.py").write_text("# test\n", encoding="utf-8")
    (app_dir / "search_index_text.py").write_text("# test\n", encoding="utf-8")
    monkeypatch.setattr(security_primitives, "WORKSPACE_ROOT", tmp_path)

    calls = []

    async def fake_run_exec_guarded(argv, *, cwd, timeout, max_output_bytes):
        calls.append(list(argv))
        if "search_index_text.py" in argv[1]:
            stdout = json.dumps({"query": "maderemeng", "total": 1, "results": [{"file_id": "1Test"}]})
        else:
            stdout = json.dumps({"success": True, "processed": 1, "skipped": 0, "failed": 0})
        return {
            "returncode": 0,
            "stdout": stdout,
            "stderr": "",
            "timed_out": False,
            "truncated": False,
            "elapsed_ms": 5,
        }

    monkeypatch.setattr(gdrive_ocr, "run_exec_guarded", fake_run_exec_guarded)
    saved = dict(tool_registry._tools)
    try:
        yield calls
    finally:
        tool_registry._tools = saved


@pytest.mark.asyncio
async def test_mcp_tools_registered_and_guarded(gdrive_ocr_tool_env):
    assert "servers.core.tools.gdrive_ocr" in core_main.TOOL_MODULES
    assert core_main.TOOL_REQUIRED_CAPABILITY["gdrive_ocr_refresh"] == "admin_system"
    assert "gdrive_index_search" not in core_main.TOOL_REQUIRED_CAPABILITY

    ocr_tool = tool_registry.get_tool("gdrive_ocr_refresh")
    search_tool = tool_registry.get_tool("gdrive_index_search")
    assert ocr_tool is not None and ocr_tool.tool_definition.idempotent is False
    assert search_tool is not None and search_tool.tool_definition.idempotent is True

    bad_id = await tool_registry.execute_tool("gdrive_ocr_refresh", {"file_id": "../etc/passwd"})
    assert bad_id.success is False and bad_id.error_code == "ARGUMENT_NOT_ALLOWED"

    ok_ocr = await tool_registry.execute_tool("gdrive_ocr_refresh", {"limit": 5})
    assert ok_ocr.success is True and ok_ocr.data["summary"]["processed"] == 1

    ok_search = await tool_registry.execute_tool("gdrive_index_search", {"query": "maderemeng"})
    assert ok_search.success is True and ok_search.data["total"] == 1
    assert ok_search.data["_security_context"]["untrusted_external_data"] is True


def test_export_knowledge_corpus_generates_markdown_and_matrix(tmp_path):
    export_mod = _load_app_module(
        "export_knowledge_corpus_test", "apps/gdrive-index/export_knowledge_corpus.py"
    )
    ocr_dir = tmp_path / "ocr_text"
    corpus_dir = tmp_path / "corpus"
    matrix_path = tmp_path / "matriks.md"
    ocr_dir.mkdir()

    (ocr_dir / "1SampleDoc.json").write_text(
        json.dumps(
            {
                "file_id": "1SampleDoc",
                "ocr_page_count": 1,
                "engine": "oar",
                "pages": [
                    {
                        "page": 1,
                        "source": "ocr",
                        "text": "KEPUTUSAN MENTERI DALAM NEGERI NOMOR 300.1.2-1096 TAHUN 2026\nSekretaris Direktorat Jenderal Bina Pembangunan Daerah",
                    }
                ],
            }
        ),
        encoding="utf-8",
    )

    res = export_mod.export_corpus(
        ocr_dir=ocr_dir,
        corpus_dir=corpus_dir,
        matrix_path=matrix_path,
        readme_path=tmp_path / "missing_readme.md",
    )
    assert res["success"] is True
    assert res["exported_docs"] == 1
    assert res["matrix_docs"] == 1
    assert (corpus_dir / "1SampleDoc.md").is_file()
    assert (corpus_dir / "00_MATRIKS_TIM_JABATAN_BANGDA.md").is_file()
    assert "Sesditjen Bina Pembangunan Daerah" in matrix_path.read_text(encoding="utf-8")
