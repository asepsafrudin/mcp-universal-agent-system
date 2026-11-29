import sys
import time

from playwright.sync_api import sync_playwright

sys.path.insert(0, "/home/aseps/MCP/workspace/sikerja_kemendagri")
from sikerja_credentials import (  # noqa: E402
    SikerjaCredentialError,
    load_sikerja_credentials,
)

try:
    _kredensial = load_sikerja_credentials("ASEP")
except SikerjaCredentialError as exc:
    print(f"[FATAL] {exc}")
    raise SystemExit(2) from exc

username = _kredensial.username
password = _kredensial.password

def delete_test_records():
    print("Membuka browser untuk memeriksa dan menghapus data uji...", flush=True)
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page(ignore_https_errors=True)
        
        # Login
        print("Login ke SIKERJA...", flush=True)
        page.goto("https://sikerja.kemendagri.go.id/admin", wait_until="domcontentloaded", timeout=60000)
        page.fill("#nip", username)
        page.fill("#password", password)
        page.click("#btnlogin")
        time.sleep(4)
        
        # Ke halaman transaksi/home2
        print("Membuka https://sikerja.kemendagri.go.id/transaksi/home2 ...", flush=True)
        page.goto("https://sikerja.kemendagri.go.id/transaksi/home2", wait_until="domcontentloaded", timeout=60000)
        time.sleep(3)
        
        # Pastikan tab 'Tahap Belum diperiksa' aktif
        try:
            page.click("#tab_belum_diperiksa a")
            time.sleep(2)
        except Exception:
            pass
            
        page.wait_for_selector("#table_belum_diperiksa", timeout=10000)
        
        # Ambil daftar baris
        rows_data = page.evaluate("""() => {
            let res = [];
            $('#table_belum_diperiksa tbody tr').each(function() {
                let text = $(this).text().trim().replace(/\\s+/g, ' ');
                let delLink = $(this).find('a[onclick*="del"], button[onclick*="del"], a.btn-danger');
                let onclickStr = delLink.attr('onclick') || '';
                res.push({
                    text: text,
                    onclick: onclickStr,
                    hasDel: delLink.length > 0
                });
            });
            return res;
        }""")
        
        print(f"Total baris ditemukan di 'Tahap Belum diperiksa': {len(rows_data)}", flush=True)
        for idx, r in enumerate(rows_data):
            print(f"[{idx+1}] {r['text'][:90]} (Onclick: {r['onclick']})", flush=True)
            
        # Filter data uji
        test_rows = [r for r in rows_data if "[TEST UJI INJEKSI]" in r['text']]
        if not test_rows:
            print(">> STATUS: SIKERJA BERSIH. Tidak ada data uji tersisa di tabel transaksi/home2.", flush=True)
        else:
            print(f">> Ditemukan {len(test_rows)} baris data uji. Menghapus...", flush=True)
            for tr in test_rows:
                # Ekstrak ID dari onclick, contoh: del('11593535')
                onclick_str = tr['onclick']
                if "del('" in onclick_str:
                    item_id = onclick_str.split("del('")[1].split("')")[0]
                    print(f"Eksekusi penghapusan ID: {item_id}", flush=True)
                    # Panggil fungsi del langsung di browser
                    page.evaluate(f"window.del('{item_id}')")
                    time.sleep(1)
                    # Klik tombol Yes di dialog modal SweetAlert
                    page.locator('.swal2-confirm, button:has-text("Yes"), .modal button.btn-success, .confirm').first.click()
                    time.sleep(3)
                    print(f"ID {item_id} berhasil dihapus.", flush=True)
                    
            page.screenshot(path="/tmp/sikerja_bersih.png")
            print("Tangkapan layar akhir disimpan di /tmp/sikerja_bersih.png", flush=True)
            
        browser.close()
        print("Proses selesai.", flush=True)

if __name__ == "__main__":
    delete_test_records()
