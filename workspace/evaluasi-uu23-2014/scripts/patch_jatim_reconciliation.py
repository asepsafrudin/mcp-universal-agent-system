#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""patch_jatim_reconciliation.py — patch koreksi rekonsiliasi Jatim 02 (TASK-237).

Mengubah record `SARM-DAERAH-02-*` pada:
  - storage/processed/saran_masukan_atomik/json/sarmak_master_atomik.json
  - storage/processed/saran_masukan_atomik/json/sarmak_master_atomik.jsonl
  - storage/processed/saran_masukan_atomik/json/batch_daerah_squad1.jsonl

Koreksi:
  1. 072/073 → LAMPIRAN_URUSAN (Kelautan dan Perikanan).
  2. 047/048/049/067 → inline commentary dipisah ke pokok_masalah.
  3. 092 → Pendidikan/Seni dan Budaya.
  4. 027 → record FRAGMEN dari 026.
  5. 100/101 → dua record KAJIAN_NARATIF.

Default DRY-RUN (tidak menulis). `--apply` menulis dengan backup lebih dulu.
"""

import argparse
import datetime
import importlib.util
import json
import re
import shutil
from pathlib import Path

ROOT = Path("/home/aseps/MCP")
JSON_DIR = ROOT / "storage/processed/saran_masukan_atomik/json"
MASTER_JSON = JSON_DIR / "sarmak_master_atomik.json"
MASTER_JSONL = JSON_DIR / "sarmak_master_atomik.jsonl"
BATCH = JSON_DIR / "batch_daerah_squad1.jsonl"
ATOMIZER = ROOT / "scripts/atomize_saran_daerah_squad1.py"
ATOMS_B05 = ROOT / "workspace/evaluasi-uu23-2014/storage/reports/jatim_vision_batches/jatim02_batch05_pages56-70.jsonl"
PROJECT = ROOT / "workspace/evaluasi-uu23-2014"
OUT_DIFF_JSON = PROJECT / "storage/reports/task-237-patch-diff.json"
OUT_DIFF_MD = PROJECT / "storage/reports/task-237-patch-diff.md"
OUT_FULL_JSON = PROJECT / "storage/reports/task-237-patch-diff-lengkap.json"
OUT_FULL_MD = PROJECT / "storage/reports/task-237-patch-diff-lengkap.md"
BACKUP_ROOT = ROOT / "storage/backups"

DOC = "SARM-DAERAH-02"
INLINE_MARKER = "<br><br>**PERMASALAHAN DAN MASUKAN:**"


def rid(suffix):
    return f"{DOC}-{suffix}"


def load_master():
    return json.loads(MASTER_JSON.read_text(encoding="utf-8"))


def load_atomizer_record(suffix):
    spec = importlib.util.spec_from_file_location("atomize_squad1", ATOMIZER)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    doc = module.process_doc(
        "02", "Jatim_Matriks",
        "02_Provinsi_Jawa_Timur_Matriks_Saran_dan_Masukan_UU_23_2014.md",
        "Pemerintah Provinsi Jawa Timur",
    )
    for rec in doc["records"]:
        if rec["id_usulan"] == rid(suffix):
            return rec
    raise SystemExit(f"Record {suffix} tidak ditemukan pada atomizer.")


def load_narrative_atoms():
    atoms = {}
    for line in ATOMS_B05.read_text(encoding="utf-8").splitlines():
        if line.strip():
            atom = json.loads(line)
            atoms[atom["atom_id"]] = atom
    return atoms


def record_027():
    rec = load_atomizer_record("027")
    rec = dict(rec)
    rec.update({
        "rujukan_pasal": "Pasal 279",
        "substansi_sumber": "Pasal 279",
        "halaman_sumber": "2. Batang Tubuh UU 23/2014 (Pasal 279 jo. Pasal 27)",
        "status_record": "FRAGMEN",
        "fragmen_dari": rid("026"),
    })
    return rec


def narrative_records():
    atoms = load_narrative_atoms()
    seni = atoms["JATIM-B5-002"]["atomic_payload"]
    terbang = atoms["JATIM-B5-006"]["atomic_payload"]

    pokok_seni = "\n\n".join(
        f"{poin['aspek']}: {poin['deskripsi']}" for poin in seni["poin_pertimbangan"]
    )
    dasar_seni = "; ".join(
        f"{d['jenis']} {d['nomor']}/{d['tahun']} tentang {d['tentang']}"
        for d in seni["dasar_hukum_pendukung"]
    )

    pokok_terbang = "\n\n".join(
        item[key] for item in terbang["argumen_utama"] for key in item
    )

    return [
        {
            "id_usulan": rid("100"),
            "kategori_sumber": "DAERAH",
            "asal_instansi": "Pemerintah Provinsi Jawa Timur",
            "dokumen_sumber": "02_Provinsi_Jawa_Timur_Matriks_Saran_dan_Masukan_UU_23_2014.md",
            "halaman_sumber": "3.10 Bidang Pendidikan (Naskah Justifikasi Usulan No. 7)",
            "target_uu23": "KAJIAN_NARATIF",
            "rujukan_pasal": None,
            "bidang_urusan": "Pendidikan",
            "sub_bidang_urusan": "Seni dan Budaya",
            "substansi_sumber": None,
            "pokok_masalah": f"{seni['judul_kajian']}\n\n{pokok_seni}",
            "bunyi_rekomendasi_saran": None,
            "usulan_norma_baru": None,
            "kewenangan_pusat": None,
            "kewenangan_provinsi": None,
            "kewenangan_kab_kota": None,
            "keterangan": f"Dasar hukum pendukung: {dasar_seni}.",
            "tipe_perubahan": "HARMONISASI_REGULASI",
            "isu_strategis": ["Pendidikan", "Seni dan Budaya"],
            "kolom_tambahan": None,
            "kelas_lampiran": "KAJIAN_NARATIF",
        },
        {
            "id_usulan": rid("101"),
            "kategori_sumber": "DAERAH",
            "asal_instansi": "Pemerintah Provinsi Jawa Timur",
            "dokumen_sumber": "02_Provinsi_Jawa_Timur_Matriks_Saran_dan_Masukan_UU_23_2014.md",
            "halaman_sumber": "Lampiran I.M (Naskah Justifikasi Hukum Usulan Kewenangan Provinsi Bidang Penerbangan)",
            "target_uu23": "KAJIAN_NARATIF",
            "rujukan_pasal": None,
            "bidang_urusan": "Perhubungan",
            "sub_bidang_urusan": "Penerbangan",
            "substansi_sumber": None,
            "pokok_masalah": f"{terbang['judul_kajian']}\n\n{pokok_terbang}",
            "bunyi_rekomendasi_saran": None,
            "usulan_norma_baru": None,
            "kewenangan_pusat": None,
            "kewenangan_provinsi": None,
            "kewenangan_kab_kota": None,
            "keterangan": "Regulasi terkait: " + "; ".join(terbang["regulasi_terkait"]) + ".",
            "tipe_perubahan": "HARMONISASI_REGULASI",
            "isu_strategis": ["Perhubungan", "Penerbangan"],
            "kolom_tambahan": None,
            "kelas_lampiran": "KAJIAN_NARATIF",
        },
    ]


def edits_for(rec):
    """Kembalikan dict field→nilai baru untuk satu record, atau None."""
    if not rec["id_usulan"].startswith(DOC + "-"):
        return None
    suffix = rec["id_usulan"].split("-")[-1]
    changes = {}

    if suffix in ("047", "048", "049"):
        for field in ("bunyi_rekomendasi_saran", "usulan_norma_baru", "kewenangan_provinsi"):
            value = rec.get(field) or ""
            if INLINE_MARKER in value:
                changes[field] = value.split(INLINE_MARKER)[0].rstrip()
        pokok = rec.get("pokok_masalah") or ""
        cleaned = re.sub(r"^\*+<br>", "", pokok).strip()
        if cleaned != pokok:
            changes["pokok_masalah"] = cleaned

    elif suffix == "067":
        text = rec.get("bunyi_rekomendasi_saran") or ""
        if "Dengan mempertimbangkan" in text and "Saran kami," in text:
            saran = text[text.index("Saran kami,"):].strip()
            match = re.search(r"seperti “(.+?)”", saran)
            changes["pokok_masalah"] = text.strip()
            changes["bunyi_rekomendasi_saran"] = saran
            changes["usulan_norma_baru"] = match.group(1) if match else saran
            changes["kewenangan_provinsi"] = None

    elif suffix in ("072", "073"):
        changes["target_uu23"] = "LAMPIRAN_URUSAN"
        changes["bidang_urusan"] = "Kelautan dan Perikanan"
        changes["sub_bidang_urusan"] = "Perikanan Tangkap"
        changes["rujukan_pasal"] = None

    elif suffix == "092":
        changes["bidang_urusan"] = "Pendidikan"
        changes["sub_bidang_urusan"] = "Seni dan Budaya"

    return {k: v for k, v in changes.items() if rec.get(k) != v} or None


def build_plan(records):
    by_id = {r["id_usulan"]: r for r in records}
    plan = []
    for rec in records:
        changes = edits_for(rec)
        if not changes:
            continue
        diff = {k: {"sebelum": rec.get(k), "sesudah": v} for k, v in changes.items()}
        plan.append({"id_usulan": rec["id_usulan"], "aksi": "ubah", "diff": diff})

    additions = [record_027()] + narrative_records()
    for rec in additions:
        existing = by_id.get(rec["id_usulan"])
        if existing is None:
            plan.append({"id_usulan": rec["id_usulan"], "aksi": "tambah", "diff": {}})
            continue
        diff = {k: {"sebelum": existing.get(k), "sesudah": v} for k, v in rec.items()
                if existing.get(k) != v}
        if diff:
            plan.append({"id_usulan": rec["id_usulan"], "aksi": "ubah", "diff": diff})
    return plan, {rec["id_usulan"]: rec for rec in additions}


def render_md(plan, records_after):
    out = [
        "# Patch Rekonsiliasi Jatim 02 — Dry-Run Diff (TASK-237)",
        "",
        "> Mode default: tidak menulis. `--apply` menulis dengan backup.",
        "",
        "## 1. Ringkasan",
        "",
        f"- Record kanonik sebelum: **{len(records_after) - len([p for p in plan if p['aksi'] == 'tambah'])}**",
        f"- Record kanonik sesudah: **{len(records_after)}**",
        f"- Record diubah: **{sum(1 for p in plan if p['aksi'] == 'ubah')}**",
        f"- Record ditambah: **{sum(1 for p in plan if p['aksi'] == 'tambah')}**",
        "",
        "## 2. Diff per record",
        "",
    ]
    for item in plan:
        out.append(f"### `{item['id_usulan']}` — {item['aksi']}")
        out.append("")
        if not item["diff"]:
            out.append("*(record baru, tanpa field pembanding)*")
            out.append("")
            continue
        out.append("| Field | Sebelum | Sesudah |")
        out.append("| :--- | :--- | :--- |")
        for field, delta in item["diff"].items():
            before = str(delta["sebelum"]).replace("|", "\\|").replace("\n", " ")
            after = str(delta["sesudah"]).replace("|", "\\|").replace("\n", " ")
            out.append(f"| `{field}` | {before[:220] or '—'} | {after[:220] or '—'} |")
        out.append("")
    out.append("*Dihasilkan oleh `scripts/patch_jatim_reconciliation.py`.*")
    out.append("")
    return "\n".join(out)


def apply_plan(records, additions):
    by_id = {r["id_usulan"]: r for r in records}
    for index, rec in enumerate(records):
        changes = edits_for(rec)
        if changes:
            updated = dict(rec)
            updated.update(changes)
            records[index] = updated
    for new_id, rec in additions.items():
        if new_id in by_id:
            records[records.index(by_id[new_id])] = rec
        else:
            records.append(rec)
    records.sort(key=lambda r: r["id_usulan"])
    return records


def apply_batch(additions):
    lines = [json.loads(line) for line in BATCH.read_text(encoding="utf-8").splitlines() if line.strip()]
    by_id = {r["id_usulan"]: r for r in lines}
    for index, rec in enumerate(lines):
        if not rec["id_usulan"].startswith(DOC + "-"):
            continue
        changes = edits_for(rec)
        if changes:
            updated = dict(rec)
            updated.update(changes)
            lines[index] = updated
    last_jatim = max(i for i, r in enumerate(lines) if r["id_usulan"].startswith(DOC + "-"))
    appended = 0
    for new_id, rec in additions.items():
        if new_id in by_id:
            lines[lines.index(by_id[new_id])] = rec
        else:
            last_jatim += 1
            lines.insert(last_jatim, rec)
            appended += 1
    BATCH.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in lines) + "\n",
                     encoding="utf-8")
    return appended


def backup(timestamp):
    target = BACKUP_ROOT / f"task-237-{timestamp}"
    target.mkdir(parents=True, exist_ok=True)
    for src in (MASTER_JSON, MASTER_JSONL, BATCH):
        shutil.copy2(src, target / src.name)
    return target


def compare(before, after):
    """Diff dua daftar record untuk mode --diff-dari (backup vs master saat ini)."""
    before_by = {r["id_usulan"]: r for r in before}
    after_by = {r["id_usulan"]: r for r in after}
    plan = []
    for rid_ in sorted(set(before_by) | set(after_by)):
        old, new = before_by.get(rid_), after_by.get(rid_)
        if old is None:
            plan.append({"id_usulan": rid_, "aksi": "tambah", "diff": {}})
        elif new is None:
            plan.append({"id_usulan": rid_, "aksi": "hapus", "diff": {}})
        else:
            diff = {k: {"sebelum": old.get(k), "sesudah": new.get(k)}
                    for k in set(old) | set(new) if old.get(k) != new.get(k)}
            if diff:
                plan.append({"id_usulan": rid_, "aksi": "ubah", "diff": diff})
    return plan


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true", help="Tulis perubahan (default dry-run).")
    parser.add_argument("--diff-dari", metavar="BACKUP_DIR",
                        help="Bandingkan master saat ini dengan backup; tulis diff lengkap, tanpa mutasi.")
    args = parser.parse_args()

    records = load_master()
    if args.diff_dari:
        before = json.loads((Path(args.diff_dari) / "sarmak_master_atomik.json").read_text(encoding="utf-8"))
        plan = compare(before, records)
        OUT_FULL_JSON.write_text(json.dumps({
            "mode": "diff-lengkap", "dari": args.diff_dari,
            "record_sebelum": len(before), "record_sesudah": len(records), "rencana": plan,
        }, ensure_ascii=False, indent=2), encoding="utf-8")
        OUT_FULL_MD.write_text(render_md(plan, records), encoding="utf-8")
        print(f"Diff lengkap: {len(plan)} record berubah terhadap {args.diff_dari}")
        for item in plan:
            print(f"  - {item['id_usulan']} [{item['aksi']}]: {', '.join(item['diff']) or 'baru/hapus'}")
        print("Artefak:", OUT_FULL_MD)
        return 0

    plan, additions = build_plan(records)
    after = apply_plan(list(records), additions)

    OUT_DIFF_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUT_DIFF_JSON.write_text(json.dumps({
        "mode": "apply" if args.apply else "dry-run",
        "record_sebelum": len(records),
        "record_sesudah": len(after),
        "rencana": plan,
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    OUT_DIFF_MD.write_text(render_md(plan, after), encoding="utf-8")

    print(f"Rencana: {len(plan)} record · {len(additions)} tambahan · "
          f"master {len(records)} → {len(after)}")
    for item in plan:
        fields = ", ".join(item["diff"]) or "baru"
        print(f"  - {item['id_usulan']} [{item['aksi']}]: {fields}")

    if not args.apply:
        print("DRY-RUN: tidak ada perubahan ditulis. Gunakan --apply untuk menerapkan.")
        print("Diff:", OUT_DIFF_MD)
        return 0

    timestamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    target = backup(timestamp)
    MASTER_JSON.write_text(json.dumps(after, ensure_ascii=False, indent=2), encoding="utf-8")
    MASTER_JSONL.write_text(
        "\n".join(json.dumps(r, ensure_ascii=False) for r in after) + "\n", encoding="utf-8")
    appended = apply_batch(additions)
    print(f"✅ Backup: {target}")
    print(f"✅ Master ditulis: {len(after)} record")
    print(f"✅ Batch diperbarui (tambahan baru: {appended})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
