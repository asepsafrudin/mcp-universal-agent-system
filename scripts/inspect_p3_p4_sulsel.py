import sys
sys.path.insert(0, "/home/aseps/MCP/.venv/lib/python3.12/site-packages")
import fitz

pdf_path = "/home/aseps/MCP/workspace/Gdrive-sync/saran-masukan-daerah/output/processed/Prov_Sulawesi_Selatan__Surat_Penyampaian_Usulan_UU_Pemda_-_Pemprov_Sulsel.pdf"
doc = fitz.open(pdf_path)

p2 = doc[2] # Hal 3
print("=== HALAMAN 3 (AWAL BATANG TUBUH) ===")
tabs = p2.find_tables()
if tabs.tables:
    tab = tabs[0]
    print("Col count:", tab.col_count)
    print("Header names:", tab.header.names)
    for idx, r in enumerate(tab.extract()):
        clean_r = [c.replace('\n', ' ') if c else '' for c in r]
        print(f"R{idx}: {clean_r}")

p3 = doc[3] # Hal 4
print("\n=== HALAMAN 4 ===")
tabs = p3.find_tables()
if tabs.tables:
    tab = tabs[0]
    print("Col count:", tab.col_count)
    print("Header names:", tab.header.names)
    for idx, r in enumerate(tab.extract()):
        clean_r = [c.replace('\n', ' ') if c else '' for c in r]
        print(f"R{idx}: {clean_r}")
