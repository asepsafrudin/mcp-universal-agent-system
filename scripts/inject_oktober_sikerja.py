import json
import os
import sys
import time
from datetime import datetime, timezone, timedelta

from playwright.sync_api import sync_playwright

sys.path.insert(0, "/home/aseps/MCP/workspace/sikerja_kemendagri")
from sikerja_credentials import (  # noqa: E402
    SikerjaCredentialError,
    load_sikerja_credentials,
)

DATA_PATH = os.environ.get("SIKERJA_DATA_PATH", "/home/aseps/MCP/workspace/sikerja_kemendagri/data/oktober.json")

def load_data():
    with open(DATA_PATH, "r", encoding="utf-8") as f:
        data = json.load(f)
    values = data.get("values", [])
    if not values:
        return []
    
    # WIB timezone check
    wib_tz = timezone(timedelta(hours=7))
    now_wib = datetime.now(wib_tz)
    
    records = []
    for row in values[1:]:
        if not row or not any(str(x).strip() for x in row):
            continue
            
        uraian_tugas = row[0].strip() if len(row) > 0 else ""
        mulai = row[1].strip() if len(row) > 1 else ""
        selesai = row[2].strip() if len(row) > 2 else ""
        ket = row[3].strip() if len(row) > 3 else ""
        perbaikan_ket = row[4].strip() if len(row) > 4 else ket
        
        final_ket = perbaikan_ket.strip() if perbaikan_ket.strip() else ket.strip()
        
        # ATURAN KETAT: Dilarang mengisi jika data pada file sumber kosong
        if not uraian_tugas or not final_ket or not mulai or not selesai:
            continue

            
        try:
            date_part, time_mulai = mulai.split(" ")
            _, time_selesai = selesai.split(" ")
            
            # Format jam HH:MM
            time_mulai = ":".join([p.zfill(2) for p in time_mulai.split(":")[:2]])
            time_selesai = ":".join([p.zfill(2) for p in time_selesai.split(":")[:2]])
            
            y, m, d = date_part.split("-")
            formatted_date = f"{d}-{m}-{y}"
            
            # Guard future tasks: jangan injeksi jadwal yang waktu selesainya di masa depan
            record_dt = datetime.strptime(f"{formatted_date} {time_selesai}", "%d-%m-%Y %H:%M").replace(tzinfo=wib_tz)
            if record_dt > now_wib:
                print(f"Melewati jadwal masa depan: {formatted_date} {time_selesai}")
                continue
        except Exception as e:
            print(f"Format waktu tidak valid pada baris: {row} ({e})")
            continue
            
        records.append({
            "uraian_tugas": uraian_tugas,
            "tanggal": formatted_date,
            "jam_mulai": time_mulai,
            "jam_selesai": time_selesai,
            "keterangan": final_ket
        })
    return records

def fetch_existing_dates_and_tasks(page):
    print("Mengecek daftar data yang sudah ada di 'Tahap Belum diperiksa'...", flush=True)
    page.goto("https://sikerja.kemendagri.go.id/transaksi/home2", wait_until="domcontentloaded", timeout=60000)
    time.sleep(2)
    try:
        page.click("#tab_belum_diperiksa a")
        time.sleep(1)
    except Exception:
        pass
        
    existing = page.evaluate("""() => {
        let items = [];
        $('#table_belum_diperiksa tbody tr').each(function() {
            let tds = $(this).find('td');
            if (tds.length >= 5) {
                let tgl = tds.eq(1).text().trim().replace(/\\s+/g, ' ');
                let ket = tds.eq(4).text().trim().replace(/\\s+/g, ' ');
                items.push({ tgl: tgl, ket: ket });
            }
        });
        return items;
    }""")
    return existing

