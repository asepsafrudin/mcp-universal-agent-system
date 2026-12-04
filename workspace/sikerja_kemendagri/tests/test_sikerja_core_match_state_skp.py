"""Tes matcher, pemetaan SKP fail-closed, dan state atomik (Fase 2)."""

import json
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO_ROOT / "workspace" / "sikerja_kemendagri"))

from core.loader import Record  # noqa: E402
from core.matcher import RemoteRecord, diff, similarity  # noqa: E402
from core.skp import Option, UnmappedTaskError, choose_option, load_peta_uraian  # noqa: E402
from core.state import StateCorruptError, SyncState  # noqa: E402


def _record(uraian="Tugas A", tanggal="05-01-2026", jam="08:00", keterangan="Rapat koordinasi lintas komponen"):
    return Record(
        hash_id="h1",
        row=2,
        uraian_tugas=uraian,
        tanggal=tanggal,
        tanggal_iso="2026-01-05",
        jam_mulai=jam,
        jam_selesai="09:00",
        keterangan=keterangan,
    )


def _remote(tanggal="05-01-2026", jam="08:00", keterangan="Rapat koordinasi lintas komponen"):
    return RemoteRecord(
        tanggal=tanggal,
        jam_mulai=jam,
        uraian_tugas="Tugas A",
        keterangan=keterangan,
    )


# --- matcher -----------------------------------------------------------


def test_similarity_identical_is_one():
    assert similarity("Rapat koordinasi", "rapat   koordinasi") == 1.0


def test_same_date_and_time_similar_text_is_matched():
    result = diff([_record()], [_remote(keterangan="Rapat koordinasi lintas komponen.")])
    assert result.missing == []
    assert result.matched_count == 1


def test_same_date_different_time_is_not_matched():
    """Regresi P1-5: teks nyaris identik pada jam berbeda bukan record yang sama."""

    result = diff([_record(jam="08:00")], [_remote(jam="13:00")])
    assert result.matched == []
    assert len(result.missing) == 1


def test_different_date_is_not_matched():
    result = diff([_record(tanggal="05-01-2026")], [_remote(tanggal="06-01-2026")])
    assert result.missing


def test_same_slot_different_text_is_not_matched():
    result = diff(
        [_record(keterangan="Menyusun laporan bulanan")],
        [_remote(keterangan="Mengikuti apel pagi")],
    )
    assert result.missing


def test_remote_record_consumed_once():
    records = [_record(keterangan="Rapat koordinasi lintas komponen")]
    records.append(_record(keterangan="Rapat koordinasi lintas komponen"))
    result = diff(records, [_remote()])
    assert result.matched_count == 1
    assert len(result.missing) == 1


# --- skp ---------------------------------------------------------------


def test_exact_uraian_maps_to_option():
    options = [
        Option("1", "Memeriksa, mengagendakan, dan menyimpan surat masuk atau nota dinas"),
        Option("2", "Menyusun laporan operasional yang meliputi kinerja, pengeluaran"),
    ]
    match = choose_option("Menyusun laporan operasional yang meliputi kinerja, pengeluaran", options)
    assert match.value == "2"
    assert match.score == 1.0


def test_near_match_above_threshold_is_accepted():
    options = [Option("1", "Menyusun laporan operasional yang meliputi kinerja, pengeluaran, dan pencapaian tujuan")]
    match = choose_option("Menyusun laporan operasional yang meliputi kinerja, pengeluaran dan pencapaian tujuan", options)
    assert match.value == "1"
    assert match.score >= 0.86


def test_unmapped_when_no_option_is_close_enough():
    options = [Option("1", "Memeriksa dan mengagendakan surat masuk")]
    with pytest.raises(UnmappedTaskError):
        choose_option("Menghadiri rapat harmonisasi rancangan peraturan", options)


def test_unmapped_when_candidates_are_ambiguous():
    options = [Option("1", "Melaksanakan tugas kedinasan lain"), Option("2", "Melaksanakan tugas kedinasan lain")]
    with pytest.raises(UnmappedTaskError):
        choose_option("Melaksanakan tugas kedinasan lain", options)


