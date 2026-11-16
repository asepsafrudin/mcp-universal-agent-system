import os
import sys
sys.path.insert(0, "/home/aseps/MCP/.venv/lib/python3.12/site-packages")
import fitz

pdf_path = "/home/aseps/MCP/workspace/Gdrive-sync/saran-masukan-daerah/output/processed/Prov_Kalimantan_Barat__Bagi_20250519112757SURAT_SEKDA_TTG_SARAN_DAN_MASUKAN_UU_23_TAHUN_2014.pdf"
doc = fitz.open(pdf_path)

for p_no in [6, 7, 8, 9]: # Halaman fisik 7, 8, 9, 10
    print(f"\n================ HALAMAN {p_no+1} ================")
    t = doc[p_no].find_tables().tables[0]
    for r_idx, r in enumerate(t.extract()):
        print(f"--- R{r_idx} ---")
        for c_idx, c in enumerate(r):
            txt = c.replace("\n", " ").strip() if c else ""
            if txt:
                print(f"  Col {c_idx}: {txt}")
