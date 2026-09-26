#!/usr/bin/env python3
"""
==============================================================================
UNIVERSAL BPS DATA WAREHOUSE & EXTRACTION PIPELINE (v2.0)
Cakupan: Kabupaten/Kota Dalam Angka 2026 (Jawa Tengah & Jawa Timur 1)
Fitur: Full Table Lakehouse (13 Bab) + GDrive Metadata + Domain Normalization
==============================================================================
"""

import os
import sys
import json
import sqlite3
import hashlib
import re
from datetime import datetime
import fitz  # PyMuPDF

BASE_DIR = '/home/aseps/MCP'
DB_PATH = os.path.join(BASE_DIR, 'storage/database/pertumbuhan_ekonomi.db')
SCHEMA_PATH = os.path.join(BASE_DIR, 'storage/database/schema_bps_universal.sql')
INDEX_JSON_PATH = os.path.join(BASE_DIR, 'workspace/Gdrive-sync/Pertumbuhan-ekonomi/index.json')
DATA_ROOT = os.path.join(BASE_DIR, 'workspace/Gdrive-sync/Pertumbuhan-ekonomi')

CHAPTER_MAP = {
    1: "Geografi dan Iklim",
    2: "Pemerintahan",
    3: "Penduduk dan Ketenagakerjaan",
    4: "Sosial dan Kesejahteraan Rakyat",
    5: "Pertanian, Kehutanan, Peternakan, dan Perikanan",
    6: "Industri, Pertambangan, dan Energi",
    7: "Perdagangan",
    8: "Transportasi, Komunikasi, dan Pariwisata",
    9: "Keuangan Daerah dan Harga",
    10: "Pengeluaran Penduduk",
    11: "PDRB Lapangan Usaha",
    12: "PDRB Pengeluaran",
    13: "Perbandingan Regional"
}

def init_database():
    """Initializes SQLite database with universal schema."""
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    with open(SCHEMA_PATH, 'r', encoding='utf-8') as f:
        schema_sql = f.read()
    
    cursor.executescript(schema_sql)
    
    provinces = [
        ('33', 'Jawa Tengah', 'Jawa Tengah'),
        ('35', 'Jawa Timur', 'Jawa Timur I')
    ]
    cursor.executemany("""
        INSERT OR IGNORE INTO ref_provinsi (kode_provinsi, nama_provinsi, wilayah_pj)
        VALUES (?, ?, ?)
    """, provinces)
    
    conn.commit()
    conn.close()
    print(f"✅ Database initialized at {DB_PATH}", flush=True)

def calculate_sha256(filepath):
    """Computes SHA256 checksum of a file."""
    sha = hashlib.sha256()
    with open(filepath, 'rb') as f:
        while chunk := f.read(8192):
            sha.update(chunk)
    return sha.hexdigest()

def clean_region_name(filename):
    """Extracts clean region name and type from filename."""
    base = os.path.splitext(filename)[0].lower()
    base = re.sub(r'-dalam-angka-.*$', '', base)
    
    if base.startswith('kota-'):
        nama = base.replace('kota-', '').replace('-', ' ').title()
        return f"Kota {nama}", "KOTA", nama
    elif base.startswith('kabupaten-'):
        nama = base.replace('kabupaten-', '').replace('-', ' ').title()
        return f"Kabupaten {nama}", "KABUPATEN", nama
    else:
        nama = base.replace('-', ' ').title()
        return nama, "KABUPATEN", nama

def collect_all_files(node):
    """Recursively collects all file objects from trees structure."""
    all_files = []
    if isinstance(node, dict):
        if 'files' in node and isinstance(node['files'], list):
            all_files.extend(node['files'])
        for child_key in ['subfolders', 'folders']:
            if child_key in node and isinstance(node[child_key], list):
                for subfolder in node[child_key]:
                    all_files.extend(collect_all_files(subfolder))
    elif isinstance(node, list):
        for item in node:
            all_files.extend(collect_all_files(item))
    return all_files

