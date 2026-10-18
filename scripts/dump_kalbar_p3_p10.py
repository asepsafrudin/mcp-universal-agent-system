import os
import sys
sys.path.insert(0, "/home/aseps/MCP/.venv/lib/python3.12/site-packages")
import fitz

pdf_path = "/home/aseps/MCP/workspace/Gdrive-sync/saran-masukan-daerah/output/processed/Prov_Kalimantan_Barat__Bagi_20250519112757SURAT_SEKDA_TTG_SARAN_DAN_MASUKAN_UU_23_TAHUN_2014.pdf"
doc = fitz.open(pdf_path)

print("=== INSPEKSI TABEL BATANG TUBUH (HALAMAN 3 - 10) ===")
for p in range(2, 10):
    page = doc[p]
    tabs = page.find_tables()
    print(f"\n--- HALAMAN {p+1} (Tabs: {len(tabs.tables)}) ---")
    for t_idx, t in enumerate(tabs.tables):
        ext = t.extract()
        for r_idx, r in enumerate(ext):
            clean_r = [c.replace("\n", " ").strip() if c else "" for c in r]
            # print first 40 chars of each cell
            r_summary = " | ".join([f"{c[:35]}..." if len(c) > 35 else c for c in clean_r])
            print(f"  R{r_idx:02d}: {r_summary}")
