import sys
sys.path.insert(0, "/home/aseps/MCP/.venv/lib/python3.12/site-packages")
import fitz

pdf_path = "/home/aseps/MCP/workspace/Gdrive-sync/saran-masukan-daerah/output/processed/Prov_Kalimantan_Barat__Matriks_Saran_dan_Masukan_UU_Pemda_Prov._Kalbar_revisi_041125_pukul_10.40_(1).pdf"
doc = fitz.open(pdf_path)

page = doc[1] # Hal 2
tabs = page.find_tables()
if tabs.tables:
    tab = tabs[0]
    print("Table bbox:", tab.bbox)
    print("Col bboxes:", tab.col_count)
    for idx, r in enumerate(tab.extract()):
        print(f"R{idx}:")
        for c_idx, c in enumerate(r):
            if c and c.strip():
                print(f"  Col {c_idx}: {c.strip()[:40]}...")
