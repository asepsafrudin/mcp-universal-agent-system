#!/usr/bin/env python3
"""
drive_folder_intervenor.py — Otomasi inspeksi folder Google Drive & Colab Notebook.
"""
import os
import sys
import time
from pathlib import Path
from playwright.sync_api import sync_playwright

PROFILE_DIR = Path.home() / ".config" / "colab_browser_profile"
DRIVE_FOLDER_URL = "https://drive.google.com/drive/folders/1CpdDercXS32DTf_owm2wAi4tlmgzaPQf"

def inspect_drive_folder():
    if not PROFILE_DIR.exists():
        print(f"❌ Profile dir {PROFILE_DIR} does not exist.")
        return

    stealth_args = [
        "--disable-blink-features=AutomationControlled",
        "--no-sandbox",
        "--disable-dev-shm-usage",
        "--disable-infobars",
        "--lang=id-ID,id,en-US,en",
    ]
    user_agent = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36"

    print(f"🔍 Membuka Google Drive folder: {DRIVE_FOLDER_URL}...")
    with sync_playwright() as p:
        browser = p.chromium.launch_persistent_context(
            user_data_dir=str(PROFILE_DIR),
            headless=True,
            ignore_default_args=["--enable-automation"],
            args=stealth_args,
            user_agent=user_agent,
            viewport={"width": 1280, "height": 800},
        )
        page = browser.new_page()
        page.add_init_script("""
            Object.defineProperty(navigator, 'webdriver', {
                get: () => undefined
            });
            window.chrome = { runtime: {}, loadTimes: function() {}, csi: function() {}, app: {} };
        """)

        try:
            page.goto(DRIVE_FOLDER_URL, timeout=60000, wait_until="domcontentloaded")
            time.sleep(5)
            
            print(f"📄 Page title: {page.title()}")
            print(f"🔗 Current URL: {page.url}")
            
            # Check if login redirected
            if "accounts.google.com" in page.url:
                print("🔒 Terdeteksi pengalihan ke login page Google.")
                page.screenshot(path="/tmp/gdrive_login.png")
                browser.close()
                return

            # Save screenshot for debugging
            page.screenshot(path="/tmp/gdrive_folder.png")
            print("📸 Screenshot disimpan di /tmp/gdrive_folder.png")

            # Look for file items
            time.sleep(3)
            items = page.query_selector_all("[data-id], [role='row'], [role='gridcell'], div[data-target='item']")
            print(f"📊 Ditemukan {len(items)} elemen potensial di halaman.")
            
            # Extract text from main view
            body_text = page.inner_text("body")
            print("\n--- RINGKASAN TEKS HALAMAN ---")
            for line in body_text.splitlines()[:35]:
                if line.strip():
                    print("  ", line.strip())
            print("------------------------------\n")

        except Exception as e:
            print(f"❌ Error during automation: {e}")
        finally:
            browser.close()

if __name__ == "__main__":
    inspect_drive_folder()
