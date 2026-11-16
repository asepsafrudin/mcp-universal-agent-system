import sys
sys.path.insert(0, "/home/aseps/MCP/.venv/lib/python3.12/site-packages")
import fitz

pdf_path = "/home/aseps/MCP/workspace/Gdrive-sync/saran-masukan-daerah/output/processed/Prov_Kalimantan_Barat__Matriks_Saran_dan_Masukan_UU_Pemda_Prov._Kalbar_revisi_041125_pukul_10.40_(1).pdf"
doc = fitz.open(pdf_path)

# Ekstrak semua baris tabel di Hal 1-19
rows_p1_19 = []
for p_idx in range(19):
    page = doc[p_idx]
    tabs = page.find_tables()
    if tabs.tables:
        t = tabs[0].extract()
        for r_idx, r in enumerate(t):
            # lewati header table
            if r_idx == 0 and any('SUBSTANSI' in str(c).upper() for c in r if c):
                continue
            if r_idx == 1 and any('PERUBAHAN' in str(c).upper() for c in r if c):
                continue
            
            clean_r = [c.strip() if c else '' for c in r]
            if any(clean_r):
                rows_p1_19.append((p_idx + 1, r_idx, clean_r))

print(f"Total baris non-header pada Hal 1-19: {len(rows_p1_19)}")

with open("/tmp/kalbar_06_p1_19_dump.txt", "w") as f:
    for page_num, r_idx, r in rows_p1_19:
        f.write(f"--- Hal {page_num} R{r_idx} ---\n")
        f.write(f"  Col0 (No): {repr(r[0])}\n")
        f.write(f"  Col1 (Substansi): {repr(r[1])}\n")
        f.write(f"  Col2 (Permasalahan): {repr(r[2])}\n")
        f.write(f"  Col3 (Prob2): {repr(r[3]) if len(r)>3 else ''}\n")
        f.write(f"  Col4 (Rekomendasi): {repr(r[4]) if len(r)>4 else ''}\n")
        f.write(f"  Col5 (Rek2): {repr(r[5]) if len(r)>5 else ''}\n")
        f.write(f"  Col6 (Keterangan): {repr(r[6]) if len(r)>6 else ''}\n\n")

print("Dumped to /tmp/kalbar_06_p1_19_dump.txt")
