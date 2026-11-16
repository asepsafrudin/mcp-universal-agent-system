import sys
sys.path.insert(0, "/home/aseps/MCP/.venv/lib/python3.12/site-packages")
import fitz

pdf_path = "/home/aseps/MCP/workspace/Gdrive-sync/saran-masukan-daerah/output/processed/Prov_Sulawesi_Selatan__Surat_Penyampaian_Usulan_UU_Pemda_-_Pemprov_Sulsel.pdf"
doc = fitz.open(pdf_path)

for p_num in range(73, 77):
    page = doc[p_num - 1]
    print(f"\n{'='*50}\n=== HALAMAN {p_num} ===")
    tabs = page.find_tables()
    print(f"Jumlah tabel: {len(tabs.tables)}")
    for t_idx, tab in enumerate(tabs.tables):
        print(f"--- Tabel {t_idx} (col_count={tab.col_count}) ---")
        print("Header names:", tab.header.names)
        ext = tab.extract()
        for r_idx, r in enumerate(ext):
            clean_r = [c.replace('\n', ' ')[:40] if c else '' for c in r]
            print(f"  R{r_idx}: {clean_r}")
    
    # Cetak teks di luar tabel bila ada
    print("--- TEKS NON-TABEL / BLOK ---")
    blocks = page.get_text("blocks")
    for b in blocks:
        b_text = b[4].strip().replace('\n', ' ')
        if "No" not in b_text and "SUBSTANSI" not in b_text and "URUSAN" not in b_text and len(b_text) > 20:
            print(f"  Block: {b_text[:80]}...")
