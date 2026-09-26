#!/usr/bin/env python3
"""
list_drive_files.py — List file di folder Colab Notebooks dan identifikasi notebook runtime.
"""
import os
import sys
import time
from pathlib import Path
from playwright.sync_api import sync_playwright

PROFILE_DIR = Path.home() / ".config" / "colab_browser_profile"
DRIVE_FOLDER_URL = "https://drive.google.com/drive/folders/1CpdDercXS32DTf_owm2wAi4tlmgzaPQf"

def list_files():
    stealth_args = [
        "--disable-blink-features=AutomationControlled",
        "--no-sandbox",
        "--disable-dev-shm-usage",
        "--disable-infobars",
    ]
    user_agent = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36"

    with sync_playwright() as p:
        browser = p.chromium.launch_persistent_context(
            user_data_dir=str(PROFILE_DIR),
            headless=True,
            ignore_default_args=["--enable-automation"],
            args=stealth_args,
            user_agent=user_agent,
            viewport={"width": 1280, "height": 900},
        )
        page = browser.new_page()

        try:
            page.goto(DRIVE_FOLDER_URL, timeout=45000, wait_until="domcontentloaded")
            time.sleep(6)

            # Find all file rows / items
            elements = page.query_selector_all("div[data-target='item'], [role='row'], [data-id], div[role='gridcell']")
            print(f"📁 Ditemukan {len(elements)} elemen data di folder Drive.")

            files_found = []
            for el in elements:
                txt = el.inner_text().strip()
                data_id = el.get_attribute("data-id") or ""
                if txt:
                    lines = [l.strip() for l in txt.split("\n") if l.strip()]
                    for l in lines:
                        if ".ipynb" in l.lower() or "mcp" in l.lower() or "runtime" in l.lower() or "serena" in l.lower() or "gpu" in l.lower():
                            files_found.append((l, data_id))

            print("\n📋 DAFTAR FILE NOTEBOOK DI GOOGLE DRIVE:")
            seen = set()
            for name, did in files_found:
                if name not in seen and len(name) < 100:
                    seen.add(name)
                    print(f"  • {name} {' (ID: ' + did + ')' if did else ''}")

            # Also check text in page
            all_text = page.inner_text("body")
            ipynb_lines = [l.strip() for l in all_text.splitlines() if ".ipynb" in l.lower()]
            for l in ipynb_lines:
                if l not in seen and len(l) < 100:
                    seen.add(l)
                    print(f"  • {l}")

            page.screenshot(path="/tmp/gdrive_files_list.png")

        except Exception as e:
            print(f"❌ Error: {e}")
        finally:
            browser.close()

if __name__ == "__main__":
    list_files()
