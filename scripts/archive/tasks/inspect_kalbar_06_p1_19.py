import sys
sys.path.insert(0, "/home/aseps/MCP/.venv/lib/python3.12/site-packages")
import fitz

pdf_path = "/home/aseps/MCP/workspace/Gdrive-sync/saran-masukan-daerah/output/processed/Prov_Kalimantan_Barat__Matriks_Saran_dan_Masukan_UU_Pemda_Prov._Kalbar_revisi_041125_pukul_10.40_(1).pdf"
doc = fitz.open(pdf_path)

print("=== DETAIL HALAMAN 1 - 19 (BATANG TUBUH) ===")
for p in range(19):
    tabs = doc[p].find_tables()
    print(f"\n--- HALAMAN {p+1} ---")
    if tabs.tables:
        ext = tabs[0].extract()
        for idx, r in enumerate(ext):
            clean_r = [c.replace('\n', ' ').strip() if c else '' for c in r]
            # jika baris ada isi non-kosong
            if any(clean_r):
                # tampilkan cuplikan
                c0 = clean_r[0]
                c1 = clean_r[1][:40]
                c2 = clean_r[2][:40]
                c4 = clean_r[4][:40] if len(clean_r) > 4 else ''
                print(f"  R{idx:02d} [No:{c0}] Sub:{c1} | Prob:{c2} | Rek:{c4}")
