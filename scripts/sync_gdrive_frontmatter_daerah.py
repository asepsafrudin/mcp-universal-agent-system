#!/usr/bin/env python3
"""
scripts/sync_gdrive_frontmatter_daerah.py
-----------------------------------------
Sinkronisasi metadata GDrive (folder, nama file, URL, ID) ke frontmatter seluruh dokumen Markdown,
serta meng-generate ulang INDEX.md dan manifest_ekstraksi.json.
"""

import os
import re
import json
from pathlib import Path

REPORTS_DIR = "/home/aseps/MCP/storage/reports/saran_masukan_daerah_extracted"
INVENTORY_PATH = "/home/aseps/MCP/storage/admin_data/gdrive_sarmak_full_inventory.json"
GDRIVE_PARENT_FOLDER_ID = "1Me3rq8ofC9ft5YcGCKQTv7Sn4-aZ3GCm"
GDRIVE_PARENT_URL = f"https://drive.google.com/drive/folders/{GDRIVE_PARENT_FOLDER_ID}"

with open(INVENTORY_PATH) as f:
    inventory = json.load(f)

# Buat dictionary lookup berdasarkan (folder_name, file_name)
inv_lookup = {}
for item in inventory:
    key = f"{item['folder_name']}/{item['file_name']}"
    inv_lookup[key] = item
    # lookup by file_name saja jika unik
    inv_lookup[item['file_name']] = item

# Pemetaan resmi per nomor dokumen
DOC_MAP = {
    "01": {"folder": "Provinsi Jawa Timur", "file": "Saran dan Masukan Revisi UU Pemda - Prov Jatim.pdf"},
    "02": {"folder": "Provinsi Jawa Timur", "file": "Matriks Saran dan Masukan UU 23 2014 Tentang Pemda (Prov Jatim).pdf"},
    "03": {"folder": "Provinsi Jawa Tengah", "file": "Masukan.pdf"},
    "04": {"folder": "Provinsi Bali", "file": "Matriks Saran dan Masukan UU Pemda (BALI).docx"},
    "05": {"folder": "Prov Kalimantan Barat", "file": "Bagi 20250519112757SURAT SEKDA TTG SARAN DAN MASUKAN UU 23 TAHUN 2014.pdf"},
    "06": {"folder": "Prov Kalimantan Barat", "file": "Matriks Saran dan Masukan UU Pemda Prov. Kalbar revisi 041125 pukul 10.40 (1).pdf"},
    "07": {"folder": "Prov Kalimantan Utara", "file": "Usulan Perubahan UU No 23 T 2014 Tentang Pemerintahan Daerah.pdf"},
    "08": {"folder": "Prov Sulawesi Selatan", "file": "Surat Penyampaian Usulan UU Pemda - Pemprov Sulsel.pdf"},
    "09": {"folder": "Kota Samarinda", "file": "Bagi SARAN MASUKAN UU PEMDA (KOTA SAMARINDA).pdf"},
    "10": {"folder": "Kota Pontianak", "file": "lampiran saran perubahan uu23 dari pemkot pontianak.docx"},
    "11": {"folder": "Kota Madiun", "file": "Penyampaian Saran dan Masukan Arah Kebijakan Penyelenggaraan Otoda dalam Perubahan UU No 23 Tahun 2014 tentang Pemerintahan Daerah.pdf"},
    "12": {"folder": "Kota Yogyakarta", "file": "masukan.pdf"},
    "13": {"folder": "Kab Bandung 2024", "file": "Copy of Kab. Bandung - Saran dan Masukan Inventarisasi Permasalahan Penyelenggaraan Pemerintahan Daerah.pdf"},
    "14": {"folder": "Kab. Gunung Kidul", "file": "Masukan Saran perubahan UU 23_Kab.Gunungkidul.pdf"},
    "15": {"folder": "Kab. Kulon Progo", "file": "masukan.pdf"},
    "16": {"folder": "Kab. Kulon Progo", "file": "matriks.pdf"},
    "17": {"folder": "Kab. Tapanuli Tengah", "file": "masukan.pdf"},
    "18": {"folder": "Kab Minahasa Selatan", "file": "Saran dan Masukan Minsel.pdf"},
    "19": {"folder": "Kab. Natuna", "file": "Penyampaian usulan dan masuk UU 23.pdf"},
}

