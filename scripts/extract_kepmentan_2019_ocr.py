import fitz
import os
import subprocess

pdf_path = '/mnt/c/Users/aseps/OneDrive/PUU BANGDA/PUU 2026/2019-Kepmentan Nomor 03_KPTS_SM.200_I_05_2019.pdf'
doc = fitz.open(pdf_path)

print("=== BATANG TUBUH (PAGES 1-4) ===")
batang_tubuh = ""
for i in range(4):
    batang_tubuh += f"\n--- HALAMAN {i+1} ---\n" + doc[i].get_text()

with open('/home/aseps/MCP/storage/raw_documents/kepmentan_03_2019_batang_tubuh.txt', 'w', encoding='utf-8') as f:
    f.write(batang_tubuh)
print(batang_tubuh[:1500])

# Check tesseract
tesseract_avail = subprocess.run(["which", "tesseract"], capture_output=True, text=True).stdout.strip()
print("\nTesseract binary:", tesseract_avail)

# Check pytesseract
try:
    import pytesseract
    print("pytesseract is installed")
except ImportError:
    print("pytesseract NOT installed")

# Check easyocr
try:
    import easyocr
    print("easyocr is installed")
except ImportError:
    print("easyocr NOT installed")
