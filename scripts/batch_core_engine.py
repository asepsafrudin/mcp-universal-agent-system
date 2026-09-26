import os
import sys
import json
import re
import glob
import subprocess
from pathlib import Path
import fitz # PyMuPDF
try:
    import pytesseract
    from PIL import Image
    HAS_OCR = True
except ImportError:
    HAS_OCR = False

# Ensure directories exist
BASE_DIR = "/home/aseps/MCP"
RAW_DIR = os.path.join(BASE_DIR, "storage/raw_documents/gdrive_data")
REPORTS_DIR = os.path.join(BASE_DIR, "storage/reports")
LTM_DIR = os.path.join(BASE_DIR, "storage/admin_data/ltm_snapshots")

os.makedirs(RAW_DIR, exist_ok=True)
os.makedirs(REPORTS_DIR, exist_ok=True)
os.makedirs(LTM_DIR, exist_ok=True)

# Load master index
with open(os.path.join(REPORTS_DIR, "index_sarmak_kl_gdrive.json"), "r", encoding="utf-8") as f:
    master_index = json.load(f)

files_list = master_index.get("files", [])

print(f"=== TOTAL ITEMS IN MASTER INDEX: {len(files_list)} ===")

def sanitize_folder_name(name):
    return re.sub(r'[^\w\-_\. ]', '_', name).strip().replace(' ', '_')

def extract_gdrive_id(url):
    m = re.search(r'/d/([a-zA-Z0-9_-]+)', url)
    if m:
        return m.group(1)
    m = re.search(r'id=([a-zA-Z0-9_-]+)', url)
    if m:
        return m.group(1)
    return None

def download_file(url, target_path):
    if os.path.exists(target_path) and os.path.getsize(target_path) > 100:
        return True
    fid = extract_gdrive_id(url)
    if not fid:
        print(f"Cannot parse GDrive ID from {url}")
        return False
    
    cmd = [
        "/home/aseps/MCP/.venv/bin/python3", "-m", "gdown",
        f"https://drive.google.com/uc?id={fid}",
        "-O", target_path,
        "--fuzzy"
    ]
    print(f"Downloading {os.path.basename(target_path)}...")
    res = subprocess.run(cmd, capture_output=True, text=True)
    if os.path.exists(target_path) and os.path.getsize(target_path) > 100:
        print(f"-> Success: {os.path.basename(target_path)} ({os.path.getsize(target_path)} bytes)")
        return True
    else:
        print(f"-> Gdown failed or empty: {res.stderr}")
        return False

def extract_text_from_pdf(pdf_path):
    doc = fitz.open(pdf_path)
    full_text = []
    page_texts = []
    
    for page_num in range(len(doc)):
        page = doc[page_num]
        txt = page.get_text()
        if len(txt.strip()) < 30 and HAS_OCR:
            # Run OCR on page
            pix = page.get_pixmap(dpi=200)
            img_path = f"/tmp/ocr_page_{os.getpid()}_{page_num}.png"
            pix.save(img_path)
            try:
                ocr_txt = pytesseract.image_to_string(Image.open(img_path), lang='ind+eng')
                txt = ocr_txt
            except Exception as e:
                txt = f"[OCR Error: {e}]"
            if os.path.exists(img_path):
                os.remove(img_path)
        
        page_texts.append(txt)
        full_text.append(f"--- PAGE {page_num+1} ---\n{txt}")
        
    doc.close()
    return "\n\n".join(full_text), page_texts

def extract_docx(docx_path):
    try:
        import docx
        doc = docx.Document(docx_path)
        paragraphs = [p.text for p in doc.paragraphs if p.text.strip()]
        tables_data = []
        for t in doc.tables:
            for r in t.rows:
                tables_data.append([c.text.strip() for c in r.cells])
        return "\n".join(paragraphs), tables_data
    except Exception as e:
        return f"[DOCX Read Error: {e}]", []

print("Helper functions initialized.")
