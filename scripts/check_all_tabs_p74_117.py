import sys
sys.path.insert(0, "/home/aseps/MCP/.venv/lib/python3.12/site-packages")
import fitz

pdf_path = "/home/aseps/MCP/workspace/Gdrive-sync/saran-masukan-daerah/output/processed/Prov_Sulawesi_Selatan__Surat_Penyampaian_Usulan_UU_Pemda_-_Pemprov_Sulsel.pdf"
doc = fitz.open(pdf_path)

# Cek struktur tabel di Hal 74 - 117
for p_idx in range(73, len(doc)):
    page = doc[p_idx]
    tabs = page.find_tables()
    p_num = p_idx + 1
    t_summary = []
    for t_idx, tab in enumerate(tabs.tables):
        ext = tab.extract()
        t_summary.append(f"T{t_idx}(r={len(ext)}, c={tab.col_count})")
    print(f"Hal {p_num:03d}: {len(tabs.tables)} tab: {', '.join(t_summary)}")