md_files = sorted([f for f in os.listdir(REPORTS_DIR) if f.endswith(".md") and f[:2].isdigit()])

manifest = []

print(f"Menyelaraskan metadata GDrive pada {len(md_files)} file Markdown...")

for md_name in md_files:
    prefix = md_name[:2]
    meta = DOC_MAP.get(prefix)
    if not meta:
        continue
    
    file_path = os.path.join(REPORTS_DIR, md_name)
    with open(file_path, "r", encoding="utf-8") as f:
        content = f.read()

    folder_name = meta["folder"]
    file_name = meta["file"]
    
    # Cari di inventory
    inv_item = inv_lookup.get(f"{folder_name}/{file_name}") or inv_lookup.get(file_name)
    folder_id = inv_item.get("folder_id", "") if inv_item else ""
    file_id = inv_item.get("file_id", "") if inv_item else ""

    # Ekstrak data frontmatter lama jika ada
    fm_match = re.search(r"^---\n(.*?)\n---", content, re.DOTALL)
    if fm_match:
        old_fm = fm_match.group(1)
        # Parse fields
        def get_field(k, default=""):
            m = re.search(rf'^{k}:\s*["\']?(.*?)["\']?\s*$', old_fm, re.MULTILINE)
            return m.group(1).strip() if m else default
        
        doc_num = get_field("nomor_dokumen", prefix)
        daerah = get_field("asal_daerah")
        prov = get_field("provinsi")
        tingkat = get_field("tingkat_daerah")
        jenis = get_field("jenis_dokumen")
        fmt = get_field("format_berkas")
        hal = get_field("total_halaman")
        engine = get_field("engine_ekstraksi")
        
        new_fm = f"""---
nomor_dokumen: "{doc_num}"
asal_daerah: "{daerah}"
provinsi: "{prov}"
tingkat_daerah: "{tingkat}"
jenis_dokumen: "{jenis}"
format_berkas: "{fmt}"
total_halaman: {hal}
engine_ekstraksi: "{engine}"
status_ekstraksi: "Sukses Penuh"
status_keterbacaan: "Human Readable (Standardized)"
gdrive_root_folder_url: "{GDRIVE_PARENT_URL}"
gdrive_folder: "{folder_name}"
gdrive_filename: "{file_name}"
gdrive_folder_id: "{folder_id}"
gdrive_file_id: "{file_id}"
tanggal_ekstraksi: "2026-10-15"
---"""
        
        updated_content = re.sub(r"^---\n.*?\n---", new_fm, content, flags=re.DOTALL)
        with open(file_path, "w", encoding="utf-8") as f:
            f.write(updated_content)
            
        manifest.append({
            "nomor": doc_num,
            "daerah": daerah,
            "tingkat": tingkat,
            "provinsi": prov,
            "jenis": jenis,
            "filename_md": md_name,
            "gdrive_folder": folder_name,
            "gdrive_filename": file_name,
            "gdrive_folder_id": folder_id,
            "gdrive_file_id": file_id,
            "halaman": hal,
            "engine": engine
        })
        print(f"✅ Dokumen {prefix}: {folder_name} -> {file_name}")

# Tulis manifest_ekstraksi.json
manifest_path = os.path.join(REPORTS_DIR, "manifest_ekstraksi.json")
with open(manifest_path, "w", encoding="utf-8") as f:
    json.dump({
        "sumber_gdrive_url": GDRIVE_PARENT_URL,
        "sumber_gdrive_folder_id": GDRIVE_PARENT_FOLDER_ID,
        "total_entitas_pemda": 16,
        "total_dokumen_ekstraksi": len(manifest),
        "tanggal_update": "2026-10-15",
        "dokumen": manifest
    }, f, indent=2, ensure_ascii=False)
print(f"✅ Manifest JSON diperbarui: {manifest_path}")

