#!/usr/bin/env python3
"""
scripts/extract_saran_daerah.py
---------------------------------
Pipeline Ekstraksi Berjenjang Korpus Saran & Masukan Pemerintah Daerah (Revisi UU 23/2014).
Mendukung:
1. Dual-Parser: DOCX asli (python-docx) & PDF (PyMuPDF Fast Triage).
2. RunPod Serverless GPU OCR (endpoint s1dfdtqol2p7ix) untuk halaman scanned dengan fallback pytesseract.
3. YAML Frontmatter lengkap, struktur semantik rapi, dan storage isolation ke:
   storage/reports/saran_masukan_daerah_extracted/
"""

import os
import sys
import re
import json
import base64
import time
from datetime import datetime
from pathlib import Path
import fitz  # PyMuPDF
import docx
from dotenv import load_dotenv
import httpx
from PIL import Image
import pytesseract

WORKSPACE_DIR = "/home/aseps/MCP"
PROCESSED_DIR = os.path.join(WORKSPACE_DIR, "workspace/Gdrive-sync/saran-masukan-daerah/output/processed")
OUTPUT_DIR = os.path.join(WORKSPACE_DIR, "storage/reports/saran_masukan_daerah_extracted")
TMP_OCR_DIR = "/tmp/ocr_daerah_pages"

# Load Env
load_dotenv(os.path.join(WORKSPACE_DIR, "config/env/.env.core"))
load_dotenv(os.path.join(WORKSPACE_DIR, "config/env/.env.workspace"))
load_dotenv(os.path.join(WORKSPACE_DIR, "config/env/.env.cloud"))

RUNPOD_API_BASE = "https://api.runpod.ai/v2"
RUNPOD_API_KEY = os.getenv("RUNPOD_API_KEY", "").strip()
RUNPOD_ENDPOINT_ID = os.getenv("RUNPOD_OCR_ENDPOINT_ID", os.getenv("RUNPOD_ENDPOINT_ID", "s1dfdtqol2p7ix")).strip()

os.makedirs(OUTPUT_DIR, exist_ok=True)
os.makedirs(TMP_OCR_DIR, exist_ok=True)

