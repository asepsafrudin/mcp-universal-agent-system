#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""TASK-226 — Merge deterministik matriks–catatan (anti-double-counting).

Alur:
- Default `--dry-run`: hitung rencana perubahan + bukti konservasi teks, tulis
  `storage/reports/task-226_merge_dryrun.json`. Tidak menyentuh master.
- `--apply --token "SETUJU TASK-226 <token>"`: backup master JSON/JSONL + snapshot,
  terapkan hanya pasangan pilot G, tulis master JSON/JSONL, lalu tulis
  `storage/reports/task-226_merge_manifest.json`.

Sifat:
- Deterministik: pasangan pilot G didefinisikan eksplisit dan divalidasi ketat.
- Idempoten: apply kedua menghasilkan 0 perubahan dan tidak menulis ulang master.
- Non-destruktif: record catatan tidak dihapus; hanya ditandai DIGABUNG + digabung_ke.
- Tidak menyentuh batch lama, skema, Markdown, HTML, atau manifest publik.
"""

import argparse
import copy
import hashlib
import json
import os
import re
import shutil
import sys
import tempfile
from collections import Counter
from datetime import datetime
from pathlib import Path

BASE = Path("/home/aseps/MCP")
MASTER_JSON = BASE / "storage/processed/saran_masukan_atomik/json/sarmak_master_atomik.json"
MASTER_JSONL = BASE / "storage/processed/saran_masukan_atomik/json/sarmak_master_atomik.jsonl"
SNAPSHOT_JSON = BASE / "workspace/evaluasi-uu23-2014/inputs/master/sarmak_master_atomik.json"
SNAPSHOT_JSONL = BASE / "workspace/evaluasi-uu23-2014/inputs/master/sarmak_master_atomik.jsonl"
BACKUP_ROOT = BASE / "storage/backups"
DRYRUN_REPORT = BASE / "storage/reports/task-226_merge_dryrun.json"
MANIFEST_REPORT = BASE / "storage/reports/task-226_merge_manifest.json"
NOOP_REPORT = BASE / "storage/reports/task-226_merge_noop.json"

PILOT_PAIRS = (
    {"pair_id": "G-01", "note": "SARM-DAERAH-08-160", "matrix": "SARM-DAERAH-08-067", "butir": "4"},
    {"pair_id": "G-02", "note": "SARM-DAERAH-08-161", "matrix": "SARM-DAERAH-08-068", "butir": "5"},
    {"pair_id": "G-03", "note": "SARM-DAERAH-08-162", "matrix": "SARM-DAERAH-08-069", "butir": "6"},
)

ID_RE = re.compile(r"^SARM-(DAERAH|KL)-\d{2}-\d{3}$")
TOKEN_PREFIX = "SETUJU TASK-226 "
TEXT_FIELDS = (
    "substansi_sumber", "pokok_masalah", "bunyi_rekomendasi_saran", "usulan_norma_baru",
    "kewenangan_pusat", "kewenangan_provinsi", "kewenangan_kab_kota", "keterangan", "pindah_ke",
)
EXPECTED_TOTAL = 787


def sha256_text(value):
    return hashlib.sha256(str(value).encode("utf-8")).hexdigest()


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def read_jsonl(path):
    return [json.loads(line) for line in Path(path).read_text(encoding="utf-8").splitlines() if line.strip()]


def norm_key(value):
    return re.sub(r"[^a-z0-9]", "", re.sub(r"<[^>]+>", " ", str(value or "")).lower())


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


def is_active(rec):
    return (rec.get("status_record") or "AKTIF").upper() not in ("DIGABUNG", "FRAGMEN")


def clean_note_text(value):
    """Bersihkan hanya separator Markdown di ujung catatan; teks lain verbatim."""
    text = str(value or "").replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"\n\s*---\s*$", "", text)
    return text.strip()


def text_pairs_hash(records, exclude_ids=()):
    pairs = []
    for rec in records:
        if rec.get("id_usulan") in exclude_ids:
            continue
        for field in TEXT_FIELDS:
            val = rec.get(field)
            if val is not None and str(val) != "":
                pairs.append((rec.get("id_usulan"), field, val))
    pairs.sort()
    return hashlib.sha256(json.dumps(pairs, ensure_ascii=False).encode("utf-8")).hexdigest()


def text_multiset(records):
    values = []
    for rec in records:
        for field in TEXT_FIELDS:
            val = rec.get(field)
            if val is not None and str(val) != "":
                values.append(str(val))
    return Counter(values)


def _pair_evidence(note, matrix):
    return {
        "note": note.get("id_usulan"),
        "matrix": matrix.get("id_usulan"),
        "dokumen_sumber": note.get("dokumen_sumber"),
        "halaman_sumber": note.get("halaman_sumber"),
        "note_sub": note.get("sub_bidang_urusan"),
        "matrix_sub": matrix.get("sub_bidang_urusan"),
        "matrix_kewenangan_provinsi": matrix.get("kewenangan_provinsi"),
        "note_pokok_masalah": note.get("pokok_masalah"),
        "note_triple_duplication": is_triple(note),
    }


def validate_pair(note, matrix):
    """Validasi ketat satu pasangan pilot. Kembalikan daftar masalah (kosong = valid)."""
    problems = []
    if note is None or matrix is None:
        return ["record catatan atau matriks tidak ditemukan"]
    if note.get("id_usulan") == matrix.get("id_usulan"):
        problems.append("catatan dan matriks menunjuk record yang sama")
    if note.get("dokumen_sumber") != matrix.get("dokumen_sumber"):
        problems.append("dokumen_sumber berbeda")
    ns, ms = norm_key(note.get("sub_bidang_urusan")), norm_key(matrix.get("sub_bidang_urusan"))
    if not ns or not ms or ns != ms:
        problems.append("sub_bidang_urusan tidak identik setelah normalisasi")
    if not has_kew(matrix):
        problems.append("record matriks tidak memiliki kewenangan_* substantif")
    if not substantive(note.get("pokok_masalah")):
        problems.append("record catatan tidak memiliki pokok_masalah substantif")
    if not (is_triple(note) or note.get("status_record") == "DIGABUNG"):
        problems.append("record catatan bukan catatan triple-duplication dan belum berstatus DIGABUNG")
    if matrix.get("status_record") == "DIGABUNG":
        problems.append("record matriks berstatus DIGABUNG (tujuan merge tidak valid)")
    if note.get("status_record") == "DIGABUNG" and note.get("digabung_ke") != matrix.get("id_usulan"):
        problems.append(f"catatan sudah DIGABUNG ke '{note.get('digabung_ke')}', bukan '{matrix.get('id_usulan')}'")
    existing = matrix.get("pokok_masalah")
    clean = clean_note_text(note.get("pokok_masalah"))
    if substantive(existing) and existing != clean:
        problems.append("matriks sudah memiliki pokok_masalah berbeda (konflik, tidak ditimpa)")
    sumber = matrix.get("pokok_masalah_sumber")
    if sumber and sumber != note.get("id_usulan"):
        problems.append(f"matriks sudah menunjuk sumber '{sumber}'")
    return problems


def plan_merge(records):
    """Rencanakan merge. Tidak memutasi input."""
    by_id = {r.get("id_usulan"): r for r in records}
    pairs, changes, conflicts, warnings = [], [], [], []

    for spec in PILOT_PAIRS:
        note, matrix = by_id.get(spec["note"]), by_id.get(spec["matrix"])
        problems = validate_pair(note, matrix)
        if problems:
            conflicts.append({"pair_id": spec["pair_id"], "note": spec["note"],
                              "matrix": spec["matrix"], "problems": problems})
            continue

        clean = clean_note_text(note.get("pokok_masalah"))
        matrix_fields, note_fields = {}, {}
        for field, new_value in (
            ("pokok_masalah", clean),
            ("pokok_masalah_sumber", note.get("id_usulan")),
            ("catatan_butir", spec["butir"]),
        ):
            old_value = matrix.get(field)
            if old_value != new_value:
                matrix_fields[field] = {"old": old_value, "new": new_value}
        for field, new_value in (
            ("status_record", "DIGABUNG"),
            ("digabung_ke", matrix.get("id_usulan")),
            ("catatan_butir", spec["butir"]),
        ):
            old_value = note.get(field)
            if old_value != new_value:
                note_fields[field] = {"old": old_value, "new": new_value}

        raw_text = str(note.get("pokok_masalah") or "")
        if raw_text != clean:
            warnings.append({
                "pair_id": spec["pair_id"],
                "note": note.get("id_usulan"),
                "warning": "teks catatan dibersihkan (separator Markdown di ujung)",
                "raw_sha256": sha256_text(raw_text),
                "clean_sha256": sha256_text(clean),
            })

        pair = {
            "pair_id": spec["pair_id"],
            "butir": spec["butir"],
            "evidence": _pair_evidence(note, matrix),
            "matrix_changes": matrix_fields,
            "note_changes": note_fields,
            "already_applied": not matrix_fields and not note_fields,
            "clean_text_sha256": sha256_text(clean),
            "raw_text_sha256": sha256_text(raw_text),
        }
        pairs.append(pair)

        if matrix_fields:
            changes.append({"id_usulan": matrix.get("id_usulan"), "role": "matrix",
                            "fields": matrix_fields, "pair_id": spec["pair_id"]})
        if note_fields:
            changes.append({"id_usulan": note.get("id_usulan"), "role": "note",
                            "fields": note_fields, "pair_id": spec["pair_id"]})

    return {
        "pairs": pairs,
        "changes": changes,
        "conflicts": conflicts,
        "warnings": warnings,
    }


def apply_plan(records, plan):
    """Terapkan rencana ke records (in-place). Kembalikan records."""
    by_id = {r.get("id_usulan"): r for r in records}
    for change in plan.get("changes", []):
        rec = by_id.get(change["id_usulan"])
        if rec is None:
            raise KeyError(f"record tidak ditemukan: {change['id_usulan']}")
        for field, diff in change["fields"].items():
            rec[field] = diff["new"]
    return records


def write_master(records, json_path=MASTER_JSON, jsonl_path=MASTER_JSONL):
    """Tulis master JSON + JSONL secara atomik, terurut berdasarkan id."""
    ordered = sorted(records, key=lambda r: r.get("id_usulan", ""))
    json_path, jsonl_path = Path(json_path), Path(jsonl_path)
    json_path.parent.mkdir(parents=True, exist_ok=True)
    jsonl_path.parent.mkdir(parents=True, exist_ok=True)

    fd, tmp_json = tempfile.mkstemp(prefix=".sarmak_master_", suffix=".json.tmp",
                                    dir=str(json_path.parent))
    os.close(fd)
    try:
        with open(tmp_json, "w", encoding="utf-8") as f:
            json.dump(ordered, f, ensure_ascii=False, indent=2)
            f.write("\n")
        os.replace(tmp_json, json_path)
    finally:
        if os.path.exists(tmp_json):
            os.unlink(tmp_json)

    fd, tmp_jsonl = tempfile.mkstemp(prefix=".sarmak_master_", suffix=".jsonl.tmp",
                                     dir=str(jsonl_path.parent))
    os.close(fd)
    try:
        with open(tmp_jsonl, "w", encoding="utf-8") as f:
            for rec in ordered:
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        os.replace(tmp_jsonl, jsonl_path)
    finally:
        if os.path.exists(tmp_jsonl):
            os.unlink(tmp_jsonl)
    return len(ordered)


def _backup(timestamp):
    dest = BACKUP_ROOT / f"task-226-master-{timestamp}"
    dest.mkdir(parents=True, exist_ok=True)
    copied = []
    # Prefiks role wajib: master dan snapshot memakai basename yang sama.
    for role, src in (
        ("master", MASTER_JSON),
        ("master", MASTER_JSONL),
        ("snapshot", SNAPSHOT_JSON),
        ("snapshot", SNAPSHOT_JSONL),
    ):
        if Path(src).exists():
            dst = dest / f"{role}_{Path(src).name}"
            shutil.copy2(src, dst)
            copied.append({"role": role, "source": str(src), "backup": str(dst),
                           "sha256": sha256_file(dst)})
    manifest = {
        "created": datetime.now().astimezone().isoformat(timespec="seconds"),
        "note": "Prefiks role mencegah tabrakan basename master vs snapshot.",
        "files": copied,
    }
    (dest / "backup_manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return dest, copied


def _summary(records, plan):
    simulated = copy.deepcopy(records)
    apply_plan(simulated, plan)
    active_after = sum(1 for r in simulated if is_active(r))
    digabung_after = sum(1 for r in simulated if (r.get("status_record") or "AKTIF") == "DIGABUNG")
    fragmen_after = sum(1 for r in simulated if (r.get("status_record") or "AKTIF") == "FRAGMEN")
    return {
        "records_total": len(records),
        "records_changed": len({c["id_usulan"] for c in plan["changes"]}),
        "fields_changed": sum(len(c["fields"]) for c in plan["changes"]),
        "active_before": sum(1 for r in records if is_active(r)),
        "active_after": active_after,
        "digabung_before": sum(1 for r in records if (r.get("status_record") or "AKTIF") == "DIGABUNG"),
        "digabung_after": digabung_after,
        "fragmen_before": sum(1 for r in records if (r.get("status_record") or "AKTIF") == "FRAGMEN"),
        "fragmen_after": fragmen_after,
        "pairs_planned": len(plan["pairs"]),
        "conflicts": len(plan["conflicts"]),
    }


def _conservation(records_before, records_after):
    pilot_ids = {s["note"] for s in PILOT_PAIRS} | {s["matrix"] for s in PILOT_PAIRS}
    before = text_multiset(records_before)
    after = text_multiset(records_after)
    missing = sorted((before - after).elements())
    protected_before = text_pairs_hash(records_before, exclude_ids=pilot_ids)
    protected_after = text_pairs_hash(records_after, exclude_ids=pilot_ids)
    return {
        "text_values_before": sum(before.values()),
        "text_values_after": sum(after.values()),
        "text_values_missing": len(missing),
        "text_values_missing_sample": missing[:5],
        "multiset_ok": not missing,
        "protected_text_sha256_before": protected_before,
        "protected_text_sha256_after": protected_after,
        "protected_text_ok": protected_before == protected_after,
    }


def _token_info(token):
    token = (token or "").strip()
    if not token:
        return None
    return {"literal": token, "sha256": sha256_text(token)}


def _write_report(path, payload):
    Path(path).write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def main():
    ap = argparse.ArgumentParser(description="Merge deterministik matriks–catatan TASK-226 (pilot G).")
    ap.add_argument("--dry-run", action="store_true", help="Hitung rencana tanpa menulis master (default).")
    ap.add_argument("--apply", action="store_true", help="Terapkan ke master; wajib --token.")
    ap.add_argument("--token", default="", help="Token owner: 'SETUJU TASK-226 <token>'.")
    args = ap.parse_args()

    if args.apply and args.dry_run:
        ap.error("--apply dan --dry-run tidak boleh bersamaan")
    apply = args.apply

    if apply:
        token = (args.token or "").strip()
        if not token.startswith(TOKEN_PREFIX) or not token[len(TOKEN_PREFIX):].strip():
            ap.error(f"--apply membutuhkan --token '{TOKEN_PREFIX}<token>'")

    records = read_json(MASTER_JSON)
    jsonl = read_jsonl(MASTER_JSONL)
    ids = [r.get("id_usulan") for r in records]
    jsonl_ids = [r.get("id_usulan") for r in jsonl]
    if len(records) != EXPECTED_TOTAL or len(set(ids)) != EXPECTED_TOTAL:
        ap.error(f"master JSON tidak valid: {len(records)} record, {len(set(ids))} ID unik")
    if ids != jsonl_ids:
        ap.error("master JSON dan JSONL tidak sinkron")
    set4 = lambda xs: {r.get("id_usulan") for r in xs}
    if set4(records) != set4(jsonl):
        ap.error("himpunan ID master JSON dan JSONL berbeda")

    before_hash = sha256_file(MASTER_JSON)
    before_jsonl_hash = sha256_file(MASTER_JSONL)
    plan = plan_merge(records)
    summary = _summary(records, plan)

    simulated = copy.deepcopy(records)
    apply_plan(simulated, plan)
    conservation = _conservation(records, simulated)

    base_payload = {
        "task": "TASK-226",
        "generated_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "sumber": str(MASTER_JSON),
        "pairs": plan["pairs"],
        "changes": plan["changes"],
        "conflicts": plan["conflicts"],
        "warnings": plan["warnings"],
        "summary": summary,
        "conservation": conservation,
        "before": {"sha256": before_hash, "jsonl_sha256": before_jsonl_hash},
    }

    if not apply:
        payload = dict(base_payload, mode="DRY_RUN", status="OK" if not plan["conflicts"] else "CONFLICT",
                       token=_token_info(args.token))
        _write_report(DRYRUN_REPORT, payload)
        print(f"→ DRY-RUN: {summary['records_changed']} record / {summary['fields_changed']} field berubah; "
              f"{summary['conflicts']} konflik; aktif {summary['active_before']}→{summary['active_after']}.")
        print(f"  Konservasi teks: missing={conservation['text_values_missing']} "
              f"protected_ok={conservation['protected_text_ok']}")
        print(f"  Laporan: {DRYRUN_REPORT}")
        for warning in plan["warnings"]:
            print(f"  ⚠ {warning['note']}: {warning['warning']}")
        for conflict in plan["conflicts"]:
            print(f"  ❌ {conflict['pair_id']}: {'; '.join(conflict['problems'])}")
        return 0 if not plan["conflicts"] and conservation["multiset_ok"] and conservation["protected_text_ok"] else 1

    if plan["conflicts"]:
        print("❌ Apply dibatalkan: ada konflik pasangan.")
        for conflict in plan["conflicts"]:
            print(f"  - {conflict['pair_id']}: {'; '.join(conflict['problems'])}")
        return 1
    if not conservation["multiset_ok"] or not conservation["protected_text_ok"]:
        print("❌ Apply dibatalkan: uji konservasi teks gagal.")
        return 1

    if not plan["changes"]:
        payload = dict(base_payload, mode="NOOP", status="ALREADY_APPLIED",
                       token=_token_info(args.token))
        _write_report(NOOP_REPORT, payload)
        print("→ NOOP: master sudah dalam kondisi merge pilot G; tidak ada penulisan.")
        print(f"  Laporan: {NOOP_REPORT}")
        return 0

    timestamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    backup_dir, backups = _backup(timestamp)

    records_before = copy.deepcopy(records)
    apply_plan(records, plan)
    total = write_master(records)

    after_records = read_json(MASTER_JSON)
    after_jsonl = read_jsonl(MASTER_JSONL)
    after_hash = sha256_file(MASTER_JSON)
    after_jsonl_hash = sha256_file(MASTER_JSONL)
    conservation_after = _conservation(records_before, after_records)

    digabung = [r for r in after_records if (r.get("status_record") or "AKTIF") == "DIGABUNG"]
    active = [r for r in after_records if is_active(r)]
    matrix_ok = all(
        substantive(next(r for r in after_records if r.get("id_usulan") == s["matrix"]).get("pokok_masalah"))
        and next(r for r in after_records if r.get("id_usulan") == s["matrix"]).get("pokok_masalah_sumber") == s["note"]
        for s in PILOT_PAIRS
    )
    note_ok = all(
        next(r for r in after_records if r.get("id_usulan") == s["note"]).get("digabung_ke") == s["matrix"]
        for s in PILOT_PAIRS
    )
    checks = {
        "total_787": len(after_records) == EXPECTED_TOTAL and total == EXPECTED_TOTAL,
        "id_unik_787": len({r.get("id_usulan") for r in after_records}) == EXPECTED_TOTAL,
        "jsonl_sinkron": [r.get("id_usulan") for r in after_records] == [r.get("id_usulan") for r in after_jsonl],
        "aktif_784": len(active) == 784,
        "digabung_3": len(digabung) == 3,
        "matriks_pokok_terisi": matrix_ok,
        "catatan_digabung_benar": note_ok,
        "teks_tidak_hilang": conservation_after["multiset_ok"],
        "teks_terlindungi_tetap": conservation_after["protected_text_ok"],
    }

    manifest = dict(base_payload, mode="APPLY", status="APPLIED" if all(checks.values()) else "CHECK_FAILED",
                    token=_token_info(args.token),
                    backup={"dir": str(backup_dir), "files": backups},
                    after={"sha256": after_hash, "jsonl_sha256": after_jsonl_hash},
                    conservation=conservation_after,
                    verification=checks)
    _write_report(MANIFEST_REPORT, manifest)

    print(f"✅ APPLY selesai: {summary['records_changed']} record / {summary['fields_changed']} field.")
    print(f"  Total={len(after_records)} aktif={len(active)} DIGABUNG={len(digabung)}")
    print(f"  Backup: {backup_dir}")
    print(f"  Manifest: {MANIFEST_REPORT}")
    print(f"  Checks: {checks}")
    return 0 if all(checks.values()) else 1


if __name__ == "__main__":
    sys.exit(main())
