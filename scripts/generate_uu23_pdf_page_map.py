#!/usr/bin/env python3
"""
Generate exact page mapping for UU No. 23 Tahun 2014 PDF (BPK RI - 460 pages).
Maps:
- Bab I s.d. XXVII -> start_page
- Pasal 1 s.d. 411 -> start_page
- Penjelasan Umum & Penjelasan Pasal 1 s.d. 411 -> start_page
- Lampiran 32 Bidang (Huruf A s.d. FF) -> start_page
"""

import os
import json
import re
import pypdf

PDF_PATH = "/home/aseps/MCP/storage/raw_documents/uu23_regulasi_pdf/UU_Nomor_23_Tahun_2014.pdf"
OUTPUT_MAP_PATH = "/home/aseps/MCP/storage/reports/uu23_pdf_page_map.json"

def generate_page_map():
    print(f"Reading PDF from: {PDF_PATH}")
    reader = pypdf.PdfReader(PDF_PATH)
    total_pages = len(reader.pages)
    print(f"Total pages: {total_pages}")

    # Step 1: Scan Batang Tubuh (Pages 1 to 212)
    bab_list = []
    pasal_list = []
    
    current_bab = {"nomor": "BAB I", "judul": "KETENTUAN UMUM", "page": 1}
    
    # Pre-extract text per page
    pages_text = [reader.pages[i].extract_text() or "" for i in range(total_pages)]

    # 1. Batang Tubuh scan (Pages 1 - 212, index 0 - 211)
    for p_idx in range(212):
        page_num = p_idx + 1
        text = pages_text[p_idx]
        
        # Check BAB
        bab_matches = re.finditer(r'(BAB\s+[IVXLCDM]+)\s*\n+\s*([^\n]+)', text, re.IGNORECASE)
        for bm in bab_matches:
            b_nomor = bm.group(1).strip().upper()
            b_judul = bm.group(2).strip().upper()
            # Hindari match duplikat
            if not any(b['nomor'] == b_nomor for b in bab_list):
                bab_item = {
                    "nomor": b_nomor,
                    "judul": b_judul,
                    "page": page_num
                }
                bab_list.append(bab_item)
                current_bab = bab_item

        # Check Pasal
        pasal_matches = re.finditer(r'Pasal\s+(\d+)', text, re.IGNORECASE)
        for pm in pasal_matches:
            p_num = int(pm.group(1))
            if 1 <= p_num <= 411:
                if not any(p['nomor'] == p_num for p in pasal_list):
                    pasal_list.append({
                        "nomor": p_num,
                        "label": f"Pasal {p_num}",
                        "page": page_num,
                        "bab": current_bab.get("nomor", "BAB I")
                    })

    pasal_list.sort(key=lambda x: x["nomor"])
    print(f"Found {len(bab_list)} BABs and {len(pasal_list)} Pasals in Batang Tubuh.")

    # 2. Penjelasan Scan (Pages 213 - 313, index 212 - 312)
    penjelasan_list = []
    penjelasan_umum = {"label": "I. UMUM", "page": 213}
    
    for p_idx in range(212, 313):
        page_num = p_idx + 1
        text = pages_text[p_idx]
        
        # Check Pasal Explanation
        p_matches = re.finditer(r'Pasal\s+(\d+)', text, re.IGNORECASE)
        for pm in p_matches:
            p_num = int(pm.group(1))
            if 1 <= p_num <= 411:
                if not any(p['nomor'] == p_num for p in penjelasan_list):
                    penjelasan_list.append({
                        "nomor": p_num,
                        "label": f"Penjelasan Pasal {p_num}",
                        "page": page_num
                    })

    penjelasan_list.sort(key=lambda x: x["nomor"])
    print(f"Found {len(penjelasan_list)} Pasal Explanations.")

    # 3. Lampiran Scan (Pages 314 - 460, index 313 - 459)
    lampiran_list = []
    
    # Daftar 32 Huruf Bidang
    for p_idx in range(313, total_pages):
        page_num = p_idx + 1
        text = pages_text[p_idx]
        
        # Match "PEMBAGIAN URUSAN PEMERINTAHAN BIDANG..." or "MATRIKS PEMBAGIAN URUSAN..." or "HURUF A..."
        bidang_matches = re.finditer(r'(BIDANG\s+([^\n]+)|MATRIKS\s+PEMBAGIAN\s+URUSAN\s+PEMERINTAHAN\s+BIDANG\s+([^\n]+)|HURUF\s+([A-Z]{1,2})\.\s*([^\n]+))', text, re.IGNORECASE)
        for bm in bidang_matches:
            raw_title = bm.group(0).strip()
            if len(raw_title) > 8 and not any(l['title'] == raw_title for l in lampiran_list):
                lampiran_list.append({
                    "title": raw_title,
                    "page": page_num
                })

    # Curate top segments for Smart TOC
    result = {
        "metadata": {
            "title": "UU Nomor 23 Tahun 2014 (BPK RI Authentic)",
            "total_pages": total_pages,
            "segments": {
                "batang_tubuh": {"start_page": 1, "end_page": 212, "total_pasal": len(pasal_list), "total_bab": len(bab_list)},
                "penjelasan": {"start_page": 213, "end_page": 313, "penjelasan_umum_page": 213, "penjelasan_pdp_page": 216},
                "lampiran": {"start_page": 314, "end_page": 460, "total_bidang": 32}
            }
        },
        "bab_list": bab_list,
        "pasal_list": pasal_list,
        "penjelasan_umum": penjelasan_umum,
        "penjelasan_list": penjelasan_list,
        "lampiran_list": lampiran_list
    }

    os.makedirs(os.path.dirname(OUTPUT_MAP_PATH), exist_ok=True)
    with open(OUTPUT_MAP_PATH, "w", encoding="utf-8") as f:
        json.dump(result, f, indent=2, ensure_ascii=False)

    print(f"Successfully generated page map at: {OUTPUT_MAP_PATH}")

if __name__ == "__main__":
    generate_page_map()
