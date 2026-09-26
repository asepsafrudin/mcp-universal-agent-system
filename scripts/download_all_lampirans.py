#!/usr/bin/env python3
"""
scripts/download_all_lampirans.py — Unduh Semua Lampiran Srikandi dari Snapshot JSON
"""

import sys
import os
import json
import urllib.request
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
SNAPSHOT_FILE = REPO_ROOT / "storage" / "admin_data" / "srikandi_verifikasi_20260915_145157.json"
TARGET_DIR = REPO_ROOT / "storage" / "documents" / "srikandi" / "default" / "2026" / "09"
TARGET_DIR.mkdir(parents=True, exist_ok=True)

def main():
    if not SNAPSHOT_FILE.exists():
        print(f"File snapshot {SNAPSHOT_FILE} tidak ditemukan.")
        return

    with open(SNAPSHOT_FILE, "r", encoding="utf-8") as f:
        data = json.load(f)

    records = data.get("records", [])
    print(f"Memproses {len(records)} naskah...")

    downloaded = 0
    for idx, r in enumerate(records, 1):
        nomor = r.get("nomor_naskah", f"Doc_{idx}").replace("/", "_").replace(" ", "_")
        urls = r.get("lampiran_urls", [])
        
        for u_idx, u in enumerate(urls, 1):
            if not u or not u.startswith("http"):
                continue

            # Tentukan ekstensi
            ext = ".pdf"
            if ".docx" in u.lower():
                ext = ".docx"
            elif ".xlsx" in u.lower():
                ext = ".xlsx"
            elif ".doc" in u.lower():
                ext = ".doc"

            filename = f"Naskah_{idx}_{nomor}_Lampiran_{u_idx}{ext}"
            out_file = TARGET_DIR / filename

            print(f"[{idx}/{len(records)}] Mengunduh: {filename}...")
            try:
                req = urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"})
                with urllib.request.urlopen(req, timeout=30) as resp:
                    content = resp.read()

                with open(out_file, "wb") as f_out:
                    f_out.write(content)

                print(f"      ✅ Berhasil: {len(content):,} bytes -> {out_file.name}")
                downloaded += 1
            except Exception as e:
                print(f"      ❌ Gagal: {e}")

    print(f"\n🎉 Selesai! Total {downloaded} file lampiran berhasil diunduh ke: {TARGET_DIR}")

if __name__ == "__main__":
    main()
