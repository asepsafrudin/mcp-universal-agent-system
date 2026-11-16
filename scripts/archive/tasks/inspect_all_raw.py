import os
import sys
import json
import re
import glob
import fitz # PyMuPDF
import docx
import openpyxl
from datetime import datetime

BASE_DIR = "/home/aseps/MCP"
RAW_DIR = os.path.join(BASE_DIR, "storage/raw_documents/gdrive_data")
REPORTS_DIR = os.path.join(BASE_DIR, "storage/reports")
LTM_DIR = os.path.join(BASE_DIR, "storage/admin_data/ltm_snapshots")

os.makedirs(REPORTS_DIR, exist_ok=True)
os.makedirs(LTM_DIR, exist_ok=True)

# Helper to read full text from any PDF
def get_pdf_text(path):
    if not os.path.exists(path):
        return ""
    try:
        doc = fitz.open(path)
        text = "\n".join([page.get_text() for page in doc])
        doc.close()
        return text
    except Exception as e:
        return f"[PDF Error: {e}]"

# Helper to read DOCX text
def get_docx_text(path):
    if not os.path.exists(path):
        return ""
    try:
        doc = docx.Document(path)
        lines = [p.text for p in doc.paragraphs if p.text.strip()]
        for t in doc.tables:
            for r in t.rows:
                lines.append(" | ".join([c.text.strip().replace("\n", " ") for c in r.cells]))
        return "\n".join(lines)
    except Exception as e:
        return f"[DOCX Error: {e}]"

# Let's inspect raw text from all downloaded directories
folders = sorted(glob.glob(os.path.join(RAW_DIR, "*")))
print(f"Found {len(folders)} downloaded folders in RAW_DIR:")
folder_summary = {}

for f in folders:
    folder_name = os.path.basename(f)
    files = glob.glob(os.path.join(f, "*"))
    file_info = []
    for fp in files:
        ext = os.path.splitext(fp)[1].lower()
        sz = os.path.getsize(fp)
        file_info.append({"file": os.path.basename(fp), "size": sz, "ext": ext})
    folder_summary[folder_name] = file_info
    print(f"  📂 {folder_name}: {len(files)} files")

with open(os.path.join(REPORTS_DIR, "raw_folders_summary.json"), "w", encoding="utf-8") as out:
    json.dump(folder_summary, out, indent=2)

print("\nSaved raw folders summary.")