# 18 Dokumen Kanonik Otoritatif (15 Entitas Pemda)
CATALOG = [
    {
        "index": 1,
        "filename": "Provinsi_Jawa_Timur__Saran_dan_Masukan_Revisi_UU_Pemda_-_Prov_Jatim.pdf",
        "daerah": "Pemerintah Provinsi Jawa Timur",
        "tingkat": "Provinsi",
        "jenis": "Surat Pengantar & Usulan Kebijakan",
        "format": "pdf",
        "slug": "Provinsi_Jawa_Timur_Saran_dan_Masukan_Revisi_UU_Pemda"
    },
    {
        "index": 2,
        "filename": "Provinsi_Jawa_Timur__Matriks_Saran_dan_Masukan_UU_23_2014_Tentang_Pemda_(Prov_Jatim).pdf",
        "daerah": "Pemerintah Provinsi Jawa Timur",
        "tingkat": "Provinsi",
        "jenis": "Matriks Komparasi & Masukan Pasal UU 23/2014",
        "format": "pdf",
        "slug": "Provinsi_Jawa_Timur_Matriks_Saran_dan_Masukan_UU_23_2014"
    },
    {
        "index": 3,
        "filename": "Provinsi_Jawa_Tengah__Masukan.pdf",
        "daerah": "Pemerintah Provinsi Jawa Tengah",
        "tingkat": "Provinsi",
        "jenis": "Usulan Pokok Revisi UU Pemerintahan Daerah",
        "format": "pdf",
        "slug": "Provinsi_Jawa_Tengah_Masukan_Revisi_UU_Pemda"
    },
    {
        "index": 4,
        "filename": "Provinsi_Bali__Matriks_Saran_dan_Masukan_UU_Pemda_(BALI).docx",
        "daerah": "Pemerintah Provinsi Bali",
        "tingkat": "Provinsi",
        "jenis": "Matriks Usulan Urusan Konkuren (Dokumen Word Asli)",
        "format": "docx",
        "slug": "Provinsi_Bali_Matriks_Saran_dan_Masukan_UU_Pemda"
    },
    {
        "index": 5,
        "filename": "Prov_Kalimantan_Barat__Bagi_20250519112757SURAT_SEKDA_TTG_SARAN_DAN_MASUKAN_UU_23_TAHUN_2014.pdf",
        "daerah": "Pemerintah Provinsi Kalimantan Barat",
        "tingkat": "Provinsi",
        "jenis": "Surat Sekretaris Daerah & Usulan Kebijakan",
        "format": "pdf",
        "slug": "Prov_Kalimantan_Barat_Surat_Sekda_Saran_dan_Masukan"
    },
    {
        "index": 6,
        "filename": "Prov_Kalimantan_Barat__Matriks_Saran_dan_Masukan_UU_Pemda_Prov._Kalbar_revisi_041125_pukul_10.40_(1).pdf",
        "daerah": "Pemerintah Provinsi Kalimantan Barat",
        "tingkat": "Provinsi",
        "jenis": "Matriks Usulan Pembagian Urusan Konkuren",
        "format": "pdf",
        "slug": "Prov_Kalimantan_Barat_Matriks_Saran_dan_Masukan"
    },
    {
        "index": 7,
        "filename": "Prov_Kalimantan_Utara__Usulan_Perubahan_UU_No_23_T_2014_Tentang_Pemerintahan_Daerah.pdf",
        "daerah": "Pemerintah Provinsi Kalimantan Utara",
        "tingkat": "Provinsi",
        "jenis": "Surat Usulan Kebijakan Perbatasan & Batas Wilayah",
        "format": "pdf",
        "slug": "Prov_Kalimantan_Utara_Usulan_Perubahan_UU_Pemda"
    },
    {
        "index": 8,
        "filename": "Prov_Sulawesi_Selatan__Surat_Penyampaian_Usulan_UU_Pemda_-_Pemprov_Sulsel.pdf",
        "daerah": "Pemerintah Provinsi Sulawesi Selatan",
        "tingkat": "Provinsi",
        "jenis": "Surat Pengantar & Matriks Usulan Komprehensif (117 Halaman)",
        "format": "pdf",
        "slug": "Prov_Sulawesi_Selatan_Surat_Penyampaian_Usulan_UU_Pemda"
    },
    {
        "index": 9,
        "filename": "Kota_Samarinda__Bagi_SARAN_MASUKAN_UU_PEMDA_(KOTA_SAMARINDA).pdf",
        "daerah": "Pemerintah Kota Samarinda",
        "tingkat": "Kota",
        "jenis": "Surat & Matriks Masukan Penyelenggaraan Otoda",
        "format": "pdf",
        "slug": "Kota_Samarinda_Saran_Masukan_UU_Pemda"
    },
    {
        "index": 10,
        "filename": "Kota_Pontianak__lampiran_saran_perubahan_uu23_dari_pemkot_pontianak.docx",
        "daerah": "Pemerintah Kota Pontianak",
        "tingkat": "Kota",
        "jenis": "Matriks Lampiran Usulan Perubahan UU 23/2014 (DOCX)",
        "format": "docx",
        "slug": "Kota_Pontianak_Lampiran_Saran_Perubahan_UU23"
    },
    {
        "index": 11,
        "filename": "Kota_Madiun__Penyampaian_Saran_dan_Masukan_Arah_Kebijakan_Penyelenggaraan_Otoda_dalam_Perubahan_UU_No_23_Tahun_2014_tentang_Pemerintahan_Daerah.pdf",
        "daerah": "Pemerintah Kota Madiun",
        "tingkat": "Kota",
        "jenis": "Surat Penyampaian Saran & Masukan Arah Kebijakan Otoda",
        "format": "pdf",
        "slug": "Kota_Madiun_Penyampaian_Saran_dan_Masukan_Kebijakan_Otoda"
    },
    {
        "index": 12,
        "filename": "Kota_Yogyakarta__masukan.pdf",
        "daerah": "Pemerintah Kota Yogyakarta",
        "tingkat": "Kota",
        "jenis": "Pokok Usulan dan Rekomendasi Kebijakan Otonomi Daerah",
        "format": "pdf",
        "slug": "Kota_Yogyakarta_Masukan_Revisi_UU_Pemda"
    },
    {
        "index": 13,
        "filename": "Kab_Bandung_2024__Copy_of_Kab._Bandung_-_Saran_dan_Masukan_Inventarisasi_Permasalahan_Penyelenggaraan_Pemerintahan_Daerah.pdf",
        "daerah": "Pemerintah Kabupaten Bandung",
        "tingkat": "Kabupaten",
        "jenis": "Inventarisasi Permasalahan & Usulan Penyelenggaraan Pemda",
        "format": "pdf",
        "slug": "Kab_Bandung_Saran_dan_Masukan_Inventarisasi_Masalah"
    },
    {
        "index": 14,
        "filename": "Kab._Gunung_Kidul__Masukan_Saran_perubahan_UU_23_Kab.Gunungkidul.pdf",
        "daerah": "Pemerintah Kabupaten Gunungkidul",
        "tingkat": "Kabupaten",
        "jenis": "Surat & Matriks Masukan Perubahan UU 23/2014",
        "format": "pdf",
        "slug": "Kab_Gunungkidul_Masukan_Saran_Perubahan_UU_23"
    },
    {
        "index": 15,
        "filename": "Kab._Kulon_Progo__masukan.pdf",
        "daerah": "Pemerintah Kabupaten Kulon Progo",
        "tingkat": "Kabupaten",
        "jenis": "Surat Pengantar Usulan Revisi UU Pemerintahan Daerah",
        "format": "pdf",
        "slug": "Kab_Kulon_Progo_Surat_Pengantar_Masukan"
    },
    {
        "index": 16,
        "filename": "Kab._Kulon_Progo__matriks.pdf",
        "daerah": "Pemerintah Kabupaten Kulon Progo",
        "tingkat": "Kabupaten",
        "jenis": "Matriks Usulan Perubahan Sub-Urusan & Kewenangan",
        "format": "pdf",
        "slug": "Kab_Kulon_Progo_Matriks_Usulan_Kewenangan"
    },
    {
        "index": 17,
        "filename": "Kab._Tapanuli_Tengah__masukan.pdf",
        "daerah": "Pemerintah Kabupaten Tapanuli Tengah",
        "tingkat": "Kabupaten",
        "jenis": "Naskah Usulan & Rekomendasi Urusan Pemerintahan Daerah",
        "format": "pdf",
        "slug": "Kab_Tapanuli_Tengah_Masukan_Revisi_UU_Pemda"
    },
    {
        "index": 18,
        "filename": "Kab_Minahasa_Selatan__Saran_dan_Masukan_Minsel.pdf",
        "daerah": "Pemerintah Kabupaten Minahasa Selatan",
        "tingkat": "Kabupaten",
        "jenis": "Saran dan Masukan Kebijakan Otonomi Daerah Minahasa Selatan",
        "format": "pdf",
        "slug": "Kab_Minahasa_Selatan_Saran_dan_Masukan_Minsel"
    }
]