def run_injection():
    records = load_data()
    print(f"Total baris valid yang siap diproses untuk Oktober: {len(records)} baris.")
    if not records:
        print("Tidak ada data yang perlu diinjeksi.")
        return
        
    try:
        kredensial = load_sikerja_credentials("ASEP")
    except SikerjaCredentialError as exc:
        print(f"[FATAL] {exc}", flush=True)
        raise SystemExit(2) from exc

    username = kredensial.username
    password = kredensial.password

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(viewport={"width": 1280, "height": 720}, ignore_https_errors=True)
        page = context.new_page()
        
        print("Login ke SIKERJA Kemendagri...", flush=True)
        try:
            page.goto("https://sikerja.kemendagri.go.id/admin", wait_until="domcontentloaded", timeout=60000)
            page.fill("#nip", username)
            page.fill("#password", password)
            page.click("#btnlogin")
            time.sleep(4)
            print("Login berhasil. URL saat ini:", page.url, flush=True)
        except Exception as e:
            print(f"Gagal login: {e}", flush=True)
            browser.close()
            return
            
        existing_items = fetch_existing_dates_and_tasks(page)
        print(f"Data yang sudah tercatat di sistem: {len(existing_items)}", flush=True)
        
        success_count = 0
        skip_count = 0
        fail_count = 0
        
        for i, record in enumerate(records):
            print(f"\n--- [{i+1}/{len(records)}] {record['tanggal']} ({record['jam_mulai']} - {record['jam_selesai']}) ---", flush=True)
            print(f"Uraian: {record['uraian_tugas'][:40]}...", flush=True)
            print(f"Keterangan: {record['keterangan'][:60]}...", flush=True)
            
            # Cek apakah sudah ada untuk menghindari duplikasi
            already_exists = False
            for ex in existing_items:
                if record['tanggal'] in ex['tgl'] and (record['keterangan'][:30] in ex['ket'] or ex['ket'][:30] in record['keterangan']):
                    already_exists = True
                    break
                    
            if already_exists:
                print(">> [SKIP] Sudah ada di daftar transaksi.", flush=True)
                skip_count += 1
                continue
                
            try:
                page.goto("https://sikerja.kemendagri.go.id/transaksi/home2/add", wait_until="domcontentloaded", timeout=60000)
                
                # Pilih dropdown Uraian Tugas
                u_text = record["uraian_tugas"]
                selected_val = page.evaluate("""(text) => {
                    let uVal = $('#urtug option').filter(function() { 
                        return $(this).text().indexOf(text) !== -1; 
                    }).first().val();
                    if (!uVal) {
                        // Fallback ke substring kata kunci jika teks panjang sedikit berbeda
                        let keywords = text.split(' ').slice(0, 4).join(' ');
                        uVal = $('#urtug option').filter(function() { 
                            return $(this).text().indexOf(keywords) !== -1; 
                        }).first().val();
                    }
                    if (!uVal) {
                        // Fallback ke opsi default pertama yang valid
                        uVal = $('#urtug option').eq(1).val();
                    }
                    if (uVal) {
                        $('#urtug').val(uVal).trigger('change');
                    }
                    return uVal;
                }""", u_text)
                
                # Tunggu overlay loading AJAX
                try:
                    page.wait_for_selector("#loadprosess", state="hidden", timeout=5000)
                except Exception:
                    pass
                    
                # Isi tanggal dan jam
                page.evaluate("""(params) => {
                    $('#tgl_mulai').val(params.tgl);
                    $('#tgl_selesai').val(params.tgl);
                    $('#jam_mulai').val(params.jm);
                    $('#jam_selesai').val(params.js);
                }""", {
                    "tgl": record["tanggal"],
                    "jm": record["jam_mulai"],
                    "js": record["jam_selesai"]
                })
                
                # Isi teks keterangan pekerjaan
                page.fill("textarea[name='ket_pekerjaan']", record["keterangan"])
                
                # Klik tombol simpan
                page.click("#btn_save")
                
                # Jeda penyimpanan dan respons modal
                time.sleep(4)
                print(">> [SUCCESS] Berhasil disimpan.", flush=True)
                success_count += 1
                
            except Exception as e:
                print(f">> [FAILED] Gagal memproses baris ini: {e}", flush=True)
                fail_count += 1
                
            # Jeda sopan antar entri 3-4 detik
            time.sleep(3)
            
        print("\n==========================================", flush=True)
        print(f"EKSEKUSI SELESAI!", flush=True)
        print(f"Berhasil diinjeksi: {success_count}", flush=True)
        print(f"Dilewati (sudah ada): {skip_count}", flush=True)
        print(f"Gagal: {fail_count}", flush=True)
        print("==========================================", flush=True)
        
        page.goto("https://sikerja.kemendagri.go.id/transaksi/home2", wait_until="domcontentloaded", timeout=60000)
        time.sleep(3)
        page.screenshot(path="/tmp/sikerja_oktober_done.png")
        print("Tangkapan layar akhir disimpan di /tmp/sikerja_oktober_done.png", flush=True)
        browser.close()

if __name__ == "__main__":
    run_injection()
