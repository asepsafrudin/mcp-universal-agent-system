"""Golden Query Set (Fase D): Uji akurasi progressive tool disclosure & query rewriter."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

ORCH_ROOT = Path(__file__).resolve().parent.parent
if str(ORCH_ROOT) not in sys.path:
    sys.path.insert(0, str(ORCH_ROOT))

from query_rewriter import rewrite_regulation_query  # noqa: E402
from mcp_bridge import MCP_DOMAIN_PREFIXES, get_dynamic_mcp_tools  # noqa: E402
from submodules.satria.tools import get_satria_tools  # noqa: E402


def _tool_names(tools: list) -> set[str]:
    names: set[str] = set()
    for t in tools:
        n = getattr(t, "name", None) or getattr(t, "__name__", None)
        if n:
            names.add(str(n))
    return names


@pytest.mark.parametrize(
    ("query", "exp_jenis", "exp_nomor", "exp_tahun", "exp_pasal"),
    [
        ("tolong carikan permendagri nomor 19 tahun 2026 tentang ktp digital", "PERMENDAGRI", "19", 2026, None),
        ("apa isi pasal 251 uu 23/2014 tentang pembatalan perda", "UU", "23", 2014, "251"),
        ("cek pp nomor 12 tahun 2017 mengenai pembinaan pengawasan pemda", "PP", "12", 2017, None),
        ("peraturan presiden no 39 tahun 2019 satu data indonesia", "PERPRES", "39", 2019, None),
        ("kepmendagri nomor 100 tahun 2024 tentang kode wilayah", "KEPMENDAGRI", "100", 2024, None),
        ("inmendagri no 5 tahun 2025", "INMENDAGRI", "5", 2025, None),
        ("perda nomor 2 tahun 2023 tentang pajak daerah", "PERDA", "2", 2023, None),
        ("aturan tentang standar pelayanan minimal kesehatan", None, None, None, None),
    ],
)
def test_golden_query_rewriter_accuracy(
    query: str,
    exp_jenis: str | None,
    exp_nomor: str | None,
    exp_tahun: int | None,
    exp_pasal: str | None,
) -> None:
    rw = rewrite_regulation_query(query)
    assert rw.jenis == exp_jenis
    assert rw.nomor == exp_nomor
    assert rw.tahun == exp_tahun
    assert rw.pasal == exp_pasal
    assert len(rw.rewritten_text) > 0
    assert "tolong" not in rw.rewritten_text.lower()


def test_golden_progressive_tool_disclosure_local_first() -> None:
    # 1. Pertanyaan regulasi -> muat search_regulation_sql, TIDAK muat read_web_url
    reg_tools, reg_flags = get_satria_tools(
        user_segment="kantor",
        last_user_msg="tolong carikan permendagri 19 tahun 2026 tentang ktp digital",
    )
    reg_names = _tool_names(reg_tools)
    assert reg_flags["keyword_detected"] is True
    assert reg_flags["url_detected"] is False
    assert "search_regulation_sql" in reg_names
    assert "search_mcp_knowledge" in reg_names
    assert "read_web_url" not in reg_names

    # 2. Pertanyaan dengan URL eksplisit -> muat read_web_url
    url_tools, url_flags = get_satria_tools(
        user_segment="kantor",
        last_user_msg="tolong baca https://jdih.kemendagri.go.id/produk-hukum",
    )
    url_names = _tool_names(url_tools)
    assert url_flags["url_detected"] is True
    assert "read_web_url" in url_names

    # 3. Segmen keluarga tetap terisolasi (tidak mendapat read_web_url / search_regulation_sql)
    fam_tools, _ = get_satria_tools(
        user_segment="keluarga",
        last_user_msg="cek https://example.com dan permendagri 19 tahun 2026",
    )
    fam_names = _tool_names(fam_tools)
    assert "read_web_url" not in fam_names
    assert "search_regulation_sql" not in fam_names


def test_dynamic_mcp_tools_excludes_domain_prefixes_for_default_and_keluarga() -> None:
    for seg in ("default", "keluarga", "ghs"):
        dyn_tools = get_dynamic_mcp_tools(user_segment=seg, exclude_prefixes=MCP_DOMAIN_PREFIXES)
        dyn_names = _tool_names(dyn_tools)
        assert "vane_search" not in dyn_names
        assert "vane_scrape_url" not in dyn_names
