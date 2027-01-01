#!/usr/bin/env python3
"""scripts/ops/storage_maintenance_bimonthly.py — Perawatan storage tiap 2 bulan.

Dijadwalkan cron: `0 5 1 1,3,5,7,9,11 *` (tanggal 1, bulan ganjil, 05:00 WIB).

Urutan kerja (berurutan, tidak paralel):
1. Prune backup lama lewat scripts/ops/prune_storage_backups.py
   — default usia >= 60 hari, menyisakan 1 direktori terbaru per keluarga,
   dan MENOLAK jalan (fail-closed) bila daftar rujukan dokumen kosong.
2. Hapus installer arsip usang di storage/downloads (default >30 hari).
3. Tulis laporan ke storage/reports/ dan kirim SATU notifikasi WhatsApp.

Default: dry-run. Cron memakai `--apply`.
"""
from __future__ import annotations

import argparse
import logging
import subprocess
import sys
from datetime import datetime
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
PRUNE = REPO_ROOT / "scripts" / "ops" / "prune_storage_backups.py"
DOWNLOADS = REPO_ROOT / "storage" / "downloads"
REPORTS = REPO_ROOT / "storage" / "reports"
LOG_FILE = REPO_ROOT / "logs" / "storage_maintenance.log"
INSTALLER_SUFFIXES = (".tar.gz", ".tgz", ".zip", ".tar")


def _setup_logger() -> logging.Logger:
    log = logging.getLogger("storage_maintenance")
    log.setLevel(logging.INFO)
    if log.handlers:
        return log
    LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
    formatter = logging.Formatter("[%(asctime)s] [%(levelname)s] %(message)s", datefmt="%Y-%m-%d %H:%M:%S")
    fh = logging.FileHandler(LOG_FILE, encoding="utf-8")
    fh.setFormatter(formatter)
    log.addHandler(fh)
    # Konsol hanya saat interaktif: mencegah log dobel saat cron me-redirect stdout.
    if sys.stdout.isatty():
        ch = logging.StreamHandler(sys.stdout)
        ch.setFormatter(formatter)
        log.addHandler(ch)
    return log


log = _setup_logger()


def prune_backups(apply: bool, min_age_days: float, keep_newest: int):
    """Jalankan prune_storage_backups.py dan kembalikan (rc, stdout, stderr)."""
    cmd = [
        sys.executable, str(PRUNE),
        "--min-age-days", str(min_age_days),
        "--keep-newest-per-family", str(keep_newest),
        "--manifest-dir", str(REPORTS),
    ]
    if apply:
        cmd.append("--apply")
    proc = subprocess.run(cmd, capture_output=True, text=True)
    return proc.returncode, proc.stdout.strip(), proc.stderr.strip()


def clean_installers(apply: bool, min_age_days: float):
    """Hapus installer arsip usang (tidak dipakai runtime)."""
    now = datetime.now().timestamp()
    removed, total_bytes = [], 0
    if not DOWNLOADS.is_dir():
        return removed, total_bytes
    for path in sorted(DOWNLOADS.iterdir()):
        if not path.is_file() or not path.name.endswith(INSTALLER_SUFFIXES):
            continue
        age_days = (now - path.stat().st_mtime) / 86400
        if age_days < min_age_days:
            continue
        size = path.stat().st_size
        log.info("%s installer usang: %s (%.1f MB, umur %.1f hari)",
                 "HAPUS" if apply else "KANDIDAT", path.name, size / 1048576, age_days)
        if apply:
            path.unlink()
        removed.append((path.name, size))
        total_bytes += size
    return removed, total_bytes


def main() -> int:
    parser = argparse.ArgumentParser(description="Perawatan storage 2-bulanan (dry-run default)")
    parser.add_argument("--apply", action="store_true", help="Eksekusi penghapusan (default dry-run)")
    parser.add_argument("--min-age-days-backups", type=float, default=60.0,
                        help="Usia minimum backup yang boleh dipangkas (default 60 hari)")
    parser.add_argument("--min-age-days-downloads", type=float, default=30.0,
                        help="Usia minimum installer usang (default 30 hari)")
    parser.add_argument("--keep-newest-per-family", type=int, default=1,
                        help="Jumlah backup terbaru yang dipertahankan per keluarga (default 1)")
    parser.add_argument("--no-notify", action="store_true", help="Jangan kirim notifikasi WhatsApp")
    args = parser.parse_args()

    stamp = datetime.now().strftime("%Y%m%dT%H%M%S")
    log.info("=== Perawatan storage mulai (mode=%s) ===", "APPLY" if args.apply else "DRY-RUN")

    prune_rc, prune_out, prune_err = prune_backups(
        args.apply, args.min_age_days_backups, args.keep_newest_per_family)
    for line in (prune_out or "").splitlines():
        log.info("[prune] %s", line)
    for line in (prune_err or "").splitlines():
        log.warning("[prune] %s", line)

    blocked = prune_rc == 2  # fail-closed guard menolak jalan
    installers, installer_bytes = ([], 0) if blocked else clean_installers(
        args.apply, args.min_age_days_downloads)

    status = "DIBATALKAN (fail-closed: daftar rujukan kosong)" if blocked else "OK"
    report = REPORTS / f"storage-maintenance-{stamp}.md"
    REPORTS.mkdir(parents=True, exist_ok=True)
    report.write_text(
        "\n".join([
            f"# Perawatan storage 2-bulanan — {datetime.now().isoformat()}",
            "",
            f"- Mode: **{'APPLY' if args.apply else 'DRY-RUN'}**",
            f"- Status: **{status}**",
            f"- Prune backup: rc={prune_rc}, ambang {args.min_age_days_backups:g} hari, "
            f"keep-newest-per-family={args.keep_newest_per_family}",
            f"- Installer usang (> {args.min_age_days_downloads:g} hari): "
            f"{len(installers)} berkas / {installer_bytes / 1048576:.1f} MB",
            "",
            "## Keluaran prune", "```", prune_out or "(kosong)", "```", "",
            "## Stderr prune", "```", prune_err or "(kosong)", "```", "",
        ]),
        encoding="utf-8",
    )
    log.info("Laporan: %s", report)

    summary = (
        f"🧹 *PERAWATAN STORAGE 2-BULANAN — {status}*\n\n"
        f"• Waktu: {datetime.now():%d %b %Y %H:%M} WIB\n"
        f"• Mode: {'APPLY' if args.apply else 'DRY-RUN'}\n"
        f"• Installer usang dihapus: {len(installers)} berkas "
        f"({installer_bytes / 1048576:.1f} MB)\n"
        f"• Laporan: `{report.relative_to(REPO_ROOT)}`\n"
    )
    if not args.no_notify:
        try:
            sys.path.insert(0, str(REPO_ROOT))
            from scripts.satria_notifier import send_satria_message

            sent = send_satria_message(summary)
            if sent:
                log.info("Notifikasi WhatsApp terkirim/terjadwal.")
            else:
                log.warning("Notifikasi WhatsApp tidak terkirim (send_satria_message=False).")
        except Exception as exc:  # noqa: BLE001 - notifikasi tidak boleh menggagalkan perawatan
            log.warning("Notifikasi WhatsApp gagal: %s", exc)

    log.info("=== Perawatan storage selesai (status=%s) ===", status)
    return prune_rc if blocked else 0


if __name__ == "__main__":
    sys.exit(main())
