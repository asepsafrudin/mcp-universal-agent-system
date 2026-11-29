import json
import time
from playwright.sync_api import sync_playwright
import argparse

from sikerja_credentials import SikerjaCredentialError, load_sikerja_credentials

def get_credentials():
    """Ambil kredensial SIKERJA secara fail-closed (tanpa fallback hardcoded)."""
    kredensial = load_sikerja_credentials("ASEP")
    return {"username": kredensial.username, "password": kredensial.password}

DATA_PATH = "/home/aseps/.gemini/antigravity-ide/brain/612f31b7-460c-4508-bc8d-c143c3a113de/.system_generated/steps/45/output.txt"

def load_data():
    with open(DATA_PATH, "r") as f:
        data = json.load(f)
    values = data.get("values", [])
    if not values:
        return []
    
    records = []
    for row in values[1:]:
        uraian_tugas = row[0] if len(row) > 0 else ""
        mulai = row[1] if len(row) > 1 else ""
        selesai = row[2] if len(row) > 2 else ""
        ket = row[3] if len(row) > 3 else ""
        perbaikan_ket = row[4] if len(row) > 4 else ket
        
        final_ket = perbaikan_ket if perbaikan_ket.strip() else ket
        if not final_ket.strip():
            final_ket = "Melaksanakan tugas kedinasan lain sesuai perintah pimpinan"
            
        if not mulai or not selesai:
            continue
            
        try:
            date_part, time_mulai = mulai.split(" ")
            _, time_selesai = selesai.split(" ")
            y, m, d = date_part.split("-")
            formatted_date = f"{d}-{m}-{y}"
        except:
            continue
            
        records.append({
            "uraian_tugas": uraian_tugas,
            "tanggal": formatted_date,
            "jam_mulai": time_mulai,
            "jam_selesai": time_selesai,
            "keterangan": final_ket
        })
    return records

def main():
    source_data = load_data()
    print(f"Loaded {len(source_data)} records from {DATA_PATH} for validation.")
    
    try:
        creds = get_credentials()
    except SikerjaCredentialError as exc:
        print(f"[FATAL] {exc}")
        raise SystemExit(2) from exc
    
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(ignore_https_errors=True)
        page = context.new_page()
        
        print("Logging in...")
        page.goto("https://sikerja.kemendagri.go.id/admin", wait_until="domcontentloaded", timeout=120000)
        page.fill('#nip', creds["username"])
        page.fill('#password', creds["password"])
        page.click('#btnlogin')
        
        # Wait for navigation after login
        page.wait_for_url("**/dashboard/home1**", timeout=120000)
        print("Login successful.")
        
        # Go to transactions
        print("Fetching transactions table...")
        page.goto("https://sikerja.kemendagri.go.id/transaksi/home2", wait_until="domcontentloaded", timeout=120000)
        # The table might be hidden in a tab. Click the tab first.
        try:
            page.click("#tab_belum_diperiksa a")
            page.wait_for_timeout(2000) # give it a moment to render
        except Exception as e:
            print("Could not click tab:", e)
            
        page.wait_for_selector("#table_belum_diperiksa", state="attached")
        
        # We will loop through all pages by clicking the next button
        scraped_data = []
        
        while True:
            # Parse rows on current page
            rows = page.locator("#table_belum_diperiksa tbody tr").all()
            for r in rows:
                tds = r.locator("td").all()
                if len(tds) < 8:
                    continue
                    
                tgl_mulai_raw = tds[1].inner_text().strip().replace('\xa0', ' ')
                if not tgl_mulai_raw:
                    continue
                    
                tgl_mulai_parts = tgl_mulai_raw.split()
                if len(tgl_mulai_parts) > 0:
                    tgl_iso = tgl_mulai_parts[0].strip()
                    try:
                        y, m, d = tgl_iso.split("-")
                        tgl_formatted = f"{d}-{m}-{y}"
                    except:
                        tgl_formatted = tgl_iso
                else:
                    tgl_formatted = ""
                    
                uraian_tugas = tds[3].inner_text().strip()
                keterangan = tds[4].inner_text().strip()
                
                scraped_data.append({
                    "tanggal": tgl_formatted,
                    "uraian_tugas": uraian_tugas,
                    "keterangan": keterangan
                })
                
            # Check if there is a next page
            is_disabled = page.evaluate("$('#table_belum_diperiksa_next').hasClass('disabled')")
            if is_disabled:
                break
            else:
                # Use evaluate to click to bypass Playwright's visibility/tab checks
                page.evaluate("$('#table_belum_diperiksa_next a').click()")
                page.wait_for_timeout(2000) # Wait for ajax table load
                
        print(f"Extracted {len(scraped_data)} rows from 'Tahap Belum diperiksa'.")
        
        # Validation matching
        print("\n--- HASIL VALIDASI ---")
        matched = 0
        missing = 0
        
        for i, src in enumerate(source_data):
            src_tgl = src.get("tanggal", "")
            src_ket = src.get("keterangan", "")
            
            # Find match
            found = False
            found_index = -1
            for j, sd in enumerate(scraped_data):
                # Basic matching: date must match, and keterangan should be somewhat similar or exact
                if sd["tanggal"] == src_tgl and (src_ket[:30] in sd["keterangan"] or sd["keterangan"][:30] in src_ket):
                    found = True
                    found_index = j
                    break
                    
            if found:
                print(f"[OK] Baris {i+1}: {src_tgl} - {src_ket[:40]}... (Tersimpan)")
                matched += 1
                # Remove matched item to prevent duplicate matching
                del scraped_data[found_index]
            else:
                print(f"[FAILED] Baris {i+1}: {src_tgl} - {src_ket[:40]}... (TIDAK DITEMUKAN)")
                missing += 1
                
        print("\n--- RINGKASAN ---")
        print(f"Total Data Sumber : {len(source_data)}")
        print(f"Berhasil Validasi : {matched}")
        print(f"Gagal Validasi    : {missing}")
        
        browser.close()

if __name__ == "__main__":
    main()
