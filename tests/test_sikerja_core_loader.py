"""Tes Strict Ingestion + Future-Date Guard pada ``core.loader`` (Fase 2)."""

import json
import sys
from datetime import datetime
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "workspace" / "sikerja_kemendagri"))

from core.guard import WIB  # noqa: E402
from core.loader import (  # noqa: E402
    SKIP_DUPLICATE,
    SKIP_EMPTY_KETERANGAN,
    SKIP_EMPTY_URAIAN,
    SKIP_END_BEFORE_START,
    SKIP_FUTURE,
    SKIP_INVALID_DATETIME,
    load_records,
)

HEADER = [
    "Uraian Tugas",
    "Tanggal, Jam Mulai",
    "Tanggal, Jam Selesai",
    "Keterangan Pekerjaan",
    "Perbaikan Keterangan Pekerjaan",
]
NOW = datetime(2026, 2, 1, 0, 0, tzinfo=WIB)


def _source(tmp_path: Path, rows: list[list[str]]) -> Path:
    path = tmp_path / "sumber.json"
    path.write_text(json.dumps({"values": [HEADER, *rows]}), encoding="utf-8")
    return path


def _row(uraian="Tugas A", mulai="2026-01-05 08:00:00", selesai="2026-01-05 09:00:00", ket="Rapat A", perbaikan=""):
    return [uraian, mulai, selesai, ket, perbaikan]


def test_empty_uraian_is_skipped_without_dummy_narrative(tmp_path):
    result = load_records(_source(tmp_path, [_row(uraian="")]), now=NOW)
    assert result.records == []
    assert [item.reason for item in result.skipped] == [SKIP_EMPTY_URAIAN]


def test_empty_keterangan_is_skipped_without_dummy_narrative(tmp_path):
    result = load_records(_source(tmp_path, [_row(ket="", perbaikan="")]), now=NOW)
    assert result.records == []
    assert [item.reason for item in result.skipped] == [SKIP_EMPTY_KETERANGAN]


def test_future_record_is_skipped(tmp_path):
    row = _row(mulai="2026-03-01 08:00:00", selesai="2026-03-01 09:00:00")
    result = load_records(_source(tmp_path, [row]), now=NOW)
    assert result.records == []
    assert [item.reason for item in result.skipped] == [SKIP_FUTURE]


def test_duplicate_rows_are_collapsed(tmp_path):
    result = load_records(_source(tmp_path, [_row(), _row()]), now=NOW)
    assert len(result.records) == 1
    assert [item.reason for item in result.skipped] == [SKIP_DUPLICATE]
    assert "baris 2" in result.skipped[0].detail


def test_time_is_normalized_and_iso_separator_accepted(tmp_path):
    row = _row(mulai="2026-01-05T8:05:00", selesai="2026-01-05T17:30")
    record = load_records(_source(tmp_path, [row]), now=NOW).records[0]
    assert (record.jam_mulai, record.jam_selesai) == ("08:05", "17:30")
    assert record.tanggal == "05-01-2026"
    assert record.tanggal_iso == "2026-01-05"
    assert len(record.hash_id) == 12


def test_end_before_start_is_skipped(tmp_path):
    row = _row(mulai="2026-01-05 09:00:00", selesai="2026-01-05 08:00:00")
    result = load_records(_source(tmp_path, [row]), now=NOW)
    assert result.records == []
    assert [item.reason for item in result.skipped] == [SKIP_END_BEFORE_START]


def test_invalid_datetime_is_skipped(tmp_path):
    row = _row(mulai="05 Januari 2026", selesai="2026-01-05 09:00:00")
    result = load_records(_source(tmp_path, [row]), now=NOW)
    assert result.records == []
    assert [item.reason for item in result.skipped] == [SKIP_INVALID_DATETIME]


def test_perbaikan_keterangan_preferred_over_raw(tmp_path):
    row = _row(ket="rapat koordinasi", perbaikan="Menghadiri rapat koordinasi lintas komponen.")
    record = load_records(_source(tmp_path, [row]), now=NOW).records[0]
    assert record.keterangan == "Menghadiri rapat koordinasi lintas komponen."


def test_hash_is_stable_and_ignores_keterangan_text(tmp_path):
    first = load_records(_source(tmp_path, [_row(ket="Versi A")]), now=NOW).records[0]
    second = load_records(_source(tmp_path, [_row(ket="Versi B")]), now=NOW).records[0]
    assert first.hash_id == second.hash_id


def test_blank_rows_do_not_crash(tmp_path):
    result = load_records(_source(tmp_path, [[""], ["", ""]]), now=NOW)
    assert result.records == []
    assert result.total_rows == 2
    assert len(result.skipped) == 2
