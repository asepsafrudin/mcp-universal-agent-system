#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""audit_record_ganda.py — deteksi record ganda & risiko laten pada dataset atomik SARM.

Read-only. Melaporkan:
  1. grup duplikat penuh di master (semua field identik kecuali `id_usulan`);
  2. risiko laten pada generator: berkas yang ada di `atomize` **dan** `narrative`
     sementara extractor primer (tabel / `#### N.`) menghasilkan nol record — jalur
     fallback lalu memproses berkas yang sama dua kali.

Dipakai sebagai bukti Fase A TASK-212 dan gerbang Fase B (target: 0 duplikat,
0 risiko laten). Exit code 1 bila masih ada temuan.

Pemakaian:
    .venv/bin/python scripts/audit_record_ganda.py
"""

import collections
import hashlib
import json
import sys
from pathlib import Path

sys.path.insert(0, "/home/aseps/MCP/scripts")
import atomize_saran_kl_squad2 as atomizer  # noqa: E402

ROOT = Path("/home/aseps/MCP")
JSON_DIR = ROOT / "storage/processed/saran_masukan_atomik/json"
MASTER = JSON_DIR / "sarmak_master_atomik.json"
KL_DIR = ROOT / "storage/reports/saran_masukan_kl_extracted"
DAERAH_DIR = ROOT / "storage/reports/saran_masukan_daerah_extracted"


def load_master():
    with open(MASTER, encoding="utf-8") as f:
        data = json.load(f)
    if isinstance(data, dict):
        data = data.get("records") or data.get("data") or []
    return data


def _content_hash(record, fields):
    payload = json.dumps({k: record.get(k) for k in fields}, sort_keys=True, ensure_ascii=False)
    return hashlib.md5(payload.encode("utf-8")).hexdigest()


def duplicate_groups(records):
    fields = sorted(set().union(*(r.keys() for r in records)) - {"id_usulan"})
    groups = collections.defaultdict(list)
    for r in records:
        doc = r["id_usulan"].rsplit("-", 1)[0]
        groups[(doc, _content_hash(r, fields))].append(r["id_usulan"])
    return {k: v for k, v in groups.items() if len(v) > 1}, fields


def latent_risks():
    """Bangun ulang tiap konfigurasi dan cari duplikat isi yang dihasilkan generator.

    Memeriksa perilaku `build()` (bukan hanya irisan daftar), sehingga perbaikan
    dedup fallback langsung terverifikasi.
    """
    risks = []
    for squad, (configs, _jsonl, md_dir) in atomizer.OUTPUTS.items():
        src_dir = DAERAH_DIR if md_dir == "daerah" else KL_DIR
        atomizer.SRC = src_dir
        for cfg in configs:
            if md_dir == "daerah":
                cfg.setdefault("kode", "SARM-DAERAH")
                cfg.setdefault("kategori", "DAERAH")
            records = atomizer.build(cfg)["records"]
            fields = sorted(set().union(*(r.keys() for r in records)) - {"id_usulan"}) if records else []
            seen = collections.Counter(_content_hash(r, fields) for r in records)
            dup = sum(n - 1 for n in seen.values() if n > 1)
            if dup:
                risks.append((squad, cfg["no"], dup))
    return risks


def main():
    records = load_master()
    dups, fields = duplicate_groups(records)
    extra = sum(len(v) - 1 for v in dups.values())

    print("=== AUDIT RECORD GANDA (read-only) ===")
    print(f"Master: {MASTER}")
    print(f"Record: {len(records)} · field dibandingkan: {len(fields)} · "
          f"grup duplikat penuh: {len(dups)} · record berlebih: {extra}")

    per_doc = collections.Counter()
    for (doc, _), ids in dups.items():
        per_doc[doc] += len(ids) - 1
    for doc in sorted(per_doc):
        total = sum(1 for r in records if r["id_usulan"].startswith(doc + "-"))
        print(f"  {doc}: {total} record · {per_doc[doc]} duplikat")

    risks = latent_risks()
    print(f"Risiko laten (generator menghasilkan record ganda): {len(risks)}")
    for squad, no, dup in risks:
        print(f"  squad{squad} no={no}: {dup} duplikat")

    if dups or risks:
        print("VERDICT: GAGAL — duplikat/risiko laten masih ada.")
        return 1
    print("VERDICT: LOLOS — 0 duplikat penuh & 0 risiko laten.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