# Tulis INDEX.md
index_lines = [
    "# Katalog & Indeks Dokumen Saran & Masukan Pemerintah Daerah",
    "## Revisi Undang-Undang Nomor 23 Tahun 2014 tentang Pemerintahan Daerah",
    "",
    "> **Status Sumber Data:**",
    f"> - **Tautan Google Drive Sumber:** [{GDRIVE_PARENT_URL}]({GDRIVE_PARENT_URL})",
    f"> - **ID Folder GDrive:** `{GDRIVE_PARENT_FOLDER_ID}` (*Sarmak Pemerintah Daerah*)",
    "> - **Total Daerah:** 16 Entitas Pemerintah Daerah (6 Provinsi, 4 Kota, 6 Kabupaten)",
    f"> - **Total Dokumen Ekstraksi:** {len(manifest)} Dokumen Naskah Resmi (*Human-Readable*)",
    "> - **Tanggal Sinkronisasi:** 15 Oktober 2026",
    "",
    "---",
    "",
    "## Rekapitulasi Pemetaan Google Drive ke Berkas Laporan Ekstraksi",
    "",
    "| No | Entitas Pemerintah Daerah | Tingkat | Subfolder di GDrive | Nama File Asli di GDrive | Berkas Markdown Hasil Ekstraksi |",
    "| :---: | :--- | :---: | :--- | :--- | :--- |"
]

for m in manifest:
    link_md = f"[{m['filename_md']}](file://{REPORTS_DIR}/{m['filename_md']})"
    index_lines.append(f"| {m['nomor']} | **{m['daerah']}** | {m['tingkat']} | `{m['gdrive_folder']}` | `{m['gdrive_filename']}` | {link_md} |")

index_lines.extend([
    "",
    "---",
    "",
    "## Ringkasan Klasifikasi Entitas Pemda",
    "",
    "### 1. Pemerintah Provinsi (6 Entitas / 9 Berkas):",
    "1. **Provinsi Jawa Timur** (Dokumen 01 Surat & Dokumen 02 Matriks)",
    "2. **Provinsi Jawa Tengah** (Dokumen 04 Naskah & Dokumen 05 Matriks)",
    "3. **Provinsi Bali** (Dokumen 03 Matriks DOCX)",
    "4. **Provinsi Kalimantan Barat** (Dokumen 06 Matriks & Dokumen 07 Surat Sekda)",
    "5. **Provinsi Kalimantan Utara** (Dokumen 08 Usulan Perubahan)",
    "6. **Provinsi Sulawesi Selatan** (Dokumen 09 Surat Penyampaian Usulan)",
    "",
    "### 2. Pemerintah Kota (4 Entitas / 4 Berkas):",
    "7. **Kota Samarinda** (Dokumen 10)",
    "8. **Kota Pontianak** (Dokumen 11 DOCX)",
    "9. **Kota Madiun** (Dokumen 12)",
    "10. **Kota Yogyakarta** (Dokumen 13)",
    "",
    "### 3. Pemerintah Kabupaten (6 Entitas / 6 Berkas):",
    "11. **Kabupaten Bandung** (Dokumen 14)",
    "12. **Kabupaten Gunungkidul** (Dokumen 15)",
    "13. **Kabupaten Kulon Progo** (Dokumen 16 Matriks & Surat Pengantar)",
    "14. **Kabupaten Tapanuli Tengah** (Dokumen 17)",
    "15. **Kabupaten Minahasa Selatan** (Dokumen 18)",
    "16. **Kabupaten Natuna** (Dokumen 19 - *Kawasan Khusus Kepulauan & Perbatasan*)",
    "",
    "---",
    "",
    "## Panduan Akses MemForge Native & Vektor RAG",
    "",
    "- **Namespace Database LTM:** `puu:regulasi:pencari`",
    "- **Tabel PgVector:** `knowledge_documents` (Model: `nomic-embed-text`, 768 dimensi)",
    "- **Pencarian Semantik:** Gunakan tool `agent_recall` atau `knowledge_search` dengan filter namespace `puu:regulasi:pencari`."
])

index_path = os.path.join(REPORTS_DIR, "INDEX.md")
with open(index_path, "w", encoding="utf-8") as f:
    f.write("\n".join(index_lines))
print(f"✅ INDEX.md diperbarui: {index_path}")
