import os
import sys
import json
import re
import gdown

BASE_DIR = "/home/aseps/MCP"
RAW_DIR = os.path.join(BASE_DIR, "storage/raw_documents/gdrive_data")
REPORTS_DIR = os.path.join(BASE_DIR, "storage/reports")

with open(os.path.join(REPORTS_DIR, "index_sarmak_kl_gdrive.json"), "r", encoding="utf-8") as f:
    master_index = json.load(f)

files_list = master_index.get("files", [])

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

def extract_gdrive_id(url):
    m = re.search(r'/d/([a-zA-Z0-9_-]+)', url)
    if m: return m.group(1)
    m = re.search(r'id=([a-zA-Z0-9_-]+)', url)
    if m: return m.group(1)
    return None

results = []

for idx, item in enumerate(files_list, 1):
    instansi = item.get("instansi", "")
    filename = item.get("filename", "")
    url = item.get("gdrive_url", "")
    tipe = item.get("tipe", "")
    slug = get_slug(instansi)
    
    inst_dir = os.path.join(RAW_DIR, slug)
    os.makedirs(inst_dir, exist_ok=True)
    clean_filename = re.sub(r'[^\w\-_ \.\(\)]', '_', filename)
    if tipe == "DOCX" and not clean_filename.endswith(".docx"):
        clean_filename += ".docx"
    elif tipe == "PDF" and not clean_filename.endswith(".pdf"):
        clean_filename += ".pdf"
    elif tipe == "XLSX" and not clean_filename.endswith(".xlsx"):
        clean_filename += ".xlsx"
        
    target_path = os.path.join(inst_dir, clean_filename)
    fid = extract_gdrive_id(url)
    status = "SKIPPED"
    
    if os.path.exists(target_path) and os.path.getsize(target_path) > 500:
        status = "ALREADY_EXISTS"
        size = os.path.getsize(target_path)
    elif fid:
        try:
            print(f"[{idx}/{len(files_list)}] Downloading {instansi} -> {clean_filename} (ID: {fid})...", flush=True)
            # If GDoc, export as docx or pdf
            if tipe == "GDoc" or "docs.google.com/document" in url:
                export_url = f"https://docs.google.com/document/d/{fid}/export?format=docx"
                out = gdown.download(export_url, output=target_path, quiet=True)
            else:
                out = gdown.download(id=fid, output=target_path, quiet=True)
                
            if out and os.path.exists(target_path) and os.path.getsize(target_path) > 100:
                status = "DOWNLOADED"
                size = os.path.getsize(target_path)
            else:
                status = "FAILED_EMPTY"
                size = 0
        except Exception as e:
            print(f"  Error downloading {fid}: {e}", flush=True)
            status = f"ERROR: {e}"
            size = 0
    else:
        status = "NO_ID"
        size = 0
        
    results.append({
        "no": item.get("no"),
        "instansi": instansi,
        "slug": slug,
        "filename": filename,
        "clean_filename": clean_filename,
        "target_path": target_path,
        "gdrive_url": url,
        "gdrive_id": fid,
        "tipe": tipe,
        "status": status,
        "size": size
    })
    print(f"  -> [{idx}] {instansi} [{clean_filename}]: {status} ({size} bytes)", flush=True)

with open(os.path.join(REPORTS_DIR, "all_downloaded_kl_status.json"), "w", encoding="utf-8") as f:
    json.dump(results, f, indent=2, ensure_ascii=False)

print("\nAll downloads finished successfully.", flush=True)
