#!/usr/bin/env python3
"""
scripts/reconstruct_sulsel_high_fidelity.py
---------------------------------------------
High-Fidelity Deterministic Extraction & Reconstruction untuk berkas:
Prov_Sulawesi_Selatan__Surat_Penyampaian_Usulan_UU_Pemda_-_Pemprov_Sulsel.pdf (117 Halaman)

Menerapkan 4 Prinsip Kanonik SKILL daerah-revision-extractor:
1. Rigid Grid Boundary Isolation (5 Kolom Batang Tubuh & 5 Kolom Urusan Konkuren)
2. Deterministic Coordinate Extraction (Bebas OCR, Native Vector Aware via pdfplumber & PyMuPDF)
3. Cross-Boundary Stitching (Penyambungan sel & baris terpotong antarhalaman)
4. Sektor Narasi/Kajian Integration (Pemisahan cerdas antara tabel dan catatan umum sektoral)
"""

import os
import re
import fitz
import pdfplumber

PDF_PATH = "/home/aseps/MCP/workspace/Gdrive-sync/saran-masukan-daerah/output/processed/Prov_Sulawesi_Selatan__Surat_Penyampaian_Usulan_UU_Pemda_-_Pemprov_Sulsel.pdf"
OUTPUT_MD = "/home/aseps/MCP/storage/reports/saran_masukan_daerah_extracted/08_Prov_Sulawesi_Selatan_Surat_Penyampaian_Usulan_UU_Pemda.md"

# Koordinat Batang Tubuh (Halaman 3 - 74)
COLS_BT = [66.5, 102.0, 378.3, 563.0, 740.0, 874.5]
SETTINGS_BT = {
    "vertical_strategy": "explicit",
    "explicit_vertical_lines": COLS_BT,
    "horizontal_strategy": "lines",
    "snap_tolerance": 3,
    "join_tolerance": 3,
}

# Koordinat Lampiran Konkuren (Halaman 74 - 117)
COLS_LAMP = [125.5, 158.5, 339.6, 535.1, 709.7, 882.5]
SETTINGS_LAMP = {
    "vertical_strategy": "explicit",
    "explicit_vertical_lines": COLS_LAMP,
    "horizontal_strategy": "lines",
    "snap_tolerance": 3,
    "join_tolerance": 3,
}

def clean_cell_text(text: str) -> str:
    """Bersihkan teks sel dan ganti newline dengan <br> untuk markdown table."""
    if not text:
        return ""
    lines = [l.strip() for l in text.split('\n') if l.strip()]
    cleaned = "<br>".join(lines)
    # Escape pipe characters
    cleaned = cleaned.replace("|", "/")
    return cleaned

def extract_bag_1_and_2(doc):
    """Ekstraksi Halaman 1 (Surat Pengantar) dan Halaman 2 (Saran Umum)."""
    p1_text = doc[0].get_text()
    p2_text = doc[1].get_text()
    return p1_text, p2_text

def extract_batang_tubuh(pdf):
    """Ekstraksi Matriks Batang Tubuh (Halaman 3 - 74) dengan Cross-Page Stitching."""
    stitched_rows = []
    
    for pno in range(2, 74): # Halaman 3 s/d 74 (0-indexed: 2..73)
        p = pdf.pages[pno]
        tab = p.extract_table(SETTINGS_BT)
        if not tab:
            continue
            
        # Filter header berulang
        rows = []
        for r in tab:
            if r[0] == 'No' and 'SUBSTANSI' in (r[1] or ''):
                continue
            rows.append(r)
            
        for r in rows:
            no_val = (r[0] or '').strip()
            substansi_val = (r[1] or '').strip()
            masalah_val = (r[2] or '').strip()
            usul_val = (r[3] or '').strip()
            ket_val = (r[4] or '').strip()
            
            if not any([no_val, substansi_val, masalah_val, usul_val, ket_val]):
                continue
                
            # Cek apakah baris ini kelanjutan baris sebelumnya
            is_continuation = False
            if not no_val and stitched_rows:
                # Jika bukan pembuka pasal baru atau bab baru
                if not any(substansi_val.startswith(k) for k in [
                    "BAB ", "Pasal ", "UNDANG-UNDANG", "Menimbang", "Mengingat", 
                    "Dengan Persetujuan", "Menetapkan", "Penambahan Pasal", "Paragraf "
                ]):
                    is_continuation = True
                    
            if is_continuation:
                prev = stitched_rows[-1]
                for c_idx in range(5):
                    txt_add = (r[c_idx] or '').strip()
                    if txt_add:
                        if prev[c_idx]:
                            prev[c_idx] = prev[c_idx] + "\n" + txt_add
                        else:
                            prev[c_idx] = txt_add
            else:
                stitched_rows.append([no_val, substansi_val, masalah_val, usul_val, ket_val])
                
    return stitched_rows

def build_markdown_table_bt(rows):
    """Format tabel batang tubuh ke markdown."""
    md_lines = []
    md_lines.append("| No | Substansi Undang-Undang | Permasalahan | Rekomendasi / Usul Perubahan | Keterangan |")
    md_lines.append("|:---:|:---|:---|:---|:---|")
    
    row_counter = 1
    for r in rows:
        no_str = r[0].strip() if r[0].strip() else str(row_counter)
        if not r[0].strip():
            row_counter += 1
        else:
            try:
                row_counter = int(no_str) + 1
            except ValueError:
                pass
                
        sub = clean_cell_text(r[1])
        masalah = clean_cell_text(r[2]) if r[2].strip() else "-"
        usul = clean_cell_text(r[3]) if r[3].strip() else "-"
        ket = clean_cell_text(r[4]) if r[4].strip() else "-"
        
        md_lines.append(f"| {no_str} | {sub} | {masalah} | {usul} | {ket} |")
        
    return "\n".join(md_lines)

print("Module prepared.")
