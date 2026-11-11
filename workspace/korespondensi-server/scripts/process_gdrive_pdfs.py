#!/usr/bin/env python3
"""
process_gdrive_pdfs.py — CLI Batch/Single Runner for Google Drive PDF Extraction & AI Summarization
"""
import sys
import os
import argparse
import logging
from pathlib import Path

# Add project root to sys.path
PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from src.database import execute_query
from src.services.gdrive_pdf_service import GDrivePDFService

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("process_gdrive_pdfs")

def process_single(letter_id: int):
    logger.info(f"Processing Letter ID: {letter_id}")
    res = GDrivePDFService.process_letter(letter_id)
    if res.get("ok"):
        print(f"\n✅ [SUKSES] ID {letter_id} ({res.get('nomor_surat')}):")
        print("━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━")
        print(res.get("ai_summary_points"))
        print("━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━")
    else:
        print(f"❌ [GAGAL] ID {letter_id}: {res.get('error')}")

def process_batch(limit: int = 30, unprocessed_only: bool = True):
    sql = "SELECT id, nomor_nd FROM surat_masuk_puu_eksternal WHERE drive_file_url IS NOT NULL AND drive_file_url != ''"
    if unprocessed_only:
        sql += " AND (pdf_processed_at IS NULL OR ai_summary_points IS NULL)"
    sql += f" ORDER BY id ASC LIMIT {limit};"
    
    rows = execute_query(sql)
    if not rows:
        print("ℹ️ Tidak ada dokumen PDF baru yang perlu diproses.")
        return
        
    print(f"🚀 Memulai batch processing untuk {len(rows)} dokumen PDF...")
    success_count = 0
    for idx, r in enumerate(rows, 1):
        lid = r["id"]
        nomor = r.get("nomor_nd") or "-"
        print(f"[{idx}/{len(rows)}] Memproses ID {lid} ({nomor})...")
        res = GDrivePDFService.process_letter(lid)
        if res.get("ok"):
            success_count += 1
            print(f"   ✅ Selesai ({res.get('file_id')})")
        else:
            print(f"   ⚠️ Error: {res.get('error')}")
            
    print(f"\n🏁 Selesai! Berhasil memproses {success_count}/{len(rows)} dokumen PDF.")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Google Drive PDF Ingestion & AI Summarizer")
    parser.add_argument("--id", type=int, help="ID spesifik surat untuk diproses")
    parser.add_argument("--limit", type=int, default=5, help="Jumlah dokumen untuk batch processing (default: 5)")
    parser.add_argument("--all", action="store_true", help="Proses ulang semua dokumen (termasuk yang sudah pernah diproses)")
    
    args = parser.parse_args()
    
    if args.id:
        process_single(args.id)
    else:
        process_batch(limit=args.limit, unprocessed_only=not args.all)
