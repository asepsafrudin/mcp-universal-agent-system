import os
import sys
import json
import re
import glob
from datetime import datetime

BASE_DIR = "/home/aseps/MCP"
RAW_DIR = os.path.join(BASE_DIR, "storage/raw_documents/gdrive_data")
REPORTS_DIR = os.path.join(BASE_DIR, "storage/reports")
LTM_DIR = os.path.join(BASE_DIR, "storage/admin_data/ltm_snapshots")

os.makedirs(REPORTS_DIR, exist_ok=True)
os.makedirs(LTM_DIR, exist_ok=True)

# 1. BSSN
bssn_ocr_path = os.path.join(REPORTS_DIR, "bssn_ocr_full.txt")
bssn_text = open(bssn_ocr_path).read() if os.path.exists(bssn_ocr_path) else ""

# 2. Kemhan
kemhan_ocr_path = os.path.join(REPORTS_DIR, "kemhan_ocr_full.txt")
kemhan_text = open(kemhan_ocr_path).read() if os.path.exists(kemhan_ocr_path) else ""

# 3. ATR/BPN
atrbpn_ocr_path = os.path.join(REPORTS_DIR, "atrbpn_ocr_full.txt")
atrbpn_text = open(atrbpn_ocr_path).read() if os.path.exists(atrbpn_ocr_path) else ""

print(f"BSSN text: {len(bssn_text)} chars")
print(f"Kemhan text: {len(kemhan_text)} chars")
print(f"ATR/BPN text: {len(atrbpn_text)} chars")
