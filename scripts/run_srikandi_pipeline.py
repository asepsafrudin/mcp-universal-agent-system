#!/usr/bin/env python3
"""
scripts/run_srikandi_pipeline.py — Pipeline Lengkap & Otomatis Browser Agent SRIKANDI
"""

import os
import sys
import json
import asyncio
from datetime import datetime
from pathlib import Path

# Unbuffered stdout/stderr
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
from core.browser.srikandi.auth_manager import srikandi_auth_manager, SRIKANDI_BASE_URL, SRIKANDI_LOGIN_URL
from core.browser.srikandi.scraper import srikandi_scraper
from core.browser.srikandi.downloader import srikandi_downloader
from core.browser.srikandi.db_sync import srikandi_db_sync


async def main():
    profile_id = "default"
    target_module = "verifikasi_naskah"
    target_url = f"{SRIKANDI_BASE_URL}/pembuatan-naskah-keluar/verifikasi-naskah"

    print("\n" + "=" * 80)
    print("🚀 PIPELINE OTOMASI SRIKANDI: VERIFIKASI NASKAH KELUAR")
    print(f"⏰ Waktu Mulai : {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"👤 Profil Akun  : {profile_id}")
    print(f"🌐 Target Modul : {target_module} ({target_url})")
    print("=" * 80 + "\n")

    # 1. Periksa apakah file sesi sudah tersedia
    session_file = srikandi_auth_manager.get_session_file(profile_id)
    if not session_file.exists():
        print("[TAHAP 1/3] 🔐 Memverifikasi / Menyegarkan Sesi Login & OTP 30 Hari...")
        seed_res = await srikandi_auth_manager.seed_interactive_session(
            profile_id=profile_id,
            timeout_seconds=300
        )
        if not seed_res.get("success"):
            print(f"❌ Sesi tidak berhasil didapatkan: {seed_res.get('error')}")
            return
        print("   ✅ Sesi berhasil terotentikasi dan tersimpan!")
    else:
        print(f"[TAHAP 1/3] ⚡ Sesi profil '{profile_id}' telah tersimpan di {session_file.name}. Menggunakan sesi aktif!")

    # 2. Ekstraksi Data Tabel & Deep Detail
    print("\n[TAHAP 2/3] 🔍 Melakukan Ekstraksi Tabel Index & Deep Detail Naskah...")
    async with async_playwright() as p:
        browser, context = await srikandi_auth_manager.create_browser_context(
            p, profile_id=profile_id, headless=False
        )
        page = await context.new_page()

        try:
            print(f"   • Mengakses halaman verifikasi naskah: {target_url}...")
            await page.goto(target_url, wait_until="domcontentloaded", timeout=45000)
            
            # Beri jeda ekstra karena server lambat
            print("   • Menunggu data tabel dimuat dari server Srikandi (8-10 detik)...")
            await asyncio.sleep(8)
            
            # Coba tunggu selector row
            try:
                await page.wait_for_selector("tbody tr:nth-child(2), .MuiTableBody-root tr:nth-child(2)", timeout=15000)
            except Exception:
                pass

            # Hitung total
            total_est = await srikandi_scraper._try_click_hitung_total(page)
            if total_est:
                print(f"   • Estimasi Total Naskah Terdaftar : {total_est} dokumen")

            # Adjust page size ke 50 jika ada
            await srikandi_scraper._adjust_page_size(page, target_size=50)
            await asyncio.sleep(4)

            rows = await srikandi_scraper._extract_table_rows(page, module=target_module, profile_id=profile_id)
            print(f"   • Total Baris Index Terekstrak : {len(rows)} dokumen valid")

            # Deep Crawling
            print("\n   🔬 Memulai Deep Crawling untuk Setiap Dokumen:")
            for idx, r in enumerate(rows, 1):
                nomor = r.get("nomor_naskah") or f"Doc-{idx}"
                perihal = r.get("perihal") or "-"
                detail_url = r.get("detail_url")

                print(f"\n      [{idx}/{len(rows)}] 📄 Dokumen: {nomor}")
                print(f"          Tanggal      : {r.get('tanggal_naskah') or '-'}")
                print(f"          Hal          : {perihal[:65]}...")
                print(f"          Asal/Pengirim: {r.get('pengirim') or '-'}")
                print(f"          Status       : {r.get('status_disposisi') or '-'}")

                if detail_url and detail_url.startswith("http"):
                    print(f"          🔎 Mengambil detail: {detail_url[:60]}...")
                    try:
                        detail_data = await srikandi_scraper._fetch_single_detail(context, detail_url)
                        if detail_data:
                            r["detail_data"] = detail_data
                            fields = detail_data.get("dom_fields", {})
                            if fields:
                                print(f"          • Jenis/Urgensi : {fields.get('Jenis Naskah', '-')} / {fields.get('Tingkat Urgensi', '-')}")
                            verifs = detail_data.get("verifikator_list", [])
                            if verifs:
                                print(f"          • Verifikator   : {len(verifs)} pejabat terdaftar")
                            logs = detail_data.get("history_logs", [])
                            if logs:
                                print(f"          • Riwayat Log   : {len(logs)} catatan")
                            lampirans = detail_data.get("lampiran_urls", [])
                            if lampirans:
                                r["lampiran_urls"].extend(lampirans)
                                r["lampiran_urls"] = list(set(r["lampiran_urls"]))
                                print(f"          • Lampiran PDF  : {len(lampirans)} file")
                    except Exception as e:
                        print(f"          ⚠️ Error detail fetch: {e}")

            # 3. Sinkronisasi Database
            print("\n[TAHAP 3/3] 💾 Menyinkronkan ke PostgreSQL & SQLite...")
            sync_res = srikandi_db_sync.sync_records(
                records=rows,
                profile_id=profile_id,
                module=target_module
            )
            print(f"   • SQLite srikandi_korespondensi.db : {sync_res.get('sqlite_saved')} baris tersimpan")
            print(f"   • PostgreSQL arsip.srikandi_surat  : {sync_res.get('postgres_saved')} baris tersimpan")

            # Simpan Snapshot JSON
            snapshot_file = REPO_ROOT / "storage" / "admin_data" / f"srikandi_verifikasi_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
            with open(snapshot_file, "w", encoding="utf-8") as f:
                json.dump({"total": len(rows), "timestamp": datetime.now().isoformat(), "records": rows}, f, indent=2, ensure_ascii=False)
            print(f"   • Snapshot JSON Tersimpan di       : {snapshot_file}")

            print("\n" + "=" * 80)
            print(f"🎉 PIPELINE SELESAI DENGAN SUKSES! Total {len(rows)} dokumen berhasil diproses.")
            print("=" * 80 + "\n")

        finally:
            await context.close()
            await browser.close()


if __name__ == "__main__":
    asyncio.run(main())
