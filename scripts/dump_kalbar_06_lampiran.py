import sys
sys.path.insert(0, "/home/aseps/MCP/.venv/lib/python3.12/site-packages")
import fitz

pdf_path = "/home/aseps/MCP/workspace/Gdrive-sync/saran-masukan-daerah/output/processed/Prov_Kalimantan_Barat__Matriks_Saran_dan_Masukan_UU_Pemda_Prov._Kalbar_revisi_041125_pukul_10.40_(1).pdf"
doc = fitz.open(pdf_path)

# Ekstrak semua baris pada Hal 20-44
rows_p20_44 = []
for p_idx in range(19, len(doc)):
    page = doc[p_idx]
    tabs = page.find_tables()
    if tabs.tables:
        t = tabs[0].extract()
        for r_idx, r in enumerate(t):
            if r_idx == 0 and any('SUB URUSAN' in str(c).upper() for c in r if c):
                continue
            clean_r = [c.strip() if c else '' for c in r]
            if any(clean_r):
                rows_p20_44.append((p_idx + 1, r_idx, clean_r))

print(f"Total baris non-header pada Hal 20-44: {len(rows_p20_44)}")

with open("/tmp/kalbar_06_p20_44_dump.txt", "w") as f:
    for page_num, r_idx, r in rows_p20_44:
        f.write(f"--- Hal {page_num} R{r_idx} ---\n")
        f.write(f"  Col0 (NO): {repr(r[0])}\n")
        f.write(f"  Col1 (SUB URUSAN): {repr(r[1])}\n")
        f.write(f"  Col2 (PUSAT): {repr(r[2]) if len(r)>2 else ''}\n")
        f.write(f"  Col3 (PROV): {repr(r[3]) if len(r)>3 else ''}\n")
        f.write(f"  Col4 (KABKOT): {repr(r[4]) if len(r)>4 else ''}\n\n")

print("Dumped to /tmp/kalbar_06_p20_44_dump.txt")
