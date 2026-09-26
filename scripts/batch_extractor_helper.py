import os
import sys
import json
import re
import glob
from pathlib import Path
import fitz
try:
    import pytesseract
    from PIL import Image
    HAS_OCR = True
except ImportError:
    HAS_OCR = False

BASE_DIR = "/home/aseps/MCP"
RAW_DIR = os.path.join(BASE_DIR, "storage/raw_documents/gdrive_data")
REPORTS_DIR = os.path.join(BASE_DIR, "storage/reports")
LTM_DIR = os.path.join(BASE_DIR, "storage/admin_data/ltm_snapshots")

os.makedirs(REPORTS_DIR, exist_ok=True)
os.makedirs(LTM_DIR, exist_ok=True)

with open(os.path.join(REPORTS_DIR, "index_sarmak_kl_gdrive.json"), "r", encoding="utf-8") as f:
    master_index = json.load(f)

files_list = master_index.get("files", [])

def extract_pdf_full(pdf_path):
    try:
        doc = fitz.open(pdf_path)
        pages_text = []
        for i, page in enumerate(doc):
            t = page.get_text()
            if len(t.strip()) < 30 and HAS_OCR:
                pix = page.get_pixmap(dpi=200)
                img_path = f"/tmp/p_{os.getpid()}_{i}.png"
                pix.save(img_path)
                try:
                    t = pytesseract.image_to_string(Image.open(img_path), lang='ind+eng')
                except Exception as e:
                    t = f"[OCR Error: {e}]"
                if os.path.exists(img_path):
                    os.remove(img_path)
            pages_text.append(t)
        doc.close()
        return pages_text
    except Exception as e:
        return [f"[PDF Error: {e}]"]

def extract_docx_full(docx_path):
    try:
        import docx
        doc = docx.Document(docx_path)
        texts = [p.text for p in doc.paragraphs if p.text.strip()]
        for t in doc.tables:
            for r in t.rows:
                row_str = " | ".join([c.text.strip().replace("\n", " ") for c in r.cells])
                if row_str.strip():
                    texts.append(row_str)
        return ["\n".join(texts)]
    except Exception as e:
        return [f"[DOCX Error: {e}]"]

print("Extractor engine ready.")
