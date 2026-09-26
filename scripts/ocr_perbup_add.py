#!/usr/bin/env python3
"""
ocr_perbup_add.py — Ekstraksi teks OCR dari PDF Perbup ADD No 1 Tahun 2026
"""

import subprocess
import os
import sys
import tempfile
from pathlib import Path

PDF_PATH = "/mnt/c/Users/aseps/OneDrive/Teguh Gasda/Perbup ADD No 1 Tahun 2026.pdf"
OUTPUT_DIR = Path("/home/aseps/MCP/storage/admin_data")
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
OUTPUT_TXT = OUTPUT_DIR / "perbup_add_1_2026_text.txt"

def ocr_pdf():
    print(f"📄 Menjalankan OCR pada: {PDF_PATH}")
    with tempfile.TemporaryDirectory() as tmpdir:
        # Convert PDF pages to PNG using pdftoppm (150 dpi for speed & quality)
        print("⚙️ Mengonversi halaman PDF ke gambar (pdftoppm)...")
        subprocess.run(
            ["pdftoppm", "-png", "-r", "150", PDF_PATH, f"{tmpdir}/page"],
            check=True
        )
        
        png_files = sorted(Path(tmpdir).glob("page-*.png"))
        print(f"🔍 Ditemukan {len(png_files)} halaman untuk di-OCR...")
        
        full_text = []
        for idx, img in enumerate(png_files):
            print(f"   [Halaman {idx+1}/{len(png_files)}] OCR...", end="\r", flush=True)
            res = subprocess.run(
                ["tesseract", str(img), "stdout", "-l", "ind+eng", "--psm", "6"],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True
            )
            page_text = res.stdout.strip()
            full_text.append(f"=== HALAMAN {idx+1} ===\n{page_text}\n")
        
        combined = "\n".join(full_text)
        with open(OUTPUT_TXT, "w", encoding="utf-8") as f:
            f.write(combined)
        
        print(f"\n✅ OCR Selesai! Disimpan ke: {OUTPUT_TXT} ({len(combined)} karakter)")

if __name__ == "__main__":
    ocr_pdf()
