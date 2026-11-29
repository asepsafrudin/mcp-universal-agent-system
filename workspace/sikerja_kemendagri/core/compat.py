"""Pembungkus kompatibilitas untuk runner lama (Fase 2).

Skrip-skrip historis (`pipeline_sikerja.py`, `sikerja_injector.py`,
`inject_oktober_sikerja.py`, `validator.py`) tidak lagi memuat logika sendiri.
Semuanya mendelegasikan ke :func:`core.runner.run` melalui :func:`legacy_main`.

Demi keamanan, mode bawaan shim adalah **dry-run**; injeksi nyata hanya terjadi
bila ``--live`` diberikan eksplisit.
"""

from __future__ import annotations

import argparse
from pathlib import Path

from core.runner import (
    DEFAULT_QUARANTINE_DIR,
    DEFAULT_SETTLE_SECONDS,
    RUN_ABORTED,
    RUN_NO_DATA,
    RUN_OK,
    RUN_PARTIAL,
    run,
)

_DEPRECATION = "modul ini sudah dipensiunkan; gunakan run_laporan.py (Fase 2)"

_EXIT_CODES = {RUN_OK: 0, RUN_PARTIAL: 1, RUN_NO_DATA: 2, RUN_ABORTED: 3}


def legacy_main(default_source: str, script_name: str, argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=f"{script_name}: {_DEPRECATION}",
    )
    parser.add_argument("--json", default=default_source, help="Path berkas JSON sumber")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--live", action="store_true", help="Kirim data ke portal (bawaan: dry-run)")
    mode.add_argument("--offline", action="store_true", help="Validasi data tanpa browser")
    mode.add_argument("--dry-run", action="store_true", help="Hitung diff tanpa injeksi (bawaan)")
    parser.add_argument("--headed", action="store_true", help="Tampilkan browser")
    parser.add_argument("--threshold", type=float, default=None, help="Ambang pencocokan keterangan")
    parser.add_argument("--skp-min-score", type=float, default=None, help="Ambang pemetaan uraian tugas")
    parser.add_argument(
        "--settle", type=float, default=DEFAULT_SETTLE_SECONDS, help="Jeda sebelum verifikasi (detik)"
    )
    parser.add_argument(
        "--retry-unverified",
        type=int,
        default=0,
        help="Ronde retry untuk record belum terbukti (bawaan 0)",
    )
    parser.add_argument(
        "--quarantine-dir", default=str(DEFAULT_QUARANTINE_DIR), help="Direktori karantina"
    )
    parser.add_argument("--state", default=None, help="Path berkas state idempotensi")
    parser.add_argument("--report-dir", default=None, help="Direktori laporan rekonsiliasi")
    args = parser.parse_args(argv)

    source = Path(args.json)
    print(f"[{script_name}] sumber: {source}")
    if not args.live:
        print(f"[{script_name}] mode aman: dry-run (tambahkan --live untuk injeksi nyata)")
    print(f"[{script_name}] catatan: {_DEPRECATION}")

    kwargs: dict[str, object] = {
        "dry_run": not args.live,
        "offline": args.offline,
        "headless": not args.headed,
        "settle_seconds": args.settle,
        "retry_unverified": args.retry_unverified,
        "quarantine_dir": args.quarantine_dir,
    }
    if args.threshold is not None:
        kwargs["threshold"] = args.threshold
    if args.skp_min_score is not None:
        kwargs["skp_min_score"] = args.skp_min_score
    if args.state:
        kwargs["state_path"] = args.state
    if args.report_dir:
        kwargs["report_dir"] = args.report_dir

    report = run(str(source), **kwargs)  # type: ignore[arg-type]
    print(
        f"[{script_name}] status={report.status} mode={report.mode} "
        f"valid={report.valid_records}/{report.total_rows} "
        f"missing={report.missing_before} "
        f"verifikasi_hilang={report.still_missing_after}"
    )
    for problem in report.problems():
        print(f"  - baris {problem.row} [{problem.status}] {problem.detail}")
    for path in report.report_paths:
        print(f"  laporan: {path}")
    return _EXIT_CODES.get(report.status, 4)
