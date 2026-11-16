#!/usr/bin/env python3
"""
scripts/scrape_srikandi.py — CLI Runner untuk Browser Agent Scraper SRIKANDI

Fitur:
- Manajemen Multi-Akun/Profil SRIKANDI (List, Add, Switch)
- Pemeriksaan Validitas Sesi (Check Session)
- Login Otomatis Headless & Interactive Seeding (untuk CAPTCHA / 2FA)
- Ekstraksi Multi-Modul (Surat Masuk, Surat Keluar, Disposisi, Naskah Dinas)
- Auto-Download Lampiran PDF ke storage/documents/srikandi/
- Sinkronisasi Otomatis ke PostgreSQL & SQLite

Contoh Penggunaan:
    # 1. Cek semua profil terdaftar & status sesi
    python3 scripts/scrape_srikandi.py --list-profiles

    # 2. Tambah profil baru
    python3 scripts/scrape_srikandi.py --add-profile tu_supd2 --label "Tata Usaha SUPD II" --username "1985xxxx" --password "secret"

    # 3. Validasi sesi untuk profil tertentu
    python3 scripts/scrape_srikandi.py --profile default --check-session

    # 4. Login interaktif (jika perlu CAPTCHA visual / OTP)
    python3 scripts/scrape_srikandi.py --profile default --interactive-seed

    # 5. Scrape surat masuk & sinkronkan ke database
    python3 scripts/scrape_srikandi.py --profile default --module surat_masuk --pages 2 --download --sync-db

    # 6. Scrape semua profil sekaligus
    python3 scripts/scrape_srikandi.py --all-profiles --module surat_masuk --sync-db
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

# Auto-re-exec into .venv if not running inside .venv
REPO_ROOT = next((p for p in Path(__file__).resolve().parents if (p / "config" / "modular-servers.json").exists()), Path(__file__).resolve().parents[2])
VENV_PYTHON = REPO_ROOT / ".venv" / "bin" / "python3"
if (sys.prefix == sys.base_prefix and not hasattr(sys, "real_prefix")) and VENV_PYTHON.exists():
    os.execv(str(VENV_PYTHON), [str(VENV_PYTHON)] + sys.argv)

import argparse
import asyncio
import json
sys.path.insert(0, str(REPO_ROOT))
sys.path.insert(0, str(REPO_ROOT / "core" / "mcp-unified"))

# Load environment
try:
    from scripts.load_env import load_env
    load_env()
except Exception:
    pass

import logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S"
)

from core.browser.srikandi.auth_manager import srikandi_auth_manager, SrikandiAccountProfile
from core.browser.srikandi.scraper import srikandi_scraper
from core.browser.srikandi.downloader import srikandi_downloader
from core.browser.srikandi.db_sync import srikandi_db_sync


async def handle_list_profiles():
    """Menampilkan tabel profil akun yang terdaftar."""
    profiles = srikandi_auth_manager.list_profiles(mask_secret=True)
    print("\n" + "=" * 70)
    print("📋 DAFTAR PROFIL AKUN SRIKANDI TERDAFTAR")
    print("=" * 70)
    if not profiles:
        print("Belum ada profil terdaftar.")
        print("Tambahkan profil via: python3 scripts/scrape_srikandi.py --add-profile <id> ...")
        print("Atau set SRIKANDI_USER dan SRIKANDI_PASS di config/env/.env.integrations")
    else:
        for p in profiles:
            status_icon = "🟢" if p.get("is_session_valid") else "🔴"
            print(f"[{status_icon}] Profile ID : {p.get('profile_id')}")
            print(f"    Label      : {p.get('label')}")
            print(f"    Username   : {p.get('username') or '(kosong)'}")
            print(f"    Unit Kerja : {p.get('unit_kerja') or '-'}")
            print(f"    Session DB : {p.get('session_file')}")
            print("-" * 70)
    print()


def handle_add_profile(args):
    """Menambahkan atau mengupdate profil akun."""
    pid = args.add_profile.strip()
    if not pid:
        print("❌ Error: Profile ID tidak boleh kosong.")
        return

    profile = SrikandiAccountProfile(
        profile_id=pid,
        label=args.label or pid,
        username=args.username or "",
        password=args.password or "",
        unit_kerja=args.unit_kerja or "",
        is_active=True,
    )
    ok = srikandi_auth_manager.save_profile(profile)
    if ok:
        print(f"✅ Profil '{pid}' berhasil disimpan ke storage/admin_data/srikandi_accounts.json")
    else:
        print(f"❌ Gagal menyimpan profil '{pid}'.")


async def handle_check_session(profile_id: str):
    """Memeriksa validitas sesi aktif."""
    print(f"\n🔍 Memeriksa status sesi untuk profil '{profile_id}'...")
    res = await srikandi_auth_manager.check_session_validity(profile_id=profile_id)
    if res.get("is_valid"):
        print(f"✅ Sesi VALID untuk profil '{profile_id}'.")
        print(f"   URL: {res.get('current_url')}")
        print(f"   Title: {res.get('title')}")
    else:
        print(f"❌ Sesi TIDAK VALID / EXPIRED untuk profil '{profile_id}'.")
        print(f"   Alasan: {res.get('reason') or res.get('error') or 'Redirected ke login page'}")
        print("   Jalankan: python3 scripts/scrape_srikandi.py --profile " + profile_id + " --login")
        print("   Atau    : python3 scripts/scrape_srikandi.py --profile " + profile_id + " --interactive-seed")


async def handle_login(profile_id: str, otp_code: str = None, wait_for_otp: bool = False, otp_timeout: int = 180):
    """Login otomatis headless."""
    print(f"\n🔐 Menjalankan login otomatis headless untuk profil '{profile_id}'...")
    res = await srikandi_auth_manager.login_headless(
        profile_id=profile_id,
        otp_code=otp_code,
        wait_for_otp=wait_for_otp,
        otp_timeout=otp_timeout,
    )
    if res.get("success"):
        print(f"✅ Login BERHASIL untuk profil '{profile_id}'!")
        print(f"   Session disimpan di: {res.get('session_file')}")
    else:
        print(f"❌ Login GAGAL untuk profil '{profile_id}'.")
        print(f"   Pesan: {res.get('error')}")


async def handle_interactive_seed(profile_id: str, timeout: int = 180):
    """Membuka browser interaktif untuk login manual."""
    print(f"\n🌐 Membuka browser interaktif untuk login profil '{profile_id}'...")
    print("👉 Silakan login manual pada jendela browser yang terbuka (termasuk isi CAPTCHA jika ada).")
    print(f"⏳ Menunggu hingga sukses login ke dashboard (Maksimal {timeout} detik)...")
    res = await srikandi_auth_manager.seed_interactive_session(profile_id=profile_id, timeout_seconds=timeout)
    if res.get("success"):
        print(f"✅ Sesi interaktif berhasil ditangkap dan disimpan ke {res.get('session_file')}!")
    else:
        print(f"❌ Gagal menangkap sesi: {res.get('error')}")


async def handle_scrape(args, profile_id: str):
    """Eksekusi scraping untuk profil tertentu."""
    is_incremental = not getattr(args, "force_all", False)
    print(f"\n🚀 Memulai ekstraksi modul '{args.module}' dengan profil '{profile_id}' (Max Pages: {args.pages}, Deep Details: {not args.no_deep}, Incremental: {is_incremental})...")
    res = await srikandi_scraper.fetch_documents(
        module=args.module,
        profile_id=profile_id,
        max_pages=args.pages,
        search_query=args.search,
        fetch_details=not args.no_deep,
        incremental=is_incremental,
    )

    if not res.get("success"):
        print(f"❌ Ekstraksi gagal untuk profil '{profile_id}': {res.get('error')}")
        return

    records = res.get("data", [])
    print(f"✅ Ekstraksi selesai! Berhasil mengambil {len(records)} baris data.")

    # Unduh lampiran jika diminta
    if args.download and records:
        print(f"📥 Mengunduh lampiran PDF ke storage/documents/srikandi/{profile_id}/...")
        for r in records:
            urls = r.get("lampiran_urls", [])
            if urls:
                down_res = await srikandi_downloader.download_attachment_by_url(
                    url=urls[0],
                    profile_id=profile_id,
                    nomor_naskah=r.get("nomor_naskah", "doc")
                )
                if down_res.get("success"):
                    r["local_file_path"] = down_res.get("file_path")
                    print(f"   [PDF] {down_res.get('file_name')} ({down_res.get('file_size')} bytes)")

    # Sinkronkan ke database jika diminta
    if args.sync_db and records:
        print("💾 Menyinkronkan data ke basis data (PostgreSQL / SQLite)...")
        sync_res = srikandi_db_sync.sync_records(
            records=records,
            profile_id=profile_id,
            module=args.module
        )
        print(f"   PostgreSQL Updated : {sync_res.get('postgres_saved')} baris")
        print(f"   SQLite Saved       : {sync_res.get('sqlite_saved')} baris")

    # Output JSON jika diminta
    if args.output:
        out_path = Path(args.output)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        with open(out_path, "w", encoding="utf-8") as f:
            json.dump(res, f, indent=2, ensure_ascii=False)
        print(f"📄 Hasil scraping diekspor ke: {out_path}")


async def main():
    parser = argparse.ArgumentParser(description="SRIKANDI Browser Agent & Scraper CLI")
    
    # Mode profil
    parser.add_argument("--list-profiles", action="store_true", help="Daftar profil akun SRIKANDI terdaftar")
    parser.add_argument("--add-profile", type=str, metavar="ID", help="Tambah/update profil akun baru dengan ID tertentu")
    parser.add_argument("--label", type=str, help="Label nama profil akun")
    parser.add_argument("--username", type=str, help="Username / NIK akun")
    parser.add_argument("--password", type=str, help="Kata sandi akun")
    parser.add_argument("--unit-kerja", type=str, help="Nama Unit Kerja / Subdit")

    # Target profil
    parser.add_argument("--profile", type=str, default="default", help="Target ID profil (default: 'default')")
    parser.add_argument("--all-profiles", action="store_true", help="Jalankan scraping untuk semua profil terdaftar")

    # Aksi sesi & login
    parser.add_argument("--check-session", action="store_true", help="Periksa validitas sesi profil")
    parser.add_argument("--login", action="store_true", help="Jalankan headless login otomatis")
    parser.add_argument("--otp", type=str, help="Kode verifikasi OTP (MFA 6-digit) untuk login headless")
    parser.add_argument("--wait-otp", action="store_true", help="Tunggu kode OTP di file sinyal setelah CAPTCHA selesai")
    parser.add_argument("--interactive-seed", action="store_true", help="Buka browser interaktif untuk login manual/CAPTCHA")
    parser.add_argument("--timeout", type=int, default=300, help="Timeout interaktif (detik, default: 300)")

    # Aksi scraping
    parser.add_argument("--module", type=str, default="verifikasi_naskah", choices=["verifikasi_naskah", "pembuatan_naskah_keluar", "surat_masuk", "surat_keluar", "disposisi", "naskah_dinas", "arsip_aktif"], help="Modul target")
    parser.add_argument("--pages", type=int, default=1, help="Jumlah halaman")
    parser.add_argument("--search", type=str, help="Filter kata kunci pencarian")
    parser.add_argument("--no-deep", action="store_true", help="Lewati ekstraksi halaman detail (hanya ambil tabel index)")
    parser.add_argument("--download", action="store_true", help="Otomatis unduh file lampiran PDF")
    parser.add_argument("--sync-db", action="store_true", help="Otomatis sinkronkan hasil ke database")
    parser.add_argument("--force-all", action="store_true", help="Paksa ambil detail seluruh naskah tanpa skip data lama (non-incremental)")
    parser.add_argument("--output", type=str, help="File path untuk ekspor JSON")

    args = parser.parse_args()

    # Route commands
    if args.list_profiles:
        await handle_list_profiles()
        return

    if args.add_profile:
        handle_add_profile(args)
        return

    if args.check_session:
        await handle_check_session(args.profile)
        return

    if args.login or args.otp or args.wait_otp:
        await handle_login(
            args.profile,
            otp_code=args.otp,
            wait_for_otp=args.wait_otp,
            otp_timeout=args.timeout,
        )
        return

    if args.interactive_seed:
        await handle_interactive_seed(args.profile, timeout=args.timeout)
        return

    # Scraping flow
    if args.all_profiles:
        profiles = srikandi_auth_manager.get_all_profiles()
        if not profiles:
            print("⚠️ Tidak ada profil akun yang ditemukan.")
            return
        for pid in profiles:
            await handle_scrape(args, profile_id=pid)
    else:
        await handle_scrape(args, profile_id=args.profile)


if __name__ == "__main__":
    asyncio.run(main())
