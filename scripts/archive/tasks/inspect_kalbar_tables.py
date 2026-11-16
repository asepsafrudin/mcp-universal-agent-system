import os
import sys
sys.path.insert(0, "/home/aseps/MCP/.venv/lib/python3.12/site-packages")
import fitz

pdf_path = "/home/aseps/MCP/workspace/Gdrive-sync/saran-masukan-daerah/output/processed/Prov_Kalimantan_Barat__Bagi_20250519112757SURAT_SEKDA_TTG_SARAN_DAN_MASUKAN_UU_23_TAHUN_2014.pdf"
doc = fitz.open(pdf_path)

print(f"Total halaman: {len(doc)}")

for p in range(len(doc)):
    page = doc[p]
    tabs = page.find_tables()
    n_tabs = len(tabs.tables)
    text_sample = page.get_text()[:150].replace("\n", " ")
    
    tab_info = ""
    if n_tabs > 0:
        tab_list = []
        for t_idx, t in enumerate(tabs.tables):
            ext = t.extract()
            rows = len(ext)
            cols = len(ext[0]) if rows > 0 else 0
            tab_list.append(f"T{t_idx}: {rows}r x {cols}c")
        tab_info = " | " + ", ".join(tab_list)
    
    print(f"Hal {p+1:02d}: {n_tabs} tabs{tab_info} | Text: {text_sample[:80]}")
