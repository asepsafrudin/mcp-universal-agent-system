#!/usr/bin/env python3
"""scripts/ops/prune_storage_backups.py — Pangkas backup task lama secara fail-closed.

Latar belakang: pada 26 Nov 2026 pemangkasan manual menghapus 229 direktori
(815 MB) alih-alih 146 (439 MB) karena daftar proteksi terbaca kosong akibat
perintah pembuat daftar dan pembaca daftar dieksekusi paralel. Skrip ini
menggantikan pola tersebut:

- **Fail-closed**: menolak berjalan bila daftar rujukan dokumen kosong atau
  kurang dari `--min-refs`.
- **Dry-run sebagai default**: penghapusan hanya terjadi dengan `--apply`.
- **Manifest sebelum hapus**: kandidat ditulis lebih dulu ke `storage/reports/`.
- Rujukan dikumpulkan **di dalam satu proses** (tanpa race).

Contoh:
    python3 scripts/ops/prune_storage_backups.py                # dry-run
    python3 scripts/ops/prune_storage_backups.py --apply        # hapus
    python3 scripts/ops/prune_storage_backups.py --min-age-days 60 --apply
"""
from __future__ import annotations

import argparse
import re
import shutil
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_BACKUPS = REPO_ROOT / "storage" / "backups"
DEFAULT_SCAN_ROOTS = ("tasks", "docs", "workspace")
REF_RE = re.compile(r"storage/backups/([A-Za-z0-9._-]+)")

# Backup sistem/terkelola yang tidak boleh disentuh skrip ini.
PROTECTED = {
    "postgres",
    "sqlite",
    "rbac-ltm",
    "legacy_env_backups",
    "mcp_schemas_legacy_backup",
}


def collect_refs(scan_roots: tuple[str, ...]) -> set[str]:
    """Kumpulkan nama direktori backup yang dirujuk dokumen (satu proses)."""
    refs: set[str] = set()
    for raw in scan_roots:
        root = Path(raw)
        if not root.is_absolute():
            root = REPO_ROOT / raw
        if not root.exists():
            continue
        for path in root.rglob("*"):
            if not path.is_file() or path.suffix.lower() not in {".md", ".json", ".txt", ".yaml", ".yml"}:
                continue
            try:
                text = path.read_text(encoding="utf-8", errors="ignore")
            except OSError:
                continue
            refs.update(REF_RE.findall(text))
    return refs


def dir_size_mb(path: Path) -> int:
    out = subprocess.run(["du", "-sm", str(path)], capture_output=True, text=True).stdout.split()
    return int(out[0]) if out else 0


FAMILY_RE = re.compile(r"^(.*?)[-_]?\d{8}(?:[_-]?\d{4,6})?[A-Za-z0-9_-]*$")


def dir_family(name: str) -> str:
    """Nama 'keluarga' direktori: timestamp di belakang dibuang.

    Contoh: task-236-arsip-20261105_145804 -> task-236-arsip
            pgvector-uu23-sync-20261019-apply -> pgvector-uu23-sync
    """
    match = FAMILY_RE.match(name)
    base = match.group(1) if match else name
    return base.strip("-_") or name


def build_candidates(backups: Path, refs: set[str], min_age_days: float,
                     protect: set[str] | None = None, keep_newest: int = 0):
    """Daftar direktori yang layak dipangkas.

    - Selalu mengecualikan PROTECTED, `protect` (dari CLI), dan nama yang dirujuk.
    - `keep_newest` > 0 mempertahankan N direktori terbaru pada setiap keluarga
      (mis. hanya menyisakan 1 `pgvector-uu23-sync-*` terbaru).
    """
    protect = protect or set()
    now = time.time()
    entries = [d for d in backups.iterdir() if d.is_dir()]

    # Nama yang dilindungi karena menjadi anggota terbaru sebuah keluarga.
    family_keep: set[str] = set()
    if keep_newest > 0:
        families: dict[str, list[Path]] = {}
        for entry in entries:
            if entry.name in PROTECTED or entry.name in protect or entry.name in refs:
                continue
            families.setdefault(dir_family(entry.name), []).append(entry)
        for members in families.values():
            for entry in sorted(members, key=lambda p: p.stat().st_mtime, reverse=True)[:keep_newest]:
                family_keep.add(entry.name)

    candidates = []
    for entry in sorted(entries):
        if entry.name in PROTECTED or entry.name in protect or entry.name in refs:
            continue
        if entry.name in family_keep:
            continue
        age_days = (now - entry.stat().st_mtime) / 86400
        if age_days >= min_age_days:
            candidates.append((dir_size_mb(entry), round(age_days, 1), entry))
    return candidates


