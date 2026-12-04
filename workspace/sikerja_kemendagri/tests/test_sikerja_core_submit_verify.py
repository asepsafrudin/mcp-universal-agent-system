"""Tes Fase 4: klasifikasi respons simpan, verifikasi injeksi, transisi status."""

import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO_ROOT / "workspace" / "sikerja_kemendagri"))

from core.loader import Record, compute_slot_key  # noqa: E402
from core.matcher import RemoteRecord  # noqa: E402
from core.portal import classify_save_response  # noqa: E402
from core.runner import (  # noqa: E402
    STATUS_INJECTED,
    STATUS_UNVERIFIED,
    STATUS_VERIFIED,
    RecordOutcome,
    RunReport,
    _finalize_leftover,
    _mark_verification,
    _timestamp,
)
from core.state import SyncState  # noqa: E402
from core.verify import InjectionVerification, verify_injection  # noqa: E402

KETERANGAN = "Menghadiri rapat koordinasi lintas komponen"


def _record(jam="08:00", uraian="Tugas A", keterangan=KETERANGAN) -> Record:
    return Record(
        hash_id="h" + jam.replace(":", ""),
        row=2,
        uraian_tugas=uraian,
        tanggal="05-01-2026",
        tanggal_iso="2026-01-05",
        jam_mulai=jam,
        jam_selesai="09:00",
        keterangan=keterangan,
        slot=compute_slot_key("05-01-2026", jam, uraian),
    )


def _remote(jam="08:00", uraian="Tugas A", keterangan=KETERANGAN) -> RemoteRecord:
    return RemoteRecord(
        tanggal="05-01-2026",
        jam_mulai=jam,
        uraian_tugas=uraian,
        keterangan=keterangan,
        sumber="Tahap Belum diperiksa",
    )


def _outcome(record: Record) -> RecordOutcome:
    return RecordOutcome(
        row=record.row,
        hash_id=record.hash_id,
        tanggal=record.tanggal,
        uraian_tugas=record.uraian_tugas,
        status=STATUS_INJECTED,
        detail="respons: json (success=true)",
    )


def test_json_success_is_accepted():
    result = classify_save_response(200, json.dumps({"success": True}))
    assert result.ok is True
    assert result.schema == "json"
    assert result.indicator == "ok"


def test_json_failure_flag_is_rejected():
    assert classify_save_response(200, json.dumps({"success": False})).ok is False


def test_json_status_gagal_is_rejected():
    assert classify_save_response(200, json.dumps({"status": "gagal"})).ok is False


def test_json_error_payload_is_rejected():
    assert classify_save_response(200, json.dumps({"error": "duplikat"})).ok is False


def test_http_error_is_rejected():
    result = classify_save_response(500, "boom")
    assert result.ok is False
    assert result.schema == "none"


def test_html_response_is_accepted_but_unproven():
    result = classify_save_response(200, "<html>ok</html>")
    assert result.ok is True
    assert result.schema == "html"


def test_empty_response_is_accepted_but_unproven():
    result = classify_save_response(200, "   ")
    assert result.ok is True
    assert result.schema == "empty"


def test_missing_status_is_rejected():
    assert classify_save_response(None, None).ok is False


def test_json_status_integer_satu_diterima():
    """Portal menjawab ``{"status": 1}`` saat simpan diterima (bukti 2026-11-29)."""

    result = classify_save_response(200, json.dumps({"status": 1}))
    assert result.ok is True
    assert result.indicator == "ok"


def test_json_status_integer_nol_ditolak():
    result = classify_save_response(200, json.dumps({"status": 0}))
    assert result.ok is False
    assert result.indicator == "fail"


class _FakeRequest:
    def __init__(self, method: str) -> None:
        self.method = method


class _FakeResponse:
    def __init__(self, url: str, method: str = "POST") -> None:
        self.url = url
        self.request = _FakeRequest(method)


