import sys
sys.path.insert(0, "/home/aseps/MCP/.venv/lib/python3.12/site-packages")
import fitz

pdf_path = "/home/aseps/MCP/workspace/Gdrive-sync/saran-masukan-daerah/output/processed/Prov_Kalimantan_Barat__Matriks_Saran_dan_Masukan_UU_Pemda_Prov._Kalbar_revisi_041125_pukul_10.40_(1).pdf"
doc = fitz.open(pdf_path)

print("=== HALAMAN 1 (HEADER 7 KOLOM) ===")
p0 = doc[0]
tabs0 = p0.find_tables()
if tabs0.tables:
    ext = tabs0[0].extract()
    for idx, r in enumerate(ext[:4]):
        print(f"R{idx}: {[c.replace(chr(10), ' ') if c else '' for c in r]}")

print("\n=== HALAMAN 20 (HEADER 5 KOLOM) ===")
p19 = doc[19]
tabs19 = p19.find_tables()
if tabs19.tables:
    ext = tabs19[0].extract()
    for idx, r in enumerate(ext[:5]):
        print(f"R{idx}: {[c.replace(chr(10), ' ') if c else '' for c in r]}")
