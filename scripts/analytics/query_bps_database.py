#!/usr/bin/env python3
"""
==============================================================================
UNIVERSAL BPS DATABASE ANALYTICAL & QUERY ENGINE
Mendukung multi-model output: GDrive Registry, Table Search, Benchmark, & RAG
==============================================================================
"""

import sqlite3
import json
import sys
import os

DB_PATH = '/home/aseps/MCP/storage/database/pertumbuhan_ekonomi.db'

def get_connection():
    if not os.path.exists(DB_PATH):
        print(f"❌ Database not found at {DB_PATH}")
        sys.exit(1)
    return sqlite3.connect(DB_PATH)

def show_summary():
    """Displays comprehensive database summary."""
    conn = get_connection()
    cur = conn.cursor()
    
    print("=" * 80)
    print("📊 RINGKASAN UNIVERSAL DATA WAREHOUSE BPS 2026 (Jateng & Jatim 1)")
    print("=" * 80)
    
    cur.execute("SELECT COUNT(*), COUNT(DISTINCT provinsi) FROM doc_registry")
    total_docs, provs = cur.fetchone()
    
    cur.execute("SELECT provinsi, COUNT(*), SUM(total_tabel_terekstrak) FROM doc_registry GROUP BY provinsi")
    prov_breakdown = cur.fetchall()
    
    cur.execute("SELECT COUNT(*) FROM table_catalog")
    total_tables = cur.fetchone()[0]
    
    cur.execute("SELECT nomor_bab, judul_bab, COUNT(*) FROM table_catalog GROUP BY nomor_bab, judul_bab ORDER BY nomor_bab")
    chapter_tables = cur.fetchall()
    
    cur.execute("SELECT COUNT(*) FROM doc_text_narratives")
    total_narratives = cur.fetchone()[0]
    
    cur.execute("SELECT COUNT(*) FROM fact_pdrb_lapangan_usaha")
    total_pdrb = cur.fetchone()[0]
    
    print(f"📁 Total Dokumen Terdaftar: {total_docs} Kabupaten/Kota")
    for p, count, tabs in prov_breakdown:
        print(f"   • {p}: {count} Kab/Kota | Total Tabel: {tabs or 0:,}")
    print(f"\n📋 Total Tabel dalam Catalog Lakehouse: {total_tables:,} Tabel")
    print(f"📖 Total Narrative Text Chunks (RAG): {total_narratives:,} Bab")
    print(f"📈 Total Baris Fakta Sektor PDRB: {total_pdrb:,} Baris")
    
    if chapter_tables:
        print("\n📚 Distribusi Tabel per Bab BPS:")
        for c_num, c_title, c_count in chapter_tables:
            print(f"   - Bab {c_num:2d} ({c_title[:45]}): {c_count} tabel")
            
    conn.close()

def list_gdrive_registry(limit=10):
    """Lists registered documents with Google Drive source links."""
    conn = get_connection()
    cur = conn.cursor()
    
    print("\n" + "=" * 80)
    print(f"🔗 SAMPLE METADATA & LINK GOOGLE DRIVE (Top {limit} Dokumen)")
    print("=" * 80)
    
    cur.execute("""
        SELECT doc_id, nama_wilayah, provinsi, gdrive_file_id, gdrive_download_url, file_size_bytes, total_tabel_terekstrak
        FROM doc_registry
        ORDER BY provinsi, nama_wilayah
        LIMIT ?
    """, (limit,))
    
    for row in cur.fetchall():
        doc_id, nama, prov, g_id, g_url, size, tabs = row
        size_mb = (size or 0) / (1024 * 1024)
        print(f"\n🏛️ {nama} ({prov}) [Doc ID: {doc_id}]")
        print(f"   • Ukuran File: {size_mb:.2f} MB | Tabel Terekstrak: {tabs} tabel")
        print(f"   • GDrive ID: {g_id}")
        print(f"   • Direct Download: {g_url[:90]}...")
        print(f"   • Web Viewer: https://drive.google.com/file/d/{g_id}/view")
        
    conn.close()

def search_tables(keyword, limit=10):
    """Searches across all extracted tables in the catalog."""
    conn = get_connection()
    cur = conn.cursor()
    
    print("\n" + "=" * 80)
    print(f"🔍 HASIL PENCARIAN TABEL DENGAN KATA KUNCI: '{keyword}' (Top {limit})")
    print("=" * 80)
    
    cur.execute("""
        SELECT tc.table_id, dr.nama_wilayah, dr.provinsi, tc.nomor_bab, tc.nomor_tabel, tc.judul_tabel_id, tc.halaman_pdf
        FROM table_catalog tc
        JOIN doc_registry dr ON tc.doc_id = dr.doc_id
        WHERE tc.judul_tabel_id LIKE ? OR tc.table_id LIKE ?
        LIMIT ?
    """, (f"%{keyword}%", f"%{keyword}%", limit))
    
    rows = cur.fetchall()
    if not rows:
        print("  (Tidak ada tabel yang cocok)")
    for r in rows:
        t_id, nama, prov, b_num, t_num, title, hal = r
        print(f" • [{prov} - {nama}] Hal {hal:3d} | Tabel {t_num}: {title[:75]}")
        print(f"   Table ID: {t_id}")
        
    conn.close()

if __name__ == '__main__':
    show_summary()
    list_gdrive_registry(5)
    search_tables('PDRB', 5)
    search_tables('Produksi', 5)
