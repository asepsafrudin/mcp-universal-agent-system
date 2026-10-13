import asyncio
import sqlite3
import json
from pathlib import Path
from playwright.async_api import async_playwright

import sys
sys.path.append("/home/aseps/MCP/core/mcp-unified")
from core.browser.srikandi.auth_manager import srikandi_auth_manager
from core.browser.srikandi.scraper import srikandi_scraper
from core.browser.srikandi.downloader import srikandi_downloader
from core.browser.srikandi.db_sync import srikandi_db_sync

DB_PATH = "/home/aseps/MCP/storage/admin_data/srikandi_korespondensi.db"

async def run_sync():
    print("Membaca database untuk record tanpa lampiran (local_file_path NULL atau kosong)...")
    with sqlite3.connect(DB_PATH) as conn:
        conn.row_factory = sqlite3.Row
        # Ambil 3 data teratas yang ada detail_url tapi belum ada lampiran lokal
        query = """
            SELECT * FROM srikandi_surat 
            WHERE detail_url IS NOT NULL 
              AND detail_url != ''
              AND (local_file_path IS NULL OR local_file_path = '')
            ORDER BY id DESC
        """
        rows = [dict(r) for r in conn.execute(query).fetchall()]
    
    if not rows:
        print("Tidak ada data yang perlu disinkronkan.")
        return

    print(f"Ditemukan {len(rows)} data index yang akan diproses detail dan unduh lampirannya...")
    
    profile_id = "default"
    session_file = f"/home/aseps/MCP/storage/admin_data/srikandi_sessions/session_{profile_id}.json"
    
    # Periksa dan perbarui sesi jika perlu
    print("Memeriksa status sesi Srikandi...")
    # Bypass strict checking and assume interactive-seed worked for now
    check = await srikandi_auth_manager.check_session_validity(profile_id)
    if not check.get("is_valid"):
        print("Peringatan: check_session_validity mengira sesi kadaluwarsa. Kita akan paksa lanjut karena Anda baru saja melakukan interactive-seed.")
    
    async with async_playwright() as p:
        browser, context = await srikandi_auth_manager.create_browser_context(p, profile_id=profile_id, headless=False)
        
        # Inisialisasi state sesi SPA dengan membuka /beranda sebentar
        dummy_page = await context.new_page()
        print("Inisialisasi sesi SPA...")
        await dummy_page.goto("https://srikandi.arsip.go.id/beranda", wait_until="domcontentloaded")
        await asyncio.sleep(2)
        await dummy_page.close()
        
        for r in rows:
            print(f"\n>> Memproses Naskah: {r.get('nomor_naskah') or r.get('nomor_surat')}")
            detail_url = r["detail_url"]
            print(f"URL: {detail_url}")
            
            # 1. Scrap detail (Hybrid API + DOM)
            print("Melakukan deep scraping (Hybrid API + DOM)...")
            detail_data = await srikandi_scraper._fetch_single_detail(context, detail_url)
            
            if not detail_data:
                print("Gagal scrape detail.")
                continue
                
            r.update(detail_data) # Gabungkan hasil scrap ke baris data
            
            urls = r.get("lampiran_urls", [])
            print(f"Ditemukan {len(urls)} S3 URLs untuk diunduh.")
            
            # 2. Unduh setiap lampiran (ambil yang pertama atau semua? Downloader kita sejauh ini hanya butuh 1 string URL per file)
            # Karena db schema lama mungkin hanya menyimpan 1 string local_file_path, kita akan unduh semuanya dan simpan path-nya digabung koma
            local_paths = []
            for url in urls:
                print(f"Mengunduh: {url[:80]}...")
                down_res = await srikandi_downloader.download_attachment_by_url(
                    url=url,
                    profile_id=profile_id,
                    nomor_naskah=r.get("nomor_naskah", "doc")
                )
                if down_res.get("success"):
                    local_paths.append(down_res.get("file_path"))
                    print(f"   [OK] Tersimpan di: {down_res.get('file_path')}")
                else:
                    print(f"   [GAGAL] {down_res.get('error')}")
                    
            r["local_file_path"] = ",".join(local_paths)
            
            # 3. Update Database via DB Sync
            print("Menyinkronkan hasil lengkap ke Database...")
            sync_res = srikandi_db_sync.sync_records([r], profile_id, r.get("module_source", "verifikasi_naskah"))
            print(f"PostgreSQL Updated: {sync_res.get('postgres_saved')}, SQLite Saved: {sync_res.get('sqlite_saved')}")
            
        await browser.close()
        print("\nSelesai!")

if __name__ == "__main__":
    asyncio.run(run_sync())
