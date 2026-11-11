import fitz
import json

pdf_path = "/home/aseps/MCP/workspace/Gdrive-sync/saran-masukan-kementerian/output/processed/Surat_Sestama_ANRI_ke_Ditjen_Otoda_Masukan_Urusan_Kearsipan_Rev_UU_23_.pdf"
doc = fitz.open(pdf_path)

output_lines = []
output_lines.append(f"Total Pages: {len(doc)}")

for page_idx in range(1, len(doc)): # pages 2 to 9 are the table
    page = doc[page_idx]
    text = page.get_text()
    output_lines.append(f"=== PAGE {page_idx + 1} ===")
    output_lines.append(text)

with open("/home/aseps/MCP/storage/reports/anri_extracted_raw.txt", "w", encoding="utf-8") as f:
    f.write("\n".join(output_lines))

print("Extracted to storage/reports/anri_extracted_raw.txt")
