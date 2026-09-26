import os
import sys
import json
import glob
import fitz
import pytesseract
from PIL import Image
from concurrent.futures import ThreadPoolExecutor

RAW_DIR = "/home/aseps/MCP/storage/raw_documents/gdrive_data"
REPORTS_DIR = "/home/aseps/MCP/storage/reports"

scanned_targets = [
    ("bssn", glob.glob(f"{RAW_DIR}/bssn/*.pdf")[0]),
    ("kemhan", glob.glob(f"{RAW_DIR}/kemhan/*.pdf")[0]),
    ("atrbpn", glob.glob(f"{RAW_DIR}/atrbpn/*.pdf")[0]),
    ("kementan", glob.glob(f"{RAW_DIR}/kementan/*.pdf")[0]),
    ("kemenko_perekonomian", glob.glob(f"{RAW_DIR}/kemenko_perekonomian/*.pdf")[0]),
    ("kemendagri_perumahan", glob.glob(f"{RAW_DIR}/kemendagri_perumahan/*.pdf")[0]),
    ("kemenpu", glob.glob(f"{RAW_DIR}/kemenpu/*.pdf")[0]),
]

def ocr_page(args):
    pdf_path, page_num = args
    doc = fitz.open(pdf_path)
    page = doc[page_num]
    pix = page.get_pixmap(dpi=200)
    img_path = f"/tmp/ocr_{os.getpid()}_{os.path.basename(pdf_path)}_{page_num}.png"
    pix.save(img_path)
    doc.close()
    
    try:
        txt = pytesseract.image_to_string(Image.open(img_path), lang='ind+eng')
    except Exception as e:
        txt = f"[OCR Error: {e}]"
        
    if os.path.exists(img_path):
        os.remove(img_path)
    return page_num, txt

def ocr_pdf(slug, pdf_path):
    print(f"Starting OCR for {slug} ({os.path.basename(pdf_path)})...", flush=True)
    doc = fitz.open(pdf_path)
    total_pages = len(doc)
    doc.close()
    print(f"  Total pages to OCR for {slug}: {total_pages}", flush=True)
    
    tasks = [(pdf_path, p) for p in range(total_pages)]
    with ThreadPoolExecutor(max_workers=4) as ex:
        results = list(ex.map(ocr_page, tasks))
    
    results.sort(key=lambda x: x[0])
    full_text = "\n\n".join([f"--- PAGE {p+1} ---\n{txt}" for p, txt in results])
    
    out_file = os.path.join(REPORTS_DIR, f"{slug}_ocr_full.txt")
    with open(out_file, "w", encoding="utf-8") as f:
        f.write(full_text)
        
    print(f"  ✅ Finished OCR for {slug} ({len(full_text)} chars saved to {out_file})", flush=True)
    return slug, len(full_text)

for slug, p in scanned_targets:
    ocr_pdf(slug, p)

print("\nAll scanned PDFs successfully OCR'd!")
