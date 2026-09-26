import sys
import asyncio
import json
from pathlib import Path
from playwright.async_api import async_playwright

sys.path.insert(0, '/home/aseps/MCP')
sys.path.insert(0, '/home/aseps/MCP/core/mcp-unified')

from core.browser.srikandi.auth_manager import srikandi_auth_manager, SRIKANDI_BASE_URL
from core.browser.srikandi.db_sync import srikandi_db_sync

async def fetch_full_index():
    beranda_url = f"{SRIKANDI_BASE_URL}/beranda"
    target_url = f"{SRIKANDI_BASE_URL}/pembuatan-naskah-keluar/verifikasi-naskah"
    
    print("🚀 Memulai ekstraksi indeks lengkap 265 naskah...")
    
    async with async_playwright() as p:
        browser, context = await srikandi_auth_manager.create_browser_context(p, profile_id="default", headless=False)
        page = await context.new_page()
        
        # 1. Init session
        print(f"1. Inisialisasi sesi di {beranda_url}...")
        await page.goto(beranda_url, wait_until="domcontentloaded", timeout=35000)
        await asyncio.sleep(3)
        
        # 2. Buka modul target
        print(f"2. Membuka {target_url}...")
        await page.goto(target_url, wait_until="domcontentloaded", timeout=40000)
        await asyncio.sleep(6)
        
        # 3. Baca Total Data target
        total_data_header = await page.evaluate('''() => {
            const bodyTxt = document.body.innerText;
            const match = bodyTxt.match(/Total\\s+Data\\s*:\\s*(\\d+)/i);
            return match ? parseInt(match[1]) : 265;
        }''')
        print(f"🎯 Target Total Data dari Header: {total_data_header} naskah")
        
        last_count = 0
        stagnant_turns = 0
        max_turns = 80
        
        for turn in range(1, max_turns + 1):
            # Cek jika ada tombol COBA LAGI (akibat server lag)
            retry_btn = page.locator('button:has-text("COBA LAGI"), button:has-text("Coba Lagi"), [role="button"]:has-text("COBA LAGI")').first
            if await retry_btn.is_visible(timeout=500):
                print(f"  ⚠️ Server sempat lag. Menekan tombol 'COBA LAGI' pada turn {turn}...")
                try:
                    await retry_btn.click()
                    await asyncio.sleep(5)
                    stagnant_turns = 0
                    continue
                except Exception:
                    pass

            # Hitung row count
            status = await page.evaluate('''() => {
                const rows = Array.from(document.querySelectorAll('table tr, .MuiTable-root tr, [role="row"]'));
                const validRows = [];
                let hasTrigger = false;
                let hasError = false;
                
                rows.forEach(r => {
                    const txt = r.innerText.trim();
                    if (txt.includes('Gulir ke bawah untuk memuat lebih banyak')) hasTrigger = true;
                    if (txt.includes('Gagal memuat data') || txt.includes('COBA LAGI')) hasError = true;
                    if (txt.length > 10 && !txt.includes('Cari Status') && !txt.includes('Gulir') && !txt.includes('Gagal') && !txt.startsWith('NO')) {
                        validRows.push(txt);
                    }
                });
                
                return {
                    count: validRows.length,
                    hasTrigger: hasTrigger,
                    hasError: hasError,
                    lastRow: validRows.length > 0 ? validRows[validRows.length - 1].replace(/\\n/g, ' | ').substring(0, 90) : ''
                };
            }''')
            
            curr_count = status.get("count", 0)
            has_trigger = status.get("hasTrigger", False)
            has_error = status.get("hasError", False)
            last_row = status.get("lastRow", "")
            
            print(f"[Turn {turn:02d}] Terkumpul: {curr_count}/{total_data_header} naskah | Trigger: {has_trigger} | Akhir: {last_row}")
            
            if curr_count >= total_data_header:
                print(f"🎉 SUKSES! Seluruh {curr_count} naskah dari {total_data_header} berhasil dimuat di DOM!")
                break
                
            if curr_count > last_count:
                stagnant_turns = 0
                last_count = curr_count
            else:
                stagnant_turns += 1
                if not has_trigger and not has_error and stagnant_turns >= 4:
                    print(f"Mencapai akhir data pada {curr_count} naskah.")
                    break
                elif stagnant_turns >= 8:
                    print(f"Data stabil pada {curr_count} naskah setelah 8x percobaan.")
                    break
            
            # Action: Scroll trigger & container
            trigger_loc = page.locator('text="Gulir ke bawah untuk memuat lebih banyak"').last
            if await trigger_loc.is_visible(timeout=500):
                try:
                    await trigger_loc.scroll_into_view_if_needed(timeout=1500)
                except Exception:
                    pass
                    
            await page.evaluate('''() => {
                window.scrollTo(0, document.body.scrollHeight);
                const containers = document.querySelectorAll('.MuiTableContainer-root, [class*="TableContainer"], [class*="table"], .overflow-auto, .overflow-y-auto');
                containers.forEach(c => c.scrollTop = c.scrollHeight);
            }''')
            
            await page.mouse.wheel(0, 2500)
            await asyncio.sleep(3.5)
            
        # Ekstraksi seluruh 265 baris terstruktur
        all_docs = await page.evaluate('''() => {
            const results = [];
            const rows = Array.from(document.querySelectorAll('table tr, .MuiTable-root tr, [role="row"]'));
            
            rows.forEach((tr, rIdx) => {
                const txt = tr.innerText.trim();
                if (!txt || txt.includes('Cari Status') || txt.includes('Gulir') || txt.includes('Gagal') || txt.startsWith('NO')) return;
                
                const cells = Array.from(tr.querySelectorAll('td, .MuiTableCell-body')).map(c => c.innerText.trim());
                if (cells.length < 3) return;
                
                const links = Array.from(tr.querySelectorAll('a, button[data-url]')).map(a => ({
                    text: a.innerText.trim() || a.getAttribute('title') || a.getAttribute('aria-label') || '',
                    href: a.href || a.getAttribute('data-url') || ''
                }));
                
                results.push({
                    index: results.length + 1,
                    cells: cells,
                    links: links,
                    nomor_naskah: cells.length >= 3 ? cells[2] : '',
                    tanggal_naskah: cells.length >= 2 ? cells[1] : '',
                    perihal: cells.length >= 4 ? cells[3] : '',
                    pengirim: cells.length >= 5 ? cells[4] : '',
                    status_disposisi: cells.length >= 6 ? cells[5] : '',
                    detail_url: links.length > 0 ? links[0].href : '',
                    raw_text: txt
                });
            });
            return results;
        }''')
        
        print(f"\n✅ Total naskah yang berhasil diekstraksi ke memori: {len(all_docs)}")
        
        # Simpan ke JSON Snapshot
        out_file = Path("/home/aseps/MCP/storage/admin_data/srikandi_verifikasi_all_rows.json")
        with open(out_file, "w", encoding="utf-8") as f:
            json.dump({"total": len(all_docs), "total_target": total_data_header, "records": all_docs}, f, indent=2, ensure_ascii=False)
        print(f"📄 Snapshot tersimpan di: {out_file}")
        
        # Sinkronkan ke SQLite
        import sqlite3
        conn = sqlite3.connect('/home/aseps/MCP/storage/admin_data/srikandi_korespondensi.db')
        cur = conn.cursor()
        
        # Pastikan kolom tabel lengkap
        cur.execute('''
            CREATE TABLE IF NOT EXISTS srikandi_surat (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                nomor_naskah TEXT UNIQUE,
                perihal TEXT,
                pengirim TEXT,
                penerima TEXT,
                tanggal_surat TEXT,
                status_disposisi TEXT,
                detail_url TEXT,
                scraped_at TEXT,
                profil_id TEXT
            )
        ''')
        
        saved_db = 0
        from datetime import datetime
        for doc in all_docs:
            if doc.get('nomor_naskah') or doc.get('detail_url'):
                cur.execute('''
                    INSERT INTO srikandi_surat 
                    (nomor_naskah, perihal, pengirim, penerima, tanggal_surat, status_disposisi, detail_url, scraped_at, profil_id)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(nomor_naskah) DO UPDATE SET
                        perihal=excluded.perihal,
                        pengirim=excluded.pengirim,
                        tanggal_surat=excluded.tanggal_surat,
                        status_disposisi=excluded.status_disposisi,
                        detail_url=excluded.detail_url,
                        scraped_at=excluded.scraped_at
                ''', (
                    doc.get('nomor_naskah', ''),
                    doc.get('perihal', ''),
                    doc.get('pengirim', ''),
                    'Tujuan',
                    doc.get('tanggal_naskah', ''),
                    doc.get('status_disposisi', ''),
                    doc.get('detail_url', ''),
                    datetime.now().isoformat(),
                    'default'
                ))
                saved_db += 1
                
        conn.commit()
        cur.execute('SELECT COUNT(*) FROM srikandi_surat')
        final_db_count = cur.fetchone()[0]
        print(f"💾 Sinkronisasi SQLite Sukses: {saved_db} baris diproses. Total records di SQLite sekarang: {final_db_count}")
        
        # Simpan tangkapan layar penuh
        await page.screenshot(path="/home/aseps/MCP/storage/admin_data/srikandi_verifikasi_full_265.png")
        print("📸 Screenshot lengkap tersimpan di: storage/admin_data/srikandi_verifikasi_full_265.png")
        
        await browser.close()

if __name__ == "__main__":
    asyncio.run(fetch_full_index())
