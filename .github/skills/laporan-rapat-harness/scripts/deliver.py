#!/usr/bin/env python3
"""Serah-terima berkas laporan dengan checksum, tanpa menimpa kecuali --force."""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sys
from pathlib import Path


def md5(path: Path) -> str:
    h = hashlib.md5()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--src", action="append", required=True, help="Berkas sumber (ulangi)")
    ap.add_argument("--dest", required=True, help="Folder tujuan")
    ap.add_argument("--force", action="store_true", help="Timpa berkas tujuan")
    ap.add_argument("--manifest", help="Tulis manifest JSON ke jalur ini")
    args = ap.parse_args()

    dest = Path(args.dest).expanduser()
    if not dest.is_dir():
        print(f"❌ Folder tujuan tidak ditemukan: {dest}", file=sys.stderr)
        return 1

    results = []
    failed = False
    for raw in args.src:
        src = Path(raw).expanduser()
        if not src.is_file():
            print(f"❌ Sumber tidak ditemukan: {src}", file=sys.stderr)
            failed = True
            continue
        target = dest / src.name
        if target.exists() and not args.force:
            results.append({"file": src.name, "status": "dilewati", "reason": "sudah ada"})
            print(f"⚠️  dilewati (sudah ada): {src.name}")
            continue
        shutil.copy2(src, target)
        same = md5(src) == md5(target)
        results.append({"file": src.name, "status": "disalin" if same else "beda"})
        print(f"{'✅' if same else '❌'} {src.name} → {target} ({'identik' if same else 'BEDA'})")
        failed = failed or not same

    if args.manifest:
        Path(args.manifest).write_text(
            json.dumps({"dest": str(dest), "files": results}, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        print(f"Manifest: {args.manifest}")

    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
