#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""apply_rekomendasi_kebijakan.py — pindahkan baris saran/rekomendasi kebijakan ke K2.

Dipakai untuk baris yang berasal dari blok *saran/masukan/rekomendasi kebijakan*
dokumen pengusul, bukan rumusan pasal/ayat (sumber biasanya menulis `Batang Tubuh: -`).
Pipeline cenderung menebak `rujukan_pasal` dari topik lalu memberi `REDLINE_PASAL`,
sehingga baris non-normatif tampil di Bagian I. `--target K4` dipakai bila baris hanya
mengulang norma eksisting tanpa usulan perubahan (reason `BUKAN_USULAN`).

Pemakaian:
    python3 apply_rekomendasi_kebijakan.py \
        --ids SARM-DAERAH-13-019 --sumber "BAGIAN IV" --dasar "TASK-259: ..."
    python3 apply_rekomendasi_kebijakan.py ... --apply

Aksi per ID:
  - section/presentasi -> K2_KAJIAN_PERMASALAHAN, reason/alasan -> REKOMENDASI
  - badge penanda (default: arahan kebijakan umum, lokus inferensi pipeline)
  - ledger: baris yang sudah ada di `--ledger` diubah ke PINDAH_K2; baris baru
    ditulis ke `--ledger-baru`

Master tidak diubah. Default DRY-RUN; `--apply` membackup kedua ledger + peta strict.
"""

import argparse
import hashlib
import json
import re
import shutil
from datetime import datetime
from pathlib import Path

ROOT = Path("/home/aseps/MCP")
PROJECT = ROOT / "workspace/evaluasi-uu23-2014"
STRICT = PROJECT / "storage/reports/strict-presentasi.jsonl"
MASTER = ROOT / "storage/processed/saran_masukan_atomik/json/sarmak_master_atomik.json"
MANIFEST = PROJECT / "manifests/dokumen_sumber.json"
LEDGER = ROOT / "storage/attestations/task-256-bagian-i-hitl.jsonl"
LEDGER_BARU = ROOT / "storage/attestations/task-259-keputusan-bagian-i.jsonl"
BACKUP_ROOT = ROOT / "storage/backups"

BADGE = "Arahan kebijakan umum — bukan usulan pasal/ayat (lokus inferensi pipeline)"
TARGETS = {
    "K2": ("K2_KAJIAN_PERMASALAHAN", "REKOMENDASI"),
    "K4": ("K4_STATUS_TINDAK_LANJUT", "BUKAN_USULAN"),
}


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load_jsonl(path):
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def write_jsonl(path, rows):
    path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--ids", nargs="+", required=True)
    ap.add_argument("--sumber", required=True,
                    help="Regex yang wajib cocok dengan halaman_sumber master (mis. 'BAGIAN IV')")
    ap.add_argument("--dasar", required=True, help="Alasan keputusan untuk ledger")
    ap.add_argument("--badge", default=BADGE)
    ap.add_argument("--target", choices=("K2", "K4"), default="K2",
                    help="K2 = rekomendasi/kajian; K4 = bukan usulan/tindak lanjut")
    ap.add_argument("--ledger", default=str(LEDGER))
    ap.add_argument("--ledger-baru", default=str(LEDGER_BARU))
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()

    section, reason = TARGETS[args.target]

    pattern = re.compile(args.sumber, re.I)
    master = {r["id_usulan"]: r for r in json.loads(MASTER.read_text(encoding="utf-8"))}
    rows = load_jsonl(STRICT)
    by_id = {r["id_usulan"]: r for r in rows}

    targets = []
    for rid in args.ids:
        rec = master.get(rid)
        if not rec:
            raise SystemExit(f"Master tidak memuat {rid}")
        sumber = f"{rec.get('halaman_sumber') or ''} {rec.get('dokumen_sumber') or ''}"
        if not pattern.search(sumber):
            raise SystemExit(f"{rid} tidak cocok pola sumber {args.sumber!r}: {sumber.strip()}")
        row = by_id.get(rid)
        if not row:
            raise SystemExit(f"{rid} tidak ada di peta strict")
        if row["section"] != "I_REDLINE_BATANG":
            raise SystemExit(f"{rid} sudah bukan Bagian I: {row['section']}")
        targets.append(row)

    print(f"Target: {len(targets)} baris → {args.target}")
    for row in targets:
        print(f"  {row['id_usulan']}: {row.get('lokus')} · {row['reason']} → {section}/{reason}")

    ledger_path, baru_path = Path(args.ledger), Path(args.ledger_baru)
    ledger_rows, baru_rows = load_jsonl(ledger_path), load_jsonl(baru_path)
    ledger_by_id = {r["id_usulan"]: r for r in ledger_rows}
    baru_by_id = {r["id_usulan"]: r for r in baru_rows}
    manifest = {d["dokumen_sumber"]: d for d in json.loads(MANIFEST.read_text(encoding="utf-8"))["dokumen"]}
    mhash, ts = sha256(MASTER), datetime.now().isoformat(timespec="seconds")

    updated, added = [], []
    for rid in args.ids:
        entry = ledger_by_id.get(rid) or baru_by_id.get(rid)
        if entry:
            entry.update({"keputusan": f"PINDAH_{args.target}", "dasar": args.dasar,
                          "status": "DIPUTUSKAN", "ts": ts})
            updated.append(rid)
            continue
        doc = master[rid].get("dokumen_sumber")
        info = manifest.get(doc)
        clean = PROJECT / info["berkas_bersih"] if info else None
        if not clean or not clean.exists():
            raise SystemExit(f"Berkas bersih untuk {rid} tidak ditemukan: {doc}")
        baru_rows.append({
            "id_usulan": rid,
            "keputusan": f"PINDAH_{args.target}",
            "dasar": args.dasar,
            "verifikator": "owner",
            "validator": "owner",
            "ts": ts,
            "status": "DIPUTUSKAN",
            "dokumen_sumber": doc,
            "sha256_master": mhash,
            "sha256_sumber": sha256(clean),
        })
        added.append(rid)

    print(f"Ledger: diubah {len(updated)} · ditambah {len(added)} "
          f"({ledger_path.name} {len(ledger_rows)} · {baru_path.name} {len(baru_rows)})")

    if not args.apply:
        print("DRY-RUN: tidak menulis apa pun. Gunakan --apply.")
        return

    backup = BACKUP_ROOT / f"task-259-apply-{datetime.now():%Y%m%d_%H%M%S}"
    backup.mkdir(parents=True, exist_ok=True)
    shutil.copy2(STRICT, backup / STRICT.name)
    for p in (ledger_path, baru_path):
        if p.exists():
            shutil.copy2(p, backup / p.name)

    for row in targets:
        row.update({
            "section": section,
            "presentasi": section,
            "reason": reason,
            "alasan": reason,
            "badge": args.badge,
        })

    write_jsonl(STRICT, rows)
    write_jsonl(ledger_path, ledger_rows)
    write_jsonl(baru_path, baru_rows)

    from collections import Counter
    print("Backup:", backup)
    print("Seksi:", dict(Counter(r["section"] for r in rows)), "| total:", len(rows))


if __name__ == "__main__":
    main()
