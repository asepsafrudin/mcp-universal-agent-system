#!/usr/bin/env python3
"""scripts/ops/prune_wsl_crash_dumps.py — Pangkas dump crash WSL secara fail-closed.

Latar belakang: insiden 1 Des 2026 menemukan 4 berkas `wsl-crash-*.dmp`
masing-masing ~3 GB (total 12 GB) di
`%LOCALAPPDATA%\\Temp\\wsl-crashes`, sisa SIGABRT extension host Node.

Skrip ini mengikuti norma operasi destruktif repo:
- **Fail-closed**: menolak berjalan bila daftar proteksi kosong.
- **Dry-run sebagai default**: penghapusan hanya dengan `--apply`.
- **Manifest sebelum hapus**: kandidat ditulis lebih dulu ke storage/reports/.
- **Tanpa paralel**: kandidat dikumpulkan dalam satu proses (tanpa race).
- **Verifikasi pasca-aksi**: kandidat hilang, berkas proteksi utuh, ruang naik.

Contoh:
    python3 scripts/ops/prune_wsl_crash_dumps.py                 # dry-run
    python3 scripts/ops/prune_wsl_crash_dumps.py --apply         # hapus
    python3 scripts/ops/prune_wsl_crash_dumps.py --min-age-days 7 --apply
"""
from __future__ import annotations

import argparse
import fnmatch
import shutil
import sys
import time
from datetime import datetime
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_TARGET = Path("/mnt/c/Users/aseps/AppData/Local/Temp/wsl-crashes")
CANDIDATE_GLOB = "wsl-crash-*.dmp"


def list_entries(target: Path) -> list[Path]:
    """Kumpulkan isi direktori dalam SATU proses (tanpa perintah paralel)."""
    return sorted((p for p in target.iterdir() if p.is_file()), key=lambda p: p.name)


def classify(entries: list[Path], min_age_days: float, keep_newest: int):
    """Pisahkan kandidat hapus dan daftar proteksi."""
    now = time.time()
    cdn = [p for p in entries if fnmatch.fnmatch(p.name, CANDIDATE_GLOB)]

    # Yang dilindungi: semua non-kandidat + N dump terbaru + dump yang masih muda.
    protected = [p for p in entries if not fnmatch.fnmatch(p.name, CANDIDATE_GLOB)]
    newest = sorted(cdn, key=lambda p: p.stat().st_mtime, reverse=True)[:keep_newest]
    protected.extend(newest)

    candidates = []
    for path in cdn:
        st = path.stat()
        age_days = (now - st.st_mtime) / 86400
        if path in newest or age_days < min_age_days:
            continue
        candidates.append((st.st_size, round(age_days, 1), path))
    return candidates, protected