def test_endpoint_simpan_add_pekerjaan_without_file_dikenali():
    """Regresi: POST ke endpoint simpan nyata harus dikenali sebagai respons simpan."""

    from core.portal import _is_save_response

    assert _is_save_response(
        _FakeResponse("https://sikerja.kemendagri.go.id/transaksi/add_pekerjaan_without_file/")
    )
    assert _is_save_response(
        _FakeResponse("https://sikerja.kemendagri.go.id/transaksi/home2/add/")
    )
    assert not _is_save_response(
        _FakeResponse("https://sikerja.kemendagri.go.id/transaksi/refresh_data/0/counter_proses")
    )
    assert not _is_save_response(
        _FakeResponse(
            "https://sikerja.kemendagri.go.id/transaksi/add_pekerjaan_without_file/", method="GET"
        )
    )


def test_slot_match_is_verified_with_slot_method():
    verification = verify_injection([_record()], [_remote()])
    assert [method for _r, method, _m in verification.verified] == ["slot"]
    assert verification.unverified == []


def test_similarity_fallback_when_slot_differs():
    record = _record(uraian="Uraian panjang dari sheet")
    remote = _remote(uraian="Uraian berbeda di portal")
    verification = verify_injection([record], [remote])
    assert [method for _r, method, _m in verification.verified] == ["similarity"]


def test_absent_record_is_unverified():
    verification = verify_injection([_record(jam="15:00")], [_remote(jam="08:00")])
    assert verification.verified == []
    assert [item.hash_id for item in verification.unverified] == ["h1500"]


def test_each_remote_record_consumed_once():
    verification = verify_injection([_record(), _record()], [_remote()])
    assert len(verification.verified) == 1
    assert len(verification.unverified) == 1


def test_verification_ringkas_counts():
    verification = verify_injection([_record(), _record(jam="15:00")], [_remote()])
    ringkas = verification.ringkas()
    assert ringkas["verified"] == 1
    assert ringkas["unverified"] == 1
    assert ringkas["metode"] == {"slot": 1}


def test_mark_verification_promotes_and_records_state(tmp_path):
    record = _record()
    outcomes = {record.hash_id: _outcome(record)}
    state = SyncState(tmp_path / "state.json")
    verification = InjectionVerification(
        verified=[(record, "slot", _remote())], unverified=[], remote_total=1
    )

    _mark_verification(verification, outcomes, state, {record.hash_id: record})

    assert outcomes[record.hash_id].status == STATUS_VERIFIED
    assert "terverifikasi via slot" in outcomes[record.hash_id].detail
    assert state.is_success(record.hash_id) is True
    assert state.entries()[record.hash_id]["slot"] == record.slot


def test_finalize_leftover_marks_unverified_and_quarantines(tmp_path):
    record = _record()
    outcomes = {record.hash_id: _outcome(record)}
    state = SyncState(tmp_path / "state.json")
    report = RunReport(started_at=_timestamp(), source_path="uji.json", mode="live")
    report.verification = {"unverified": 1}
    quarantine_dir = tmp_path / "karantina"

    total = _finalize_leftover(outcomes, {record.hash_id: record}, state, quarantine_dir, report)

    assert total == 1
    assert outcomes[record.hash_id].status == STATUS_UNVERIFIED
    assert state.is_success(record.hash_id) is False
    assert state.entries()[record.hash_id]["status"] == "FAILED"
    assert report.verification["unverified_final"] == 1
    assert len(report.quarantine) == 1
    payload = json.loads(Path(report.quarantine[0]).read_text(encoding="utf-8"))
    assert payload["jumlah"] == 1
    assert payload["records"][0]["hash_id"] == record.hash_id


def test_finalize_leftover_noop_without_pending(tmp_path):
    report = RunReport(started_at=_timestamp(), source_path="uji.json", mode="live")
    report.verification = {}
    total = _finalize_leftover({}, {}, SyncState(tmp_path / "state.json"), tmp_path / "k", report)
    assert total == 0
    assert report.quarantine == []
