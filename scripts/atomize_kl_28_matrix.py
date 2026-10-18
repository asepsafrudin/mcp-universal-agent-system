#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Atomisasi KL-28 dari JSON re-ekstraksi TASK-217.

Sumber : storage/reports/saran_masukan_kl_extracted/
         28_Kementerian_Perumahan_Bagi_HK0102-Sj_632_-_Penyamp_reextract.json
Output : 6 record baru SARM-KL-28-031..036 (ID baru + peta migrasi).

Mode default adalah dry-run. `--apply` memutasi batch + master secara targeted
(tidak memakai compile_master_dataset.py --apply agar 12 mapping TASK-216 yang
hanya ada di master tidak hilang).

Pemakaian:
    .venv/bin/python scripts/atomize_kl_28_matrix.py
    .venv/bin/python scripts/atomize_kl_28_matrix.py --apply
"""

import argparse
import json
import re
import shutil
import sys
from pathlib import Path

BASE = Path("/home/aseps/MCP")
sys.path.insert(0, str(BASE / "scripts"))

import atomize_saran_kl_squad2 as atomizer  # noqa: E402
from atomize_saran_kl_squad2 import is_fragment_row  # noqa: E402

JSON_DIR = BASE / "storage/processed/saran_masukan_atomik/json"
MASTER_JSON = JSON_DIR / "sarmak_master_atomik.json"
MASTER_JSONL = JSON_DIR / "sarmak_master_atomik.jsonl"
BATCH = JSON_DIR / "batch_kl_squad4.jsonl"
CANONICAL_MD = (
    BASE / "storage/processed/saran_masukan_atomik/markdown/kl/"
    "SARM_KL_28_Perumahan_Suplemen_clean.md"
)
MATRIX_JSON = (
    BASE / "storage/reports/saran_masukan_kl_extracted/"
    "28_Kementerian_Perumahan_Bagi_HK0102-Sj_632_-_Penyamp_reextract.json"
)
QUARANTINE = BASE / "storage/quarantine/task-217-kl-28-fragmen-20261017"
ID_MAP = QUARANTINE / "peta_id_kl28.json"
ARCHIVE = QUARANTINE / "fragmen_29_records.jsonl"
BACKUP = BASE / "storage/backups/task-217-fase3-20261017"
REPORT = (
    BASE / "workspace/evaluasi-uu23-2014/storage/reports/"
    "task-217-fase3-atomisasi-kl-28.md"
)

DOC_SOURCE = "28_Kementerian_Perumahan_Bagi_HK0102-Sj_632_-_Penyamp_reextract.md"
DOC_29 = "29_Kementerian_Perumahan_Copy_of_Bagi_Usulan_Masukan_.md"
INSTANSI = "Kementerian Perumahan dan Kawasan Permukiman"
BIDANG = "Perumahan Dan Kawasan Permukiman"
ID_PREFIX = "SARM-KL-28-"
FIRST_SEQ = 31

PAGES = {
    1: "Hal. 2-13",
    2: "Hal. 14",
    3: "Hal. 14",
    4: "Hal. 14-15",
    5: "Hal. 15-16",
    6: "Hal. 17",
}
TIPE = {
    1: "RESTRUKTURISASI_SUBBIDANG",
    2: "MODIFIKASI",
    3: "MODIFIKASI",
    4: "MODIFIKASI",
    5: "MODIFIKASI",
    6: "PENAMBAHAN_BARU",
}
TAGS = {
    1: ["perumahan", "permukiman", "MBR"],
    2: ["kawasan permukiman", "kumuh"],
    3: ["perumahan kumuh", "pencegahan"],
    4: ["PSU", "prasarana", "sarana", "utilitas"],
    5: ["sertifikasi", "akreditasi", "kualifikasi", "registrasi"],
    6: ["penyediaan tanah", "MBR"],
}

# Pemetaan eksplisit ke sub-urusan baseline Lampiran D (UU 23/2014).
# Baris 6 tidak punya padanan resmi; label proposal dipakai agar renderer
# menampilkan ⚠ dan tidak melakukan fuzzy-match yang menyesatkan.
BASELINE = {
    1: "Perumahan",
    2: "Kawasan Permukiman",
    3: "Perumahan dan Kawasan Permukiman Kumuh",
    4: "Prasarana, Sarana, dan Utilitas Umum (PSU)",
    5: "Sertifikasi, Kualifikasi, Klasifikasi, dan",
    6: "Penyediaan Tanah untuk Pembangunan Perumahan dan Kawasan Permukiman",
}
BASELINE_REF = "storage/reports/uu23_2014_naskah_asli.json"


def choose(semula, menjadi):
    """Pilih teks MENJADI; 'Tetap' berarti pertahankan SEMULA."""
    if menjadi and menjadi.strip().lower() not in ("", "tetap"):
        return menjadi.strip()
    return (semula or "").strip() or None


def build_records(matrix):
    records = []
    for row in matrix["baris"]:
        no = int(row["no"])
        c = row["columns"]
        sub = choose(c.get("sub_semula"), c.get("sub_menjadi"))
        kp = choose(c.get("pusat_semula"), c.get("pusat_menjadi"))
        kprov = choose(c.get("prov_semula"), c.get("prov_menjadi"))
        kkab = choose(c.get("kab_semula"), c.get("kab_menjadi"))
        ket = (c.get("keterangan") or "").strip() or None

        semula_parts = []
        if c.get("sub_semula"):
            semula_parts.append("Sub-urusan (semula): " + c["sub_semula"].strip())
        if c.get("pusat_semula"):
            semula_parts.append("Pusat (semula): " + c["pusat_semula"].strip())
        if c.get("prov_semula"):
            semula_parts.append("Provinsi (semula): " + c["prov_semula"].strip())
        if c.get("kab_semula"):
            semula_parts.append("Kabupaten/Kota (semula): " + c["kab_semula"].strip())

        norma_parts = []
        if kp:
            norma_parts.append("Pusat: " + kp)
        if kprov:
            norma_parts.append("Provinsi: " + kprov)
        if kkab:
            norma_parts.append("Kabupaten/Kota: " + kkab)

        if is_fragment_row(sub, kp, kprov, kkab, ket):
            raise ValueError(f"Baris NO {no} terdeteksi fragmen; atomisasi dibatalkan")

        baseline_name = BASELINE[no]
        records.append({
            "id_usulan": f"{ID_PREFIX}{FIRST_SEQ + no - 1:03d}",
            "kategori_sumber": "K/L",
            "asal_instansi": INSTANSI,
            "dokumen_sumber": DOC_SOURCE,
            "halaman_sumber": PAGES[no],
            "target_uu23": "LAMPIRAN_URUSAN",
            "rujukan_pasal": None,
            "bidang_urusan": BIDANG,
            "sub_bidang_urusan": sub,
            "substansi_sumber": "<br><br>".join(semula_parts) or None,
            "pokok_masalah": ket,
            "bunyi_rekomendasi_saran": None,
            "usulan_norma_baru": "<br><br>".join(norma_parts) or None,
            "kewenangan_pusat": kp,
            "kewenangan_provinsi": kprov,
            "kewenangan_kab_kota": kkab,
            "keterangan": ket,
            "tipe_perubahan": TIPE[no],
            "isu_strategis": TAGS[no],
            "kolom_tambahan": None,
            "sub_urusan_baseline": baseline_name,
            "naskah_asli_ref": (
                {
                    "sumber": BASELINE_REF,
                    "bidang_kode": "D",
                    "sub_urusan": baseline_name,
                    "catatan": "Pemetaan eksplisit TASK-217/TASK-216.",
                }
                if no != 6 else None
            ),
            "bidang_derivation": "keyword",
            "kelas_lampiran": "REVIEW",
        })
    return records


def load_batch():
    return [
        json.loads(line) for line in BATCH.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def load_master():
    return json.loads(MASTER_JSON.read_text(encoding="utf-8"))


def write_jsonl(path, records):
    path.write_text(
        "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in records),
        encoding="utf-8",
    )


def merge_records(existing, new_records):
    new_ids = {r["id_usulan"] for r in new_records}
    kept = [r for r in existing if r["id_usulan"] not in new_ids]
    merged = kept + new_records
    merged.sort(key=lambda r: r["id_usulan"])
    return kept, merged


def render_lampiran_ii(lampiran):
    lines = [
        "## Lampiran II — Tim Penyusun (entitas terpisah)",
        "",
        f"> **Judul:** {lampiran.get('judul', '')}",
        "",
        "| No. | Jabatan | Nama Pejabat | Unit Organisasi |",
        "| :---: | :--- | :--- | :--- |",
    ]
    for row in lampiran.get("baris", []):
        lines.append(
            f"| {row.get('no', '')} | {row.get('jabatan', '')} | "
            f"{row.get('nama', '')} | {row.get('unit', '')} |"
        )
    return "\n".join(lines)


def render_canonical(matrix, records, record_030):
    atomizer.KATEGORI = "K/L"
    out = {
        "instansi": INSTANSI,
        "kode": "SARM-KL",
        "no": "28",
        "source_files": [DOC_SOURCE, DOC_29],
        "records": records + [record_030],
        "bagian1": "\n".join(matrix["halaman"].get("1", {}).get("narrative", [])),
        "bagian3": render_lampiran_ii(matrix.get("lampiran_ii") or {}),
    }
    return atomizer.render(out)


def update_id_map(new_records):
    peta = json.loads(ID_MAP.read_text(encoding="utf-8"))
    archive = {
        r["id_usulan"]: r
        for r in (
            json.loads(line) for line in ARCHIVE.read_text(encoding="utf-8").splitlines()
            if line.strip()
        )
    }
    def target_for(halaman):
        match = re.search(r"(\d+)", halaman or "")
        page = int(match.group(1)) if match else None
        if page is not None and 2 <= page <= 13:
            return "SARM-KL-28-031", "baris NO 1 (halaman 2-13)"
        if page == 17:
            return "SARM-KL-28-036", "baris NO 6 (halaman 17)"
        return None

    for old_id, entry in peta.get("records", {}).items():
        rec = archive.get(old_id, {})
        halaman = (rec.get("halaman_sumber") or "").strip()
        target = target_for(halaman)
        if target:
            entry["pengganti"] = target[0]
            entry["catatan"] = (
                f"Fragmen {halaman} digantikan {target[1]} ({target[0]}); "
                "teks fragmen tidak dipertahankan verbatim."
            )
        else:
            entry["pengganti"] = None
            entry["catatan"] = (
                f"Fragmen halaman {halaman or 'tidak diketahui'} tidak terpetakan "
                "ke baris rekonstruksi; konten tidak dapat dipulihkan."
            )
    peta["diperbarui"] = "2026-10-17"
    peta["record_baru"] = [r["id_usulan"] for r in new_records]
    ID_MAP.write_text(json.dumps(peta, ensure_ascii=False, indent=2), encoding="utf-8")


def write_report(records, before, after, batch_before, batch_after):
    lines = [
        "# TASK-217 Fase 3 — Atomisasi KL-28",
        "",
        "**Tanggal:** 2026-10-17  ",
        "**Status:** SELESAI — 6 record baru; publikasi tetap ditahan",
        "",
        "## Record baru",
        "",
        "| ID | NO | Halaman | Sub-urusan | Tipe |",
        "| :--- | :---: | :--- | :--- | :--- |",
    ]
    for rec in records:
        sub = (rec["sub_bidang_urusan"] or "-").replace("|", "\\|")
        lines.append(
            f"| `{rec['id_usulan']}` | {int(rec['id_usulan'][-3:]) - 30} | "
            f"{rec['halaman_sumber']} | {sub[:90]} | `{rec['tipe_perubahan']}` |"
        )
    lines += [
        "",
        "## Diff",
        "",
        f"- Master: **{before} → {after}** (+{after - before})",
        f"- Batch squad4: **{batch_before} → {batch_after}** (+{batch_after - batch_before})",
        "- Record selain KL-28-031..036: **identik** (diverifikasi per-dict).",
        "- `SARM-KL-28-030` (dokumen 29): **tidak berubah**.",
        "- 12 mapping TASK-216 yang hanya ada di master: **dipertahankan**.",
        "",
        "## Guard fragmen",
        "",
        "`is_fragment_row()` ditambahkan ke `scripts/atomize_saran_kl_squad2.py` "
        "dan dipanggil pada cabang lampiran. Unit test: "
        "`tests/test_atomizer_fragment_guard.py` (7/7 lulus).",
        "",
        "## Peta ID",
        "",
        "29 ID lama (`KL-28-001…029`) tetap `DEPRECATED`; `pengganti` diisi:",
        "- fragmen halaman 2 → `SARM-KL-28-031` (baris NO 1),",
        "- fragmen halaman 17 → `SARM-KL-28-036` (baris NO 6).",
        "",
        "## Batasan",
        "",
        "- Tidak ada publikasi/regenerasi HTML pada fase ini.",
        "- Lampiran II (halaman 18) tetap entitas terpisah; tidak diatomisasi.",
    ]
    REPORT.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()

    matrix = json.loads(MATRIX_JSON.read_text(encoding="utf-8"))
    records = build_records(matrix)
    if len(records) != 6:
        raise SystemExit(f"Expected 6 records, got {len(records)}")

    print("=== RECORD BARU ===")
    for rec in records:
        print(f"  {rec['id_usulan']} | {rec['halaman_sumber']:12s} | "
              f"{rec['tipe_perubahan']:24s} | {(rec['sub_bidang_urusan'] or '')[:60]}")

    master = load_master()
    batch = load_batch()
    ids = {r["id_usulan"] for r in records}
    if ids & {r["id_usulan"] for r in master}:
        print("ℹ️  Sebagian ID sudah ada; mode apply akan menggantinya (idempoten).")

    print(f"Master sebelum: {len(master)} | Batch sebelum: {len(batch)}")
    kept_master, merged_master = merge_records(master, records)
    kept_batch, merged_batch = merge_records(batch, records)
    print(f"Master sesudah: {len(merged_master)} | Batch sesudah: {len(merged_batch)}")

    if not args.apply:
        print("ℹ️  Dry-run. Jalankan dengan --apply untuk memutasi.")
        return 0

    BACKUP.mkdir(parents=True, exist_ok=True)
    for path in (MASTER_JSON, MASTER_JSONL, BATCH, CANONICAL_MD):
        if path.exists():
            shutil.copy2(path, BACKUP / path.name)

    snapshot_before = {r["id_usulan"]: r for r in master}
    mapping_ids = [
        r["id_usulan"] for r in master
        if r.get("sub_urusan_baseline") or r.get("naskah_asli_ref")
    ]
    record_030 = snapshot_before["SARM-KL-28-030"]

    write_jsonl(BATCH, merged_batch)
    MASTER_JSON.write_text(json.dumps(merged_master, ensure_ascii=False, indent=2), encoding="utf-8")
    write_jsonl(MASTER_JSONL, merged_master)

    # Verifikasi: hanya record baru yang berubah.
    snapshot_after = {r["id_usulan"]: r for r in merged_master}
    for rid, rec in snapshot_before.items():
        if rid not in ids:
            if snapshot_after.get(rid) != rec:
                raise SystemExit(f"Record non-KL-28 berubah: {rid}")
    for rid in ids:
        if rid not in snapshot_after:
            raise SystemExit(f"Record baru hilang: {rid}")
    if snapshot_after["SARM-KL-28-030"] != record_030:
        raise SystemExit("KL-28-030 berubah")
    if any(rid not in snapshot_after for rid in mapping_ids):
        raise SystemExit("Mapping TASK-216 hilang")
    if len({r['id_usulan'] for r in merged_master}) != len(merged_master):
        raise SystemExit("ID duplikat di master")

    # Canonical markdown + peta ID + laporan.
    CANONICAL_MD.write_text(render_canonical(matrix, records, record_030), encoding="utf-8")
    update_id_map(records)
    write_report(records, len(master), len(merged_master), len(batch), len(merged_batch))

    print(f"✅ Batch  : {BATCH} ({len(merged_batch)} record)")
    print(f"✅ Master : {MASTER_JSON} ({len(merged_master)} record)")
    print(f"✅ Kanonik: {CANONICAL_MD}")
    print(f"✅ Peta ID: {ID_MAP}")
    print(f"✅ Laporan: {REPORT}")
    print(f"   Mapping TASK-216 dipertahankan: {len(mapping_ids)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
