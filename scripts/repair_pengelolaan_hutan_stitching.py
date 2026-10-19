#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""TASK-230 — rekonstruksi lintas-halaman baris Pengelolaan Hutan (08-094).

Sumber:
- Proposal Sulawesi Selatan: PDF halaman 93–96 (teks a–k).
- Naskah asli UU 23/2014: PDF halaman 430–432 (pusat a–g, provinsi a–h).

Target:
- Master: SARM-DAERAH-08-094 (`kewenangan_provinsi`, `bunyi`, `usulan`).
- Baseline: matriks_komparasi_lampiran_uu23.json BB/Pengelolaan Hutan.
- Markdown sumber: baris 578 row Pengelolaan Hutan.

Default `--dry-run`; `--apply` wajib `--approval`.
"""

import argparse
import copy
import hashlib
import importlib.util
import json
import shutil
import sys
from datetime import datetime
from pathlib import Path

BASE = Path("/home/aseps/MCP")
MASTER_JSON = BASE / "storage/processed/saran_masukan_atomik/json/sarmak_master_atomik.json"
MASTER_JSONL = BASE / "storage/processed/saran_masukan_atomik/json/sarmak_master_atomik.jsonl"
BASELINE_JSON = BASE / "storage/reports/matriks_komparasi_lampiran_uu23.json"
SOURCE_MD = BASE / "storage/reports/saran_masukan_daerah_extracted/08_Prov_Sulawesi_Selatan_Surat_Penyampaian_Usulan_UU_Pemda.md"
SNAPSHOT_JSON = BASE / "workspace/evaluasi-uu23-2014/inputs/master/sarmak_master_atomik.json"
SNAPSHOT_JSONL = BASE / "workspace/evaluasi-uu23-2014/inputs/master/sarmak_master_atomik.jsonl"
BACKUP_ROOT = BASE / "storage/backups"
DRYRUN_REPORT = BASE / "storage/reports/task-230_dryrun.json"
MANIFEST_REPORT = BASE / "storage/reports/task-230_apply_manifest.json"
NOOP_REPORT = BASE / "storage/reports/task-230_noop.json"
LINTER = BASE / "scripts/lint_sarmak_atomik.py"
MERGE = BASE / "scripts/merge_matriks_catatan.py"

TARGET_ID = "SARM-DAERAH-08-094"
TARGET_SUB = "Pengelolaan Hutan"
NEW_REF = {
    "sumber": "UU 23/2014 Lampiran BB",
    "bidang_kode": "BB",
    "sub_urusan": "Pengelolaan Hutan",
    "catatan": "Rekonstruksi lintas-halaman TASK-230.",
}
EXPECTED_TOTAL = 787
EXPECTED_ACTIVE = 776
EXPECTED_DIGABUNG = 3
EXPECTED_FRAGMEN = 8

PROPOSAL_LINES = [
    "a. Pelaksanaan tata hutan",
    "kesatuan pengelolaan",
    "hutan kecuali pada",
    "kesatuan pengelolaan",
    "hutan konservasi (KPHK).",
    "b. Pelaksanaan rencana",
    "pengelolaan kesatuan",
    "pengelolaan hutan kecuali",
    "pada kesatuan pengelolaan",
    "hutan konservasi (KPHK).",
    "c. Revisi: Pelaksanaan",
    "inventarisasi potensi",
    "areal izin pemanfaatan",
    "hutan",
    "d. Pelaksanaan",
    "pemanfaatan hutan di",
    "kawasan hutan produksi",
    "dan hutan lindung,",
    "meliputi:",
    "1) Pemanfaatan",
    "kawasan hutan;",
    "2) Pemanfaatan",
    "hasil hutan bukan kayu;",
    "3) Pemungutan hasil",
    "hutan",
    "4) Pemanfaatan jasa",
    "lingkungan kecuali",
    "pemanfaatan,",
    "penyimpanan",
    "dan/atau",
    "penyerapan karbon.",
    "Revisi:",
    "Pemanfaatan jasa",
    "lingkungan",
    "e. Revisi:",
    "Penyelenggaraan",
    "penggunaan",
    "kawasan",
    "hutan, meliputi:",
    "1) Persetujuan",
    "Penggunaan",
    "Kawasan",
    "Hutan (PPKH) komersil luas",
    "maksimal 5 Ha",
    "2) Persetujuan",
    "Penggunaan",
    "Kawasan",
    "Hutan (PPKH) non komersil",
    "f. Revisi:",
    "Pelaksanaan",
    "rehabilitasi",
    "hutan",
    "di",
    "hutan lindung, hutan",
    "produksi dan di luar",
    "kawasan hutan negara.",
    "g. Revisi:",
    "Pemanfaatan",
    "tumbuhan dan satwa",
    "liar yang tidak dilindungi",
    "dan/atau tidak masuk",
    "dalam",
    "lampiran",
    "(Appendix) CITES.",
    "h. Pelaksanaan",
    "perlindungan hutan di",
    "hutan lindung, dan",
    "hutan produksi.",
    "i. Pelaksanaan",
    "pengolahan hasil hutan",
    "bukan kayu.",
    "j. Pelaksanaan",
    "pengolahan, hasil hutan",
    "kayu dengan kapasitas",
    "produksi < 6000",
    "m³/tahun.",
    "k. Revisi:",
    "Pelaksanaan",
    "pengelolaan",
    "KHDTK",
    "untuk kepentingan religi",
    "dan Jasa Lingkungan.",
]
PROPOSAL_PROVINSI = "<br>".join(PROPOSAL_LINES)

PUSAT_BUTIR = [
    ("a", "Penyelenggaraan tata hutan."),
    ("b", "Penyelenggaraan rencana pengelolaan hutan."),
    ("c", "Penyelenggaraan pemanfaatan hutan dan penggunaan kawasan hutan."),
    ("d", "Penyelenggaraan rehabilitasi dan reklamasi hutan."),
    ("e", "Penyelenggaraan perlindungan hutan."),
    ("f", "Penyelenggaraan pengolahan dan penatausahaan hasil hutan."),
    ("g", "Penyelenggaraan pengelolaan kawasan hutan dengan tujuan khusus (KHDTK)."),
]
PROVINSI_BUTIR = [
    ("a", "Pelaksanaan tata hutan kesatuan pengelolaan hutan kecuali pada kesatuan pengelolaan hutan konservasi (KPHK)."),
    ("b", "Pelaksanaan rencana pengelolaan kesatuan pengelolaan hutan kecuali pada kesatuan pengelolaan hutan konservasi (KPHK)."),
    ("c", "Pelaksanaan pemanfaatan hutan di kawasan hutan produksi dan hutan lindung, meliputi: "
          "1) Pemanfaatan kawasan hutan; 2) Pemanfaatan hasil hutan bukan kayu; "
          "3) Pemungutan hasil hutan; 4) Pemanfaatan jasa lingkungan kecuali pemanfaatan "
          "penyimpanan dan/atau penyerapan karbon."),
    ("d", "Pelaksanaan rehabilitasi di luar kawasan hutan negara."),
    ("e", "Pelaksanaan perlindungan hutan di hutan lindung, dan hutan produksi."),
    ("f", "Pelaksanaan pengolahan hasil hutan bukan kayu."),
    ("g", "Pelaksanaan pengolahan hasil hutan kayu dengan kapasitas produksi < 6000 m³/tahun."),
    ("h", "Pelaksanaan pengelolaan KHDTK untuk kepentingan religi."),
]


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


def _butir(pairs):
    return [{"huruf": h, "teks": t} for h, t in pairs]


def _baseline_target(baseline):
    for bidang in baseline.get("data_komparasi", []):
        if str(bidang.get("nama_bidang", "")).upper() != "KEHUTANAN":
            continue
        for sub in bidang.get("sub_urusan_list", []):
            if str(sub.get("nama_sub_urusan", "")).strip().lower() == TARGET_SUB.lower():
                return sub
    return None


def _new_eksisting():
    return {
        "pusat": {"teks_umum": "", "butir": _butir(PUSAT_BUTIR)},
        "provinsi": {"teks_umum": "", "butir": _butir(PROVINSI_BUTIR)},
        "kab_kota": {"teks_umum": "", "butir": []},
    }


def _source_lines():
    return SOURCE_MD.read_text(encoding="utf-8").splitlines()


def _find_source_row(lines):
    for idx, line in enumerate(lines):
        if line.startswith("| 2 | Pengelolaan Hutan |"):
            return idx
    return None


def plan_fix(records, baseline):
    by_id = {r.get("id_usulan"): r for r in records}
    rec = by_id.get(TARGET_ID)
    if rec is None:
        return {"error": f"record {TARGET_ID} tidak ditemukan", "changes": {}, "conflicts": []}

    conflicts = []
    if (rec.get("target_uu23") or "").upper() != "LAMPIRAN_URUSAN":
        conflicts.append("target_uu23 bukan LAMPIRAN_URUSAN")
    if (rec.get("dokumen_sumber") or "").split("_")[0] != "08":
        conflicts.append("dokumen bukan 08")
    if str(rec.get("sub_bidang_urusan") or "").strip() != TARGET_SUB:
        conflicts.append(f"sub_bidang_urusan bukan {TARGET_SUB!r}")
    if "KHDTK" in str(rec.get("kewenangan_provinsi") or ""):
        pass
    elif "kesatuan pengelolaan" not in str(rec.get("kewenangan_provinsi") or ""):
        conflicts.append("teks provinsi tidak sesuai pola truncation yang diharapkan")

    sub = _baseline_target(baseline)
    if sub is None:
        conflicts.append("baseline BB/Pengelolaan Hutan tidak ditemukan")

    lines = _source_lines()
    src_idx = _find_source_row(lines)
    if src_idx is None:
        conflicts.append("baris sumber '| 2 | Pengelolaan Hutan |' tidak ditemukan")

    new_prov = PROPOSAL_PROVINSI
    new_saran = f"Provinsi: {new_prov}"
    master_fields = {}
    for field, new_value in (
        ("kewenangan_provinsi", new_prov),
        ("bunyi_rekomendasi_saran", new_saran),
        ("usulan_norma_baru", new_saran),
        ("naskah_asli_ref", NEW_REF),
    ):
        old = rec.get(field)
        if old != new_value:
            master_fields[field] = {"old": old, "new": new_value}

    baseline_change = None
    if sub is not None:
        old_eks = copy.deepcopy(sub.get("kewenangan_eksisting"))
        new_eks = _new_eksisting()
        if old_eks != new_eks:
            baseline_change = {"old": old_eks, "new": new_eks}

    source_change = None
    if src_idx is not None:
        new_line = f"| 2 | Pengelolaan Hutan | - | {new_prov} | - |"
        if lines[src_idx] != new_line:
            source_change = {"line": src_idx + 1, "old": lines[src_idx], "new": new_line}

    return {
        "changes": {
            "master": master_fields,
            "baseline": baseline_change,
            "source": source_change,
        },
        "conflicts": conflicts,
        "record": rec,
        "baseline_sub": sub,
        "source_index": src_idx,
    }


def apply_plan(records, baseline, plan, write_source=True):
    if plan["changes"]["master"]:
        rec = next(r for r in records if r.get("id_usulan") == TARGET_ID)
        for field, diff in plan["changes"]["master"].items():
            rec[field] = diff["new"]
    if plan["changes"]["baseline"]:
        sub = _baseline_target(baseline)
        sub["kewenangan_eksisting"] = copy.deepcopy(plan["changes"]["baseline"]["new"])
    if plan["changes"]["source"] and write_source:
        lines = _source_lines()
        lines[plan["source_index"]] = plan["changes"]["source"]["new"]
        _atomic_text(SOURCE_MD, "\n".join(lines) + "\n")
    return records, baseline


def _atomic_text(path, text):
    task_id = "task230"
    tmp = Path(path).with_name(f".{task_id}_{Path(path).name}.tmp")
    tmp.write_text(text, encoding="utf-8")
    tmp.replace(path)


def _atomic_json(path, obj):
    task_id = "task230"
    tmp = Path(path).with_name(f".{task_id}_{Path(path).name}.tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=2)
        f.write("\n")
    tmp.replace(path)


def _backup(timestamp):
    dest = BACKUP_ROOT / f"task-230-stitching-{timestamp}"
    dest.mkdir(parents=True, exist_ok=True)
    copied = []
    for role, src in (
        ("master", MASTER_JSON), ("master", MASTER_JSONL),
        ("baseline", BASELINE_JSON), ("source", SOURCE_MD),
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


def _verify_text(rec, baseline, source_line):
    def plain(value):
        return " ".join(str(value or "").replace("<br>", " ").replace("<br/>", " ").split())

    prov = str(rec.get("kewenangan_provinsi") or "")
    saran = str(rec.get("bunyi_rekomendasi_saran") or "")
    usulan = str(rec.get("usulan_norma_baru") or "")
    prov_plain = plain(prov)
    source_plain = plain(source_line)
    sub = _baseline_target(baseline)
    eks = (sub or {}).get("kewenangan_eksisting", {})
    pusat = plain(" ".join(b.get("teks", "") for b in eks.get("pusat", {}).get("butir", [])))
    prov_eks = plain(" ".join(b.get("teks", "") for b in eks.get("provinsi", {}).get("butir", [])))
    return {
        "proposal_a_k": all(f"{c}." in prov_plain for c in "abcdefghijk"),
        "proposal_khdtk": "KHDTK" in prov_plain,
        "proposal_inventarisasi": "inventarisasi potensi areal" in prov_plain,
        "proposal_full_in_bunyi": prov in saran and prov in usulan,
        "naskah_ref_ok": rec.get("naskah_asli_ref") == NEW_REF,
        "baseline_pusat_g": "KHDTK" in pusat,
        "baseline_provinsi_h": "KHDTK" in prov_eks,
        "baseline_provinsi_3_4": "Pemungutan hasil hutan" in prov_eks and "Pemanfaatan jasa lingkungan" in prov_eks,
        "source_line_full": "KHDTK" in source_plain and "inventarisasi potensi" in source_plain,
    }


def _write_report(path, payload):
    Path(path).write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def main():
    ap = argparse.ArgumentParser(description="Rekonstruksi Pengelolaan Hutan 08-094 + baseline BB (TASK-230).")
    ap.add_argument("--dry-run", action="store_true", help="Hitung rencana tanpa menulis (default).")
    ap.add_argument("--apply", action="store_true", help="Terapkan; wajib --approval.")
    ap.add_argument("--approval", default="", help="Teks persetujuan owner.")
    args = ap.parse_args()
    if args.apply and args.dry_run:
        ap.error("--apply dan --dry-run tidak boleh bersamaan")

    merge = _load(MERGE, "merge_matriks_catatan_task230")
    lint = _load(LINTER, "lint_sarmak_atomik_task230")
    records = merge.read_json(MASTER_JSON)
    jsonl = merge.read_jsonl(MASTER_JSONL)
    baseline = json.loads(BASELINE_JSON.read_text(encoding="utf-8"))
    if len(records) != EXPECTED_TOTAL or len({r.get("id_usulan") for r in records}) != EXPECTED_TOTAL:
        ap.error(f"master tidak valid: {len(records)} record")
    if [r.get("id_usulan") for r in records] != [r.get("id_usulan") for r in jsonl]:
        ap.error("master JSON dan JSONL tidak sinkron")

    before_counts = _counts(records)
    if before_counts != {"total": 787, "active": 776, "digabung": 3, "fragmen": 8}:
        ap.error(f"status record tidak sesuai: {before_counts}")

    plan = plan_fix(records, baseline)
    if "error" in plan:
        print(f"❌ {plan['error']}")
        return 1

    simulated_records = copy.deepcopy(records)
    simulated_baseline = copy.deepcopy(baseline)
    apply_plan(simulated_records, simulated_baseline, plan, write_source=False)
    src_line = plan["changes"]["source"]["new"] if plan["changes"]["source"] else (
        _source_lines()[plan["source_index"]] if plan["source_index"] is not None else "")
    after_rec = next(r for r in simulated_records if r.get("id_usulan") == TARGET_ID)
    verification = _verify_text(after_rec, simulated_baseline, src_line)
    before_guard = lint.find_entity_loss(records)
    after_guard = lint.find_entity_loss(simulated_records)

    changed = bool(plan["changes"]["master"] or plan["changes"]["baseline"] or plan["changes"]["source"])
    payload = {
        "task": "TASK-230",
        "generated_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "target": TARGET_ID,
        "changes": plan["changes"],
        "conflicts": plan["conflicts"],
        "counts": before_counts,
        "verification_preview": verification,
        "guard_before": before_guard,
        "guard_after": after_guard,
        "before": {"master_sha256": sha256_file(MASTER_JSON),
                   "jsonl_sha256": sha256_file(MASTER_JSONL),
                   "baseline_sha256": sha256_file(BASELINE_JSON),
                   "source_sha256": sha256_file(SOURCE_MD)},
        "approval": {"literal": args.approval.strip(),
                     "sha256": sha256_text(args.approval.strip())} if args.approval.strip() else None,
    }

    if not args.apply:
        payload["mode"] = "DRY_RUN"
        payload["status"] = "OK" if not plan["conflicts"] else "CONFLICT"
        _write_report(DRYRUN_REPORT, payload)
        print(f"→ DRY-RUN TASK-230: master={len(plan['changes']['master'])} field; "
              f"baseline={'ya' if plan['changes']['baseline'] else 'tidak'}; "
              f"source={'ya' if plan['changes']['source'] else 'tidak'}; konflik={len(plan['conflicts'])}")
        print(f"  Verifikasi: {verification}")
        print(f"  Laporan: {DRYRUN_REPORT}")
        for conflict in plan["conflicts"]:
            print(f"  ❌ {conflict}")
        return 0 if not plan["conflicts"] and all(verification.values()) else 1

    approval = args.approval.strip()
    if not approval:
        ap.error("--apply membutuhkan --approval '<persetujuan owner>'")
    if plan["conflicts"]:
        print("❌ Apply dibatalkan: konflik.")
        for conflict in plan["conflicts"]:
            print(f"  - {conflict}")
        return 1
    if not all(verification.values()):
        print(f"❌ Apply dibatalkan: verifikasi teks gagal: {verification}")
        return 1
    if not changed:
        payload.update(mode="NOOP", status="ALREADY_APPLIED")
        _write_report(NOOP_REPORT, payload)
        print("→ NOOP: baris Pengelolaan Hutan sudah lengkap; tidak ada penulisan.")
        print(f"  Laporan: {NOOP_REPORT}")
        return 0

    timestamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    backup_dir, backups = _backup(timestamp)
    records_before = copy.deepcopy(records)
    baseline_before = copy.deepcopy(baseline)
    apply_plan(records, baseline, plan)
    merge.write_master(records)
    _atomic_json(BASELINE_JSON, baseline)

    after_records = merge.read_json(MASTER_JSON)
    after_jsonl = merge.read_jsonl(MASTER_JSONL)
    after_baseline = json.loads(BASELINE_JSON.read_text(encoding="utf-8"))
    after_rec = next(r for r in after_records if r.get("id_usulan") == TARGET_ID)
    after_src_line = _source_lines()[plan["source_index"]]
    after_verification = _verify_text(after_rec, after_baseline, after_src_line)
    other_changed = []
    before_by = {r.get("id_usulan"): r for r in records_before}
    for rec in after_records:
        if rec.get("id_usulan") == TARGET_ID:
            continue
        if rec != before_by.get(rec.get("id_usulan")):
            other_changed.append(rec.get("id_usulan"))
    old_prov = str(before_by[TARGET_ID].get("kewenangan_provinsi") or "")
    new_prov = str(after_rec.get("kewenangan_provinsi") or "")
    after_guard = lint.find_entity_loss(after_records)
    checks = {
        "total_787": len(after_records) == EXPECTED_TOTAL,
        "id_unik_787": len({r.get("id_usulan") for r in after_records}) == EXPECTED_TOTAL,
        "jsonl_sinkron": [r.get("id_usulan") for r in after_records] == [r.get("id_usulan") for r in after_jsonl],
        "aktif_776": sum(1 for r in after_records if is_active(r)) == EXPECTED_ACTIVE,
        "digabung_3": sum(1 for r in after_records if (r.get("status_record") or "AKTIF") == "DIGABUNG") == EXPECTED_DIGABUNG,
        "fragmen_8": sum(1 for r in after_records if (r.get("status_record") or "AKTIF") == "FRAGMEN") == EXPECTED_FRAGMEN,
        "tidak_ada_record_lain_berubah": not other_changed,
        "teks_lama_tidak_hilang": old_prov in new_prov,
        "entity_guard_nol": not after_guard,
    }
    checks.update(after_verification)
    manifest = dict(payload, mode="APPLY",
                    status="APPLIED" if all(checks.values()) else "CHECK_FAILED",
                    approval={"literal": approval, "sha256": sha256_text(approval)},
                    backup={"dir": str(backup_dir), "files": backups},
                    after={"master_sha256": sha256_file(MASTER_JSON),
                           "jsonl_sha256": sha256_file(MASTER_JSONL),
                           "baseline_sha256": sha256_file(BASELINE_JSON),
                           "source_sha256": sha256_file(SOURCE_MD)},
                    verification=after_verification,
                    checks=checks,
                    other_changed=other_changed,
                    guard_after=after_guard)
    _write_report(MANIFEST_REPORT, manifest)
    print(f"✅ APPLY TASK-230: master={len(plan['changes']['master'])} field; "
          f"baseline={'ya' if plan['changes']['baseline'] else 'tidak'}; "
          f"source={'ya' if plan['changes']['source'] else 'tidak'}.")
    print(f"  Verifikasi: {after_verification}")
    print(f"  Backup: {backup_dir}")
    print(f"  Manifest: {MANIFEST_REPORT}")
    print(f"  Checks: {checks}")
    return 0 if all(checks.values()) else 1


if __name__ == "__main__":
    sys.exit(main())
