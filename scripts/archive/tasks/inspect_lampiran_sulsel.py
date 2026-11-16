import sys
sys.path.insert(0, "/home/aseps/MCP/.venv/lib/python3.12/site-packages")
import fitz

pdf_path = "/home/aseps/MCP/workspace/Gdrive-sync/saran-masukan-daerah/output/processed/Prov_Sulawesi_Selatan__Surat_Penyampaian_Usulan_UU_Pemda_-_Pemprov_Sulsel.pdf"
doc = fitz.open(pdf_path)

print("=== INSPEKSI LAMPIRAN PEMBAGIAN URUSAN SULSEL (HAL 74 - 117) ===")

with open("/tmp/sulsel_lampiran_overview.txt", "w") as f:
    for p_idx in range(73, len(doc)):
        page = doc[p_idx]
        p_num = p_idx + 1
        f.write(f"\n{'='*60}\n=== HALAMAN {p_num} ===\n")
        
        # 1. Blocks teks
        blocks = page.get_text("blocks")
        f.write(f"Total blocks teks: {len(blocks)}\n")
        for b_idx, b in enumerate(blocks):
            # b: (x0, y0, x1, y1, text, block_no, block_type)
            b_text = b[4].strip()
            # Cek apakah footer barcode / bsre
            is_footer = any(kw in b_text for kw in ["ditandatangani secara elektronik", "BSrE", "Balai Sertifikasi Elektronik", "Dokumen ini telah"]) or b[1] > 550
            f_tag = " [FOOTER]" if is_footer else ""
            f.write(f"  B{b_idx:02d} (y0={b[1]:.1f}, y1={b[3]:.1f}){f_tag}: {repr(b_text[:80])}\n")
            
        # 2. Tabel
        tabs = page.find_tables()
        f.write(f"Total tabel: {len(tabs.tables)}\n")
        for t_idx, tab in enumerate(tabs.tables):
            ext = tab.extract()
            f.write(f"  Tab {t_idx} (cols={tab.col_count}, rows={len(ext)}):\n")
            for r_idx, r in enumerate(ext[:3]):
                clean_r = [c.replace('\n', ' ')[:35] if c else '' for c in r]
                f.write(f"    R{r_idx}: {clean_r}\n")

print("Dumped Lampiran overview to /tmp/sulsel_lampiran_overview.txt")
