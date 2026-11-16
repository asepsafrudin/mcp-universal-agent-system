import sys
sys.path.insert(0, "/home/aseps/MCP/.venv/lib/python3.12/site-packages")
import fitz

pdf_path = "/home/aseps/MCP/workspace/Gdrive-sync/saran-masukan-daerah/output/processed/Prov_Kalimantan_Barat__Matriks_Saran_dan_Masukan_UU_Pemda_Prov._Kalbar_revisi_041125_pukul_10.40_(1).pdf"
doc = fitz.open(pdf_path)
print(f"Total Halaman Dokumen 06: {len(doc)}")

for p in range(len(doc)):
    text = doc[p].get_text("text").strip()
    lines = [l.strip() for l in text.split("\n") if l.strip()]
    header_preview = " | ".join(lines[:3]) if lines else "KOSONG"
    tabs = doc[p].find_tables()
    tab_info = f"{len(tabs.tables)} tabel"
    if tabs.tables:
        t0 = tabs[0].extract()
        tab_info += f" (T0: {len(t0)} rows, {len(t0[0]) if t0 else 0} cols)"
    print(f"Hal {p+1:02d}: {tab_info} -> {header_preview[:120]}")
