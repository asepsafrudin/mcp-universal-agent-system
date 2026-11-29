"""Tes verifikasi state vs portal + CLI ``state_tool`` (Fase 3)."""

import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
PROJECT_DIR = REPO_ROOT / "workspace" / "sikerja_kemendagri"
sys.path.insert(0, str(PROJECT_DIR))

import state_tool  # noqa: E402
from core.loader import compute_slot_key  # noqa: E402
from core.matcher import RemoteRecord  # noqa: E402
from core.verify import verify_state  # noqa: E402

SLOT_AKTIF = compute_slot_key("05-01-2026", "08:00", "Tugas A")
SLOT_HILANG = compute_slot_key("06-01-2026", "08:00", "Tugas A")
SLOT_MANUAL = compute_slot_key("07-01-2026", "09:00", "Tugas A")
HASH_AKTIF = "aaaaaaaaaaaa"
HASH_HILANG = "bbbbbbbbbbbb"
HASH_LEGACY = "5ebef58a"


def _remote(tanggal="05-01-2026", jam="08:00", keterangan="Rapat koordinasi", sumber="Tahap Belum diperiksa"):
    return RemoteRecord(
        tanggal=tanggal,
        jam_mulai=jam,
        uraian_tugas="Tugas A",
        keterangan=keterangan,
        sumber=sumber,
    )


def _entries():
    return {
        HASH_AKTIF: {"status": "SUCCESS", "slot": SLOT_AKTIF, "keterangan": "Rapat koordinasi"},
        HASH_HILANG: {"status": "SUCCESS", "slot": SLOT_HILANG, "keterangan": "Sudah dihapus"},
        HASH_LEGACY: {"status": "SUCCESS", "keterangan": "Entri lama"},
        "cccccccccccc": {"status": "FAILED", "slot": SLOT_MANUAL, "reason": "HTTP 500"},
    }


def test_verify_matches_success_entries_present_in_portal():
    result = verify_state(_entries(), [_remote()])
    assert [key for key, _ in result.matched] == [HASH_AKTIF]
    assert result.orphan_state == [HASH_HILANG]


def test_verify_legacy_entries_are_not_expected_on_portal():
    result = verify_state(_entries(), [])
    assert result.state_legacy == 1
    assert HASH_LEGACY not in result.orphan_state
    assert result.state_success == 3


def test_verify_failed_entries_are_ignored():
    result = verify_state(_entries(), [_remote()])
    assert "cccccccccccc" not in result.orphan_state


def test_verify_reports_untracked_remote_and_per_tab():
    remote = [_remote(), _remote(tanggal="08-01-2026", sumber="Tahap Disetujui")]
    result = verify_state(_entries(), remote)
    assert len(result.untracked_remote) == 1
    assert result.untracked_remote[0].sumber == "Tahap Disetujui"
    assert result.per_tab == {"Tahap Belum diperiksa": 1, "Tahap Disetujui": 1}


def test_verify_detects_portal_duplicates():
    result = verify_state({}, [_remote(), _remote()])
    assert len(result.duplicates) == 1
    assert result.ringkas()["duplicates"] == 1


def test_verify_empty_inputs_are_safe():
    result = verify_state({}, [])
    assert result.ringkas()["matched"] == 0
    assert result.ringkas()["orphan_state"] == 0


# --- CLI state_tool -------------------------------------------------------


def _write_state(tmp_path: Path, payload: dict) -> Path:
    path = tmp_path / "state.json"
    path.write_text(json.dumps(payload), encoding="utf-8")
    return path


def test_cli_stats(tmp_path, capsys):
    path = _write_state(tmp_path, _entries())
    assert state_tool.main(["--state", str(path), "stats"]) == 0
    out = capsys.readouterr().out
    assert '"legacy": 1' in out
    assert '"current": 3' in out


def test_cli_archive_legacy_dry_run_does_not_write(tmp_path, capsys):
    path = _write_state(tmp_path, {HASH_LEGACY: {"status": "SUCCESS"}})
    assert state_tool.main(["--state", str(path), "archive-legacy"]) == 0
    assert "DRY-RUN" in capsys.readouterr().out
    assert HASH_LEGACY in json.loads(path.read_text(encoding="utf-8"))


def test_cli_archive_legacy_apply_writes(tmp_path, capsys):
    path = _write_state(tmp_path, {HASH_LEGACY: {"status": "SUCCESS"}})
    assert state_tool.main(["--state", str(path), "archive-legacy", "--apply"]) == 0
    assert "DITERAPKAN" in capsys.readouterr().out
    payload = json.loads(path.read_text(encoding="utf-8"))
    assert HASH_LEGACY in payload["_legacy"]


def test_cli_corrupt_state_fails_closed(tmp_path, capsys):
    path = tmp_path / "state.json"
    path.write_text("{rusak", encoding="utf-8")
    assert state_tool.main(["--state", str(path), "stats"]) == 3
    assert "FATAL" in capsys.readouterr().out
