import json
import time

from playwright.sync_api import sync_playwright

from sikerja_credentials import SikerjaCredentialError, load_sikerja_credentials

DATA_PATH = "/home/aseps/.gemini/antigravity-ide/brain/612f31b7-460c-4508-bc8d-c143c3a113de/.system_generated/steps/45/output.txt"

def load_data():
    with open(DATA_PATH, "r") as f:
        data = json.load(f)
    # values is a list of lists. First row is header.
    values = data.get("values", [])
    if not values:
        return []
    
    header = values[0]
    records = []
    for row in values[1:]:
        # row: [uraian_tugas, mulai, selesai, ket, perbaikan_ket]
        # Some rows might not have 5 elements, handle gracefully
        uraian_tugas = row[0] if len(row) > 0 else ""
        mulai = row[1] if len(row) > 1 else ""
        selesai = row[2] if len(row) > 2 else ""
        ket = row[3] if len(row) > 3 else ""
        perbaikan_ket = row[4] if len(row) > 4 else ket
        
        # We use perbaikan_ket as final description
        final_ket = perbaikan_ket if perbaikan_ket.strip() else ket
        if not final_ket.strip():
            final_ket = "Melaksanakan tugas kedinasan lain sesuai perintah pimpinan"
            
        # Parse date "2026-07-01 8:00:00"
        if not mulai or not selesai:
            continue
            
        try:
            date_part, time_mulai = mulai.split(" ")
            _, time_selesai = selesai.split(" ")
            # dd-mm-yyyy for Sikerja UI? Usually datepicker needs specific format.
            # Assuming date_part is yyyy-mm-dd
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

def check_server_status(page):
    try:
        # Check if login or dashboard is responsive
        response = page.request.get("https://sikerja.kemendagri.go.id/", ignore_https_errors=True, timeout=60000)
        if response.status != 200:
            print(f"Warning: Server status {response.status}")
            return False
        return True
    except Exception as e:
        print(f"Error checking server status: {e}")
        return False

def run_automation():
    records = load_data()
    print(f"Loaded {len(records)} records for processing.")
    
    # Load credentials (fail-closed: tanpa nilai default, tanpa hardcode)
    try:
        kredensial = load_sikerja_credentials("ASEP")
    except SikerjaCredentialError as exc:
        print(f"[FATAL] {exc}")
        raise SystemExit(2) from exc

    username = kredensial.username
    password = kredensial.password
    
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(viewport={"width": 1280, "height": 720}, ignore_https_errors=True)
        page = context.new_page()
        
        # Initial check
        if not check_server_status(page):
            print("Server is not ready. Aborting.")
            browser.close()
            return
            
        print("Logging in...")
        try:
            page.goto("https://sikerja.kemendagri.go.id/admin", wait_until="domcontentloaded", timeout=60000)
            page.fill("input[name='nip']", username)
            page.fill("input[name='password']", password)
            page.click("#btnlogin")
            page.wait_for_url("**/dashboard/home1**", timeout=60000)
            print("Login successful.")
        except Exception as e:
            print(f"Login failed: {e}")
            browser.close()
            return
            
        # Only process the 8 rows that failed validation (1-indexed from report)
        missing_indices = [3, 4, 6, 8, 12, 14, 24, 30]
        missing_indices_0 = [i-1 for i in missing_indices]
        
        for i, record in enumerate(records):
            if i not in missing_indices_0:
                continue
                
            print(f"\nProcessing record {i+1}/{len(records)}: {record['tanggal']} - {record['keterangan'][:30]}...")
            
            try:
                # Safe Navigation Protocol
                page.goto("https://sikerja.kemendagri.go.id/transaksi/home2/add", wait_until="domcontentloaded", timeout=120000)
                
                # Dynamic Dropdown Selection for Uraian Tugas
                u_text = record["uraian_tugas"]
                script = f"""() => {{
                let uVal = $('#urtug option').filter(function() {{ return $(this).text().includes('{u_text}'); }}).first().val();
                if(uVal) {{
                    $('#urtug').val(uVal).trigger('change');
                }} else {{
                    // Fallback to first available task if exact text not found
                    uVal = $('#urtug option').eq(1).val();
                    $('#urtug').val(uVal).trigger('change');
                }}
                return uVal;
                }}"""
                selected_val = page.evaluate(script)
                if not selected_val:
                    print(f"(FAILED) Could not select Uraian Tugas for '{u_text}'")
                    continue
                    
                # Wait for ajax overlay (assuming #loadprosess)
                try:
                    page.wait_for_selector("#loadprosess", state="hidden", timeout=10000)
                except:
                    pass # Ignore if not present or hidden fast
                    
                # Date and Time
                page.evaluate(f"""() => {{
                $('#tgl_mulai').val('{record['tanggal']}');
                $('#tgl_selesai').val('{record['tanggal']}');
                $('#jam_mulai').val('{record['jam_mulai']}');
                $('#jam_selesai').val('{record['jam_selesai']}');
                }}""")
                
                # Keterangan
                # Since textarea might not trigger validation if updated via val(), let's use fill
                page.fill("textarea[name='ket_pekerjaan']", record['keterangan'])
                
                # Ensure loadprosess overlay is gone before attempting to save
                # We do NOT use try..except here so it fails properly if it's stuck!
                page.wait_for_selector("#loadprosess", state="hidden", timeout=120000)
                
                # Submit and wait for the actual POST response to verify it's not overloaded
                try:
                    # The URL in Sikerja is /transaksi/home2/add
                    with page.expect_response(lambda r: "add" in r.url and r.request.method == "POST", timeout=60000) as response_info:
                        # Use JS evaluation to click bypassing UI interceptors if needed
                        page.evaluate("$('#btn_save').click()")
                    
                    response = response_info.value
                    if response.status == 200:
                        print("(SUCCESS) Data saved. Server responded 200 OK.")
                    else:
                        print(f"(FAILED) Server responded with {response.status} (Possible Overload).")
                except Exception as e:
                    print(f"(FAILED) Save request timed out or failed: {e}")
                
                # Wait for SweetAlert to process the UI update
                time.sleep(3)
                
            except Exception as e:
                print(f"(FAILED) Error processing record {i+1}: {e}")
                
            # Jeda 3-5 detik sesuai kesepakatan
            print("Waiting 4 seconds before next entry...")
            time.sleep(4)
            
            if not check_server_status(page):
                print("Server connection lost. Pausing...")
                time.sleep(10)
                
        browser.close()
        print("Automation complete.")

if __name__ == "__main__":
    run_automation()
