from playwright.sync_api import sync_playwright

from sikerja_credentials import load_sikerja_credentials

kredensial = load_sikerja_credentials("ASEP")
username = kredensial.username
password = kredensial.password

with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    page = browser.new_page(ignore_https_errors=True)
    page.goto("https://sikerja.kemendagri.go.id/admin")
    page.fill('#nip', username)
    page.fill('#password', password)
    page.click('#btnlogin')
    page.wait_for_url("**/dashboard/home1**")
    page.goto("https://sikerja.kemendagri.go.id/transaksi/home2")
    
    del_source = page.evaluate("String(window.del)")
    print("=== DEL FUNCTION SOURCE ===")
    print(del_source)
    browser.close()
