import docx

doc_path = "/home/aseps/MCP/workspace/Gdrive-sync/saran-masukan-daerah/output/processed/Provinsi_Bali__Matriks_Saran_dan_Masukan_UU_Pemda_(BALI).docx"
doc = docx.Document(doc_path)

with open("/tmp/bali_dump.txt", "w", encoding="utf-8") as out:
    out.write(f"=== PARAGRAPHS ({len(doc.paragraphs)}) ===\n")
    for i, p in enumerate(doc.paragraphs):
        t = p.text.strip()
        if t:
            out.write(f"P{i}: {t}\n")
            
    out.write(f"\n=== TABLES ({len(doc.tables)}) ===\n")
    for t_idx, t in enumerate(doc.tables):
        out.write(f"\n--- TABLE {t_idx} (rows: {len(t.rows)}, cols: {len(t.columns)}) ---\n")
        for r_idx, row in enumerate(t.rows):
            # deduplicate merged cells across columns
            cells_text = []
            prev_text = None
            for cell in row.cells:
                ct = cell.text.replace("\n", " <br> ").strip()
                cells_text.append(ct)
            out.write(f"  R{r_idx}: {cells_text}\n")

print("Done writing /tmp/bali_dump.txt")