def main() -> int:
    parser = argparse.ArgumentParser(description="Pangkas backup task lama (fail-closed, dry-run default)")
    parser.add_argument("--backups", default=str(DEFAULT_BACKUPS), help="Direktori backup (default: storage/backups)")
    parser.add_argument("--scan-root", action="append", default=None,
                        help=f"Root dokumen pencari rujukan (boleh berulang; default: {', '.join(DEFAULT_SCAN_ROOTS)})")
    parser.add_argument("--min-age-days", type=float, default=30.0, help="Usia minimum direktori (hari)")
    parser.add_argument("--min-refs", type=int, default=1,
                        help="Minimum rujukan yang harus terdeteksi; bila kurang, skrip MENOLAK jalan (fail-closed)")
    parser.add_argument("--protect", action="append", default=None,
                        help="Nama direktori yang selalu dilindungi (boleh berulang)")
    parser.add_argument("--keep-newest-per-family", type=int, default=0,
                        help="Pertahankan N direktori terbaru pada setiap keluarga nama (default: 0)")
    parser.add_argument("--apply", action="store_true", help="Benar-benar hapus (tanpa ini hanya dry-run)")
    parser.add_argument("--manifest-dir", default=str(REPO_ROOT / "storage" / "reports"),
                        help="Direktori manifest audit")
    args = parser.parse_args()

    backups = Path(args.backups)
    if not backups.is_dir():
        print(f"ERROR: direktori backup tidak ada: {backups}", file=sys.stderr)
        return 1

    scan_roots = tuple(args.scan_root) if args.scan_root else DEFAULT_SCAN_ROOTS
    refs = collect_refs(scan_roots)

    # --- FAIL-CLOSED GUARD ---
    if len(refs) < args.min_refs:
        print(
            f"ABORT: hanya {len(refs)} rujukan backup terdeteksi (minimum {args.min_refs}).\n"
            f"       Tanpa daftar proteksi yang sah, penghapusan tidak dijalankan.\n"
            f"       Periksa --scan-root atau turunkan --min-refs secara sadar.",
            file=sys.stderr,
        )
        return 2

    candidates = build_candidates(
        backups,
        refs,
        args.min_age_days,
        protect=set(args.protect or ()),
        keep_newest=args.keep_newest_per_family,
    )
    total_mb = sum(mb for mb, _, _ in candidates)

    print(f"Rujukan dokumen terdeteksi : {len(refs)}")
    print(f"Kandidat (>={args.min_age_days:g} hari, tidak dirujuk): {len(candidates)} direktori / {total_mb} MB")

    if not candidates:
        print("Tidak ada kandidat. Selesai.")
        return 0

    manifest_dir = Path(args.manifest_dir)
    manifest_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%dT%H%M%S")
    manifest = manifest_dir / f"prune-backups-{stamp}.txt"
    with open(manifest, "w", encoding="utf-8") as fh:
        fh.write(f"# Manifest prune backup — {datetime.now().isoformat()}\n")
        fh.write(f"# Mode: {'APPLY' if args.apply else 'DRY-RUN'}\n")
        fh.write(f"# Kriteria: usia >= {args.min_age_days:g} hari, tidak dirujuk dokumen, bukan PROTECTED\n")
        fh.write(f"# Rujukan terdeteksi: {len(refs)} (scan: {', '.join(scan_roots)})\n")
        fh.write(f"# Total kandidat: {len(candidates)} direktori / {total_mb} MB\n")
        for mb, age, path in sorted(candidates, reverse=True):
            fh.write(f"{mb:5d} MB  umur {age:6.1f} hr  {path}\n")
    print(f"Manifest: {manifest}")

    if not args.apply:
        print("DRY-RUN: tidak ada yang dihapus. Jalankan ulang dengan --apply untuk mengeksekusi.")
        return 0

    refs_before = {name for name in refs if (backups / name).exists()}
    deleted_mb = 0
    for mb, _age, path in candidates:
        shutil.rmtree(path)
        deleted_mb += mb
    refs_after = {name for name in refs if (backups / name).exists()}

    print(f"DIHAPUS: {len(candidates)} direktori / ~{deleted_mb} MB")
    print(f"Rujukan dokumen utuh: {len(refs_after)}/{len(refs_before)} "
          f"(tidak ada yang hilang: {refs_before == refs_after})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