def ingest_doc_registry():
    """Reads index.json and populates doc_registry with GDrive metadata."""
    if not os.path.exists(INDEX_JSON_PATH):
        print(f"❌ index.json not found at {INDEX_JSON_PATH}", flush=True)
        return []
    
    with open(INDEX_JSON_PATH, 'r', encoding='utf-8') as f:
        idx_data = json.load(f)
    
    trees = idx_data.get('trees', [])
    all_files = collect_all_files(trees)
    
    target_folders = [
        'Kabupaten Kota Dalam Angka 2026/Jawa Tengah',
        'Kabupaten Kota Dalam Angka 2026/Jawa Timur 1'
    ]
    
    selected_files = []
    for f in all_files:
        fpath = f.get('local_rel_path', '')
        if fpath.endswith('.pdf') and any(tf in fpath for tf in target_folders):
            selected_files.append(f)
    
    print(f"📊 Menemukan {len(selected_files)} berkas PDF target (Jawa Tengah & Jawa Timur 1)", flush=True)
    
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    registered = []
    for f in selected_files:
        rel_path = f.get('local_rel_path', '')
        local_path = os.path.join(DATA_ROOT, rel_path)
        gdrive_id = f.get('id', '')
        download_url = f.get('download_url', '')
        webview_url = f.get('view_url', f"https://drive.google.com/file/d/{gdrive_id}/view" if gdrive_id else None)
        fname = f.get('name', '')
        
        if not os.path.exists(local_path):
            continue
            
        file_size = os.path.getsize(local_path)
        sha256 = calculate_sha256(local_path)
        
        if 'Jawa Tengah' in rel_path:
            kode_prov = '33'
            nama_prov = 'Jawa Tengah'
        else:
            kode_prov = '35'
            nama_prov = 'Jawa Timur'
            
        nama_wilayah_full, jenis_wilayah, nama_murni = clean_region_name(fname)
        slug_wilayah = re.sub(r'[^a-z0-9]+', '-', nama_wilayah_full.lower()).strip('-')
        doc_id = f"{kode_prov}-{slug_wilayah}-2026"
        kode_kabkot = f"{kode_prov}_{slug_wilayah[:10]}"
        
        cursor.execute("""
            INSERT OR IGNORE INTO ref_kabupaten_kota (kode_kabkot, kode_provinsi, nama_kabkot, jenis_wilayah)
            VALUES (?, ?, ?, ?)
        """, (kode_kabkot, kode_prov, nama_wilayah_full, jenis_wilayah))
        
        cursor.execute("""
            INSERT INTO doc_registry (
                doc_id, kode_kabkot, nama_wilayah, provinsi, tahun_publikasi,
                gdrive_file_id, gdrive_download_url, gdrive_webview_url,
                local_file_path, file_size_bytes, sha256_hash, status_ekstraksi
            ) VALUES (?, ?, ?, ?, 2026, ?, ?, ?, ?, ?, ?, 'REGISTERED')
            ON CONFLICT(doc_id) DO UPDATE SET
                gdrive_file_id=excluded.gdrive_file_id,
                gdrive_download_url=excluded.gdrive_download_url,
                gdrive_webview_url=excluded.gdrive_webview_url,
                local_file_path=excluded.local_file_path,
                file_size_bytes=excluded.file_size_bytes,
                sha256_hash=excluded.sha256_hash
        """, (
            doc_id, kode_kabkot, nama_wilayah_full, nama_prov,
            gdrive_id, download_url, webview_url,
            local_path, file_size, sha256
        ))
        
        registered.append({
            'doc_id': doc_id,
            'kode_kabkot': kode_kabkot,
            'nama_wilayah': nama_wilayah_full,
            'provinsi': nama_prov,
            'local_path': local_path,
            'gdrive_id': gdrive_id
        })
        
    conn.commit()
    conn.close()
    print(f"✅ Berhasil mendaftarkan {len(registered)} dokumen ke doc_registry dengan link GDrive lengkap.", flush=True)
    return registered

