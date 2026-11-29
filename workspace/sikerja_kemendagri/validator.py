#!/usr/bin/env python3
"""Validator read-only: bandingkan sumber JSON dengan portal SIKERJA.

Tidak pernah mengirim data (selalu ``dry_run=True``). Logika pencocokan berada
di ``core.matcher`` (bukan lagi heuristik 30 karakter pertama).
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from core.runner import run  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Validasi laporan SIKERJA (read-only)")
    parser.add_argument("--json", required=True, help="Path berkas JSON sumber")
    parser.add_argument("--threshold", type=float, default=None, help="Ambang pencocokan (0-1)")
    parser.add_argument("--headed", action="store_true", help="Tampilkan browser")
    args = parser.parse_args(argv)

    kwargs: dict[str, object] = {"dry_run": True, "headless": not args.headed}
    if args.threshold is not None:
        kwargs["threshold"] = args.threshold
    report = run(args.json, **kwargs)  # type: ignore[arg-type]

    print(f"Status validasi : {report.status}")
    print(f"Baris sumber    : {report.total_rows} (valid {report.valid_records})")
    print(f"Rekaman portal  : {report.remote_before}")
    print(f"Sudah ada       : {report.remote_before - report.missing_before}")
    print(f"Belum ada       : {report.missing_before}")
    if report.skipped:
        print(f"Dilewati        : {report.skip_reasons()}")
    for path in report.report_paths:
        print(f"Laporan         : {path}")
    return 0 if report.missing_before == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
