#!/usr/bin/env python3
"""
scripts/audit_jatim_matriks_layout.py
-------------------------------------
Audit komprehensif struktur halaman, teks, dan tabel pada PDF:
Provinsi_Jawa_Timur__Matriks_Saran_dan_Masukan_UU_23_2014_Tentang_Pemda_(Prov_Jatim).pdf
"""

import os
import fitz
import json

PDF_PATH = "/home/aseps/MCP/workspace/Gdrive-sync/saran-masukan-daerah/output/processed/Provinsi_Jawa_Timur__Matriks_Saran_dan_Masukan_UU_23_2014_Tentang_Pemda_(Prov_Jatim).pdf"
OUT_AUDIT = "/home/aseps/MCP/storage/admin_data/jatim_pages_audit.json"

doc = fitz.open(PDF_PATH)
total_pages = len(doc)
print(f"Total Halaman PDF: {total_pages}")

pages_summary = []

for i in range(total_pages):
    page = doc[i]
    page_num = i + 1
    text = page.get_text()
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    
    # Deteksi tabel vs paragraf
    # Ciri tabel di PDF: adanya header kolom atau banyak baris pendek
    has_table_header = any("NO" in ln.upper() and ("PASAL" in ln.upper() or "URUSAN" in ln.upper() or "USULAN" in ln.upper()) for ln in lines[:10])
    
    pages_summary.append({
        "page": page_num,
        "line_count": len(lines),
        "char_count": len(text),
        "first_5_lines": lines[:5],
        "has_table_header": has_table_header
    })

with open(OUT_AUDIT, "w", encoding="utf-8") as f:
    json.dump({
        "total_pages": total_pages,
        "pages": pages_summary
    }, f, indent=2, ensure_ascii=False)

print(f"✅ Audit selesai, disimpan ke {OUT_AUDIT}")

# Print khusus untuk segmen yang disorot pengguna:
# Halaman 1 (surat pengantar)
# Halaman 57-58 (paragraf)
# Halaman 63-68 (paragraf)
# Halaman lainnya (tabel)
print("\n" + "=" * 60)
print("ANALISIS SEGMEN SPESIFIK:")
print("=" * 60)

for p_num in [1, 2, 3, 56, 57, 58, 59, 62, 63, 64, 68, 69, 70]:
    if p_num <= total_pages:
        info = pages_summary[p_num - 1]
        print(f"\nHalaman {p_num} (Lines: {info['line_count']}, Chars: {info['char_count']}):")
        for ln in info['first_5_lines']:
            print(f"  > {ln}")