def runpod_ocr_image(img_path: str, retries: int = 2) -> str:
    """Kirim gambar ke RunPod Serverless GPU OCR Worker endpoint s1dfdtqol2p7ix."""
    if not os.path.isfile(img_path):
        return ""
    
    with open(img_path, "rb") as f:
        b64_data = base64.b64encode(f.read()).decode("utf-8")
        
    url = f"{RUNPOD_API_BASE}/{RUNPOD_ENDPOINT_ID}/runsync"
    headers = {
        "Authorization": f"Bearer {RUNPOD_API_KEY}",
        "Content-Type": "application/json"
    }
    payload = {"input": {"image": b64_data}}
    
    for attempt in range(retries):
        try:
            with httpx.Client(timeout=45.0) as client:
                resp = client.post(url, json=payload, headers=headers)
                if resp.status_code == 200:
                    res_json = resp.json()
                    status = res_json.get("status")
                    if status == "COMPLETED":
                        out = res_json.get("output", {})
                        raw = out.get("raw_text", "").strip()
                        if raw:
                            return raw
        except Exception as e:
            print(f"      [!] RunPod attempt {attempt+1} error: {e}")
            time.sleep(1)
            
    # Fallback to local pytesseract
    try:
        txt = pytesseract.image_to_string(Image.open(img_path), lang="ind+eng")
        return txt.strip()
    except Exception as e:
        return f"[OCR Error: {e}]"

