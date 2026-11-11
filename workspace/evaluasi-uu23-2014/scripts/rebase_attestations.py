#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""rebase_attestations.py — rebase hash master pada atestasi setelah dataset berubah.

Atestasi menyimpan `sha256_master` (versi dataset saat direview). Bila master berubah
karena dokumen LAIN, atestasi menjadi stale walau nilai field yang direview tidak berubah.

Skrip ini:
  1. membandingkan nilai field teratestasi pada master saat ini vs master backup;
  2. menolak rebase bila ada satu saja field yang berubah;
  3. memverifikasi `sha256_sumber` masih cocok dengan berkas bersih di manifest;
  4. menulis ulang `sha256_master` + catatan rebase (backup berkas atestasi lebih dulu).

Default DRY-RUN. `--apply` menulis.
"""

import argparse
import datetime
import hashlib
import json
import shutil
from pathlib import Path

ROOT = Path("/home/aseps/MCP")
PROJECT = ROOT / "workspace/evaluasi-uu23-2014"
ATTEST_DIR = PROJECT / "storage/attestations"
MASTER = ROOT / "storage/processed/saran_masukan_atomik/json/sarmak_master_atomik.json"
MANIFEST = PROJECT / "manifests/dokumen_sumber.json"
BACKUP_ROOT = ROOT / "storage/backups"
DEFAULT_BACKUP = BACKUP_ROOT / "task-237-20261020-151444/sarmak_master_atomik.json"


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load_jsonl(path: Path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--backup-master", default=str(DEFAULT_BACKUP),
                    help="Master pra-perubahan (JSON) untuk pembanding nilai field.")
    ap.add_argument("--apply", action="store_true", help="Tulis rebase (default dry-run).")
    args = ap.parse_args()

    backup_path = Path(args.backup_master)
    if not backup_path.exists():
        raise SystemExit(f"Backup master tidak ada: {backup_path}")

    old_hash, new_hash = sha256(backup_path), sha256(MASTER)
    old = {r["id_usulan"]: r for r in json.loads(backup_path.read_text(encoding="utf-8"))}
    new = {r["id_usulan"]: r for r in json.loads(MASTER.read_text(encoding="utf-8"))}

    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    doc_hash = {d["dokumen_sumber"]: d.get("sha256_bersih") for d in manifest["dokumen"]}

    files = sorted(ATTEST_DIR.glob("*.jsonl"))
    total = rebased = skipped = 0
    problems = []
    stamp = datetime.datetime.now().strftime("%Y-%m-%dT%H:%M:%S")

    for path in files:
        rows = load_jsonl(path)
        changed = False
        local = 0
        for row in rows:
            total += 1
            if row.get("sha256_master") != old_hash:
                skipped += 1
                continue
            rid, field = row.get("id_usulan"), row.get("field")
            before = (old.get(rid) or {}).get(field)
            after = (new.get(rid) or {}).get(field)
            if rid not in new:
                problems.append(f"{path.name}: {rid} tidak ada di master saat ini")
                continue
            if before != after:
                problems.append(f"{path.name}: {rid}.{field} berubah — atestasi harus direview ulang")
                continue
            doc = (new.get(rid) or {}).get("dokumen_sumber")
            if row.get("sha256_sumber") != doc_hash.get(doc):
                problems.append(f"{path.name}: {rid} sha256_sumber tidak cocok manifest")
                continue
            row["sha256_master"] = new_hash
            note = (f"Rebase hash master {stamp} pasca TASK-237: nilai field tidak berubah "
                    f"(diverifikasi terhadap {backup_path.parent.name}).")
            if note not in (row.get("catatan") or ""):
                row["catatan"] = (row.get("catatan") + " " + note).strip()
            rebased += 1
            local += 1
            changed = True

        if changed:
            print(f"{'APPLY' if args.apply else 'DRY-RUN'} {path.name}: {local} baris direbase")
            if args.apply:
                backup_dir = BACKUP_ROOT / f"task-237-attest-{datetime.datetime.now():%Y%m%d-%H%M%S}"
                backup_dir.mkdir(parents=True, exist_ok=True)
                shutil.copy2(path, backup_dir / path.name)
                path.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n",
                                encoding="utf-8")

    print(f"\nTotal baris atestasi: {total} · direbase: {rebased} · dilewati: {skipped}")
    print(f"sha256 master lama : {old_hash}")
    print(f"sha256 master baru : {new_hash}")
    if problems:
        print("MASALAH:")
        for p in problems:
            print("  -", p)
        return 1
    if not args.apply:
        print("DRY-RUN: tidak ada perubahan ditulis. Gunakan --apply.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
