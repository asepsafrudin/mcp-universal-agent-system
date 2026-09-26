import sys
from pathlib import Path

# Setup paths
REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

mcp_unified_path = REPO_ROOT / "core" / "mcp-unified"
if str(mcp_unified_path) not in sys.path:
    sys.path.append(str(mcp_unified_path))

docx_path = Path("/mnt/c/Users/aseps/OneDrive/PUU BANGDA/PUU 2026/Konsep SEB final pembahasan Kementan-Kemendagri_maju ttd.docx")

def extract_docx(file_path: Path) -> str:
    import docx
    doc = docx.Document(file_path)
    full_text = []

    # 1. Paragraphs
    for p in doc.paragraphs:
        txt = p.text.strip()
        if txt:
            full_text.append(txt)

    # 2. Tables
    for t_idx, table in enumerate(doc.tables, 1):
        full_text.append(f"\n--- [TABEL {t_idx}] ---")
        for row in table.rows:
            row_data = [cell.text.strip().replace("\n", " ") for cell in row.cells]
            full_text.append(" | ".join(row_data))
        full_text.append("--- [AKHIR TABEL] ---\n")

    return "\n".join(full_text)

def main():
    if not docx_path.exists():
        print(f"Error: File tidak ditemukan di {docx_path}")
        sys.exit(1)

    print(f"Reading DOCX from: {docx_path}")
    content = extract_docx(docx_path)
    print(f"Extracted length: {len(content)} characters, {len(content.splitlines())} lines.")

    # Save to storage
    out_file = REPO_ROOT / "storage" / "raw_documents" / "Konsep_SEB_Kementan_Kemendagri_raw.txt"
    out_file.parent.mkdir(parents=True, exist_ok=True)
    with open(out_file, "w", encoding="utf-8") as f:
        f.write(content)
    print(f"Saved raw text to: {out_file}")

    # Print first 50 lines to inspect
    print("\n" + "=" * 60)
    print("PREVIEW AWAL NASKAH DRAF SEB:")
    print("=" * 60)
    for line in content.splitlines()[:60]:
        print(line)

if __name__ == "__main__":
    main()
