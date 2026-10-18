import sys
sys.path.insert(0, "/home/aseps/MCP/.venv/lib/python3.12/site-packages")
import fitz

pdf_path = "/home/aseps/MCP/workspace/Gdrive-sync/saran-masukan-daerah/output/processed/Prov_Kalimantan_Barat__Matriks_Saran_dan_Masukan_UU_Pemda_Prov._Kalbar_revisi_041125_pukul_10.40_(1).pdf"
doc = fitz.open(pdf_path)

for p_idx in range(19):
    page = doc[p_idx]
    tabs = page.find_tables()
    if tabs.tables:
        tab = tabs[0]
        # cetak col bboxes
        header_names = tab.header.names
        print(f"Hal {p_idx+1:02d}: col_count={tab.col_count}, headers={header_names}")
