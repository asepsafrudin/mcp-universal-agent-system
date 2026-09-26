#!/usr/bin/env python3
"""
colab_notebook_inspector.py — Inspeksi dan kontrol Colab Notebook `mcp_gpu_runtime.ipynb`.
"""
import os
import sys
import time
from pathlib import Path
from playwright.sync_api import sync_playwright

PROFILE_DIR = Path.home() / ".config" / "colab_browser_profile"
COLAB_NOTEBOOK_URL = "https://colab.research.google.com/drive/1I1btYHxfLp-NpHHYgrgupjAOTYn3Ev4A"

def inspect_colab():
    stealth_args = [
        "--disable-blink-features=AutomationControlled",
        "--no-sandbox",
        "--disable-dev-shm-usage",
        "--disable-infobars",
    ]
    user_agent = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36"

    print(f"🚀 Membuka Colab Notebook: {COLAB_NOTEBOOK_URL}...")
    with sync_playwright() as p:
        browser = p.chromium.launch_persistent_context(
            user_data_dir=str(PROFILE_DIR),
            headless=True,
            ignore_default_args=["--enable-automation"],
            args=stealth_args,
            user_agent=user_agent,
            viewport={"width": 1366, "height": 900},
        )
        page = browser.new_page()

        try:
            page.goto(COLAB_NOTEBOOK_URL, timeout=60000, wait_until="domcontentloaded")
            time.sleep(8)

            print(f"📄 Page title: {page.title()}")
            page.screenshot(path="/tmp/colab_view.png")

            # Extract cell texts
            cells = page.query_selector_all(".cell, .code-cell, .text-cell, colab-cell")
            print(f"📊 Jumlah cell terdeteksi di UI: {len(cells)}")

            # Check connect status
            connect_btn = page.query_selector("colab-connect-button, #connect")
            if connect_btn:
                print(f"🔌 Status Connect Button: {connect_btn.inner_text().strip().replace(chr(10), ' ')}")

            # Extract cell headers
            body_text = page.inner_text("body")
            headers = [l.strip() for l in body_text.splitlines() if l.strip().startswith("Cell") or "##" in l or "Ollama" in l or "Serena" in l or "Transformer" in l or "Hugging" in l or "Tunnel" in l]
            print("\n📋 STRUKTUR CELL TERDETEKSI DI COLAB:")
            for h in headers[:20]:
                print(f"  • {h}")

        except Exception as e:
            print(f"❌ Error: {e}")
        finally:
            browser.close()

if __name__ == "__main__":
    inspect_colab()
