#!/usr/bin/env python3
"""
run_correspondence_alert_pipeline.py — CLI Runner untuk Pipeline Notifikasi Surat Masuk PUU.

Contoh penggunaan:
  python scripts/run_correspondence_alert_pipeline.py --dry-run
  python scripts/run_correspondence_alert_pipeline.py --force
  python scripts/run_correspondence_alert_pipeline.py --phone +6285885241434
"""

import sys
import argparse
from pathlib import Path

# Setup path
ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR))
sys.path.insert(0, str(ROOT_DIR / "core" / "mcp-unified"))

from integrations.whatsapp.correspondence_alert_pipeline import run_pipeline, DEFAULT_RECIPIENT_PHONE

def main():
    parser = argparse.ArgumentParser(
        description="Jalankan pipeline notifikasi WhatsApp untuk surat masuk PUU (September 2026 ke atas)"
    )
    parser.add_argument(
        "--phone",
        default=DEFAULT_RECIPIENT_PHONE,
        help=f"Nomor WhatsApp tujuan (default: {DEFAULT_RECIPIENT_PHONE})"
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Kirim notifikasi meskipun surat sudah pernah dicatat di riwayat dispatch"
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Hanya pratinjau pesan dan daftar surat tanpa melakukan pengiriman fisik"
    )

    args = parser.parse_args()
    print("=" * 60)
    print("🚀 MEMULAI PIPELINE NOTIFIKASI KORESPONDENSI PUU BANGDA")
    print(f"🎯 Target Penerima: {args.phone}")
    print(f"⚙️ Mode: {'DRY RUN' if args.dry_run else 'LIVE DISPATCH'}")
    print(f"🔄 Force Mode: {args.force}")
    print("=" * 60)

    result = run_pipeline(
        recipient_phone=args.phone,
        force=args.force,
        dry_run=args.dry_run
    )

    print("\n" + "=" * 60)
    print("📊 HASIL EKSEKUSI PIPELINE:")
    print(f"Status: {result.get('status')}")
    print(f"Total Surat Terdeteksi: {result.get('count', 0)}")
    if result.get("reason"):
        print(f"Keterangan: {result.get('reason')}")
    print("=" * 60)

if __name__ == "__main__":
    main()
