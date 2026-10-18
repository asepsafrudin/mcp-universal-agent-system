import sys
sys.path.insert(0, "/home/aseps/MCP/.venv/lib/python3.12/site-packages")
import fitz

pdf_path = "/home/aseps/MCP/workspace/Gdrive-sync/saran-masukan-daerah/output/processed/Prov_Sulawesi_Selatan__Surat_Penyampaian_Usulan_UU_Pemda_-_Pemprov_Sulsel.pdf"
doc = fitz.open(pdf_path)

with open("/tmp/sulsel_p78_117_summary.txt", "w") as f:
    for p_idx in range(77, len(doc)): # Hal 78 s/d 117
        page = doc[p_idx]
        p_num = p_idx + 1
        blocks = page.get_text("blocks")
        blocks.sort(key=lambda b: (b[1], b[0]))
        f.write(f"\n{'='*60}\n=== HALAMAN {p_num} ===\n")
        
        # Cek apakah ada tabel dengan isi
        tabs = page.find_tables()
        has_table_content = False
        if tabs.tables:
            for t_idx, tab in enumerate(tabs.tables):
                ext = tab.extract()
                non_empty = [r for r in ext if any(c.strip() for c in r if c and c.strip() not in ["NO", "SUB URUSAN", "PEMERINTAH PUSAT", "DAERAH PROVINSI", "DAERAH KABUPATEN/ KOTA", "-"])]
                if non_empty:
                    has_table_content = True
                    f.write(f"  [TABEL DENGAN ISI: {len(non_empty)} baris non-empty]\n")
                    for r in non_empty[:4]:
                        f.write(f"    TabRow: {[c.replace(chr(10), ' ')[:30] if c else '' for c in r]}\n")
        
        # Cetak teks narasi
        for b in blocks:
            text = b[4].strip()
            if b[1] < 55 and text.startswith("-") and text.endswith("-"): continue
            if b[1] > 545 and (text.isdigit() or "ditandatangani" in text or "BSrE" in text): continue
            if "Balai Sertifikasi" in text or "Dokumen ini telah" in text: continue
            
            # jika teks bukan cuma header kolom
            if text in ["NO", "SUB URUSAN", "PEMERINTAH PUSAT", "DAERAH PROVINSI", "DAERAH", "KABUPATEN/ KOTA", "-"]:
                continue
            f.write(f"  TEXT: {text[:100].replace(chr(10), ' ')}\n")

print("Dumped summary Hal 78-117 to /tmp/sulsel_p78_117_summary.txt")
