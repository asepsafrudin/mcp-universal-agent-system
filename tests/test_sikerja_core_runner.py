"""Tes orkestrasi ``core.runner`` pada mode offline (tanpa browser)."""

import json
import sys
from datetime import datetime
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "workspace" / "sikerja_kemendagri"))

from core.guard import WIB  # noqa: E402
from core.runner import RUN_NO_DATA, RUN_OK, STATUS_DRY_RUN, run  # noqa: E402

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


def _valid_row():
    return [
        "Menyusun laporan operasional",
        "2026-01-05 08:00:00",
        "2026-01-05 09:00:00",
        "Rapat koordinasi",
        "",
    ]


def test_offline_run_reports_dry_run_and_writes_reports(tmp_path):
    source = _source(tmp_path, [_valid_row()])
    report_dir = tmp_path / "laporan"
    report = run(source, offline=True, report_dir=report_dir, now=NOW)

    assert report.status == RUN_OK
    assert report.mode == "offline"
    assert [outcome.status for outcome in report.outcomes] == [STATUS_DRY_RUN]
    assert report.remote_before == 0
    assert len(report.report_paths) == 2
    for path in report.report_paths:
        assert Path(path).is_file()
    markdown = Path(report.report_paths[0]).read_text(encoding="utf-8")
    assert "Laporan Rekonsiliasi SIKERJA" in markdown
    assert STATUS_DRY_RUN in markdown


def test_run_without_valid_rows_does_not_touch_portal(tmp_path):
    source = _source(tmp_path, [["", "2026-01-05 08:00:00", "2026-01-05 09:00:00", "", ""]])
    report = run(source, offline=False, report_dir=tmp_path / "laporan", now=NOW)

    assert report.status == RUN_NO_DATA
    assert report.valid_records == 0
    assert report.outcomes == []
    assert report.skip_reasons() == {"SKIP_EMPTY_URAIAN": 1}
    assert "portal tidak dihubungi" in " ".join(report.notes)


def test_report_files_do_not_overwrite_each_other(tmp_path):
    source = _source(tmp_path, [_valid_row()])
    report_dir = tmp_path / "laporan"
    first = run(source, offline=True, report_dir=report_dir, now=NOW)
    second = run(source, offline=True, report_dir=report_dir, now=NOW)

    assert first.report_paths != second.report_paths
    assert all(Path(path).is_file() for path in second.report_paths)
