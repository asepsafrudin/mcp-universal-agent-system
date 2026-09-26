import sys
import os
import asyncio
import json
import sqlite3
import hashlib
import urllib.request
import urllib.parse
from pathlib import Path
from datetime import datetime
from playwright.async_api import async_playwright

sys.stdout.reconfigure(line_buffering=True)
sys.stderr.reconfigure(line_buffering=True)

_orig_print = print
def print(*args, **kwargs):
    kwargs.setdefault('flush', True)
    _orig_print(*args, **kwargs)

sys.path.insert(0, '/home/aseps/MCP')
sys.path.insert(0, '/home/aseps/MCP/core/mcp-unified')

try:
    from scripts.load_env import load_env
    load_env()
except Exception:
    pass

from core.browser.srikandi.auth_manager import srikandi_auth_manager, SRIKANDI_BASE_URL
from core.browser.srikandi.downloader import srikandi_downloader

LOG_FILE = Path("/home/aseps/MCP/storage/admin_data/batch_download.log")
LOG_FILE.parent.mkdir(parents=True, exist_ok=True)

def log(msg: str):
    ts = datetime.now().strftime("%H:%M:%S")
    line = f"[{ts}] {msg}"
    print(line)
    try:
        with open(LOG_FILE, "a", encoding="utf-8") as lf:
            lf.write(line + "\n")
    except Exception:
        pass

SNAPSHOT_FILE = Path("/home/aseps/MCP/storage/admin_data/srikandi_verifikasi_all_rows.json")
DB_PATH = Path("/home/aseps/MCP/storage/admin_data/srikandi_korespondensi.db")
DOCS_DIR = Path("/home/aseps/MCP/storage/documents/srikandi/default")
PROGRESS_FILE = Path("/home/aseps/MCP/storage/admin_data/download_progress.json")

def init_db():
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute('''
        CREATE TABLE IF NOT EXISTS srikandi_surat (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nomor_naskah TEXT,
            perihal TEXT,
            pengirim TEXT,
            penerima TEXT,
            tanggal_naskah TEXT,
            tanggal_surat TEXT,
            status_disposisi TEXT,
            detail_url TEXT,
            isi_ringkas TEXT,
            verifikator_json TEXT,
            penandatangan_json TEXT,
            linimasa_json TEXT,
            scraped_at TEXT,
            profil_id TEXT
        )
    ''')
    cur.execute('''
        CREATE TABLE IF NOT EXISTS srikandi_lampiran (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nomor_naskah TEXT,
            filename TEXT,
            file_type TEXT,
            file_size INTEGER,
            sha256 TEXT,
            local_path TEXT,
            download_url TEXT,
            downloaded_at TEXT
        )
    ''')
    
    # Periksa dan tambahkan kolom jika belum ada
    cur.execute('PRAGMA table_info(srikandi_surat)')
    existing_cols = [c[1] for c in cur.fetchall()]
    needed_cols = {
        'nomor_naskah': 'TEXT',
        'perihal': 'TEXT',
        'pengirim': 'TEXT',
        'penerima': 'TEXT',
        'tanggal_naskah': 'TEXT',
        'tanggal_surat': 'TEXT',
        'status_disposisi': 'TEXT',
        'detail_url': 'TEXT',
        'isi_ringkas': 'TEXT',
        'verifikator_json': 'TEXT',
        'penandatangan_json': 'TEXT',
        'linimasa_json': 'TEXT',
        'scraped_at': 'TEXT',
        'profil_id': 'TEXT'
    }
    for col, col_type in needed_cols.items():
        if col not in existing_cols:
            try:
                cur.execute(f'ALTER TABLE srikandi_surat ADD COLUMN {col} {col_type}')
            except Exception:
                pass

    conn.commit()
    conn.close()

