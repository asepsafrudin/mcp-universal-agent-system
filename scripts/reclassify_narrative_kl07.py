#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""TASK-232 — reklasifikasi tabel rekomendasi naratif KL-07 (Kemnaker).

10 record SARM-KL-07-001..010 berasal dari Lampiran II (GAMBARAN MASALAH /
RUMUSAN PENGUATAN / URGENSI KEMENDESAKAN), bukan matriks pembagian urusan.
Skrip ini menggeser target ke KAJIAN_NARATIF tanpa mengubah teks.

Default: dry-run (non-mutasi). Apply: `--apply --token '<token>'`.
"""

import argparse
import copy
import hashlib
import json
import re
import shutil
from collections import Counter
from datetime import datetime
from pathlib import Path

BASE = Path("/home/aseps/MCP")
MASTER_JSON = BASE / "storage/processed/saran_masukan_atomik/json/sarmak_master_atomik.json"
MASTER_JSONL = BASE / "storage/processed/saran_masukan_atomik/json/sarmak_master_atomik.jsonl"
BATCH_JSONL = BASE / "storage/processed/saran_masukan_atomik/json/batch_kl_squad2.jsonl"
SNAPSHOT_JSON = BASE / "workspace/evaluasi-uu23-2014/inputs/master/sarmak_master_atomik.json"
SNAPSHOT_JSONL = BASE / "workspace/evaluasi-uu23-2014/inputs/master/sarmak_master_atomik.jsonl"
SNAPSHOT_BATCH = BASE / "workspace/evaluasi-uu23-2014/inputs/master/batches/batch_kl_squad2.jsonl"
REPORT_DIR = BASE / "storage/reports"
BACKUP_ROOT = BASE / "storage/backups"

IDS = [f"SARM-KL-07-{i:03d}" for i in range(1, 11)]
NEW_TARGET = "KAJIAN_NARATIF"
NEW_KELAS = "KAJIAN_NARATIF"
NEW_PAGE = "Lampiran II — Rekomendasi Awal Arah Kebijakan (Hal. 3–9)"
TEXT_FIELDS = (
    "substansi_sumber", "pokok_masalah", "bunyi_rekomendasi_saran",
    "usulan_norma_baru", "rujukan_pasal", "keterangan", "kolom_tambahan",
    "tipe_perubahan", "sub_bidang_urusan", "bidang_urusan",
)


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def read_jsonl(path):
    return [json.loads(line) for line in Path(path).read_text(encoding="utf-8").splitlines() if line.strip()]


def write_json(path, data):
    Path(path).write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def write_jsonl(path, records):
    with Path(path).open("w", encoding="utf-8") as f:
        for rec in records:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")


def text_payload(rec):
    return {k: rec.get(k) for k in TEXT_FIELDS}


def fingerprint(payload):
    return hashlib.sha256(json.dumps(payload, ensure_ascii=False, sort_keys=True).encode()).hexdigest()


def counts(records):
    active = [r for r in records
              if (r.get("status_record") or "AKTIF").upper() not in ("DIGABUNG", "FRAGMEN")]
    return {
        "total": len(records),
        "active": len(active),
        "digabung": sum(1 for r in records if (r.get("status_record") or "").upper() == "DIGABUNG"),
        "fragmen": sum(1 for r in records if (r.get("status_record") or "").upper() == "FRAGMEN"),
        "target": dict(Counter(r["target_uu23"] for r in active)),
    }


def plan(records):
    by_id = {r["id_usulan"]: r for r in records}
    errors, changes = [], []
    for rid in IDS:
        rec = by_id.get(rid)
        if not rec:
            errors.append(f"{rid}: record tidak ada")
            continue
        if rec.get("dokumen_sumber") != "07_Kementerian_Ketenagakerjaan_Surat_Penyampaian_Usul.md":
            errors.append(f"{rid}: dokumen_sumber tidak sesuai")
        if "Ketenagakerjaan" not in (rec.get("asal_instansi") or ""):
            errors.append(f"{rid}: asal_instansi tidak sesuai")
        if not re.match(r"^SUB\s*BIDANG\b", rec.get("sub_bidang_urusan") or "", re.I):
            errors.append(f"{rid}: bukan label sub bidang naratif")
        if any(rec.get(k) for k in ("kewenangan_pusat", "kewenangan_provinsi", "kewenangan_kab_kota")):
            errors.append(f"{rid}: memiliki kewenangan (bukan naratif)")
        if rec.get("target_uu23") not in ("LAMPIRAN_URUSAN", NEW_TARGET):
            errors.append(f"{rid}: target tak terduga {rec.get('target_uu23')}")
        if not any(rec.get(k) for k in ("pokok_masalah", "bunyi_rekomendasi_saran", "usulan_norma_baru")):
            errors.append(f"{rid}: teks naratif kosong")
        for field, new in (("target_uu23", NEW_TARGET), ("kelas_lampiran", NEW_KELAS),
                           ("halaman_sumber", NEW_PAGE)):
            old = rec.get(field)
            if old != new:
                changes.append({"id_usulan": rid, "field": field, "old": old, "new": new})
    return {"errors": errors, "changes": changes,
            "changed_ids": sorted({c["id_usulan"] for c in changes})}


def apply_plan(records, changes):
    by_id = {r["id_usulan"]: r for r in records}
    for ch in changes:
        by_id[ch["id_usulan"]][ch["field"]] = ch["new"]


def backup_files():
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    bdir = BACKUP_ROOT / f"task-232-narrative-kl07-{stamp}"
    bdir.mkdir(parents=True, exist_ok=False)
    files = []
    for role, src, name in (
        ("master", MASTER_JSON, "master_sarmak_master_atomik.json"),
        ("master", MASTER_JSONL, "master_sarmak_master_atomik.jsonl"),
        ("batch", BATCH_JSONL, "batch_kl_squad2.jsonl"),
        ("snapshot", SNAPSHOT_JSON, "snapshot_sarmak_master_atomik.json"),
        ("snapshot", SNAPSHOT_JSONL, "snapshot_sarmak_master_atomik.jsonl"),
        ("snapshot_batch", SNAPSHOT_BATCH, "snapshot_batch_kl_squad2.jsonl"),
    ):
        if not src.exists():
            continue
        dst = bdir / name
        shutil.copy2(src, dst)
        files.append({"role": role, "source": str(src), "backup": str(dst), "sha256": sha256(src)})
    return bdir, files


def sync_batch(records):
    batch = read_jsonl(BATCH_JSONL)
    by_id = {r["id_usulan"]: r for r in records}
    touched = 0
    for rec in batch:
        if rec.get("id_usulan") in IDS:
            src = by_id[rec["id_usulan"]]
            for k in ("target_uu23", "kelas_lampiran", "halaman_sumber"):
                if rec.get(k) != src.get(k):
                    rec[k] = src.get(k)
                    touched += 1
    write_jsonl(BATCH_JSONL, batch)
    return touched


def verify(before, after, changes, batch_before):
    before_counts = counts(before)
    after_counts = counts(after)
    before_by = {r["id_usulan"]: r for r in before}
    after_by = {r["id_usulan"]: r for r in after}
    other_changed = [
        rid for rid in before_by
        if rid not in set(IDS) and json.dumps(before_by[rid], ensure_ascii=False, sort_keys=True)
        != json.dumps(after_by[rid], ensure_ascii=False, sort_keys=True)
    ]
    text_ok = all(
        fingerprint(text_payload(before_by[rid])) == fingerprint(text_payload(after_by[rid]))
        for rid in IDS
    )
    batch_after = {r["id_usulan"]: r for r in read_jsonl(BATCH_JSONL)}
    batch_ok = all(
        all(batch_after[rid].get(k) == after_by[rid].get(k)
            for k in ("target_uu23", "kelas_lampiran", "halaman_sumber"))
        for rid in IDS
    )
    idem = plan(after)
    return {
        "counts_before": before_counts,
        "counts_after": after_counts,
        "other_changed": other_changed,
        "text_unchanged": text_ok,
        "batch_synced": batch_ok,
        "idempotent": not idem["changes"] and not idem["errors"],
        "checks": {
            "total_788": after_counts["total"] == 788,
            "active_776": after_counts["active"] == 776,
            "digabung_4": after_counts["digabung"] == 4,
            "fragmen_8": after_counts["fragmen"] == 8,
            "target_444_259_73": after_counts["target"] == {
                "BATANG_TUBUH": 444, "LAMPIRAN_URUSAN": 259, "KAJIAN_NARATIF": 73,
            },
            "kl07_10_kajian": all(after_by[rid].get("target_uu23") == NEW_TARGET for rid in IDS),
            "kl07_10_kelas": all(after_by[rid].get("kelas_lampiran") == NEW_KELAS for rid in IDS),
            "kl07_10_page": all(after_by[rid].get("halaman_sumber") == NEW_PAGE for rid in IDS),
            "no_other_record_changed": not other_changed,
            "text_unchanged": text_ok,
            "batch_synced": batch_ok,
            "snapshot_identical": sha256(MASTER_JSON) == sha256(SNAPSHOT_JSON)
                                 and sha256(MASTER_JSONL) == sha256(SNAPSHOT_JSONL),
            "batch_before_has_records": bool(batch_before),
        },
    }


def main():
    ap = argparse.ArgumentParser(description="TASK-232 reklasifikasi tabel naratif KL-07.")
    ap.add_argument("--apply", action="store_true", help="Terapkan (default dry-run).")
    ap.add_argument("--token", help="Token approval owner (wajib untuk --apply).")
    args = ap.parse_args()

    before = read_json(MASTER_JSON)
    batch_before = read_jsonl(BATCH_JSONL)
    p = plan(before)
    if p["errors"]:
        print("❌ Validasi gagal:")
        for e in p["errors"]:
            print("  -", e)
        return 1
    print(f"→ Kandidat: {len(p['changed_ids'])} record; {len(p['changes'])} field akan berubah.")
    for ch in p["changes"]:
        print(f"  • {ch['id_usulan']} {ch['field']}: {ch['old']!r} → {ch['new']!r}")

    if not args.apply:
        report = {
            "task": "TASK-232", "mode": "DRY_RUN", "status": "NOOP" if not p["changes"] else "READY",
            "generated_at": datetime.now().astimezone().isoformat(timespec="seconds"),
            "counts_before": counts(before), "changes": p["changes"],
            "changed_ids": p["changed_ids"], "errors": p["errors"],
        }
        write_json(REPORT_DIR / "task-232_dryrun.json", report)
        print("→ Dry-run selesai; master tidak disentuh.")
        return 0

    if not args.token:
        print("❌ --token wajib untuk --apply.")
        return 1

    bdir, files = backup_files()
    before_hash = {
        "master": sha256(MASTER_JSON), "master_jsonl": sha256(MASTER_JSONL),
        "batch": sha256(BATCH_JSONL), "snapshot": sha256(SNAPSHOT_JSON),
    }
    before_records = copy.deepcopy(before)
    apply_plan(before, p["changes"])
    write_json(MASTER_JSON, before)
    write_jsonl(MASTER_JSONL, before)
    batch_touched = sync_batch(before)
    shutil.copy2(MASTER_JSON, SNAPSHOT_JSON)
    shutil.copy2(MASTER_JSONL, SNAPSHOT_JSONL)
    if SNAPSHOT_BATCH.parent.exists():
        shutil.copy2(BATCH_JSONL, SNAPSHOT_BATCH)

    after = read_json(MASTER_JSON)
    v = verify(before_records, after, p["changes"], batch_before)
    v["batch_fields_touched"] = batch_touched
    v["backup"] = {"dir": str(bdir), "files": files}
    v["hash_before"] = before_hash
    v["hash_after"] = {
        "master": sha256(MASTER_JSON), "master_jsonl": sha256(MASTER_JSONL),
        "batch": sha256(BATCH_JSONL), "snapshot": sha256(SNAPSHOT_JSON),
    }
    v["approval"] = {"literal": f"SETUJU TASK-232 {args.token}",
                     "token_sha256": hashlib.sha256(args.token.encode()).hexdigest()}
    v["task"] = "TASK-232"
    v["mode"] = "APPLY"
    v["status"] = "APPLIED" if all(v["checks"].values()) else "FAILED_CHECKS"
    v["generated_at"] = datetime.now().astimezone().isoformat(timespec="seconds")
    write_json(REPORT_DIR / "task-232_apply_manifest.json", v)
    write_json(REPORT_DIR / "task-232_idempotence.json", {
        "task": "TASK-232", "second_plan_changes": plan(after)["changes"],
        "second_plan_errors": plan(after)["errors"],
        "idempotent": not plan(after)["changes"] and not plan(after)["errors"],
    })
    print("\n✅ APPLIED" if v["status"] == "APPLIED" else "\n❌ CHECKS GAGAL")
    for k, val in v["checks"].items():
        print(f"  {'✅' if val else '❌'} {k}: {val}")
    print(f"  backup: {bdir}")
    return 0 if v["status"] == "APPLIED" else 1


if __name__ == "__main__":
    raise SystemExit(main())