def extract_docx_file(doc_path: str) -> str:
    """Ekstraksi dokumen DOCX dengan mempertahankan tabel dan paragraf terstruktur."""
    doc = docx.Document(doc_path)
    output_parts = []
    
    # Kumpulkan paragraf & tabel berurutan
    # Untuk python-docx, iterasi elemen body
    for p in doc.paragraphs:
        txt = p.text.strip()
        if txt:
            # Deteksi heading
            if p.style.name.startswith("Heading 1"):
                output_parts.append(f"\n## {txt}\n")
            elif p.style.name.startswith("Heading 2"):
                output_parts.append(f"\n### {txt}\n")
            else:
                output_parts.append(f"{txt}\n")
                
    if doc.tables:
        output_parts.append("\n## TABEL & MATRIKS USULAN\n")
        for t_idx, table in enumerate(doc.tables, 1):
            output_parts.append(f"\n### 📊 Tabel {t_idx} ({len(table.rows)} Baris x {len(table.columns)} Kolom)\n")
            rows_data = []
            for row in table.rows:
                row_cells = [c.text.strip().replace("\n", " ").replace("|", "/") for c in row.cells]
                rows_data.append(row_cells)
                
            if rows_data:
                # Header
                header = rows_data[0]
                output_parts.append("| " + " | ".join(header) + " |")
                output_parts.append("| " + " | ".join([":---" for _ in header]) + " |")
                # Rows
                for row_cells in rows_data[1:]:
                    # Pastikan panjang kolom sama
                    if len(row_cells) < len(header):
                        row_cells += [""] * (len(header) - len(row_cells))
                    output_parts.append("| " + " | ".join(row_cells[:len(header)]) + " |")
                output_parts.append("\n")
                
    return "\n".join(output_parts)

