#!/usr/bin/env python3
import os
import sys
import psycopg
import re

# ── 1. Redirect stdout to stderr defensively during imports ──────
_orig_stdout = sys.stdout
sys.stdout = sys.stderr

# ── 2. Dynamic Path Resolution ─────────────────────────────────────
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(SCRIPT_DIR)

try:
    from dotenv import load_dotenv
    load_dotenv(os.path.join(PROJECT_ROOT, '.env'))
finally:
    # Restore stdout
    sys.stdout = _orig_stdout

DB_HOST = os.getenv("PG_HOST", "localhost")
DB_PORT = os.getenv("PG_PORT", "5433")
DB_NAME = os.getenv("PG_DATABASE", "mcp_knowledge")
DB_USER = os.getenv("PG_USER", "mcp_user")
DB_PASSWORD = os.getenv("PG_PASSWORD") or os.getenv("POSTGRES_PASSWORD")

def extract_drive_id(url):
    if not url: return ""
    m = re.search(r'id=([^&]+)', url)
    if m: return m.group(1)
    m = re.search(r'/d/([^/]+)', url)
    if m: return m.group(1)
    return url

try:
    conn = psycopg.connect(
        host=DB_HOST, port=int(DB_PORT),
        dbname=DB_NAME, user=DB_USER, password=DB_PASSWORD
    )
    cur = conn.cursor()

    cur.execute("SELECT COUNT(*) FROM arsip.surat_masuk")
    total_arsip = cur.fetchone()[0]

    cur.execute("SELECT file_link FROM arsip.surat_masuk")
    all_links = [r[0] for r in cur.fetchall()]
    
    with_link = [lnk for lnk in all_links if lnk]
    without_link = total_arsip - len(with_link)

    cur.execute("SELECT gdrive_url, status FROM vision_results")
    vision_results = cur.fetchall()
    
    vision_status = {}
    for url, status in vision_results:
        vid = extract_drive_id(url)
        if vid:
            vision_status[vid] = status

    pending_ocr = 0
    failed_ocr = 0
    success_ocr = 0
    no_ocr_entry = 0

    for lnk in with_link:
        vid = extract_drive_id(lnk)
        status = vision_status.get(vid)
        if status == 'success':
            success_ocr += 1
        elif status == 'failed':
            failed_ocr += 1
        elif status == 'pending' or status == 'processing':
            pending_ocr += 1
        else:
            no_ocr_entry += 1

    print("=== Laporan Status Data Arsip Surat Masuk ===")
    print(f"Total Data Arsip: {total_arsip}")
    print(f"Data tanpa File Link: {without_link} (Belum diupload / Kosong)")
    print(f"Data dengan File Link: {len(with_link)}")
    print("---------------------------------------------")
    print(f"Status OCR untuk Data dengan File Link ({len(with_link)} dokumen):")
    print(f" - Sukses di-OCR: {success_ocr}")
    print(f" - Gagal di-OCR (failed): {failed_ocr}")
    print(f" - Sedang diproses (pending): {pending_ocr}")
    print(f" - Belum masuk antrean OCR (no entry): {no_ocr_entry}")
    
    if without_link == 0 and pending_ocr == 0 and failed_ocr == 0 and no_ocr_entry == 0:
        print("\n✅ KESIMPULAN: Seluruh data telah terproses.")
    else:
        print("\n⚠️ KESIMPULAN: Masih ada data yang belum terproses sepenuhnya.")

    cur.close()
    conn.close()
except Exception as e:
    print(f"Error: {e}")
