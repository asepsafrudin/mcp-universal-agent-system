#!/usr/bin/env python3
"""Entrypoint produksi modul laporan SIKERJA (Fase 2 — satu sumber logika).

Contoh pemakaian::

    # validasi berkas sumber tanpa menyentuh portal
    python run_laporan.py --json data/november.json --offline

    # hitung selisih terhadap portal tanpa mengirim data
    python run_laporan.py --json data/november.json --dry-run

    # eksekusi penuh + verifikasi ulang + laporan rekonsiliasi
    python run_laporan.py --json data/november.json

Laporan hasil selalu ditulis ke ``storage/sikerja/reports/``.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from core.matcher import DEFAULT_THRESHOLD  # noqa: E402
from core.runner import (  # noqa: E402
    DEFAULT_PAUSE_SECONDS,
    DEFAULT_QUARANTINE_DIR,
    DEFAULT_REPORT_DIR,
    DEFAULT_SETTLE_SECONDS,
    DEFAULT_STATE_PATH,
    RUN_ABORTED,
    RUN_NO_DATA,
    RUN_OK,
    RUN_PARTIAL,
    run,
)
from core.skp import DEFAULT_MIN_SCORE  # noqa: E402

EXIT_CODES = {RUN_OK: 0, RUN_PARTIAL: 1, RUN_NO_DATA: 2, RUN_ABORTED: 3}


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Pipeline laporan SIKERJA Kemendagri")
    parser.add_argument("--json", required=True, help="Path berkas JSON sumber (hasil sinkronisasi sheet)")
    parser.add_argument("--offline", action="store_true", help="Hanya validasi data, tanpa browser")
    parser.add_argument("--dry-run", action="store_true", help="Hitung diff terhadap portal, tanpa injeksi")
    parser.add_argument("--headed", action="store_true", help="Tampilkan browser (default headless)")
    parser.add_argument("--account", default="ASEP", help="Sufiks akun kredensial SIKERJA (default: ASEP)")
    parser.add_argument(
        "--threshold", type=float, default=DEFAULT_THRESHOLD, help="Ambang pencocokan keterangan (0-1)"
    )
    parser.add_argument(
        "--skp-min-score", type=float, default=DEFAULT_MIN_SCORE, help="Ambang pemetaan uraian tugas (0-1)"
    )
    parser.add_argument("--pause", type=float, default=DEFAULT_PAUSE_SECONDS, help="Jeda antar entri (detik)")
    parser.add_argument(
        "--settle",
        type=float,
        default=DEFAULT_SETTLE_SECONDS,
        help="Jeda sebelum sapuan verifikasi (detik)",
    )
    parser.add_argument(
        "--retry-unverified",
        type=int,
        default=0,
        help="Ronde retry untuk record yang belum terbukti (bawaan 0 = tanpa retry)",
    )
    parser.add_argument(
        "--quarantine-dir", default=str(DEFAULT_QUARANTINE_DIR), help="Direktori karantina record tak terbukti"
    )
    parser.add_argument("--state", default=str(DEFAULT_STATE_PATH), help="Path berkas state idempotensi")
    parser.add_argument("--report-dir", default=str(DEFAULT_REPORT_DIR), help="Direktori laporan rekonsiliasi")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    report = run(
        args.json,
        dry_run=args.dry_run,
        offline=args.offline,
        headless=not args.headed,
        threshold=args.threshold,
        skp_min_score=args.skp_min_score,
        account=args.account,
        state_path=args.state,
        report_dir=args.report_dir,
        pause_seconds=args.pause,
        settle_seconds=args.settle,
        retry_unverified=args.retry_unverified,
        quarantine_dir=args.quarantine_dir,
    )

    print(f"Status      : {report.status}")
    print(f"Mode        : {report.mode}")
    print(f"Baris valid : {report.valid_records}/{report.total_rows}")
    if report.skipped:
        print(f"Dilewati    : {len(report.skipped)} baris -> {report.skip_reasons()}")
    print(f"Portal      : {report.remote_before} rekaman (sebelum)")
    print(f"Belum ada   : {report.missing_before}")
    for status, total in sorted(report.counts().items()):
        print(f"  - {status}: {total}")
    if report.still_missing_after is not None:
        print(f"Terverifikasi: {report.remote_after} rekaman; masih hilang: {report.still_missing_after}")

    problems = report.problems()
    if problems:
        print("\nPerlu tindakan manual:")
        for outcome in problems:
            print(f"  baris {outcome.row} [{outcome.status}] {outcome.detail}")

    for path in report.report_paths:
        print(f"Laporan: {path}")

    return EXIT_CODES.get(report.status, 4)


if __name__ == "__main__":
    raise SystemExit(main())
