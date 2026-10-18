import sys
sys.path.insert(0, "/home/aseps/MCP/.venv/lib/python3.12/site-packages")
import fitz

pdf_path = "/home/aseps/MCP/workspace/Gdrive-sync/saran-masukan-daerah/output/processed/Prov_Kalimantan_Barat__Matriks_Saran_dan_Masukan_UU_Pemda_Prov._Kalbar_revisi_041125_pukul_10.40_(1).pdf"
doc = fitz.open(pdf_path)

page = doc[1]
tabs = page.find_tables()
tab = tabs[0]
print("Batas x kolom (col_count = %d):" % tab.col_count)
# tab.header.x_ranges
for c in tab.header.names:
    print(" ", c)

# Cek sel di R5
for cell in tab.rows[5].cells:
    print("Cell bbox:", cell)

# Mari kita ekstrak teks berdasarkan kata-kata atau koordinat kotak sel