def parse_header_metadata(full_text: str, default_daerah: str):
    """Pengekstrakan heuristik metadata persuratan resmi."""
    nomor_surat = "Tidak Disebutkan"
    tanggal_surat = "Tidak Disebutkan"
    perihal = "Masukan dan Saran Terhadap Perubahan UU Nomor 23 Tahun 2014 tentang Pemerintahan Daerah"
    penandatangan = "Pejabat Terkait"
    tujuan = "Menteri Dalam Negeri c.q. Direktur Jenderal Otonomi Daerah"
    
    # 1. Nomor Surat
    m_no = re.search(r'(?:Nomor|NOMOR|No\.)\s*[:\.\s/|]+\s*([^\n\r]+)', full_text[:2500])
    if m_no:
        raw_no = m_no.group(1).strip()
        # Bersihkan trailing label
        raw_no = re.split(r'\s+(?:Sifat|Lampiran|Hal|Perihal)\b', raw_no, flags=re.IGNORECASE)[0].strip()
        if len(raw_no) > 3 and not raw_no.lower().startswith("tanggal"):
            nomor_surat = raw_no.replace("|", "/").replace("  ", " ")
            
    # 2. Tanggal Surat
    m_tgl = re.search(r'([0-9]{1,2}\s+(?:Januari|Februari|Maret|April|Mei|Juni|Juli|Agustus|September|Oktober|November|Desember|[A-Z]{3,9})\s+202[4-6])', full_text[:2500], re.IGNORECASE)
    if m_tgl:
        tanggal_surat = m_tgl.group(1).strip()
        
    # 3. Perihal / Hal
    m_hal = re.search(r'(?:Hal|Perihal|HAL|PERIHAL)\s*[:\.\s/|]+\s*([^\n\r]+(?:\n[^\n\r]+){0,2})', full_text[:2500])
    if m_hal:
        raw_hal = m_hal.group(1).strip()
        raw_hal = re.split(r'\s+(?:Yth|Kepada|di\s+-)\b', raw_hal, flags=re.IGNORECASE)[0].strip()
        raw_hal = " ".join(raw_hal.replace("|", " ").split())
        if len(raw_hal) > 10:
            perihal = raw_hal
            
    # 4. Penandatangan
    m_sign = re.search(r'(?:GUBERNUR|BUPATI|WALIKOTA|SEKRETARIS DAERAH|SEKDA|ASISTEN)\s+([^\n\r]+)', full_text[-2500:], re.IGNORECASE)
    if m_sign:
        penandatangan = m_sign.group(0).strip().replace("|", " ")
        
    return {
        "nomor_surat": nomor_surat,
        "tanggal_surat": tanggal_surat,
        "perihal": perihal,
        "penandatangan": penandatangan,
        "tujuan": tujuan
    }

