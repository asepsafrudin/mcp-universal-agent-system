import sys
sys.path.insert(0, "/home/aseps/MCP/.venv/lib/python3.12/site-packages")
import fitz

pdf_path = "/home/aseps/MCP/workspace/Gdrive-sync/saran-masukan-daerah/output/processed/Prov_Kalimantan_Barat__Matriks_Saran_dan_Masukan_UU_Pemda_Prov._Kalbar_revisi_041125_pukul_10.40_(1).pdf"
doc = fitz.open(pdf_path)

print("=== DETAIL HALAMAN 20 - 44 (LAMPIRAN URUSAN KONKUREN) ===")
for p in range(19, len(doc)):
    tabs = doc[p].find_tables()
    print(f"\n--- HALAMAN {p+1} ---")
    if tabs.tables:
        ext = tabs[0].extract()
        for idx, r in enumerate(ext):
            clean_r = [c.replace('\n', ' ').strip() if c else '' for c in r]
            if any(clean_r):
                c0 = clean_r[0]
                c1 = clean_r[1][:50]
                c2 = clean_r[2][:35] if len(clean_r) > 2 else ''
                c3 = clean_r[3][:35] if len(clean_r) > 3 else ''
                c4 = clean_r[4][:35] if len(clean_r) > 4 else ''
                print(f"  R{idx:02d} [No:{c0}] Sub:{c1} | Pusat:{c2} | Prov:{c3} | KabKot:{c4}")
