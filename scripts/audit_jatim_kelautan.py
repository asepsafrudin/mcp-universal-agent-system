#!/usr/bin/env python3
import fitz

pdf_path = "/home/aseps/MCP/workspace/Gdrive-sync/saran-masukan-daerah/output/processed/Provinsi_Jawa_Timur__Matriks_Saran_dan_Masukan_UU_23_2014_Tentang_Pemda_(Prov_Jatim).pdf"
doc = fitz.open(pdf_path)

out_path = "/home/aseps/MCP/storage/reports/saran_masukan_daerah_extracted/audit_kelautan.txt"

with open(out_path, "w", encoding="utf-8") as f:
    for p in range(42, 47): # fisik 43 s.d. 47 (cetak 42 s.d. 46)
        page = doc[p]
        text = page.get_text()
        first_lines = [l.strip() for l in text.splitlines() if l.strip()][:4]
        tabs = page.find_tables()
        f.write(f"\n======================================================\n")
        f.write(f"=== HALAMAN FISIK {p+1} (CETAK {p}) ===\n")
        f.write(f"First text: {' | '.join(first_lines)}\n")
        f.write(f"Tabs count: {len(tabs.tables)}\n")
        for t_idx, tab in enumerate(tabs.tables):
            ext = tab.extract()
            f.write(f"\n  [Table {t_idx}]: rows={len(ext)}, cols={len(ext[0]) if ext else 0}\n")
            for r_idx, r in enumerate(ext):
                clean_r = [c.replace("\n", " ") if c else "" for c in r]
                f.write(f"    R{r_idx}: {clean_r}\n")

print("Selesai audit kelautan")