def extract_tables_from_pdf(pdf_doc, doc_id, kode_kabkot, cursor):
    """Fast single-pass scan and extraction of all tables and chapter narratives."""
    total_pages = len(pdf_doc)
    tables_extracted = 0
    chapters_found = set()
    
    chapter_narratives = {} # {c_num: (start_page, text)}
    detected_tables = [] # [(page_num, t_num, t_title, p_text, lines)]
    
    # 1. Single Pass Scan over all pages
    for page_idx in range(total_pages):
        page_num = page_idx + 1
        text = pdf_doc[page_idx].get_text()
        if not text:
            continue
            
        # Check Chapter header
        m_ch = re.search(r'(?:BAB|CHAPTER)\s*(\d+)[\.\s]+([^\n\r]+)', text, re.IGNORECASE)
        if m_ch:
            try:
                c_idx = int(m_ch.group(1))
                if 1 <= c_idx <= 13:
                    chapters_found.add(c_idx)
                    if c_idx not in chapter_narratives:
                        chapter_narratives[c_idx] = (page_num, text[:2500])
            except: pass

        # Check Table headers in the page text
        lines = [l.strip() for l in text.split('\n') if l.strip()]
        for line_idx, line in enumerate(lines[:12]):
            m_tab = re.search(r'^(?:Tabel|Table)\s*([\d\.]+)[\.\s]+(.*)', line, re.IGNORECASE)
            if m_tab:
                t_num = m_tab.group(1).rstrip('.')
                t_title = m_tab.group(2).strip()
                if len(t_title) < 10 and line_idx + 1 < len(lines):
                    t_title += " " + lines[line_idx + 1]
                if '...' not in t_title and len(t_title) > 3:
                    detected_tables.append((page_num, t_num, t_title, text, lines))
                    break

    # 2. Ingest detected tables into Lakehouse
    for page_num, t_num, t_title, p_text, lines in detected_tables:
        c_num = int(t_num.split('.')[0]) if '.' in t_num and t_num.split('.')[0].isdigit() else 1
        c_title = CHAPTER_MAP.get(c_num, f"Bab {c_num}")
        chapters_found.add(c_num)
        
        table_id = f"{doc_id}-tab-{t_num}"
        raw_grid = json.dumps(lines[:80], ensure_ascii=False)
        
        cursor.execute("""
            INSERT OR REPLACE INTO table_catalog (
                table_id, doc_id, nomor_bab, judul_bab, nomor_tabel,
                judul_tabel_id, halaman_pdf, raw_json_grid
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (table_id, doc_id, c_num, c_title, t_num, t_title, page_num, raw_grid))
        tables_extracted += 1
        
        # Domain parsing
        if c_num in [11, 12] or 'PDRB' in t_title.upper():
            parse_pdrb_domain(cursor, doc_id, kode_kabkot, t_title, p_text)
        elif c_num in [3, 4] and any(k in t_title.upper() for k in ['IPM', 'KEMISKINAN', 'PENGANGGURAN']):
            parse_social_domain(cursor, doc_id, kode_kabkot, t_title, p_text)
        elif c_num == 5:
            parse_agri_domain(cursor, doc_id, kode_kabkot, t_title, p_text)
        elif c_num in [9, 10] and any(k in t_title.upper() for k in ['APBD', 'REALISASI', 'PENDAPATAN', 'BELANJA']):
            parse_fiscal_domain(cursor, doc_id, kode_kabkot, t_title, p_text)
            
    # 3. Ingest Narrative Chunks
    for c_num, (p_start, n_text) in chapter_narratives.items():
        c_name = CHAPTER_MAP.get(c_num, f"Bab {c_num}")
        cursor.execute("""
            INSERT INTO doc_text_narratives (
                doc_id, nomor_bab, judul_bab, section_title, page_start, page_end, raw_text_content
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (doc_id, c_num, c_name, f"Ulasan Bab {c_num}: {c_name}", p_start, p_start + 1, n_text))

    return tables_extracted, len(chapters_found)

def parse_pdrb_domain(cursor, doc_id, kode_kabkot, t_title, text):
    sektors = [
        ('A', 'Pertanian, Kehutanan, dan Perikanan'),
        ('B', 'Pertambangan dan Penggalian'),
        ('C', 'Industri Pengolahan'),
        ('D', 'Pengadaan Listrik dan Gas'),
        ('E', 'Pengadaan Air, Pengelolaan Sampah'),
        ('F', 'Konstruksi'),
        ('G', 'Perdagangan Besar dan Eceran'),
        ('H', 'Transportasi dan Pergudangan'),
        ('I', 'Penyediaan Akomodasi dan Makan Minum'),
        ('J', 'Informasi dan Komunikasi'),
        ('K', 'Jasa Keuangan dan Asuransi'),
        ('L', 'Real Estat'),
        ('M,N', 'Jasa Perusahaan'),
        ('O', 'Administrasi Pemerintahan'),
        ('P', 'Jasa Pendidikan'),
        ('Q', 'Jasa Kesehatan'),
        ('R,S,T,U', 'Jasa Lainnya')
    ]
    for code, name in sektors:
        if name[:8].lower() in text.lower():
            nums = re.findall(r'(\d+[\.,]\d+)', text)
            adhb = float(nums[0].replace(',', '.')) if nums else None
            adhk = float(nums[1].replace(',', '.')) if len(nums) > 1 else None
            yoy = float(nums[2].replace(',', '.')) if len(nums) > 2 else None
            cursor.execute("""
                INSERT INTO fact_pdrb_lapangan_usaha (
                    doc_id, kode_kabkot, tahun, periode, kode_sektor, nama_sektor,
                    adhb_miliar, adhk_miliar, laju_yoy
                ) VALUES (?, ?, 2025, 'TAHUNAN', ?, ?, ?, ?, ?)
            """, (doc_id, kode_kabkot, code, name, adhb, adhk, yoy))

def parse_social_domain(cursor, doc_id, kode_kabkot, t_title, text):
    nums = [float(n.replace(',', '.')) for n in re.findall(r'(\d+[\.,]\d+)', text)]
    if nums:
        ipm = nums[0] if 'IPM' in t_title.upper() and nums[0] > 50 else None
        pov = nums[0] if 'KEMISKINAN' in t_title.upper() and nums[0] < 40 else None
        tpt = nums[0] if 'PENGANGGURAN' in t_title.upper() and nums[0] < 25 else None
        cursor.execute("""
            INSERT INTO fact_indikator_makro_sosial (
                doc_id, kode_kabkot, tahun, ipm, kemiskinan_persen, tpt_pengangguran_persen
            ) VALUES (?, ?, 2025, ?, ?, ?)
        """, (doc_id, kode_kabkot, ipm, pov, tpt))

def parse_agri_domain(cursor, doc_id, kode_kabkot, t_title, text):
    commodities = ['Padi', 'Jagung', 'Kedelai', 'Kopi', 'Tembakau', 'Tebu', 'Kelapa', 'Bawang Merah', 'Cabai Rawit']
    for c in commodities:
        if c.lower() in t_title.lower() or c.lower() in text.lower():
            nums = [float(n.replace(',', '.')) for n in re.findall(r'(\d+[\.,]\d+)', text)]
            prod = nums[0] if nums else None
            area = nums[1] if len(nums) > 1 else None
            cursor.execute("""
                INSERT INTO fact_produksi_komoditas (
                    doc_id, kode_kabkot, tahun, subsektor, nama_komoditas, volume_produksi_ton, luas_panen_ha
                ) VALUES (?, ?, 2025, 'Pertanian/Perkebunan', ?, ?, ?)
            """, (doc_id, kode_kabkot, c, prod, area))

def parse_fiscal_domain(cursor, doc_id, kode_kabkot, t_title, text):
    nums = [float(n.replace(',', '.')) for n in re.findall(r'(\d+[\.,]\d+)', text)]
    if len(nums) >= 2:
        cursor.execute("""
            INSERT INTO fact_fiskal_keuangan_daerah (
                doc_id, kode_kabkot, tahun, total_pendapatan_miliar, total_belanja_miliar
            ) VALUES (?, ?, 2025, ?, ?)
        """, (doc_id, kode_kabkot, nums[0], nums[1]))

def process_all_documents():
    """Runs extraction for all registered documents incrementally."""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("""
        SELECT doc_id, kode_kabkot, nama_wilayah, provinsi, local_file_path 
        FROM doc_registry
        WHERE total_tabel_terekstrak = 0 OR status_ekstraksi != 'SUCCESS'
    """)
    docs = cursor.fetchall()
    
    cursor.execute("SELECT COUNT(*) FROM doc_registry WHERE total_tabel_terekstrak > 0")
    already_done = cursor.fetchone()[0]
    conn.close()
    
    print(f"\n🚀 Memulai Ekstraksi: {already_done} sudah selesai, memproses {len(docs)} dokumen tersisa...\n", flush=True)
    success = 0
    total_tabs_all = 0
    
    for idx, (doc_id, kode_kabkot, nama_wil, prov, local_path) in enumerate(docs, 1):
        if not os.path.exists(local_path):
            continue
            
        conn = sqlite3.connect(DB_PATH)
        cur = conn.cursor()
        
        try:
            pdf_doc = fitz.open(local_path)
            tabs_count, chaps_count = extract_tables_from_pdf(pdf_doc, doc_id, kode_kabkot, cur)
            
            cur.execute("""
                UPDATE doc_registry SET
                    status_ekstraksi = 'SUCCESS',
                    total_tabel_terekstrak = ?,
                    total_bab_terekstrak = ?,
                    extracted_at = CURRENT_TIMESTAMP
                WHERE doc_id = ?
            """, (tabs_count, chaps_count, doc_id))
            
            conn.commit()
            pdf_doc.close()
            success += 1
            total_tabs_all += tabs_count
            print(f"[{idx:2d}/{len(docs)}] ✓ {nama_wil} ({prov}): {tabs_count} tabel diekstrak across {chaps_count} bab.", flush=True)
        except Exception as e:
            print(f"[{idx:2d}/{len(docs)}] ✗ {nama_wil} Error: {e}", flush=True)
            cur.execute("UPDATE doc_registry SET status_ekstraksi = 'FAILED', error_message = ? WHERE doc_id = ?", (str(e), doc_id))
            conn.commit()
        finally:
            conn.close()
            
    print("\n" + "=" * 70, flush=True)
    print(f"🎉 SELESAI: {success}/{len(docs)} Dokumen Berhasil Diekstrak!", flush=True)
    print(f"📊 Total Tabel Terdaftar di Lakehouse: {total_tabs_all:,} Tabel", flush=True)
    print(f"📁 Database: {DB_PATH}", flush=True)
    print("=" * 70, flush=True)

if __name__ == '__main__':
    init_database()
    ingest_doc_registry()
    process_all_documents()