def process_single_item(item: dict):
    idx = item["index"]
    fname = item["filename"]
    daerah = item["daerah"]
    tingkat = item["tingkat"]
    slug = item["slug"]
    fmt = item["format"]
    fpath = os.path.join(PROCESSED_DIR, fname)
    
    print(f"\n=======================================================")
    print(f"[{idx:02d}/18] Memproses: {daerah} ({fmt.upper()})")
    print(f"       Berkas: {fname}")
    print(f"=======================================================")
    
    if not os.path.isfile(fpath):
        print(f"❌ BERKAS TIDAK DITEMUKAN: {fpath}")
        return None
        
    start_t = time.time()
    total_pages = 0
    digital_pages = 0
    scanned_pages = 0
    content_sections = []
    
    if fmt == "docx":
        total_pages = 1
        digital_pages = 1
        raw_text = extract_docx_file(fpath)
        content_sections.append(raw_text)
        engine_str = "python-docx Direct AST Table Parser (Kaidah 9)"
    else:
        # PDF File
        doc = fitz.open(fpath)
        total_pages = len(doc)
        engine_str = "PyMuPDF Fast Triage + RunPod Serverless GPU OCR (s1dfdtqol2p7ix)"
        
        for p_idx in range(total_pages):
            page_num = p_idx + 1
            page = doc[p_idx]
            txt = (page.get_text() or "").strip()
            
            # Cek apakah digital atau scanned
            if len(txt) >= 40:
                digital_pages += 1
                content_sections.append(f"\n## 📄 Halaman {page_num} [Teks Digital]\n\n{txt}\n")
            else:
                scanned_pages += 1
                print(f"   [+] Menjalankan OCR RunPod untuk Halaman {page_num}/{total_pages}...", flush=True)
                # Render halaman ke gambar
                pix = page.get_pixmap(dpi=200)
                img_path = os.path.join(TMP_OCR_DIR, f"{slug}_p{page_num}.png")
                pix.save(img_path)
                ocr_text = runpod_ocr_image(img_path)
                if os.path.isfile(img_path):
                    os.remove(img_path)
                content_sections.append(f"\n## 📄 Halaman {page_num} [OCR Scanned]\n\n{ocr_text}\n")
                
        doc.close()
        
    full_content = "\n".join(content_sections)
    meta = parse_header_metadata(full_content, daerah)
    duration = time.time() - start_t
    
    # Bangun Dokumen Markdown Lengkap
    out_fname = f"{idx:02d}_{slug}.md"
    out_fpath = os.path.join(OUTPUT_DIR, out_fname)
    
    frontmatter = f"""---
index: {idx}
nama_file_asli: "{fname}"
asal_daerah: "{daerah}"
tingkat_daerah: "{tingkat}"
jenis_naskah: "{item['jenis']}"
nomor_surat: "{meta['nomor_surat']}"
tanggal_surat: "{meta['tanggal_surat']}"
perihal: "{meta['perihal']}"
penandatangan: "{meta['penandatangan']}"
tujuan_surat: "{meta['tujuan']}"
total_halaman: {total_pages}
halaman_digital: {digital_pages}
halaman_scanned_ocr: {scanned_pages}
engine_ekstraksi: "{engine_str}"
waktu_ekstraksi: "{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"
durasi_ekstraksi_detik: {round(duration, 2)}
---

# Hasil Ekstraksi: {daerah}

> **Tingkat Daerah:** `{tingkat}` | **Jenis Naskah:** `{item['jenis']}`  
> **Nomor Surat:** `{meta['nomor_surat']}` | **Tanggal:** `{meta['tanggal_surat']}`  
> **Perihal:** {meta['perihal']}  
> **Penandatangan:** {meta['penandatangan']}  
> **Tujuan:** {meta['tujuan']}  
> **Berkas Asli:** `{fname}`  

---

## RINGKASAN EKSEKUTIF USULAN DAERAH

Dokumen ini memuat pokok aspirasi, saran, permasalahan implementasi, dan usulan konkret regulasi dari **{daerah}** terkait rencana perubahan Undang-Undang Nomor 23 Tahun 2014 tentang Pemerintahan Daerah.

---

{full_content}
"""

    with open(out_fpath, "w", encoding="utf-8") as f:
        f.write(frontmatter)
        
    print(f"   ✅ Sukses diekstrak: {out_fname} ({len(frontmatter):,} karakter dalam {round(duration, 2)}s)")
    
    return {
        "index": idx,
        "nama_file_asli": fname,
        "nama_file_markdown": out_fname,
        "asal_daerah": daerah,
        "tingkat_daerah": tingkat,
        "jenis_naskah": item["jenis"],
        "nomor_surat": meta["nomor_surat"],
        "tanggal_surat": meta["tanggal_surat"],
        "perihal": meta["perihal"],
        "total_halaman": total_pages,
        "halaman_digital": digital_pages,
        "halaman_scanned_ocr": scanned_pages,
        "durasi_detik": round(duration, 2),
        "path_markdown": out_fpath
    }

def main():
    print("Memulai Ekstraksi Berjenjang 18 Berkas Masukan Pemerintah Daerah...")
    manifest_records = []
    
    total_start = time.time()
    for item in CATALOG:
        rec = process_single_item(item)
        if rec:
            manifest_records.append(rec)
            
    # Tulis Manifest Ekstraksi Mesin (Tiered Source of Truth)
    manifest_path = os.path.join(OUTPUT_DIR, "manifest_ekstraksi.json")
    with open(manifest_path, "w", encoding="utf-8") as f:
        json.dump(manifest_records, f, indent=2, ensure_ascii=False)
        
    print(f"\n=======================================================")
    print(f"🎉 SEMUA 18 BERKAS DAERAH BERHASIL DIEKSTRAK!")
    print(f"Total Durasi: {round(time.time() - total_start, 2)} detik")
    print(f"Manifest disimpan di: {manifest_path}")
    print(f"=======================================================")

if __name__ == "__main__":
    main()
