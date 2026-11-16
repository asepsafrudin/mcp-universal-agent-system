import sys
sys.path.insert(0, "/home/aseps/MCP/.venv/lib/python3.12/site-packages")
import fitz

pdf_path = "/home/aseps/MCP/workspace/Gdrive-sync/saran-masukan-daerah/output/processed/Prov_Sulawesi_Selatan__Surat_Penyampaian_Usulan_UU_Pemda_-_Pemprov_Sulsel.pdf"
doc = fitz.open(pdf_path)

print("=== INSPEKSI BATANG TUBUH SULSEL (HALAMAN 3 - 74) ===")

bt_items = []
for p_idx in range(2, 74): # Hal 3 s/d 74 (0-indexed: 2 to 73)
    page = doc[p_idx]
    tabs = page.find_tables()
    if not tabs.tables:
        continue
    # Di Hal 74 ada 2 tabel, tabel 0 adalah BT, tabel 1 adalah Lampiran
    tab = tabs[0]
    ext = tab.extract()
    cells_bbox_list = tab.rows
    
    for r_idx, row in enumerate(ext):
        if r_idx == 0 and any('SUBSTANSI' in str(c).upper() for c in row if c):
            continue
        if r_idx == 1 and any('PERUBAHAN' in str(c).upper() for c in row if c):
            continue
            
        clean_r = [c.strip() if c else '' for c in row]
        if not any(clean_r):
            continue
            
        # Simpan raw row
        bt_items.append({
            "page": p_idx + 1,
            "r_idx": r_idx,
            "row": clean_r
        })

print(f"Total baris raw Batang Tubuh terdeteksi: {len(bt_items)}")

# Tampilkan sample 30 baris pertama dan analisis kolom
with open("/tmp/sulsel_bt_raw_dump.txt", "w") as f:
    for item in bt_items:
        f.write(f"--- Hal {item['page']} R{item['r_idx']} ---\n")
        for c_idx, c in enumerate(item['row']):
            if c:
                f.write(f"  Col{c_idx}: {repr(c)}\n")
        f.write("\n")

print("Dumped raw BT to /tmp/sulsel_bt_raw_dump.txt")
