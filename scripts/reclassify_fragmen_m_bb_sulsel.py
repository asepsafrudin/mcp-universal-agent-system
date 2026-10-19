#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""TASK-229 — reklasifikasi fragmen lanjutan section M & BB Sulawesi Selatan.

Empat record:
- 08-170, 08-171 -> fragmen sel 08-078 (Administrasi Pemerintahan Desa)
- 08-172         -> fragmen sel 08-079 (Lembaga Kemasyarakatan/Adat)
- 08-177         -> fragmen sel 08-095 (Konservasi SDA Hayati) — keyakinan lebih rendah

Reklasifikasi `status_record=FRAGMEN` + `fragmen_dari`; teks tetap tersimpan,
record tidak dirender sebagai usulan. Default `--dry-run`; `--apply` wajib `--approval`.
"""

import argparse
import copy
import hashlib
import importlib.util
import json
import re
import shutil
import sys
from datetime import datetime
from pathlib import Path

BASE = Path("/home/aseps/MCP")
MASTER_JSON = BASE / "storage/processed/saran_masukan_atomik/json/sarmak_master_atomik.json"
MASTER_JSONL = BASE / "storage/processed/saran_masukan_atomik/json/sarmak_master_atomik.jsonl"
SNAPSHOT_JSON = BASE / "workspace/evaluasi-uu23-2014/inputs/master/sarmak_master_atomik.json"
SNAPSHOT_JSONL = BASE / "workspace/evaluasi-uu23-2014/inputs/master/sarmak_master_atomik.jsonl"
BACKUP_ROOT = BASE / "storage/backups"
DRYRUN_REPORT = BASE / "storage/reports/task-229_dryrun.json"
MANIFEST_REPORT = BASE / "storage/reports/task-229_apply_manifest.json"
NOOP_REPORT = BASE / "storage/reports/task-229_noop.json"
LINTER = BASE / "scripts/lint_sarmak_atomik.py"
MERGE = BASE / "scripts/merge_matriks_catatan.py"

TARGETS = (
    {"fragmen": "SARM-DAERAH-08-170", "matrix": "SARM-DAERAH-08-078",
     "frasa": "Pembinaan dan pengawasan penyelenggaraan pemerintahan desa Kabupaten",
     "section": "M. PEMBAGIAN URUSAN", "confidence": "tinggi"},
    {"fragmen": "SARM-DAERAH-08-171", "matrix": "SARM-DAERAH-08-078",
     "frasa": "Peningkatan", "section": "M. PEMBAGIAN URUSAN", "confidence": "tinggi"},
    {"fragmen": "SARM-DAERAH-08-172", "matrix": "SARM-DAERAH-08-079",
     "frasa": "Pemberdayaan lembaga", "section": "M. PEMBAGIAN URUSAN", "confidence": "tinggi"},
    {"fragmen": "SARM-DAERAH-08-177", "matrix": "SARM-DAERAH-08-095",
     "frasa": "Pemanfaatan", "section": "BB. PEMBAGIAN URUSAN", "confidence": "lebih rendah"},
)
# Matrix resmi pada section sumber, untuk uji keunikan bukti 08-177.
SECTION_MATRICES = {
    "M. PEMBAGIAN URUSAN": ("SARM-DAERAH-08-076", "SARM-DAERAH-08-077",
                            "SARM-DAERAH-08-078", "SARM-DAERAH-08-079"),
    "BB. PEMBAGIAN URUSAN": ("SARM-DAERAH-08-093", "SARM-DAERAH-08-094",
                             "SARM-DAERAH-08-095", "SARM-DAERAH-08-096",
                             "SARM-DAERAH-08-097"),
}
STATUS_FRAGMEN = "FRAGMEN"
EXPECTED_TOTAL = 787
EXPECTED_DIGABUNG = 3
EXPECTED_FRAGMEN_BEFORE = 4
EXPECTED_FRAGMEN_AFTER = 8
EXPECTED_ACTIVE_AFTER = 776


def _load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def sha256_text(value):
    return hashlib.sha256(str(value).encode("utf-8")).hexdigest()


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def norm(value):
    return re.sub(r"[^a-z0-9]", "", re.sub(r"<[^>]+>", " ", str(value or "")).lower())


def is_active(rec):
    return (rec.get("status_record") or "AKTIF").upper() not in ("DIGABUNG", "FRAGMEN")


def substantive(value):
    if value is None:
        return False
    s = str(value).strip()
    if s.lower() in {"", "-", "—", "–", "tidak ada", "*(tidak diatur)*"}:
        return False
    return len(re.sub(r"[*_`]", "", s).strip(".-–—:")) >= 3


def has_kew(rec):
    return any(substantive(rec.get(f)) for f in
               ("kewenangan_pusat", "kewenangan_provinsi", "kewenangan_kab_kota"))


def is_triple(rec):
    p, b, u = rec.get("pokok_masalah"), rec.get("bunyi_rekomendasi_saran"), rec.get("usulan_norma_baru")
    return substantive(p) and substantive(b) and substantive(u) and p == b == u


def plan_fix(records):
    by_id = {r.get("id_usulan"): r for r in records}
    changes, conflicts = [], []
    for spec in TARGETS:
        frag, matrix = by_id.get(spec["fragmen"]), by_id.get(spec["matrix"])
        if frag is None or matrix is None:
            conflicts.append(f"{spec['fragmen']}: fragmen/matrix tidak ditemukan")
            continue
        if (frag.get("target_uu23") or "").upper() != "LAMPIRAN_URUSAN":
            conflicts.append(f"{spec['fragmen']}: target_uu23 bukan LAMPIRAN_URUSAN")
        if (frag.get("dokumen_sumber") or "").split("_")[0] != "08":
            conflicts.append(f"{spec['fragmen']}: dokumen bukan 08")
        if not str(frag.get("halaman_sumber") or "").startswith(spec["section"]):
            conflicts.append(f"{spec['fragmen']}: bukan section {spec['section']}")
        if has_kew(frag):
            conflicts.append(f"{spec['fragmen']}: memiliki kewenangan_*")
        if not is_triple(frag):
            conflicts.append(f"{spec['fragmen']}: bukan triple duplication")
        if norm(spec["frasa"]) not in norm(matrix.get("kewenangan_provinsi")):
            conflicts.append(f"{spec['fragmen']}: frasa bukti tidak ada di {spec['matrix']}")
        if matrix.get("status_record") in ("DIGABUNG", "FRAGMEN"):
            conflicts.append(f"{spec['matrix']}: matrix asal non-aktif")

        # 08-177: pastikan frasa hanya muncul di satu matrix pada section yang sama.
        if spec["fragmen"].endswith("-177"):
            hits = [mid for mid in SECTION_MATRICES[spec["section"]]
                    if mid in by_id and norm(spec["frasa"]) in norm(by_id[mid].get("kewenangan_provinsi"))]
            if hits != [spec["matrix"]]:
                conflicts.append(f"{spec['fragmen']}: bukti tidak unik di section (hits={hits})")

        status = frag.get("status_record")
        target = frag.get("fragmen_dari")
        if status == STATUS_FRAGMEN and target == spec["matrix"]:
            continue
        if status == STATUS_FRAGMEN and target != spec["matrix"]:
            conflicts.append(f"{spec['fragmen']}: sudah FRAGMEN dari '{target}'")
            continue
        if status not in (None, "AKTIF"):
            conflicts.append(f"{spec['fragmen']}: status tak terduga '{status}'")
            continue

        fields = {}
        if status != STATUS_FRAGMEN:
            fields["status_record"] = {"old": status, "new": STATUS_FRAGMEN}
        if target != spec["matrix"]:
            fields["fragmen_dari"] = {"old": target, "new": spec["matrix"]}
        if fields:
            changes.append({"id_usulan": spec["fragmen"], "matrix": spec["matrix"],
                            "frasa": spec["frasa"], "confidence": spec["confidence"],
                            "fields": fields})
    return {"changes": changes, "conflicts": conflicts}


def apply_plan(records, plan):
    by_id = {r.get("id_usulan"): r for r in records}
    for change in plan["changes"]:
        rec = by_id[change["id_usulan"]]
        for field, diff in change["fields"].items():
            rec[field] = diff["new"]
    return records


def _backup(timestamp):
    dest = BACKUP_ROOT / f"task-229-master-{timestamp}"
    dest.mkdir(parents=True, exist_ok=True)
    copied = []
    for role, src in (
        ("master", MASTER_JSON), ("master", MASTER_JSONL),
        ("snapshot", SNAPSHOT_JSON), ("snapshot", SNAPSHOT_JSONL),
    ):
        if Path(src).exists():
            dst = dest / f"{role}_{Path(src).name}"
            shutil.copy2(src, dst)
            copied.append({"role": role, "source": str(src), "backup": str(dst),
                           "sha256": sha256_file(dst)})
    (dest / "backup_manifest.json").write_text(
        json.dumps({"created": datetime.now().astimezone().isoformat(timespec="seconds"),
                    "files": copied}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return dest, copied


def _counts(records):
    return {
        "total": len(records),
        "active": sum(1 for r in records if is_active(r)),
        "digabung": sum(1 for r in records if (r.get("status_record") or "AKTIF") == "DIGABUNG"),
        "fragmen": sum(1 for r in records if (r.get("status_record") or "AKTIF") == "FRAGMEN"),
    }


def _write_report(path, payload):
    Path(path).write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def main():
    ap = argparse.ArgumentParser(description="Reklasifikasi fragmen lanjutan M/BB Sulawesi Selatan (TASK-229).")
    ap.add_argument("--dry-run", action="store_true", help="Hitung rencana tanpa menulis master (default).")
    ap.add_argument("--apply", action="store_true", help="Terapkan ke master; wajib --approval.")
    ap.add_argument("--approval", default="", help="Teks persetujuan owner untuk --apply.")
    args = ap.parse_args()
    if args.apply and args.dry_run:
        ap.error("--apply dan --dry-run tidak boleh bersamaan")

    merge = _load(MERGE, "merge_matriks_catatan_task229")
    lint = _load(LINTER, "lint_sarmak_atomik_task229")
    records = merge.read_json(MASTER_JSON)
    jsonl = merge.read_jsonl(MASTER_JSONL)
    if len(records) != EXPECTED_TOTAL or len({r.get("id_usulan") for r in records}) != EXPECTED_TOTAL:
        ap.error(f"master tidak valid: {len(records)} record")
    if [r.get("id_usulan") for r in records] != [r.get("id_usulan") for r in jsonl]:
        ap.error("master JSON dan JSONL tidak sinkron")

    before_counts = _counts(records)
    if before_counts["digabung"] != EXPECTED_DIGABUNG:
        ap.error(f"DIGABUNG tidak sesuai: {before_counts['digabung']}")
    if before_counts["fragmen"] not in (EXPECTED_FRAGMEN_BEFORE, EXPECTED_FRAGMEN_AFTER):
        ap.error(f"FRAGMEN tidak sesuai: {before_counts['fragmen']}")

    plan = plan_fix(records)
    simulated = copy.deepcopy(records)
    apply_plan(simulated, plan)
    after_counts = _counts(simulated)
    before_guard = lint.find_entity_loss(records)
    after_guard = lint.find_entity_loss(simulated)
    before_text = merge.text_multiset(records)
    after_text = merge.text_multiset(simulated)
    missing = sorted((before_text - after_text).elements())

    payload = {
        "task": "TASK-229",
        "generated_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "targets": [dict(s) for s in TARGETS],
        "changes": plan["changes"],
        "conflicts": plan["conflicts"],
        "counts_before": before_counts,
        "counts_after": after_counts,
        "conservation": {"text_values_missing": len(missing), "missing_sample": missing[:5],
                         "ok": not missing},
        "guard_before": before_guard,
        "guard_after": after_guard,
        "before": {"sha256": sha256_file(MASTER_JSON), "jsonl_sha256": sha256_file(MASTER_JSONL)},
        "approval": {"literal": args.approval.strip(),
                     "sha256": sha256_text(args.approval.strip())} if args.approval.strip() else None,
    }

    if not args.apply:
        payload["mode"] = "DRY_RUN"
        payload["status"] = "OK" if not plan["conflicts"] else "CONFLICT"
        _write_report(DRYRUN_REPORT, payload)
        print(f"→ DRY-RUN TASK-229: {len(plan['changes'])} record / "
              f"{sum(len(c['fields']) for c in plan['changes'])} field; konflik={len(plan['conflicts'])}")
        print(f"  Counts: {before_counts} → {after_counts}")
        print(f"  Konservasi teks: missing={len(missing)} | Guard: {len(before_guard)} → {len(after_guard)}")
        print(f"  Laporan: {DRYRUN_REPORT}")
        for conflict in plan["conflicts"]:
            print(f"  ❌ {conflict}")
        return 0 if not plan["conflicts"] and not missing else 1

    approval = args.approval.strip()
    if not approval:
        ap.error("--apply membutuhkan --approval '<persetujuan owner>'")
    if plan["conflicts"]:
        print("❌ Apply dibatalkan: konflik.")
        for conflict in plan["conflicts"]:
            print(f"  - {conflict}")
        return 1
    if missing:
        print("❌ Apply dibatalkan: konservasi teks gagal.")
        return 1
    if not plan["changes"]:
        payload.update(mode="NOOP", status="ALREADY_APPLIED")
        _write_report(NOOP_REPORT, payload)
        print("→ NOOP: fragmen M/BB sudah direklasifikasi; tidak ada penulisan.")
        print(f"  Laporan: {NOOP_REPORT}")
        return 0

    timestamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    backup_dir, backups = _backup(timestamp)
    records_before = copy.deepcopy(records)
    apply_plan(records, plan)
    total = merge.write_master(records)

    after_records = merge.read_json(MASTER_JSON)
    after_jsonl = merge.read_jsonl(MASTER_JSONL)
    target_ids = {s["fragmen"] for s in TARGETS}
    other_changed = []
    before_by = {r.get("id_usulan"): r for r in records_before}
    for rec in after_records:
        if rec.get("id_usulan") in target_ids:
            continue
        if rec != before_by.get(rec.get("id_usulan")):
            other_changed.append(rec.get("id_usulan"))
    after_counts = _counts(after_records)
    after_guard = lint.find_entity_loss(after_records)
    after_text = merge.text_multiset(after_records)
    missing_after = sorted((merge.text_multiset(records_before) - after_text).elements())
    by_id = {r.get("id_usulan"): r for r in after_records}
    targets_ok = all(
        by_id[s["fragmen"]].get("status_record") == STATUS_FRAGMEN
        and by_id[s["fragmen"]].get("fragmen_dari") == s["matrix"]
        for s in TARGETS
    )
    checks = {
        "total_787": len(after_records) == EXPECTED_TOTAL and total == EXPECTED_TOTAL,
        "id_unik_787": len({r.get("id_usulan") for r in after_records}) == EXPECTED_TOTAL,
        "jsonl_sinkron": [r.get("id_usulan") for r in after_records] == [r.get("id_usulan") for r in after_jsonl],
        "aktif_776": after_counts["active"] == EXPECTED_ACTIVE_AFTER,
        "digabung_3": after_counts["digabung"] == EXPECTED_DIGABUNG,
        "fragmen_8": after_counts["fragmen"] == EXPECTED_FRAGMEN_AFTER,
        "target_fields_ok": targets_ok,
        "tidak_ada_record_lain_berubah": not other_changed,
        "teks_tidak_hilang": not missing_after,
        "entity_guard_nol": not after_guard,
    }
    manifest = dict(payload, mode="APPLY",
                    status="APPLIED" if all(checks.values()) else "CHECK_FAILED",
                    approval={"literal": approval, "sha256": sha256_text(approval)},
                    backup={"dir": str(backup_dir), "files": backups},
                    after={"sha256": sha256_file(MASTER_JSON),
                           "jsonl_sha256": sha256_file(MASTER_JSONL)},
                    counts_after=after_counts,
                    conservation={"text_values_missing": len(missing_after),
                                  "missing_sample": missing_after[:5],
                                  "ok": not missing_after},
                    guard_after=after_guard,
                    other_changed=other_changed,
                    verification=checks)
    _write_report(MANIFEST_REPORT, manifest)
    print(f"✅ APPLY TASK-229: {len(plan['changes'])} record / "
          f"{sum(len(c['fields']) for c in plan['changes'])} field.")
    print(f"  Counts: {after_counts}")
    print(f"  Guard: {len(after_guard)} | Teks hilang: {len(missing_after)}")
    print(f"  Backup: {backup_dir}")
    print(f"  Manifest: {MANIFEST_REPORT}")
    print(f"  Checks: {checks}")
    return 0 if all(checks.values()) else 1


if __name__ == "__main__":
    sys.exit(main())
