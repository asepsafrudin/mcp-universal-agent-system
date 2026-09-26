import os
import sys
import json
import re
import glob
import subprocess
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

with open(os.path.join(REPORTS_DIR, "index_sarmak_kl_gdrive.json"), "r", encoding="utf-8") as f:
    master_index = json.load(f)

files_list = master_index.get("files", [])

# Map of processed slugs
PROCESSED_SLUGS = ["bpom", "bappenas", "bapanas", "kemnaker", "kemensos", "anri", "polkam"]

def get_slug(instansi):
    name = instansi.lower()
    if "badan siber" in name or "bssn" in name: return "bssn"
    if "pangan" in name and "koordinator" in name: return "kemenko_pangan"
    if "pertahanan" in name: return "kemhan"
    if "perdagangan" in name: return "kemendag"
    if "agraria" in name or "atr" in name or "bpn" in name: return "atrbpn"
    if "pertanian" in name: return "kementan"
    if "perekonomian" in name: return "kemenko_perekonomian"
    if "perhubungan" in name: return "kemenhub"
    if "pekerja migran" in name or "bp2mi" in name: return "kp2mi"
    if "pemuda" in name or "kemenpora" in name: return "kemenpora"
    if "kelautan" in name or "kkp" in name: return "kkp"
    if "komunikasi" in name or "komdigi" in name or "kominfo" in name: return "komdigi"
    if "perumahan" in name: return "kemendagri_perumahan"
    if "ekonomi kreatif" in name or "ekraf" in name: return "ekraf"
    if "dikdasmen" in name or "pendidikan" in name: return "kemendikdasmen"
    if "pekerjaan umum" in name or " pu" in name or name.endswith("pu"): return "kemenpu"
    if "kependudukan" in name or "bkkbn" in name: return "bkkbn"
    if "sosial" in name or "kemensos" in name: return "kemensos"
    if "ketenagakerjaan" in name or "kemnaker" in name: return "kemnaker"
    if "arsip" in name or "anri" in name: return "anri"
    if "politik" in name or "polkam" in name: return "polkam"
    if "pom" in name: return "bpom"
    if "bappenas" in name: return "bappenas"
    return re.sub(r'[^a-z0-9]', '_', name)

print("Starting scan of remaining files...")
downloaded_files = []

for item in files_list:
    instansi = item.get("instansi", "")
    filename = item.get("filename", "")
    url = item.get("gdrive_url", "")
    tipe = item.get("tipe", "")
    slug = get_slug(instansi)
    
    inst_dir = os.path.join(RAW_DIR, slug)
    os.makedirs(inst_dir, exist_ok=True)
    clean_filename = re.sub(r'[^\w\-_ \.\(\)]', '_', filename)
    target_path = os.path.join(inst_dir, clean_filename)
    
    print(f"\nProcessing [{item.get('no')}] {instansi} - {filename}")
    
    # Extract ID
    m = re.search(r'/d/([a-zA-Z0-9_-]+)', url)
    fid = m.group(1) if m else None
    
    if fid:
        # Download if not exists
        if not os.path.exists(target_path) or os.path.getsize(target_path) < 100:
            cmd = ["/home/aseps/MCP/.venv/bin/python3", "-m", "gdown", f"https://drive.google.com/uc?id={fid}", "-O", target_path, "--fuzzy"]
            res = subprocess.run(cmd, capture_output=True, text=True)
            if os.path.exists(target_path) and os.path.getsize(target_path) > 100:
                print(f"Downloaded: {clean_filename} ({os.path.getsize(target_path)} bytes)")
            else:
                print(f"Download note: {res.stderr[:200]}")
        else:
            print(f"Already exists: {clean_filename} ({os.path.getsize(target_path)} bytes)")
            
        downloaded_files.append({
            "no": item.get("no"),
            "instansi": instansi,
            "slug": slug,
            "filename": filename,
            "local_path": target_path,
            "url": url,
            "tipe": tipe,
            "size": os.path.getsize(target_path) if os.path.exists(target_path) else 0
        })

print(f"\nTotal files processed/checked: {len(downloaded_files)}")
with open(os.path.join(REPORTS_DIR, "batch_downloaded_status.json"), "w", encoding="utf-8") as f:
    json.dump(downloaded_files, f, indent=2, ensure_ascii=False)