def test_unmapped_when_dropdown_empty():
    with pytest.raises(UnmappedTaskError):
        choose_option("Tugas apa pun", [])


def test_no_fallback_to_first_option():
    """Regresi P0-3: tidak boleh ada pemilihan opsi pertama secara diam-diam."""

    options = [Option("1", "Memeriksa surat masuk"), Option("2", "Menyusun laporan")]
    with pytest.raises(UnmappedTaskError):
        choose_option("Mengikuti apel pagi", options)


# --- peta uraian tugas (keputusan pemilik data atas dropdown kembar) ----

PETA_TEKS = (
    "Memeriksa, mengagendakan, dan menyimpan surat masuk atau nota dinas di lingkungan badan"
)


def _opsi_kembar():
    """Dua opsi dropdown yang teksnya identik (kasus nyata portal, ID 757022/757016)."""

    return [
        Option("757022", f"2. {PETA_TEKS}"),
        Option("757016", f"8. {PETA_TEKS}"),
    ]


def test_peta_uraian_memilih_value_keputusan_pemilik_data():
    match = choose_option(PETA_TEKS, _opsi_kembar(), peta={PETA_TEKS.lower(): "757022"})
    assert match.value == "757022"
    assert match.score == 1.0


def test_peta_uraian_value_tidak_ada_di_dropdown_tetap_fail_closed():
    with pytest.raises(UnmappedTaskError) as excinfo:
        choose_option(PETA_TEKS, _opsi_kembar(), peta={PETA_TEKS.lower(): "999999"})
    assert "999999" in str(excinfo.value)


def test_tanpa_peta_opsi_kembar_tetap_ditolak():
    """Tanpa keputusan eksplisit, dua opsi kembar wajib tetap ambigu (fail-closed)."""

    with pytest.raises(UnmappedTaskError):
        choose_option(PETA_TEKS, _opsi_kembar(), peta={})


def test_peta_dari_manifest_resmi_valid_dan_konsisten():
    peta = load_peta_uraian()
    assert peta, "blok 'pemetaan_uraian_tugas' wajib ada di manifest"
    assert peta.get(PETA_TEKS.lower()) == "757022"

    manifest = json.loads((REPO_ROOT / "config" / "sikerja" / "taksonomi-skp.json").read_text(encoding="utf-8"))
    kanonik = {item["teks_kanonik"] for item in manifest["opsi"]}
    for teks in peta:
        assert teks in {teks_kanonik.lower() for teks_kanonik in kanonik}, teks


# --- state -------------------------------------------------------------


def test_state_marks_and_reads_success(tmp_path):
    state = SyncState(tmp_path / "state.json")
    assert state.is_success("h1") is False
    state.mark_success("h1", "Rapat koordinasi")
    assert state.is_success("h1") is True
    assert state.success_hashes() == {"h1"}


def test_state_write_is_atomic(tmp_path):
    state = SyncState(tmp_path / "state.json")
    state.mark_success("h1", "Rapat koordinasi")
    assert not list(tmp_path.glob("*.tmp"))
    payload = json.loads((tmp_path / "state.json").read_text(encoding="utf-8"))
    assert payload["h1"]["status"] == "SUCCESS"


def test_state_mark_failure_is_not_success(tmp_path):
    state = SyncState(tmp_path / "state.json")
    state.mark_failure("h2", "Catatan", "HTTP 500")
    assert state.is_success("h2") is False
    assert state.entries()["h2"]["reason"] == "HTTP 500"


def test_corrupt_state_raises_instead_of_resetting(tmp_path):
    path = tmp_path / "state.json"
    path.write_text("{bukan json", encoding="utf-8")
    with pytest.raises(StateCorruptError) as excinfo:
        SyncState(path).entries()
    assert "reset otomatis dilarang" in str(excinfo.value)
