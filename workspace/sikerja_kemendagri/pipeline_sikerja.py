import os
import json
import time
import argparse
import hashlib
from datetime import datetime, timezone, timedelta
from dotenv import load_dotenv
from playwright.sync_api import sync_playwright

def load_source_data(data_path):
    with open(data_path, "r") as f:
        data = json.load(f)
    values = data.get("values", [])
    if not values:
        return []
    
    # Define WIB (UTC+7)
    wib_tz = timezone(timedelta(hours=7))
    now_wib = datetime.now(wib_tz)
    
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
            
        if not uraian_tugas.strip():
            uraian_tugas = "Melaksanakan tugas kedinasan lain yang diberikan oleh atasan baik secara tertulis maupun lisan"
            
        if not mulai or not selesai:
            continue
            
        try:
            date_part, time_mulai = mulai.split(" ")
            _, time_selesai = selesai.split(" ")
            y, m, d = date_part.split("-")
            formatted_date = f"{d}-{m}-{y}"
            
            # Zero-pad time to enforce HH:MM format
            time_mulai = ":".join([p.zfill(2) for p in time_mulai.split(":")[:2]])
            time_selesai = ":".join([p.zfill(2) for p in time_selesai.split(":")[:2]])
            
            # Validate if the task end time has already passed
            record_time_str = f"{formatted_date} {time_selesai}"
            record_dt = datetime.strptime(record_time_str, "%d-%m-%Y %H:%M").replace(tzinfo=wib_tz)
            if record_dt > now_wib:
                print(f"Skipping future record: {record_time_str}")
                continue
            
            # Generate deterministic hash for indexing
            hash_str = f"{formatted_date}_{time_mulai}_{time_selesai}_{uraian_tugas}_{final_ket}"
            hash_id = hashlib.md5(hash_str.encode('utf-8')).hexdigest()[:8]
        except Exception as e:
            continue
            
        records.append({
            "hash_id": hash_id,
            "uraian_tugas": uraian_tugas,
            "tanggal": formatted_date,
            "jam_mulai": time_mulai,
            "jam_selesai": time_selesai,
            "keterangan": final_ket
        })
    return records

def fetch_sikerja_records(page):
    print("Fetching existing records from 'Tahap Belum diperiksa'...")
    page.goto("https://sikerja.kemendagri.go.id/transaksi/home2", wait_until="domcontentloaded", timeout=120000)
    
    try:
        page.click("#tab_belum_diperiksa a")
        page.wait_for_timeout(2000)
    except:
        pass
        
    page.wait_for_selector("#table_belum_diperiksa", state="attached")
    
    scraped_data = []
    while True:
        rows = page.locator("#table_belum_diperiksa tbody tr").all()
        for r in rows:
            tds = r.locator("td").all()
            if len(tds) < 8:
                continue
            
            tgl_mulai_raw = tds[1].inner_text().strip().replace('\xa0', ' ')
            if not tgl_mulai_raw:
                continue
                
            tgl_iso = tgl_mulai_raw.split()[0].strip()
            try:
                y, m, d = tgl_iso.split("-")
                tgl_formatted = f"{d}-{m}-{y}"
            except:
                tgl_formatted = tgl_iso
                
            scraped_data.append({
                "tanggal": tgl_formatted,
                "uraian_tugas": tds[3].inner_text().strip(),
                "keterangan": tds[4].inner_text().strip()
            })
            
        is_disabled = page.evaluate("$('#table_belum_diperiksa_next').hasClass('disabled')")
        if is_disabled:
            break
        else:
            page.evaluate("$('#table_belum_diperiksa_next a').click()")
            page.wait_for_timeout(2000)
            
    print(f"Extracted {len(scraped_data)} records from Sikerja.")
    return scraped_data

def get_missing_records(source_records, existing_records):
    missing = []
    scraped = existing_records.copy()
    
    # Load sync state
    state_path = "/home/aseps/MCP/workspace/sikerja_kemendagri/sikerja_sync_state.json"
    state = {}
    if os.path.exists(state_path):
        try:
            with open(state_path, "r") as f:
                state = json.load(f)
        except:
            pass
            
    for src in source_records:
        src_hash = src.get("hash_id", "")
        
        # First Layer: Check State DB
        if src_hash and src_hash in state and state[src_hash].get("status") == "SUCCESS":
            continue
            
        src_tgl = src.get("tanggal", "")
        src_ket = src.get("keterangan", "")
        
        found = False
        found_index = -1
        for j, sd in enumerate(scraped):
            if sd["tanggal"] == src_tgl and (src_ket[:30] in sd["keterangan"] or sd["keterangan"][:30] in src_ket):
                found = True
                found_index = j
                break
                
        if found:
            del scraped[found_index]
        else:
            missing.append(src)
            
    return missing

def check_server_status(page):
    try:
        res = page.request.get("https://sikerja.kemendagri.go.id/", ignore_https_errors=True, timeout=60000)
        return res.status == 200
    except:
        return False

