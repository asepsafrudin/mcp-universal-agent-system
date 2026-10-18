import os
import sys
sys.path.insert(0, "/home/aseps/MCP/.venv/lib/python3.12/site-packages")
import fitz

pdf_path = "/home/aseps/MCP/workspace/Gdrive-sync/saran-masukan-daerah/output/processed/Prov_Kalimantan_Barat__Bagi_20250519112757SURAT_SEKDA_TTG_SARAN_DAN_MASUKAN_UU_23_TAHUN_2014.pdf"
doc = fitz.open(pdf_path)

print("=== HALAMAN 11 - 13 DETAILED ===")
for p_no in range(10, 13):
    print(f"\n--- HALAMAN {p_no+1} ---")
    t = doc[p_no].find_tables().tables[0]
    for r_idx, r in enumerate(t.extract()):
        clean_r = [c.replace("\n", " ").strip() if c else "" for c in r]
        print(f"R{r_idx}: {clean_r}")
