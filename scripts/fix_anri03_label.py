#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""TASK-227 — perbaikan label sub-urusan ANRI 03 untuk entity guard.

Masalah: `SARM-KL-03-001` memuat isi baris 1 tabel ANRI, tetapi
`sub_bidang_urusan`-nya memakai label baris 2 (`Pengelolaan Arsip`).
Entity guard mencocokkan label literal, sehingga label baris 1
`Kebijakan, Pembinaan, dan Pengawasan Kearsipan` dilaporkan hilang.

Perbaikan (hanya 1 record, 2 field):
- `sub_bidang_urusan` -> label sumber baris 1.
- `naskah_asli_ref` -> pin baseline `X/Pengelolaan Arsip` agar render tetap
  memakai sub-urusan baseline dan tidak menambah warning baru.

Default `--dry-run`; `--apply` wajib `--approval` (persetujuan owner).
"""

import argparse
import copy
import hashlib
import importlib.util
import json
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path

BASE = Path("/home/aseps/MCP")
MASTER_JSON = BASE / "storage/processed/saran_masukan_atomik/json/sarmak_master_atomik.json"
MASTER_JSONL = BASE / "storage/processed/saran_masukan_atomik/json/sarmak_master_atomik.jsonl"
SNAPSHOT_JSON = BASE / "workspace/evaluasi-uu23-2014/inputs/master/sarmak_master_atomik.json"
SNAPSHOT_JSONL = BASE / "workspace/evaluasi-uu23-2014/inputs/master/sarmak_master_atomik.jsonl"
BACKUP_ROOT = BASE / "storage/backups"
DRYRUN_REPORT = BASE / "storage/reports/task-227_dryrun.json"
MANIFEST_REPORT = BASE / "storage/reports/task-227_apply_manifest.json"
NOOP_REPORT = BASE / "storage/reports/task-227_noop.json"
LINTER = BASE / "scripts/lint_sarmak_atomik.py"
MERGE = BASE / "scripts/merge_matriks_catatan.py"

TARGET_ID = "SARM-KL-03-001"
OLD_SUB = "Pengelolaan Arsip"
NEW_SUB = "Kebijakan, Pembinaan, dan Pengawasan Kearsipan"
SOURCE_DOC = "03_ANRI_Surat_Sestama_ANRI_kepada_Dirjen_Otoda_terkai.md"
NEW_REF = {
    "sumber": SOURCE_DOC,
    "bidang_kode": "X",
    "sub_urusan": "Pengelolaan Arsip",
    "catatan": "Label sumber baris 1 dipetakan ke baseline Pengelolaan Arsip (TASK-227).",
}
EXPECTED_TOTAL = 787
EXPECTED_ACTIVE = 780
EXPECTED_DIGABUNG = 3
EXPECTED_FRAGMEN = 4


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


def is_active(rec):
    return (rec.get("status_record") or "AKTIF").upper() not in ("DIGABUNG", "FRAGMEN")


def plan_fix(records):
    by_id = {r.get("id_usulan"): r for r in records}
    target = by_id.get(TARGET_ID)
    if target is None:
        return {"error": f"record {TARGET_ID} tidak ditemukan", "changes": {}, "conflicts": []}

    conflicts = []
    if (target.get("target_uu23") or "").upper() != "LAMPIRAN_URUSAN":
        conflicts.append("target_uu23 bukan LAMPIRAN_URUSAN")
    if (target.get("bidang_urusan") or "").strip().lower() != "kearsipan":
        conflicts.append("bidang_urusan bukan Kearsipan")

    current_sub = target.get("sub_bidang_urusan")
    current_ref = target.get("naskah_asli_ref")
    if current_sub not in (OLD_SUB, NEW_SUB):
        conflicts.append(f"sub_bidang_urusan tak terduga: {current_sub!r}")
    if current_sub == NEW_SUB and current_ref == NEW_REF:
        return {"changes": {}, "conflicts": conflicts, "already_applied": True}

    changes = {}
    if current_sub != NEW_SUB:
        changes["sub_bidang_urusan"] = {"old": current_sub, "new": NEW_SUB}
    if current_ref != NEW_REF:
        if current_ref not in (None, {}) and current_ref != NEW_REF:
            conflicts.append(f"naskah_asli_ref sudah terisi berbeda: {current_ref!r}")
        changes["naskah_asli_ref"] = {"old": current_ref, "new": NEW_REF}

    return {
        "changes": changes,
        "conflicts": conflicts,
        "already_applied": not changes,
        "record": target,
    }


def apply_plan(records, plan):
    by_id = {r.get("id_usulan"): r for r in records}
    target = by_id[TARGET_ID]
    for field, diff in plan["changes"].items():
        target[field] = copy.deepcopy(diff["new"])
    return records


def _guard_findings(lint, records):
    try:
        return lint.find_entity_loss(records)
    except Exception as exc:  # pragma: no cover - diagnostik
        return {"<error>": [str(exc)]}


def _backup(timestamp):
    dest = BACKUP_ROOT / f"task-227-master-{timestamp}"
    dest.mkdir(parents=True, exist_ok=True)
    copied = []
    for role, src in (
        ("master", MASTER_JSON),
        ("master", MASTER_JSONL),
        ("snapshot", SNAPSHOT_JSON),
        ("snapshot", SNAPSHOT_JSONL),
    ):
        if Path(src).exists():
            dst = dest / f"{role}_{Path(src).name}"
            import shutil
            shutil.copy2(src, dst)
            copied.append({"role": role, "source": str(src), "backup": str(dst),
                           "sha256": sha256_file(dst)})
    (dest / "backup_manifest.json").write_text(
        json.dumps({"created": datetime.now().astimezone().isoformat(timespec="seconds"),
                    "files": copied}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return dest, copied


def _text_conservation(merge, before, after):
    before_ms = merge.text_multiset(before)
    after_ms = merge.text_multiset(after)
    missing = sorted((before_ms - after_ms).elements())
    return {
        "text_values_before": sum(before_ms.values()),
        "text_values_after": sum(after_ms.values()),
        "text_values_missing": len(missing),
        "missing_sample": missing[:5],
        "ok": not missing,
    }


def _write_report(path, payload):
    Path(path).write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def main():
    ap = argparse.ArgumentParser(description="Perbaikan label sub-urusan ANRI 03 (TASK-227).")
    ap.add_argument("--dry-run", action="store_true", help="Hitung rencana tanpa menulis master (default).")
    ap.add_argument("--apply", action="store_true", help="Terapkan ke master; wajib --approval.")
    ap.add_argument("--approval", default="", help="Teks persetujuan owner untuk --apply.")
    args = ap.parse_args()
    if args.apply and args.dry_run:
        ap.error("--apply dan --dry-run tidak boleh bersamaan")

    merge = _load(MERGE, "merge_matriks_catatan_task227")
    lint = _load(LINTER, "lint_sarmak_atomik_task227")
    records = merge.read_json(MASTER_JSON)
    jsonl = merge.read_jsonl(MASTER_JSONL)

    if len(records) != EXPECTED_TOTAL or len({r.get("id_usulan") for r in records}) != EXPECTED_TOTAL:
        ap.error(f"master tidak valid: {len(records)} record")
    if [r.get("id_usulan") for r in records] != [r.get("id_usulan") for r in jsonl]:
        ap.error("master JSON dan JSONL tidak sinkron")

    active = sum(1 for r in records if is_active(r))
    digabung = sum(1 for r in records if (r.get("status_record") or "AKTIF") == "DIGABUNG")
    fragmen = sum(1 for r in records if (r.get("status_record") or "AKTIF") == "FRAGMEN")
    if active != EXPECTED_ACTIVE or digabung != EXPECTED_DIGABUNG or fragmen != EXPECTED_FRAGMEN:
        ap.error(f"status record tidak sesuai: aktif={active} digabung={digabung} fragmen={fragmen}")

    plan = plan_fix(records)
    if "error" in plan:
        print(f"❌ {plan['error']}")
        return 1

    before_guard = _guard_findings(lint, records)
    simulated = copy.deepcopy(records)
    apply_plan(simulated, plan)
    after_guard = _guard_findings(lint, simulated)
    conservation = _text_conservation(merge, records, simulated)

    changed_ids = [TARGET_ID] if plan["changes"] else []
    summary = {
        "records_total": len(records),
        "records_changed": len(changed_ids),
        "fields_changed": len(plan["changes"]),
        "active": active,
        "digabung": digabung,
        "fragmen": fragmen,
        "guard_before": len(before_guard),
        "guard_after": len(after_guard),
        "guard_anri_before": SOURCE_DOC in before_guard,
        "guard_anri_after": SOURCE_DOC in after_guard,
    }
    payload = {
        "task": "TASK-227",
        "generated_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "target": TARGET_ID,
        "changes": [{"id_usulan": TARGET_ID, "fields": plan["changes"]}] if plan["changes"] else [],
        "conflicts": plan["conflicts"],
        "summary": summary,
        "conservation": conservation,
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
        print(f"→ DRY-RUN TASK-227: {summary['records_changed']} record / "
              f"{summary['fields_changed']} field; konflik={len(plan['conflicts'])}")
        print(f"  Guard findings: {summary['guard_before']} → {summary['guard_after']} "
              f"(ANRI03: {summary['guard_anri_before']} → {summary['guard_anri_after']})")
        print(f"  Konservasi teks: missing={conservation['text_values_missing']}")
        print(f"  Laporan: {DRYRUN_REPORT}")
        for conflict in plan["conflicts"]:
            print(f"  ❌ {conflict}")
        return 0 if not plan["conflicts"] and conservation["ok"] else 1

    approval = args.approval.strip()
    if not approval:
        ap.error("--apply membutuhkan --approval '<persetujuan owner>'")
    if plan["conflicts"]:
        print("❌ Apply dibatalkan: konflik.")
        for conflict in plan["conflicts"]:
            print(f"  - {conflict}")
        return 1
    if not conservation["ok"]:
        print("❌ Apply dibatalkan: konservasi teks gagal.")
        return 1

    if not plan["changes"]:
        payload.update(mode="NOOP", status="ALREADY_APPLIED")
        _write_report(NOOP_REPORT, payload)
        print("→ NOOP: label ANRI 03 sudah diperbaiki; tidak ada penulisan.")
        print(f"  Laporan: {NOOP_REPORT}")
        return 0

    timestamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    backup_dir, backups = _backup(timestamp)
    records_before = copy.deepcopy(records)
    apply_plan(records, plan)
    total = merge.write_master(records)

    after_records = merge.read_json(MASTER_JSON)
    after_jsonl = merge.read_jsonl(MASTER_JSONL)
    target = next(r for r in after_records if r.get("id_usulan") == TARGET_ID)
    other_changed = []
    before_by = {r.get("id_usulan"): r for r in records_before}
    for rec in after_records:
        if rec.get("id_usulan") == TARGET_ID:
            continue
        if rec != before_by.get(rec.get("id_usulan")):
            other_changed.append(rec.get("id_usulan"))
    after_guard = _guard_findings(lint, after_records)
    conservation_after = _text_conservation(merge, records_before, after_records)
    checks = {
        "total_787": len(after_records) == EXPECTED_TOTAL and total == EXPECTED_TOTAL,
        "id_unik_787": len({r.get("id_usulan") for r in after_records}) == EXPECTED_TOTAL,
        "jsonl_sinkron": [r.get("id_usulan") for r in after_records] == [r.get("id_usulan") for r in after_jsonl],
        "aktif_780": sum(1 for r in after_records if is_active(r)) == EXPECTED_ACTIVE,
        "digabung_3": sum(1 for r in after_records if (r.get("status_record") or "AKTIF") == "DIGABUNG") == EXPECTED_DIGABUNG,
        "fragmen_4": sum(1 for r in after_records if (r.get("status_record") or "AKTIF") == "FRAGMEN") == EXPECTED_FRAGMEN,
        "sub_label_baru": target.get("sub_bidang_urusan") == NEW_SUB,
        "naskah_ref_baru": target.get("naskah_asli_ref") == NEW_REF,
        "tidak_ada_record_lain_berubah": not other_changed,
        "teks_tidak_hilang": conservation_after["ok"],
        "entity_guard_nol": not after_guard,
        "entity_guard_anri_nol": SOURCE_DOC not in after_guard,
    }
    manifest = dict(payload, mode="APPLY",
                    status="APPLIED" if all(checks.values()) else "CHECK_FAILED",
                    approval={"literal": approval, "sha256": sha256_text(approval)},
                    backup={"dir": str(backup_dir), "files": backups},
                    after={"sha256": sha256_file(MASTER_JSON),
                           "jsonl_sha256": sha256_file(MASTER_JSONL)},
                    conservation=conservation_after,
                    guard_after=after_guard,
                    other_changed=other_changed,
                    verification=checks)
    _write_report(MANIFEST_REPORT, manifest)
    print(f"✅ APPLY TASK-227: {summary['records_changed']} record / {summary['fields_changed']} field.")
    print(f"  Total={len(after_records)} aktif={sum(1 for r in after_records if is_active(r))} "
          f"DIGABUNG={sum(1 for r in after_records if (r.get('status_record') or 'AKTIF') == 'DIGABUNG')}")
    print(f"  Entity guard findings: {len(after_guard)}")
    print(f"  Backup: {backup_dir}")
    print(f"  Manifest: {MANIFEST_REPORT}")
    print(f"  Checks: {checks}")
    return 0 if all(checks.values()) else 1


if __name__ == "__main__":
    sys.exit(main())
