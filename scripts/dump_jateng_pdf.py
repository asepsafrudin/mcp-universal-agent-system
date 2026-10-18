import fitz

pdf_path = "/home/aseps/MCP/workspace/Gdrive-sync/saran-masukan-daerah/output/processed/Provinsi_Jawa_Tengah__Masukan.pdf"
doc = fitz.open(pdf_path)

with open("/tmp/jateng_dump.txt", "w", encoding="utf-8") as out:
    out.write(f"Total Halaman PDF: {len(doc)}\n\n")
    
    # Page 1
    p1 = doc[0]
    out.write("=== HALAMAN 1 (SURAT PENGANTAR) ===\n")
    out.write(p1.get_text() + "\n\n")
    
    # Pages 2-6
    for p_idx in range(1, len(doc)):
        page = doc[p_idx]
        out.write(f"=== HALAMAN {p_idx+1} ===\n")
        tabs = page.find_tables()
        if tabs.tables:
            tab = tabs.tables[0]
            ext = tab.extract()
            out.write(f"Table rows: {len(ext)}, cols: {len(ext[0]) if ext else 0}\n")
            for r_idx, r in enumerate(ext):
                clean_r = [c.replace("\n", " ").strip() if c else "" for c in r]
                out.write(f"  R{r_idx}: {clean_r}\n")
        else:
            out.write("No table found\n")
            out.write(page.get_text() + "\n")
        out.write("\n")

print("Done writing /tmp/jateng_dump.txt")
