"""Tes Fase 5: logika pembersihan fail-closed + guardrail keluaran Groq."""

import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[3]
PROJECT_DIR = REPO_ROOT / "workspace" / "sikerja_kemendagri"
sys.path.insert(0, str(PROJECT_DIR))

from core import cleanup  # noqa: E402
from core.cleanup import CleanupError  # noqa: E402

groq = pytest.importorskip("groq_logbook_processor")


# --- pembersihan ---------------------------------------------------------


def _row(item_id="11", teks="Rapat [TEST UJI INJEKSI] A", tabel="table_belum_diperiksa", tombol=True):
    onclick = f"del('{item_id}')" if item_id else ""
    return {"tabel": tabel, "teks": teks, "onclick": onclick, "ada_tombol": tombol}


def test_extract_item_id_variants():
    assert cleanup.extract_item_id("del('123')") == "123"
    assert cleanup.extract_item_id('del("456")') == "456"
    assert cleanup.extract_item_id("hapus(789)") is None
    assert cleanup.extract_item_id("") is None


def test_select_by_marker_is_case_insensitive():
    rows = [_row(teks="rapat [test uji injeksi] a"), _row(item_id="22", teks="kegiatan asli")]
    selected = cleanup.select_candidates(rows, marker="[TEST UJI INJEKSI]")
    assert [item["id"] for item in selected] == ["11"]


def test_select_by_explicit_id():
    rows = [_row(item_id="11"), _row(item_id="22", teks="lain")]
    assert [item["id"] for item in cleanup.select_candidates(rows, ids=["22"])] == ["22"]


def test_select_skips_rows_without_delete_button():
    rows = [_row(tombol=False)]
    assert cleanup.select_candidates(rows, marker="[TEST UJI INJEKSI]") == []


def test_select_deduplicates_ids():
    rows = [_row(), _row()]
    assert len(cleanup.select_candidates(rows, marker="[TEST UJI INJEKSI]")) == 1


def test_assert_safe_blocks_apply_without_candidates():
    with pytest.raises(CleanupError):
        cleanup.assert_safe([], "apply")
    cleanup.assert_safe([], "dry-run")  # dry-run tetap boleh


def test_manifest_records_targets_before_action():
    manifest = cleanup.build_manifest(
        [_row()], marker="[TEST UJI INJEKSI]", ids=[], mode="apply", source="x"
    )
    assert manifest["jumlah_kandidat"] == 1
    assert manifest["dihapus"] == []
    assert manifest["verifikasi"]["bersih"] is None


def test_apply_results_marks_verification():
    manifest = cleanup.build_manifest([_row()], mode="apply")
    cleanup.apply_results(manifest, deleted=["11"], failed=[], remaining_ids=[])
    assert manifest["verifikasi"] == {"masih_ada": [], "bersih": True}
    assert manifest["dihapus"] == ["11"]


def test_apply_results_reports_leftovers():
    manifest = cleanup.build_manifest([_row()], mode="apply")
    cleanup.apply_results(manifest, deleted=[], failed=[], remaining_ids=["11"])
    assert manifest["verifikasi"] == {"masih_ada": ["11"], "bersih": False}


def test_render_markdown_contains_counts():
    manifest = cleanup.build_manifest([_row()], marker="[TEST UJI INJEKSI]", mode="dry-run")
    text = cleanup.render_markdown(manifest)
    assert "Manifest Pembersihan" in text
    assert "**Kandidat:** 1" in text


# --- guardrail keluaran Groq ---------------------------------------------


def test_daftar_tugas_is_non_empty():
    assert groq.DAFTAR_TUGAS
    assert all(isinstance(item, str) and item.strip() for item in groq.DAFTAR_TUGAS)


def test_validasi_uraian_accepts_exact_match_with_normalization():
    kanonik = groq.DAFTAR_TUGAS[0]
    assert groq.validasi_uraian(kanonik.upper()) == kanonik
    assert groq.validasi_uraian("  " + kanonik.replace(" ", "   ") + " . ") == kanonik


def test_validasi_uraian_accepts_near_match():
    kanonik = groq.DAFTAR_TUGAS[0]
    nyaris = kanonik[:-1]  # hilang satu karakter terakhir
    assert groq.validasi_uraian(nyaris) == kanonik


def test_validasi_uraian_rejects_out_of_list():
    assert groq.validasi_uraian("Menghadiri apel pagi di lapangan kantor pusat") is None


def test_validasi_uraian_rejects_empty():
    assert groq.validasi_uraian("") is None
    assert groq.validasi_uraian("   ") is None


def test_rapikan_perbaikan_capitalizes_and_adds_period():
    assert groq.rapikan_perbaikan("  menyusun   laporan rutin ") == "Menyusun laporan rutin."


def test_rapikan_perbaikan_keeps_existing_punctuation():
    assert groq.rapikan_perbaikan("Sudah lengkap?") == "Sudah lengkap?"


def test_rapikan_perbaikan_uses_fallback():
    assert groq.rapikan_perbaikan("", "rapat koordinasi") == "Rapat koordinasi."


def test_rapikan_perbaikan_empty_returns_empty():
    assert groq.rapikan_perbaikan("", "") == ""