def save_doc_to_db(doc_meta: dict, files: list):
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    
    # Check all existing columns in srikandi_surat
    cur.execute('PRAGMA table_info(srikandi_surat)')
    cols = [c[1] for c in cur.fetchall()]
    
    durl = doc_meta.get('detail_url', '')
    cur.execute('SELECT id FROM srikandi_surat WHERE detail_url = ?', (durl,))
    row = cur.fetchone()
    
    data_map = {
        'nomor_naskah': doc_meta.get('nomor_naskah', ''),
        'perihal': doc_meta.get('perihal', ''),
        'pengirim': doc_meta.get('pengirim', ''),
        'penerima': doc_meta.get('penerima', 'Tujuan'),
        'tanggal_naskah': doc_meta.get('tanggal_naskah', ''),
        'tanggal_surat': doc_meta.get('tanggal_naskah', ''),
        'status_disposisi': doc_meta.get('status_disposisi', 'Naskah Keluar'),
        'status_verifikasi': doc_meta.get('status_disposisi', 'Selesai'),
        'detail_url': durl,
        'isi_ringkas': doc_meta.get('isi_ringkas', ''),
        'ringkasan': doc_meta.get('isi_ringkas', ''),
        'verifikator_json': json.dumps(doc_meta.get('verifikator_list', []), ensure_ascii=False),
        'penandatangan_json': json.dumps(doc_meta.get('penandatangan_list', []), ensure_ascii=False),
        'linimasa_json': json.dumps(doc_meta.get('history_logs', []), ensure_ascii=False),
        'scraped_at': datetime.now().isoformat(),
        'profil_id': 'default',
        'profile_id': 'default',
        'module_source': 'verifikasi_naskah',
        'jenis_naskah': 'Naskah Keluar',
        'srikandi_id': durl
    }
    
    durl = doc_meta.get('detail_url', '')
    nomor = doc_meta.get('nomor_naskah', '')
    perihal = doc_meta.get('perihal', '')
    
    cur.execute('SELECT id FROM srikandi_surat WHERE (detail_url = ? AND detail_url != "") OR (nomor_naskah = ? AND perihal = ?)', (durl, nomor, perihal))
    row = cur.fetchone()
    
    if row:
        target_id = row[0]
        set_clauses = []
        vals = []
        for col in cols:
            if col in data_map and col != 'id':
                set_clauses.append(f"{col} = ?")
                vals.append(data_map[col])
        vals.append(target_id)
        cur.execute(f"UPDATE srikandi_surat SET {', '.join(set_clauses)} WHERE id = ?", vals)
    else:
        try:
            insert_cols = [col for col in cols if col in data_map and col != 'id']
            placeholders = ', '.join(['?'] * len(insert_cols))
            vals = [data_map[col] for col in insert_cols]
            cur.execute(f"INSERT INTO srikandi_surat ({', '.join(insert_cols)}) VALUES ({placeholders})", vals)
        except Exception:
            # Fallback update jika unique constraint triggered
            set_clauses = []
            vals = []
            for col in cols:
                if col in data_map and col != 'id':
                    set_clauses.append(f"{col} = ?")
                    vals.append(data_map[col])
            vals.extend([nomor, perihal])
            cur.execute(f"UPDATE srikandi_surat SET {', '.join(set_clauses)} WHERE nomor_naskah = ? AND perihal = ?", vals)
    
    for f in files:
        cur.execute('''
            INSERT INTO srikandi_lampiran 
            (nomor_naskah, filename, file_type, file_size, sha256, local_path, download_url, downloaded_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        ''', (
            doc_meta.get('nomor_naskah', ''),
            f.get('filename', ''),
            f.get('file_type', ''),
            f.get('file_size', 0),
            f.get('sha256', ''),
            f.get('local_path', ''),
            f.get('download_url', ''),
            datetime.now().isoformat()
        ))
    conn.commit()
    conn.close()

def direct_download_url(url: str, dest_path: Path) -> dict:
    try:
        dest_path.parent.mkdir(parents=True, exist_ok=True)
        req = urllib.request.Request(
            url,
            headers={
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
            }
        )
        with urllib.request.urlopen(req, timeout=30) as resp, open(dest_path, "wb") as out_f:
            data = resp.read()
            out_f.write(data)
            
        sha = hashlib.sha256(data).hexdigest()
        return {
            "success": True,
            "file_size": len(data),
            "sha256": sha,
            "local_path": str(dest_path)
        }
    except Exception as e:
        return {"success": False, "error": str(e)}