def update_state(hash_id, record):
    state_path = "/home/aseps/MCP/workspace/sikerja_kemendagri/sikerja_sync_state.json"
    state = {}
    if os.path.exists(state_path):
        try:
            with open(state_path, "r") as f:
                state = json.load(f)
        except:
            pass
    state[hash_id] = {
        "status": "SUCCESS",
        "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
        "keterangan": record['keterangan']
    }
    with open(state_path, "w") as f:
        json.dump(state, f, indent=4)

def inject_records(page, records_to_inject):
    print(f"Starting injection for {len(records_to_inject)} records...")
    
    for i, record in enumerate(records_to_inject):
        print(f"\nInjecting [{i+1}/{len(records_to_inject)}]: {record['tanggal']} - {record['keterangan'][:30]}...")
        
        try:
            page.goto("https://sikerja.kemendagri.go.id/transaksi/home2", wait_until="domcontentloaded", timeout=120000)
            try:
                page.click("text=Tambah Data Kinerja", timeout=5000)
            except:
                page.evaluate("$('a[data-toggle=\"tab\"]:contains(\"Tambah Data Kinerja\")').click()")
            page.wait_for_timeout(2000)
            
            u_text = record['uraian_tugas']
            script = f"""() => {{
                let uVal = $('#urtug option').filter(function() {{ return $(this).text().includes('{u_text}'); }}).first().val();
                if(uVal) {{
                    $('#urtug').val(uVal).trigger('change');
                }} else {{
                    uVal = $('#urtug option').eq(1).val();
                    $('#urtug').val(uVal).trigger('change');
                }}
                return uVal;
            }}"""
            selected_val = page.evaluate(script)
            if not selected_val:
                print(f"(FAILED) Could not select Uraian Tugas for '{u_text}'")
                continue
            
            # Wait for ajax overlay
            page.wait_for_selector("#loadprosess", state="hidden", timeout=120000)
            
            # Fill form
            page.evaluate(f"""() => {{
                $('#tgl_mulai').val('{record['tanggal']}');
                $('#tgl_selesai').val('{record['tanggal']}');
                $('#jam_mulai').val('{record['jam_mulai']}');
                $('#jam_selesai').val('{record['jam_selesai']}');
            }}""")
            page.fill("textarea[name='ket_pekerjaan']", record['keterangan'])
            
            # Network Validation for Save
            page.wait_for_selector("#loadprosess", state="hidden", timeout=120000)
            try:
                with page.expect_response(lambda r: "add" in r.url and r.request.method == "POST", timeout=60000) as response_info:
                    page.evaluate("$('#btn_save').click()")
                if response_info.value.status == 200:
                    print("(SUCCESS) Data submitted to server.")
                    update_state(record['hash_id'], record)
                else:
                    print(f"(FAILED) Server responded with {response_info.value.status}.")
            except Exception as e:
                print(f"(FAILED) Network request error: {e}")
                
            time.sleep(3)
            
        except Exception as e:
            print(f"(FAILED) Error on UI operations: {e}")
            
        print("Waiting 4 seconds before next...")
        time.sleep(4)
        
        if not check_server_status(page):
            print("Server down. Pausing 10s...")
            time.sleep(10)

def main():
    load_dotenv()
    
    parser = argparse.ArgumentParser()
    parser.add_argument("--json", required=True, help="Path to source JSON data")
    args = parser.parse_args()
    
    source_data = load_source_data(args.json)
    print(f"Loaded {len(source_data)} records from source file.")
    
    username = os.environ.get("SIKERJA_USER_ASEP")
    password = os.environ.get("SIKERJA_PASSWORD_ASEP")
    
    if not username or not password:
        print("ERROR: Kredensial tidak ditemukan! Pastikan SIKERJA_USER_ASEP dan SIKERJA_PASSWORD_ASEP terisi di file .env")
        return
        
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(ignore_https_errors=True)
        page = context.new_page()
        
        if not check_server_status(page):
            print("Server is completely down. Aborting pipeline.")
            return
            
        print("Logging in...")
        page.goto("https://sikerja.kemendagri.go.id/admin", wait_until="domcontentloaded", timeout=120000)
        page.fill('#nip', username)
        page.fill('#password', password)
        page.click('#btnlogin')
        page.wait_for_url("**/dashboard/home1**", timeout=120000)
        print("Login successful.")
        
        existing_records = fetch_sikerja_records(page)
        missing_records = get_missing_records(source_data, existing_records)
        
        if not missing_records:
            print("All source records are already present in Sikerja! Nothing to inject.")
        else:
            print(f"Found {len(missing_records)} missing records. Starting injector...")
            inject_records(page, missing_records)
            
            print("\nRe-validating data after injection...")
            existing_records = fetch_sikerja_records(page)
            still_missing = get_missing_records(source_data, existing_records)
            
            print("\n--- FINAL PIPELINE REPORT ---")
            print(f"Total Source Records : {len(source_data)}")
            print(f"Total In Sikerja     : {len(source_data) - len(still_missing)}")
            print(f"Still Missing        : {len(still_missing)}")
            
        browser.close()

if __name__ == "__main__":
    main()
