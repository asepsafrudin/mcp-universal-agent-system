#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Kompilasi Master Dataset Saran & Masukan UU 23/2014
Menyatukan seluruh batch olahan atomik K/L dan Daerah menjadi Master JSON/JSONL dan Master Index.

Mode operasi:
- Default (TANPA `--apply`): **INDEX-only, non-mutasi.** Membaca master kanonik yang sudah ada,
  menjalankan linter kanonik secara read-only, lalu menulis ulang `INDEX.md` agar metrik dan
  klaim gerbangnya jujur. Dataset master TIDAK disentuh.
- `--apply`: jalur MUTASI penuh (merge 9 batch → tulis master → enrichment → reklasifikasi →
  merge stage TASK-226). Wajib dipilih eksplisit; mengikuti kebijakan gerbang proyek
  (dry-run default + `--apply` + persetujuan pemilik). Merge stage TASK-226 berjalan otomatis
  dan idempoten; nonaktifkan dengan `--no-merge-catatan`. Variabel `SARM_SKIP_ENRICH=1` tetap
  dihormati untuk mematikan tail enrichment/reklasifikasi pada mode ini.
"""

import argparse
import datetime
import json
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path

BASE = Path("/home/aseps/MCP")
JSON_DIR = BASE / "storage/processed/saran_masukan_atomik/json"
MD_KL = BASE / "storage/processed/saran_masukan_atomik/markdown/kl"
MD_DAERAH = BASE / "storage/processed/saran_masukan_atomik/markdown/daerah"
INDEX_MD = BASE / "storage/processed/saran_masukan_atomik/INDEX.md"
LINT_SCRIPT = BASE / "scripts/lint_sarmak_atomik.py"

BATCH_FILES = [
    "batch_daerah_squad1.jsonl",
    "batch_daerah_squad5.jsonl",
    "batch_kl_squad2.jsonl",
    "batch_kl_squad3.jsonl",
    "batch_kl_squad4.jsonl",
    "batch_kl_infrastruktur_digital.jsonl",
    "batch_kl_pu_perumahan.jsonl",
    "batch_kl_pertahanan.jsonl",
    "pilot_sarmak_atomik.jsonl"
]


def _read_jsonl(path):
    records = []
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                records.append(json.loads(line))
    return records


def _lint_verdict(jsonl_path):
    """Jalankan linter kanonik (read-only, gerbang SKEMA) → (label_gerbang, rekap).

    `label_gerbang` berisi verdict yang bisa dicetak; `rekap` ringkasan pelanggaran per field
    atau string kosong bila lolos. Verdict berasal dari exit code linter, bukan asumsi.
    Guard kelengkapan entitas dimatikan agar kolom ini murni menilai kepatuhan skema.
    """
    if not jsonl_path.exists():
        return "— berkas tidak ada", ""
    proc = subprocess.run([sys.executable, str(LINT_SCRIPT), str(jsonl_path), "--no-entity-guard"],
                          capture_output=True, text=True)
    if proc.returncode == 0:
        return "✅ LOLOS", ""
    match = re.search(r"Ditemukan (\d+) kesalahan", proc.stdout)
    count = match.group(1) if match else "?"
    rekap_match = re.search(r"Rekap pelanggaran per field: (.+)", proc.stdout)
    return f"❌ {count} pelanggaran", (rekap_match.group(1).strip() if rekap_match else "")


def main():
    ap = argparse.ArgumentParser(
        description="Kompilasi master dataset SARM UU 23/2014 + generate INDEX.md.")
    ap.add_argument("--apply", action="store_true",
                    help="Jalur MUTASI: merge batch, tulis master, enrichment, reklasifikasi. "
                         "Tanpa flag ini skrip hanya me-regenerate INDEX.md (non-mutasi).")
    ap.add_argument("--merge-catatan", dest="merge_catatan", action="store_true", default=True,
                    help="Jalankan merge stage deterministik matriks–catatan TASK-226 setelah "
                         "enrichment (default aktif; idempoten, hanya pilot G).")
    ap.add_argument("--no-merge-catatan", dest="merge_catatan", action="store_false",
                    help="Nonaktifkan merge stage TASK-226 pada jalur --apply.")
    args = ap.parse_args()

    master_jsonl = JSON_DIR / "sarmak_master_atomik.jsonl"
    master_json = JSON_DIR / "sarmak_master_atomik.json"

    batch_stats = {}
    for fname in BATCH_FILES:
        p = JSON_DIR / fname
        if p.exists():
            batch_stats[fname] = len(_read_jsonl(p))

    if args.apply:
        all_records = {}
        for fname in BATCH_FILES:
            p = JSON_DIR / fname
            if not p.exists():
                continue
            for rec in _read_jsonl(p):
                all_records[rec["id_usulan"]] = rec

        sorted_records = sorted(all_records.values(), key=lambda x: x["id_usulan"])

        with open(master_jsonl, "w", encoding="utf-8") as f:
            for r in sorted_records:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")

        with open(master_json, "w", encoding="utf-8") as f:
            json.dump(sorted_records, f, ensure_ascii=False, indent=2)

        print(f"✅ Master JSONL ditulis: {master_jsonl} ({len(sorted_records)} records)")
        print(f"✅ Master JSON ditulis: {master_json}")
    else:
        if not master_jsonl.exists():
            print(f"❌ Master belum ada ({master_jsonl}). Bangun dulu dengan `--apply`.")
            return 1
        sorted_records = _read_jsonl(master_jsonl)
        print(f"→ Mode INDEX-only (tanpa mutasi): membaca master kanonik ({len(sorted_records)} records).")

    # Statistik deskriptif — dihitung dari data, bukan literal.
    # TASK-226/228: metrik usulan hanya menghitung record AKTIF; DIGABUNG/FRAGMEN terpisah.
    active_records = [r for r in sorted_records
                      if (r.get("status_record") or "AKTIF").upper() not in ("DIGABUNG", "FRAGMEN")]
    n_digabung = sum(1 for r in sorted_records
                     if (r.get("status_record") or "").upper() == "DIGABUNG")
    n_fragmen = sum(1 for r in sorted_records
                    if (r.get("status_record") or "").upper() == "FRAGMEN")
    kat_counts = Counter(r["kategori_sumber"] for r in active_records)
    target_counts = Counter(r["target_uu23"] for r in active_records)
    tipe_counts = Counter(r["tipe_perubahan"] for r in active_records)

    doc_kat = {}
    for r in active_records:
        doc_kat.setdefault(r.get("dokumen_sumber"), r.get("kategori_sumber"))
    n_docs_kl = sum(1 for k, v in doc_kat.items() if v == "K/L")
    n_docs_daerah = sum(1 for k, v in doc_kat.items() if v == "DAERAH")

    kl_md_files = sorted(MD_KL.glob("*.md"))
    daerah_md_files = sorted(MD_DAERAH.glob("*.md"))

    # Gerbang lint kanonik — dijalankan sungguhan (read-only), bukan diklaim.
    batch_verdicts = {fn: _lint_verdict(JSON_DIR / fn) for fn in batch_stats}
    n_lolos = sum(1 for label, _ in batch_verdicts.values() if label.startswith("✅"))
    master_label, master_rekap = _lint_verdict(master_jsonl)

    status_line = (f"{n_lolos}/{len(batch_stats)} batch lolos gerbang lint kanonik · "
                   f"master: {master_label}")
    if master_rekap:
        status_line += f" ({master_rekap})"

    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    lines = [
        "# MASTER INDEX: DATA OLAHAN ATOMIK SARAN & MASUKAN REVISI UU 23/2014",
        "",
        f"> **Status Gerbang**: {status_line}",
        f"> **Tanggal Kompilasi**: `{now}`",
        f"> **Total Record Kanonik**: **{len(sorted_records)}** ({n_digabung} DIGABUNG, {n_fragmen} FRAGMEN)",
        f"> **Total Butir Usulan Aktif**: **{len(active_records)} butir atomik**",
        "> **Standar Arsitektur**: 3-Bagian Verbatim (Formalitas, Butir Atomik, Naskah Bebas/Kajian Yuridis)",
        "> **Integritas Skema**: diverifikasi dengan menjalankan `scripts/lint_sarmak_atomik.py` "
        "atas `config/schemas/sarmak_atomik.schema.json` (lihat Status Gerbang di atas).",
        "",
        "---",
        "",
        "## 1. RINGKASAN METRIK MASTER DATASET",
        "",
        "| Parameter | Metrik | Keterangan |",
        "| :--- | :---: | :--- |",
        f"| **Total Record Kanonik** | **{len(sorted_records)}** | Termasuk {n_digabung} DIGABUNG + {n_fragmen} FRAGMEN (provenance, bukan usulan) |",
        f"| **Total Butir Usulan Aktif** | **{len(active_records)}** | Hanya record AKTIF (DIGABUNG/FRAGMEN dikecualikan) |",
        f"| **Record DIGABUNG** | **{n_digabung}** | Catatan naratif yang dipindahkan ke pokok_masalah matriks |",
        f"| **Record FRAGMEN** | **{n_fragmen}** | Potongan sel/notes-block yang bukan usulan mandiri |",
        f"| **Klaster K/L (Pusat)** | **{kat_counts.get('K/L', 0)} butir** | Dari {n_docs_kl} dokumen K/L terpetakan ({len(kl_md_files)} berkas Markdown bersih) |",
        f"| **Klaster Daerah (Pemda)** | **{kat_counts.get('DAERAH', 0)} butir** | Dari {n_docs_daerah} dokumen Pemda terpetakan ({len(daerah_md_files)} berkas Markdown bersih) |",
        f"| **Target Batang Tubuh** | **{target_counts.get('BATANG_TUBUH', 0)} butir** | Siap-petakan ke Pasal UU 23/2014 |",
        f"| **Target Lampiran Urusan** | **{target_counts.get('LAMPIRAN_URUSAN', 0)} butir** | Siap-petakan ke Matriks Pembagian Urusan Konkuren |",
        f"| **Target Kajian Naratif** | **{target_counts.get('KAJIAN_NARATIF', 0)} butir** | Bukan usulan normatif; materi kajian/argumentasi |",
        f"| **Total Deliverable Markdown** | **{len(kl_md_files) + len(daerah_md_files)} file** | {len(kl_md_files)} K/L + {len(daerah_md_files)} Daerah di `markdown/` |",
        "",
        "### Sebaran Tipe Perubahan Norma:",
        "",
        "| Tipe Perubahan (Enum Resmi) | Jumlah Butir | Persentase |",
        "| :--- | :---: | :---: |",
    ]

    for t, cnt in tipe_counts.most_common():
        pct = (cnt / len(active_records)) * 100
        lines.append(f"| `{t}` | {cnt} | {pct:.1f}% |")

    lines.extend([
        "",
        "---",
        "",
        "## 2. INVENTARIS BATCH SUMBER DATA (JSONL)",
        "",
        "| File Batch | Jumlah Record | Status Gate Skema |",
        "| :--- | :---: | :---: |",
    ])

    for fn, c in batch_stats.items():
        label, rekap = batch_verdicts[fn]
        detail = f" — {rekap}" if rekap else ""
        lines.append(f"| [`{fn}`](file:///home/aseps/MCP/storage/processed/saran_masukan_atomik/json/{fn}) | {c} | {label}{detail} |")

    lines.extend([
        f"| **MASTER DATASET JSONL** | **{len(sorted_records)}** | [`sarmak_master_atomik.jsonl`](file:///home/aseps/MCP/storage/processed/saran_masukan_atomik/json/sarmak_master_atomik.jsonl) |",
        f"| **MASTER DATASET JSON** | **{len(sorted_records)}** | [`sarmak_master_atomik.json`](file:///home/aseps/MCP/storage/processed/saran_masukan_atomik/json/sarmak_master_atomik.json) |",
        "",
        "---",
        "",
        "## 3. DAFTAR ARTEFAK MARKDOWN BERSIH (HUMAN AUDIT)",
        "",
        f"### A. Klaster Kementerian & Lembaga ({len(kl_md_files)} File)",
        "",
        "| No | Kode / Nama Berkas | Ukuran |",
        "| :---: | :--- | :---: |",
    ])

    for i, f in enumerate(kl_md_files, 1):
        sz_kb = f.stat().st_size / 1024
        lines.append(f"| {i} | [{f.name}](file://{f.resolve()}) | {sz_kb:.1f} KB |")

    lines.extend([
        "",
        f"### B. Klaster Pemerintah Daerah ({len(daerah_md_files)} File)",
        "",
        "| No | Kode / Nama Berkas | Ukuran |",
        "| :---: | :--- | :---: |",
    ])

    for i, f in enumerate(daerah_md_files, 1):
        sz_kb = f.stat().st_size / 1024
        lines.append(f"| {i} | [{f.name}](file://{f.resolve()}) | {sz_kb:.1f} KB |")

    lines.extend([
        "",
        "---",
        "",
        "## 4. PEDOMAN PENGGUNAAN HILIR (DIM & VECTOR RAG)",
        "",
        "1. **Pencarian Semantik & RAG**: Data olahan siap diumpankan ke model embedding (`nomic-embed-text` / `all-minilm`) untuk temu-balik cerdas pada penyusunan DIM Revisi UU 23/2014.",
        "2. **Harmonisasi Regulasi**: Field `tipe_perubahan`, `pokok_masalah`, dan `usulan_norma_baru` memungkinkan penyusunan matriks persandingan DIM secara otomatis.",
        "3. **Zero Loss Verification**: Setiap butir usulan tertaut ke dokumen sumber aslinya melalui `dokumen_sumber` dan `halaman_sumber`.",
        "",
        "---",
        "*Dokumen ini di-generate otomatis oleh `scripts/compile_master_dataset.py`.*",
        ""
    ])

    INDEX_MD.write_text("\n".join(lines), encoding="utf-8")
    print(f"✅ Master Index ditulis: {INDEX_MD}")

    if not args.apply:
        print("ℹ️  Dataset master tidak disentuh (mode INDEX-only).")
        return 0

    # Pasca-kompilasi MUTASI: turunkan kembali bidang_urusan yang hilang (idempoten).
    import os
    if os.environ.get("SARM_SKIP_ENRICH") != "1":
        enrich = Path(__file__).resolve().parent / "enrich_sarmak_bidang.py"
        if enrich.exists():
            print("→ Menjalankan enrichment bidang_urusan…")
            subprocess.run([sys.executable, str(enrich)], check=False)
        reklas = Path(__file__).resolve().parent / "audit_reklasifikasi_lampiran.py"
        if reklas.exists():
            print("→ Menjalankan reklasifikasi lampiran…")
            subprocess.run([sys.executable, str(reklas), "--apply"], check=False)
        arah = Path(__file__).resolve().parent / "enrich_arah_pindah.py"
        if arah.exists():
            print("→ Menjalankan enrichment arah pindah…")
            subprocess.run([sys.executable, str(arah), "--apply"], check=False)

    if args.merge_catatan:
        import importlib.util
        merge_path = Path(__file__).resolve().parent / "merge_matriks_catatan.py"
        spec = importlib.util.spec_from_file_location("merge_matriks_catatan", merge_path)
        merge = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(merge)
        records = merge.read_json(merge.MASTER_JSON)
        pilot_ids = {s["note"] for s in merge.PILOT_PAIRS} | {s["matrix"] for s in merge.PILOT_PAIRS}
        present = {r.get("id_usulan") for r in records}
        if not pilot_ids <= present:
            print("→ Merge stage TASK-226 dilewati: record pilot G tidak lengkap pada master.")
        else:
            plan = merge.plan_merge(records)
            if plan["conflicts"]:
                print("❌ Merge stage TASK-226 dibatalkan: konflik pasangan.")
                for conflict in plan["conflicts"]:
                    print(f"  - {conflict['pair_id']}: {'; '.join(conflict['problems'])}")
                return 1
            if plan["changes"]:
                merge.apply_plan(records, plan)
                merge.write_master(records)
                print(f"→ Merge stage TASK-226: {len(plan['changes'])} record diperbarui "
                      f"({len({c['id_usulan'] for c in plan['changes']})} unik).")
            else:
                print("→ Merge stage TASK-226: sudah diterapkan (NOOP).")

    # INDEX di atas dibuat dari master pra-pascaproses; regenerasi dari master final
    # agar metrik (termasuk distribusi tipe) tidak menyesatkan.
    print("→ Regenerasi INDEX dari master final…")
    subprocess.run([sys.executable, str(Path(__file__).resolve())], check=False)
    return 0


if __name__ == "__main__":
    sys.exit(main())
