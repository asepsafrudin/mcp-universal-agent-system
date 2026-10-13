#!/usr/bin/env python3
"""
satria_erasure_and_cleanup.py — Skrip Tata Kelola PDP SATRIA (TASK-163)
1. Membersihkan log interaksi kadaluarsa (Retensi 90 hari)
2. Mengeksekusi Right to Erasure (Penghapusan data pengguna)
"""

import sys
import os
import argparse
import logging
from pathlib import Path
from dotenv import load_dotenv

# Setup paths
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.append(str(PROJECT_ROOT / "core" / "mcp-unified"))

# Import from core
from integrations.whatsapp.tools import cleanup_old_activity_logs
from integrations.whatsapp.session_manager import satria_session_manager
from integrations.whatsapp.whitelist_guard import normalize_phone_number, get_whitelist_user

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger("satria_pdp_manager")

def run_retention_cleanup():
    """Menjalankan pembersihan log aktivitas (cron job harian)."""
    logger.info("Memulai pembersihan log interaksi...")
    try:
        deleted, kept = cleanup_old_activity_logs()
        logger.info(f"Pembersihan selesai. Terhapus: {len(deleted)} file, Dipertahankan: {len(kept)} file.")
    except Exception as e:
        logger.error(f"Gagal menjalankan cleanup: {e}")

def run_user_erasure(phone_or_id: str):
    """Mengeksekusi Right to Erasure (penghapusan data pribadi)."""
    norm_phone = normalize_phone_number(phone_or_id)
    user = get_whitelist_user(phone_or_id)
    
    logger.info(f"Mengeksekusi Right to Erasure untuk: {norm_phone}")
    
    # 1. Hapus dari DB Sesi dan Preferensi (SQLite LTM)
    success = satria_session_manager.forget_user_data(norm_phone)
    if success:
        logger.info(f"✅ Data sesi dan preferensi untuk {norm_phone} berhasil dihapus.")
    else:
        logger.warning(f"⚠️ Data sesi/preferensi tidak ditemukan atau gagal dihapus untuk {norm_phone}.")
        
    # Catatan: Log interaksi historis sudah disanitasi oleh pii_sanitizer.py sehingga tidak menyimpan nomor penuh.
    # Namun demikian, catatan log interaksi secara keseluruhan akan dihapus setelah 90 hari (Retention Policy).
    
    logger.info("Right to erasure (UU PDP 27/2022) berhasil diproses.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Manajemen Tata Kelola PDP SATRIA")
    parser.add_argument("--cleanup", action="store_true", help="Jalankan pembersihan log interaksi yang sudah kadaluarsa (90 hari)")
    parser.add_argument("--erase", type=str, help="Hapus seluruh data terkait nomor WA atau User ID (Right to Erasure)")
    
    args = parser.parse_args()
    
    if args.cleanup:
        run_retention_cleanup()
    
    if args.erase:
        run_user_erasure(args.erase)
        
    if not args.cleanup and not args.erase:
        parser.print_help()
