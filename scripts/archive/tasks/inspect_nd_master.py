import docx
import os

path = "/mnt/c/Users/aseps/OneDrive/PUU BANGDA/PUU 2026/master ND Laporan Rapat.docx"
if not os.path.exists(path):
    print("File not found:", path)
    exit(1)

doc = docx.Document(path)
print("Paragraphs count:", len(doc.paragraphs))
for i, p in enumerate(doc.paragraphs):
    if p.text.strip():
        print(f"P{i} [style={p.style.name}]: {p.text}")

print("Tables count:", len(doc.tables))
for i, t in enumerate(doc.tables):
    print(f"Table {i}: {len(t.rows)} rows, {len(t.columns)} cols")
    for r_idx, r in enumerate(t.rows):
        cells = [c.text.strip().replace('\n', ' ') for c in r.cells]
        print(f"  R{r_idx}: {cells}")
