import fitz
import pytesseract
from PIL import Image
import io
import re

pdf_path = '/mnt/c/Users/aseps/OneDrive/PUU BANGDA/PUU 2026/2019-Kepmentan Nomor 03_KPTS_SM.200_I_05_2019.pdf'
doc = fitz.open(pdf_path)

print(f"Total Pages: {len(doc)}")

# Read Batang Tubuh pages 1-4
full_ocr_text = ""
for i in range(4):
    full_ocr_text += f"\n\n=== HALAMAN {i+1} (TEKS ASLI) ===\n\n" + doc[i].get_text()

# OCR for pages 5 to 28
print("Starting OCR for pages 5 to 28...")
for i in range(4, len(doc)):
    page = doc[i]
    pix = page.get_pixmap(dpi=150)
    img = Image.open(io.BytesIO(pix.tobytes("png")))
    text = pytesseract.image_to_string(img, lang="ind")
    print(f"Page {i+1} OCR completed: length={len(text)}")
    full_ocr_text += f"\n\n=== HALAMAN {i+1} (OCR) ===\n\n" + text

# Save full OCR text
output_text_path = '/home/aseps/MCP/storage/raw_documents/kepmentan_03_2019_full_ocr.txt'
with open(output_text_path, 'w', encoding='utf-8') as f:
    f.write(full_ocr_text)

print(f"Full text saved to {output_text_path}, total length: {len(full_ocr_text)}")

# Keywords search
target_keywords = [
    'videotron',
    'drone',
    'seeder',
    'laptop',
    'notebook',
    'keamanan',
    'multimedia',
    'sarana',
    'prasarana',
    'komputer',
    'proyektor',
    'kamera',
    'alat mesin',
    'alsintan',
    'satpam'
]

print("\n================== HASIL PENCARIAN KATA KUNCI ==================")
for kw in target_keywords:
    matches = []
    for line_num, line in enumerate(full_ocr_text.splitlines()):
        if re.search(r'\b' + re.escape(kw) + r'\b', line, re.IGNORECASE):
            matches.append((line_num, line.strip()))
    print(f"\nKata Kunci: '{kw}' -> Ditemukan {len(matches)} baris:")
    for m in matches[:10]:
        print(f"   [Baris {m[0]}]: {m[1]}")
