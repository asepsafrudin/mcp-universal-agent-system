#!/usr/bin/env python3
"""
dump_colab_cells.py — Dump isi seluruh cell dari mcp_gpu_runtime.ipynb di Colab.
"""
import os
import sys
import time
from pathlib import Path
from playwright.sync_api import sync_playwright

PROFILE_DIR = Path.home() / ".config" / "colab_browser_profile"
COLAB_URL = "https://colab.research.google.com/drive/1I1btYHxfLp-NpHHYgrgupjAOTYn3Ev4A"

def dump_cells():
    stealth_args = ["--disable-blink-features=AutomationControlled", "--no-sandbox", "--disable-dev-shm-usage"]
    with sync_playwright() as p:
        browser = p.chromium.launch_persistent_context(
            user_data_dir=str(PROFILE_DIR),
            headless=True,
            args=stealth_args,
            viewport={"width": 1366, "height": 900},
        )
        page = browser.new_page()
        try:
            page.goto(COLAB_URL, timeout=60000, wait_until="domcontentloaded")
            time.sleep(6)
            
            # Extract monaco lines or code mirrors
            editors = page.query_selector_all(".monaco-editor, .view-lines")
            print(f"📊 Ditemukan {len(editors)} editor code cell di Colab.")
            
            for idx, ed in enumerate(editors):
                txt = ed.inner_text().strip()
                if txt:
                    print(f"\n--- [CELL #{idx+1}] ---")
                    print(txt[:300] + ("..." if len(txt) > 300 else ""))
                    
        except Exception as e:
            print(f"❌ Error: {e}")
        finally:
            browser.close()

if __name__ == "__main__":
    dump_cells()
