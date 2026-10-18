import sys
sys.path.insert(0, "/home/aseps/MCP/.venv/lib/python3.12/site-packages")
import fitz

pdf_path = "/home/aseps/MCP/workspace/Gdrive-sync/saran-masukan-daerah/output/processed/Prov_Sulawesi_Selatan__Surat_Penyampaian_Usulan_UU_Pemda_-_Pemprov_Sulsel.pdf"
doc = fitz.open(pdf_path)

for p_num in [3, 10, 25, 50, 73]:
    page = doc[p_num - 1]
    tabs = page.find_tables()
    if tabs.tables:
        tab = tabs[0]
        print(f"Hal {p_num}: col_count={tab.col_count}")
        # print header x ranges
        for c_idx, cell in enumerate(tab.rows[0].cells):
            if cell:
                print(f"  Col {c_idx} bbox: ({cell[0]:.1f}, {cell[2]:.1f})")