async def run_batch_download():
    init_db()
    
    if not SNAPSHOT_FILE.exists():
        log(f"❌ File snapshot {SNAPSHOT_FILE} tidak ditemukan!")
        return
        
    with open(SNAPSHOT_FILE, "r", encoding="utf-8") as f:
        snapshot_data = json.load(f)
        
    records = snapshot_data.get("records", [])
    total_records = len(records)
    log(f"📦 Total Dokumen untuk diproses: {total_records} naskah.")
    
    # Load progress
    done_ids = set()
    if PROGRESS_FILE.exists():
        try:
            with open(PROGRESS_FILE, "r") as pf:
                done_ids = set(json.load(pf).get("done_urls", []))
            log(f"⏩ Melanjutkan progress: {len(done_ids)} naskah sudah diproses sebelumnya.")
        except Exception:
            pass

    async with async_playwright() as p:
        browser, context = await srikandi_auth_manager.create_browser_context(p, profile_id="default", headless=False)
        
        # Init session
        beranda_page = await context.new_page()
        await beranda_page.goto(f"{SRIKANDI_BASE_URL}/beranda", wait_until="domcontentloaded")
        await asyncio.sleep(3)
        await beranda_page.close()
        
        page = await context.new_page()
        
        success_count = 0
        file_download_count = 0
        
        for idx, rec in enumerate(records, 1):
            nomor = rec.get("nomor_naskah", f"doc_{idx}")
            detail_url = rec.get("detail_url", "")
            
            if not detail_url or not detail_url.startswith("http"):
                log(f"[{idx}/{total_records}] ⚠️ Tidak ada detail_url untuk {nomor}, melewati...")
                continue
                
            if detail_url in done_ids:
                log(f"[{idx}/{total_records}] ⏭️ Naskah #{idx} ({nomor}) sudah selesai diproses.")
                continue
                
            log(f"\n[{idx}/{total_records}] 🔍 Membuka detail: {nomor}")
            log(f"   Perihal: {rec.get('perihal', '')[:70]}...")
            
            # Navigasi ke detail
            try:
                await page.goto(detail_url, wait_until="domcontentloaded", timeout=35000)
                await asyncio.sleep(4)
                
                # Deteksi jika token kadaluarsa & terlempar ke halaman login
                if "/auth/login" in page.url or "/login" in page.url or "auth" in page.url:
                    log(f"⚠️ Sesi/Token Kadaluarsa terdeteksi pada URL: {page.url}")
                    log("   Membuka form login & menunggu Anda memasukkan kredensial/OTP di layar...")
                    
                    # Coba auto-fill password jika di halaman login
                    try:
                        profile = srikandi_auth_manager.get_profile("default")
                        if profile and profile.username:
                            await page.locator('input[type="text"]').first.fill(profile.username)
                        if profile and profile.password:
                            await page.locator('input[type="password"]').first.fill(profile.password)
                    except Exception:
                        pass
                        
                    # Polling sampai login berhasil
                    start_wait = asyncio.get_event_loop().time()
                    reauthenticated = False
                    while (asyncio.get_event_loop().time() - start_wait) < 300: # 5 menit
                        await asyncio.sleep(3)
                        if "/auth/" not in page.url and ("/beranda" in page.url or "/pembuatan-naskah" in page.url or "/verifikasi-naskah" in page.url or "/dashboard" in page.url):
                            log(f"   ✅ Login Berhasil terdeteksi pada {page.url}!")
                            session_file = srikandi_auth_manager.get_session_file("default")
                            await context.storage_state(path=str(session_file))
                            log(f"   💾 Sesi baru disimpan ke {session_file}")
                            reauthenticated = True
                            await asyncio.sleep(2)
                            break
                            
                    if reauthenticated:
                        # Kembali ke detail target
                        log(f"   🔄 Membuka kembali detail target: {nomor}")
                        await page.goto(detail_url, wait_until="domcontentloaded", timeout=35000)
                        await asyncio.sleep(4)
                    else:
                        log(f"   ❌ Timeout menunggu login ulang untuk {nomor}, melewati...")
                        continue
                
                # Expand accordions
                accs = await page.locator('div:has-text("Daftar Verifikator"), div:has-text("Daftar Penandatangan"), div:has-text("Linimasa"), div:has-text("Daftar Riwayat")').all()
                for acc in accs:
                    try:
                        await acc.click(timeout=800)
                        await asyncio.sleep(0.3)
                    except Exception:
                        pass
                        
                # Ekstrak data detail DOM
                detail_data = await page.evaluate('''() => {
                    const res = {
                        isi_ringkas: '',
                        lampiran_cards: [],
                        direct_urls: [],
                        verifikator_list: [],
                        penandatangan_list: [],
                        history_logs: []
                    };
                    
                    // 1. Text card & Isi ringkas
                    document.querySelectorAll('div, p, span').forEach(el => {
                        const txt = el.innerText ? el.innerText.trim() : '';
                        if (txt.startsWith('Dalam Rangka') || txt.startsWith('Sehubungan') || txt.startsWith('Menindaklanjuti')) {
                            if (!res.isi_ringkas && txt.length > 20) res.isi_ringkas = txt;
                        }
                    });
                    
                    // 2. Lampiran & Dokumen Cards (DOCX / PDF / XLS)
                    document.querySelectorAll('.card, .MuiCard-root, [class*="lampiran" i], div:has(> svg)').forEach(card => {
                        const txt = card.innerText ? card.innerText.trim() : '';
                        if (txt.includes('.docx') || txt.includes('.pdf') || txt.includes('.doc') || txt.includes('.xlsx') || txt.includes('Lampiran')) {
                            const lines = txt.split('\\n').map(l => l.trim()).filter(Boolean);
                            const fileName = lines.find(l => l.includes('.') && (l.endsWith('.docx') || l.endsWith('.pdf') || l.endsWith('.doc') || l.endsWith('.xlsx'))) || lines[0] || 'Lampiran';
                            const linkEl = card.querySelector('a, div.cursor-pointer, button');
                            const href = (linkEl && linkEl.href) ? linkEl.href : '';
                            res.lampiran_cards.push({
                                filename: fileName,
                                download_url: href
                            });
                        }
                    });
                    
                    // 3. Links download
                    document.querySelectorAll('a[href*="download"], a[href*="pdf"], a[href*="docx"], a[href*="s3.arsip.go.id"], embed[src], iframe[src]').forEach(el => {
                        const src = el.href || el.src;
                        if (src && !src.startsWith('javascript:')) res.direct_urls.push(src);
                    });
                    
                    // 4. Verifikator & Penandatangan
                    const allTables = Array.from(document.querySelectorAll('table, .MuiTable-root'));
                    allTables.forEach(tbl => {
                        const tblText = tbl.innerText || '';
                        if (tblText.includes('Verifikator') || tblText.includes('Paraf') || tblText.includes('URUTAN')) {
                            const rows = tbl.querySelectorAll('tbody tr, tr');
                            rows.forEach(tr => {
                                const cells = Array.from(tr.querySelectorAll('td, th')).map(c => c.innerText.trim());
                                if (cells.length >= 2) res.verifikator_list.push(cells);
                            });
                        } else if (tblText.includes('Penandatangan') || tblText.includes('TTE')) {
                            const rows = tbl.querySelectorAll('tbody tr, tr');
                            rows.forEach(tr => {
                                const cells = Array.from(tr.querySelectorAll('td, th')).map(c => c.innerText.trim());
                                if (cells.length >= 2) res.penandatangan_list.push(cells);
                            });
                        }
                    });
                    
                    // 5. Linimasa
                    document.querySelectorAll('.timeline-item, .history-log, .log-item, .activity-item, [class*="timeline" i]').forEach(l => {
                        if (l.innerText.trim()) res.history_logs.push(l.innerText.trim());
                    });
                    
                    return res;
                }''')
                
                # Unduh file fisik
                safe_nomor = nomor.replace('/', '_').replace(' ', '_').replace(':', '')
                date_str = rec.get("tanggal_naskah", "")
                year = "2026"
                month = "09"
                if "2025" in date_str:
                    year = "2025"
                if "Januari" in date_str: month = "01"
                elif "Februari" in date_str: month = "02"
                elif "Maret" in date_str: month = "03"
                elif "April" in date_str: month = "04"
                elif "Mei" in date_str: month = "05"
                elif "Juni" in date_str: month = "06"
                elif "Juli" in date_str: month = "07"
                elif "Agustus" in date_str: month = "08"
                elif "September" in date_str: month = "09"
                elif "Oktober" in date_str: month = "10"
                elif "November" in date_str: month = "11"
                elif "Desember" in date_str: month = "12"
                
                doc_save_dir = DOCS_DIR / year / month / safe_nomor
                doc_save_dir.mkdir(parents=True, exist_ok=True)
                
                downloaded_files = []
                all_urls = list(set(detail_data.get("direct_urls", []) + [c.get("download_url") for c in detail_data.get("lampiran_cards", []) if c.get("download_url")]))
                
                # Unduh S3 Signed URLs langsung (Sangat Cepat)
                for u_idx, u in enumerate(all_urls, 1):
                    if u and u.startswith("http"):
                        # Extract extension
                        ext = ".pdf"
                        if ".docx" in u.lower(): ext = ".docx"
                        elif ".xlsx" in u.lower(): ext = ".xlsx"
                        elif ".doc" in u.lower(): ext = ".doc"
                        
                        fname = f"lampiran_{u_idx}{ext}"
                        target_file = doc_save_dir / fname
                        
                        d_res = direct_download_url(u, target_file)
                        if d_res.get("success"):
                            file_download_count += 1
                            downloaded_files.append({
                                "filename": fname,
                                "file_type": ext.replace('.', ''),
                                "file_size": d_res.get("file_size"),
                                "sha256": d_res.get("sha256"),
                                "local_path": d_res.get("local_path"),
                                "download_url": u
                            })
                            log(f"   📥 Berhasil unduh: {fname} ({d_res.get('file_size')} bytes)")
                        else:
                            log(f"   ⚠️ Direct download gagal: {d_res.get('error')}")

                # Gabungkan metadata & simpan ke SQLite
                full_meta = {
                    "nomor_naskah": nomor,
                    "perihal": rec.get("perihal", ""),
                    "pengirim": rec.get("pengirim", ""),
                    "tanggal_naskah": rec.get("tanggal_naskah", ""),
                    "status_disposisi": rec.get("status_disposisi", ""),
                    "detail_url": detail_url,
                    "isi_ringkas": detail_data.get("isi_ringkas", ""),
                    "verifikator_list": detail_data.get("verifikator_list", []),
                    "penandatangan_list": detail_data.get("penandatangan_list", []),
                    "history_logs": detail_data.get("history_logs", [])
                }
                
                save_doc_to_db(full_meta, downloaded_files)
                done_ids.add(detail_url)
                success_count += 1
                
                # Update progress JSON
                with open(PROGRESS_FILE, "w", encoding="utf-8") as pf:
                    json.dump({"done_count": len(done_ids), "done_urls": list(done_ids)}, pf, indent=2)
                    
                log(f"   💾 Tersimpan ke SQLite: {len(downloaded_files)} file lampiran terasosiasi.")
                
            except Exception as e:
                log(f"   ❌ Gagal memproses {nomor}: {e}")
                
            await asyncio.sleep(1.5)
            
        log("\n" + "="*50)
        log(f"🎉 BATCH DOWNLOAD SELESAI!")
        log(f"Total Dokumen Diproses: {success_count}/{total_records}")
        log(f"Total File Fisik Diunduh: {file_download_count}")
        log(f"Database Lokal: {DB_PATH}")
        log("="*50)
        
        await browser.close()

if __name__ == "__main__":
    asyncio.run(run_batch_download())
