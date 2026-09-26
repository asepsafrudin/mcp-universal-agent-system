import docx
from pathlib import Path

doc_path = Path("/home/aseps/MCP/storage/templates/naskah_dinas/nota_dinas/master_nd_laporan_kegiatan.docx")
doc = docx.Document(doc_path)

print("=== SECTIONS ===")
for i, sec in enumerate(doc.sections):
    print(f"Section {i}:")
    header = sec.header
    for p in header.paragraphs:
        if p.text.strip():
            print("  Header Paragraph:", p.text)
    for t in header.tables:
        for r in t.rows:
            print("  Header Table Row:", [c.text.strip().replace("\n", " ") for c in r.cells])

print("\n=== TOP DOCUMENT ELEMENTS ===")
for p in doc.paragraphs[:10]:
    if p.text.strip():
        print("  Doc Paragraph:", p.text)

for i, t in enumerate(doc.tables[:2]):
    print(f"  Doc Table {i}:")
    for r in t.rows:
        print("    Row:", [c.text.strip().replace("\n", " ") for c in r.cells])
