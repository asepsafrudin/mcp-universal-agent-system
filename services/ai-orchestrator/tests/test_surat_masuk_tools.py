"""
Unit test untuk Tool Kedinasan: get_daftar_surat_masuk_puu dan get_daftar_surat_masuk_ula.
"""

from mcp_tools import get_daftar_surat_masuk_puu, get_daftar_surat_masuk_ula


def test_get_daftar_surat_masuk_puu_fallback_recent():
    res = get_daftar_surat_masuk_puu.invoke({"tanggal": "hari ini", "limit": 3})
    assert "surat masuk" in res.lower()
    assert "puu" in res.lower()
    assert "• *Tanggal:*" in res
    assert "• *Dari:*" in res
    assert "• *Perihal:*" in res


def test_get_daftar_surat_masuk_puu_query_search():
    res = get_daftar_surat_masuk_puu.invoke({"query": "SPM", "limit": 3})
    assert "SPM" in res or "Tidak ditemukan" in res


def test_get_daftar_surat_masuk_ula_fallback_recent():
    res = get_daftar_surat_masuk_ula.invoke({"tanggal": "hari ini", "limit": 3})
    assert "surat masuk ula" in res.lower()
    assert "agenda ula:" in res.lower()
    assert "• *Nomor Surat:*" in res
    assert "• *Dari:*" in res
