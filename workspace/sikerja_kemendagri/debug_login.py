import os
import time
from dotenv import load_dotenv
from playwright.sync_api import sync_playwright

load_dotenv("/home/aseps/MCP/workspace/sikerja_kemendagri/.env")
username = os.environ.get("SIKERJA_USER_ASEP")
password = os.environ.get("SIKERJA_PASSWORD_ASEP")

print("Starting debug login...", flush=True)
with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    context = browser.new_context(ignore_https_errors=True)
    page = context.new_page()
    
    print("Navigating to login page...", flush=True)
    page.goto("https://sikerja.kemendagri.go.id/admin", wait_until="domcontentloaded", timeout=60000)
    page.fill("#nip", username)
    page.fill("#password", password)
    print("Submitting login form...", flush=True)
    page.click("#btnlogin")
    
    time.sleep(5)
    print("Current URL:", page.url, flush=True)
    
    print("Navigating to transaksi/home2...", flush=True)
    page.goto("https://sikerja.kemendagri.go.id/transaksi/home2", wait_until="domcontentloaded", timeout=60000)
    print("Current URL after navigating to transaksi/home2:", page.url, flush=True)
    print("Title:", page.title(), flush=True)
    
    tab_elem = page.locator("#tab_belum_diperiksa").count()
    print("Found tab_belum_diperiksa:", tab_elem, flush=True)
    
    browser.close()
    print("Debug login finished successfully.", flush=True)