def free_bytes(path: Path) -> int:
    return shutil.disk_usage(path).free


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Pangkas dump crash WSL (fail-closed, dry-run default)")
    parser.add_argument("--target", default=str(DEFAULT_TARGET),
                        help=f"Direktori dump (default: {DEFAULT_TARGET})")
    parser.add_argument("--min-age-days", type=float, default=3.0,
                        help="Usia minimum dump untuk boleh dihapus (default: 3 hari)")
    parser.add_argument("--keep-newest", type=int, default=1,
                        help="Jumlah dump terbaru yang selalu dipertahankan (default: 1)")
    parser.add_argument("--min-protected", type=int, default=1,
                        help="Minimum berkas proteksi; bila kurang, skrip MENOLAK jalan")
    parser.add_argument("--apply", action="store_true",
                        help="Benar-benar hapus (tanpa ini hanya dry-run)")
    parser.add_argument("--manifest-dir", default=str(REPO_ROOT / "storage" / "reports"),
                        help="Direktori manifest audit")
    args = parser.parse_args()

    target = Path(args.target)
    if not target.is_dir():
        print(f"ERROR: direktori target tidak ada: {target}", file=sys.stderr)
        return 1

    entries = list_entries(target)
    candidates, protected = classify(entries, args.min_age_days, args.keep_newest)

    # --- FAIL-CLOSED GUARD ---
    if len(protected) < args.min_protected:
        print(
            f"ABORT: hanya {len(protected)} berkas proteksi terdeteksi "
            f"(minimum {args.min_protected}).\n"
            f"       Tanpa daftar proteksi sah, penghapusan tidak dijalankan.",
            file=sys.stderr,
        )
        return 2
    missing = [p for p in protected if not p.exists()]
    if missing:
        print(f"ABORT: berkas proteksi hilang saat verifikasi: {missing}", file=sys.stderr)
        return 2

    total_mb = sum(size for size, _, _ in candidates) / (1024 * 1024)
    print(f"Total berkas di target     : {len(entries)}")
    print(f"Berkas proteksi (utuh)     : {len(protected)}")
    for path in protected:
        print(f"  PROTECT  {path.name}")
    print(f"Kandidat (>={args.min_age_days:g} hari) : {len(candidates)} berkas / {total_mb:.0f} MB")

    if not candidates:
        print("Tidak ada kandidat. Selesai.")
        return 0

    manifest_dir = Path(args.manifest_dir)
    manifest_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%dT%H%M%S")
    manifest = manifest_dir / f"prune-wsl-crash-dumps-{stamp}.txt"
    with open(manifest, "w", encoding="utf-8") as fh:
        fh.write(f"# Manifest prune dump crash WSL — {datetime.now().isoformat()}\n")
        fh.write(f"# Mode: {'APPLY' if args.apply else 'DRY-RUN'}\n")
        fh.write(f"# Target: {target}\n")
        fh.write(f"# Kriteria: pola {CANDIDATE_GLOB}, usia >= {args.min_age_days:g} hari, "
                 f"bukan {args.keep_newest} dump terbaru\n")
        fh.write(f"# Total kandidat: {len(candidates)} berkas / {total_mb:.0f} MB\n")
        fh.write("# --- KANDIDAT HAPUS ---\n")
        for size, age, path in sorted(candidates, reverse=True):
            fh.write(f"{size:>12d} B  umur {age:6.1f} hr  {path.name}\n")
        fh.write("# --- PROTEKSI (tidak disentuh) ---\n")
        for path in protected:
            fh.write(f"{path.stat().st_size:>12d} B  {path.name}\n")
    print(f"Manifest: {manifest}")

    if not args.apply:
        print("DRY-RUN: tidak ada yang dihapus. Jalankan ulang dengan --apply untuk mengeksekusi.")
        return 0

    before_free = free_bytes(target)
    deleted = 0
    failed: list[str] = []
    for size, _age, path in candidates:
        # Guard TOCTOU: pastikan metadata berkas belum berubah sebelum hapus.
        st = path.stat()
        if st.st_size != size:
            failed.append(f"{path.name} (ukuran berubah, dilewati)")
            continue
        try:
            path.unlink()
            deleted += 1
        except OSError as exc:
            failed.append(f"{path.name} ({exc})")

    after_free = free_bytes(target)

    # --- VERIFIKASI PASCA-AKSI ---
    still_there = [p.name for _s, _a, p in candidates if p.exists()]
    protected_after = [p for p in protected if p.exists()]
    checks = {
        "semua kandidat terhapus": not still_there,
        "berkas proteksi utuh": 0 < len(protected_after) == len(protected),
        "ruang disk bertambah": after_free > before_free,
        "tidak ada kegagalan": not failed,
    }

    with open(manifest, "a", encoding="utf-8") as fh:
        fh.write("# --- HASIL EKSEKUSI ---\n")
        fh.write(f"# Dihapus: {deleted}/{len(candidates)} berkas\n")
        fh.write(f"# Ruang bebas: {before_free} -> {after_free} B "
                 f"(+{(after_free - before_free) / (1024 ** 3):.2f} GB)\n")
        for name, ok in checks.items():
            fh.write(f"# {'OK   ' if ok else 'GAGAL'} {name}\n")
        for item in failed:
            fh.write(f"# GAGAL hapus: {item}\n")

    print(f"DIHAPUS: {deleted}/{len(candidates)} berkas | "
          f"ruang bebas +{(after_free - before_free) / (1024 ** 3):.2f} GB")
    for name, ok in checks.items():
        print(f"  {'OK    ' if ok else 'GAGAL '} {name}")
    for item in failed:
        print(f"  GAGAL hapus: {item}", file=sys.stderr)
    return 0 if all(checks.values()) else 3


if __name__ == "__main__":
    sys.exit(main())


