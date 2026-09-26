#!/usr/bin/env python3
"""
scripts/run_srikandi_live.py — Eksekusi Langsung & Monitoring Terkontrol Ekstraksi SRIKANDI
"""

import os
import sys
import json
import asyncio
from datetime import datetime
from pathlib import Path

# Force unbuffered stdout/stderr
sys.stdout.reconfigure(line_buffering=True)
sys.stderr.reconfigure(line_buffering=True)

REPO_ROOT = Path(__file__).resolve().parents[1]
VENV_PYTHON = REPO_ROOT / ".venv" / "bin" / "python3"
if (sys.prefix == sys.base_prefix and not hasattr(sys, "real_prefix")) and VENV_PYTHON.exists():
    os.execv(str(VENV_PYTHON), [str(VENV_PYTHON), "-u"] + sys.argv)

sys.path.insert(0, str(REPO_ROOT))
sys.path.insert(0, str(REPO_ROOT / "core" / "mcp-unified"))

try:
    from scripts.load_env import load_env
    load_env()
except Exception:
    pass

from playwright.async_api import async_playwright
from core.browser.srikandi.auth_manager import srikandi_auth_manager, SRIKANDI_BASE_URL
from core.browser.srikandi.downloader import srikandi_downloader
from core.browser.srikandi.db_sync import srikandi_db_sync


async def main():
    profile_id = "default"
    session_file = srikandi_auth_manager.get_session_file(profile_id)
    target_url = f"{SRIKANDI_BASE_URL}/pembuatan-naskah-keluar/verifikasi-naskah"

    print("\n" + "=" * 75)
    print("🚀 MEMULAI EKSEKUSI TERKONTROL: EKSTRAKSI VERIFIKASI NASKAH SRIKANDI")
    print(f"⏰ Waktu Mulai : {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"👤 Profil Akun  : {profile_id}")
    print(f"🌐 Target URL   : {target_url}")
    print(f"📂 Session File : {session_file}")
    print("=" * 75 + "\n")

    if not session_file.exists():
        print("❌ Error: File sesi tidak ditemukan. Harap jalankan --interactive-seed terlebih dahulu.")
        return

    async with async_playwright() as p:
        print("[1/5] 🌐 Menginisialisasi Browser Context dengan Anti-Bot Stealth...")
        browser, context = await srikandi_auth_manager.create_browser_context(
            p, profile_id=profile_id, headless=True
        )
        page = await context.new_page()

        try:
            # 1. Buka Beranda untuk Inisialisasi Auth State
            print("[2/5] 🔄 Membuka /beranda untuk hidrasi sesi React SPA...")
            await page.goto(f"{SRIKANDI_BASE_URL}/beranda", wait_until="domcontentloaded", timeout=35000)
            await asyncio.sleep(3)
            print(f"      Status URL Beranda: {page.url}")

            # 2. Navigasi ke Halaman Target
            print("[3/5] 📑 Mengakses Halaman Verifikasi Naskah...")
            await page.goto(target_url, wait_until="domcontentloaded", timeout=40000)
            await asyncio.sleep(4)
            print(f"      URL Halaman Aktif : {page.url}")
            print(f"      Judul Halaman     : {await page.title()}")

            # 3. Ekstraksi Data Tabel Index
            print("[4/5] 🔍 Mengekstrak Baris Data Tabel...")
            from core.browser.srikandi.scraper import srikandi_scraper

            # Klik Hitung Total jika ada
            total_est = await srikandi_scraper._try_click_hitung_total(page)
            if total_est:
                print(f"      Estimasi Total Naskah: {total_est} dokumen")

            # Adjust page size ke 50 jika ada
            await srikandi_scraper._adjust_page_size(page, target_size=50)
            await asyncio.sleep(2)

            rows = await srikandi_scraper._extract_table_rows(page, module="verifikasi_naskah", profile_id=profile_id)
            print(f"      ✅ Berhasil mengekstrak {len(rows)} naskah pada halaman index!")

            # 4. Deep Crawling untuk Setiap Naskah
            print("\n[5/5] 🔬 Melakukan Deep Crawling untuk Ekstraksi Detail Naskah & Log Verifikasi...")
            for idx, r in enumerate(rows, 1):
                nomor = r.get("nomor_naskah") or f"Doc-{idx}"
                perihal = r.get("perihal") or "-"
                detail_url = r.get("detail_url")

                print(f"\n   [{idx}/{len(rows)}] 📄 Nomor Naskah : {nomor}")
                print(f"         Hal          : {perihal[:70]}...")
                print(f"         Asal/Pengirim: {r.get('pengirim') or '-'}")
                print(f"         Status       : {r.get('status_disposisi') or '-'}")

                if detail_url and detail_url.startswith("http"):
                    print(f"         🔎 Membuka Detail : {detail_url[:65]}...")
                    detail_data = await srikandi_scraper._fetch_single_detail(context, detail_url)
                    if detail_data:
                        r["detail_data"] = detail_data
                        fields = detail_data.get("dom_fields", {})
                        if fields:
                            print(f"            • Jenis Naskah : {fields.get('Jenis Naskah', '-')}")
                            print(f"            • Urgensi      : {fields.get('Tingkat Urgensi', '-')}")
                        verifs = detail_data.get("verifikator_list", [])
                        if verifs:
                            print(f"            • Verifikator  : {len(verifs)} pejabat terdaftar")
                        logs = detail_data.get("history_logs", [])
                        if logs:
                            print(f"            • Riwayat Log  : {len(logs)} catatan")
                        lampirans = detail_data.get("lampiran_urls", [])
                        if lampirans:
                            r["lampiran_urls"].extend(lampirans)
                            r["lampiran_urls"] = list(set(r["lampiran_urls"]))
                            print(f"            • Lampiran PDF : {len(lampirans)} file terdeteksi")

            # 5. Sinkronisasi ke Database
            print("\n" + "-" * 75)
            print("💾 MENYINKRONKAN HASIL KE DATABASE (PostgreSQL & SQLite)...")
            sync_res = srikandi_db_sync.sync_records(
                records=rows,
                profile_id=profile_id,
                module="verifikasi_naskah"
            )
            print(f"   • SQLite Database   : {sync_res.get('sqlite_saved')} baris tersimpan")
            print(f"   • PostgreSQL Arsip  : {sync_res.get('postgres_saved')} baris tersimpan")
            print("-" * 75)

            # Export JSON snapshot ke storage
            output_file = REPO_ROOT / "storage" / "admin_data" / f"srikandi_verifikasi_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
            with open(output_file, "w", encoding="utf-8") as f:
                json.dump({"total": len(rows), "timestamp": datetime.now().isoformat(), "data": rows}, f, indent=2, ensure_ascii=False)
            print(f"📄 Snapshot JSON tersimpan di : {output_file}")
            print("\n🎉 EKSEKUSI SCRAPING SELESAI DENGAN SUKSES!\n")

        except Exception as e:
            print(f"\n❌ Error selama eksekusi: {e}")
        finally:
            await context.close()
            await browser.close()


if __name__ == "__main__":
    asyncio.run(main())
