#!/usr/bin/env python3
"""
Sync & Recursive Indexer for Google Drive Folders:
- PERTUMBUHAN_EKONOMI_ID_FOLDER
- PERTUMBUHAN_EKONOMI_KABUPATEN_KOTA_ID_FOLDER

Downloads all files recursively into:
/home/aseps/MCP/workspace/Gdrive-sync/Pertumbuhan-ekonomi
and generates a structured index (JSON & Markdown).
"""

import os
import sys
import re
import json
import time
import subprocess
import html
from urllib.parse import urlparse, parse_qs
from bs4 import BeautifulSoup
from dotenv import load_dotenv

# Load environment
ENV_PATH = "/home/aseps/MCP/workspace/Gdrive-sync/.env"
load_dotenv(ENV_PATH)

BASE_OUTPUT_DIR = "/home/aseps/MCP/workspace/Gdrive-sync/Pertumbuhan-ekonomi"

def sanitize_filename(name: str) -> str:
    """Sanitize filename to prevent invalid filesystem characters."""
    name = html.unescape(name).strip()
    name = re.sub(r'[\\/*?:"<>|]', '_', name)
    return name

def fetch_embedded_folder_html(folder_id: str, max_retries: int = 3) -> str:
    """Fetch folder HTML using curl for robust handling of cookies and redirects."""
    url = f"https://drive.google.com/embeddedfolderview?id={folder_id}"
    cmd = [
        "curl", "-sL",
        "-H", "User-Agent: Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "--connect-timeout", "15",
        "--max-time", "60",
        url
    ]
    
    for attempt in range(1, max_retries + 1):
        try:
            res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, check=True)
            if res.stdout and len(res.stdout) > 200:
                return res.stdout
        except Exception as e:
            print(f"⚠️ [Attempt {attempt}/{max_retries}] Gagal fetch folder {folder_id}: {e}", file=sys.stderr)
            time.sleep(2)
            
    return ""

def parse_folder_contents(folder_id: str) -> dict:
    """Parse embedded folder view into subfolders and files."""
    html_content = fetch_embedded_folder_html(folder_id)
    if not html_content:
        return {"folder_name": f"folder_{folder_id}", "subfolders": [], "files": []}

    soup = BeautifulSoup(html_content, "html.parser")
    folder_title = soup.title.string.strip() if soup.title and soup.title.string else f"folder_{folder_id}"
    
    # Clean default google drive suffix
    folder_title = re.sub(r'\s*-\s*Google Drive\s*$', '', folder_title, flags=re.IGNORECASE).strip()

    subfolders = []
    files = []

    # Find all entry elements
    entries = soup.find_all("div", class_="flip-entry")
    if not entries:
        # Fallback to finding links
        entries = soup.find_all("a")

    seen_ids = set()

    for entry in entries:
        a_tag = entry.find("a") if entry.name != "a" else entry
        if not a_tag:
            continue

        href = a_tag.get("href", "")
        title_div = entry.find("div", class_="flip-entry-title")
        file_name = title_div.get_text(strip=True) if title_div else a_tag.get_text(strip=True)
        if not file_name:
            file_name = "Untitled"

        # Check if folder
        folder_match = re.search(r'/drive/folders/([a-zA-Z0-9_-]{25,})', href)
        if folder_match:
            sub_id = folder_match.group(1)
            if sub_id not in seen_ids:
                seen_ids.add(sub_id)
                subfolders.append({
                    "id": sub_id,
                    "name": sanitize_filename(file_name),
                    "url": f"https://drive.google.com/drive/folders/{sub_id}"
                })
            continue

        # Check if Google Sheet
        sheet_match = re.search(r'docs\.google\.com/spreadsheets/d/([a-zA-Z0-9_-]{25,})', href)
        if sheet_match:
            doc_id = sheet_match.group(1)
            if doc_id not in seen_ids:
                seen_ids.add(doc_id)
                clean_name = sanitize_filename(file_name)
                if not clean_name.lower().endswith(('.xlsx', '.csv', '.xls')):
                    clean_name += '.xlsx'
                files.append({
                    "id": doc_id,
                    "name": clean_name,
                    "type": "google_spreadsheet",
                    "download_url": f"https://docs.google.com/spreadsheets/d/{doc_id}/export?format=xlsx",
                    "view_url": f"https://docs.google.com/spreadsheets/d/{doc_id}/edit"
                })
            continue

        # Check if Google Doc
        doc_match = re.search(r'docs\.google\.com/document/d/([a-zA-Z0-9_-]{25,})', href)
        if doc_match:
            doc_id = doc_match.group(1)
            if doc_id not in seen_ids:
                seen_ids.add(doc_id)
                clean_name = sanitize_filename(file_name)
                if not clean_name.lower().endswith(('.docx', '.pdf', '.doc')):
                    clean_name += '.docx'
                files.append({
                    "id": doc_id,
                    "name": clean_name,
                    "type": "google_document",
                    "download_url": f"https://docs.google.com/document/d/{doc_id}/export?format=docx",
                    "view_url": f"https://docs.google.com/document/d/{doc_id}/edit"
                })
            continue

        # Check if Google Slides
        slides_match = re.search(r'docs\.google\.com/presentation/d/([a-zA-Z0-9_-]{25,})', href)
        if slides_match:
            doc_id = slides_match.group(1)
            if doc_id not in seen_ids:
                seen_ids.add(doc_id)
                clean_name = sanitize_filename(file_name)
                if not clean_name.lower().endswith(('.pptx', '.pdf', '.ppt')):
                    clean_name += '.pptx'
                files.append({
                    "id": doc_id,
                    "name": clean_name,
                    "type": "google_presentation",
                    "download_url": f"https://docs.google.com/presentation/d/{doc_id}/export/pptx",
                    "view_url": f"https://docs.google.com/presentation/d/{doc_id}/edit"
                })
            continue

        # Check if standard Google Drive file (PDF, XLSX, ZIP, image, etc.)
        file_match = re.search(r'/file/d/([a-zA-Z0-9_-]{25,})', href)
        if file_match:
            f_id = file_match.group(1)
            if f_id not in seen_ids:
                seen_ids.add(f_id)
                files.append({
                    "id": f_id,
                    "name": sanitize_filename(file_name),
                    "type": "drive_binary_file",
                    "download_url": f"https://drive.usercontent.google.com/download?id={f_id}&export=download&confirm=t",
                    "view_url": f"https://drive.google.com/file/d/{f_id}/view"
                })
            continue

    return {
        "folder_name": sanitize_filename(folder_title),
        "subfolders": subfolders,
        "files": files
    }

def scan_tree_recursive(folder_id: str, current_path: str = "", visited_folders: set = None) -> dict:
    """Recursively scan folder and build entire hierarchy tree."""
    if visited_folders is None:
        visited_folders = set()

    if folder_id in visited_folders:
        print(f"⚠️ Circular reference prevented for folder {folder_id}")
        return None

    visited_folders.add(folder_id)
    print(f"🔍 Mengindeks folder [{folder_id}] - Path: '{current_path}'...")
    
    data = parse_folder_contents(folder_id)
    folder_name = data["folder_name"]
    folder_rel_path = os.path.join(current_path, folder_name) if current_path else folder_name

    tree_node = {
        "id": folder_id,
        "name": folder_name,
        "rel_path": folder_rel_path,
        "files": [],
        "subfolders": []
    }

    # Add files with relative paths
    for f in data["files"]:
        f_copy = dict(f)
        f_copy["local_rel_path"] = os.path.join(folder_rel_path, f["name"])
        tree_node["files"].append(f_copy)

    # Recurse into subfolders
    for sub in data["subfolders"]:
        sub_tree = scan_tree_recursive(sub["id"], current_path=folder_rel_path, visited_folders=visited_folders)
        if sub_tree:
            tree_node["subfolders"].append(sub_tree)

    return tree_node

def flatten_tree(tree_node: dict, flat_files: list = None, flat_folders: list = None):
    """Flatten hierarchical tree for iteration and reporting."""
    if flat_files is None:
        flat_files = []
    if flat_folders is None:
        flat_folders = []

    flat_folders.append({
        "id": tree_node["id"],
        "name": tree_node["name"],
        "rel_path": tree_node["rel_path"],
        "files_count": len(tree_node["files"]),
        "subfolders_count": len(tree_node["subfolders"])
    })

    for f in tree_node["files"]:
        flat_files.append(f)

    for sub in tree_node["subfolders"]:
        flatten_tree(sub, flat_files, flat_folders)

    return flat_files, flat_folders

def download_file(file_info: dict, target_abs_path: str, max_retries: int = 3) -> bool:
    """Download a single file using curl with error checking and resume support."""
    os.makedirs(os.path.dirname(target_abs_path), exist_ok=True)
    
    # If already exists and size > 0, check
    if os.path.exists(target_abs_path) and os.path.getsize(target_abs_path) > 0:
        size_kb = os.path.getsize(target_abs_path) / 1024
        print(f"⏭️  Sudah ada ({size_kb:.1f} KB): {file_info['name']}")
        return True

    temp_path = target_abs_path + ".downloading"
    download_url = file_info["download_url"]

    cmd = [
        "curl", "-sL",
        "-H", "User-Agent: Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
        "--connect-timeout", "20",
        "--max-time", "600",
        "-o", temp_path,
        download_url
    ]

    for attempt in range(1, max_retries + 1):
        try:
            print(f"⬇️  [{attempt}/{max_retries}] Mengunduh: {file_info['name']}...")
            res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True)
            if os.path.exists(temp_path) and os.path.getsize(temp_path) > 0:
                # Check if it returned an HTML error page instead of binary content
                file_size = os.path.getsize(temp_path)
                if file_size < 3000:
                    with open(temp_path, "rb") as test_f:
                        header = test_f.read(300)
                        if b"<!DOCTYPE html" in header or b"<html" in header:
                            # Direct download might require confirmation for large files
                            confirm_url = f"https://drive.google.com/uc?id={file_info['id']}&export=download"
                            subprocess.run([
                                "curl", "-sL", "-o", temp_path, confirm_url
                            ], check=True)
                
                os.replace(temp_path, target_abs_path)
                final_size = os.path.getsize(target_abs_path) / 1024
                print(f"✅ Selesai ({final_size:.1f} KB): {file_info['name']}")
                return True
        except Exception as e:
            print(f"⚠️ Gagal download {file_info['name']}: {e}", file=sys.stderr)
            time.sleep(2)

    if os.path.exists(temp_path):
        try:
            os.remove(temp_path)
        except Exception:
            pass
    return False

def generate_index_markdown(trees: list, flat_files: list, flat_folders: list, output_md_path: str):
    """Generate comprehensive INDEX.md documentation."""
    total_files = len(flat_files)
    total_folders = len(flat_folders)
    
    total_size_bytes = 0
    downloaded_count = 0
    for f in flat_files:
        local_path = os.path.join(BASE_OUTPUT_DIR, f["local_rel_path"])
        if os.path.exists(local_path):
            downloaded_count += 1
            total_size_bytes += os.path.getsize(local_path)

    total_size_mb = total_size_bytes / (1024 * 1024)

    lines = []
    lines.append("# 📊 Indeks Berkas & Dokumen: Pertumbuhan Ekonomi")
    lines.append(f"> **Waktu Sinkronisasi:** {time.strftime('%Y-%m-%d %H:%M:%S')}  ")
    lines.append(f"> **Direktori Penyimpanan:** `{BASE_OUTPUT_DIR}`  ")
    lines.append("")
    lines.append("## 📈 Ringkasan Statistik")
    lines.append(f"- **Total Folder Terindeks:** {total_folders}")
    lines.append(f"- **Total Berkas Terindeks:** {total_files}")
    lines.append(f"- **Total Berkas Berhasil Diunduh:** {downloaded_count}/{total_files} ({downloaded_count/total_files*100:.1f}%)" if total_files > 0 else "- **Total Berkas:** 0")
    lines.append(f"- **Total Ukuran Data Lokal:** {total_size_mb:.2f} MB")
    lines.append("")

    lines.append("## 📁 Struktur Hirarki Folder & Berkas")
    lines.append("")

    def render_tree_md(node, depth=0):
        indent = "  " * depth
        lines.append(f"{indent}- 📂 **{node['name']}** (`ID: {node['id']}`)")
        for fl in node["files"]:
            local_p = os.path.join(BASE_OUTPUT_DIR, fl["local_rel_path"])
            size_str = f"{os.path.getsize(local_p)/1024:.1f} KB" if os.path.exists(local_p) else "Belum diunduh"
            lines.append(f"{indent}  - 📄 [{fl['name']}]({fl['view_url']}) — *{fl['type']}* ({size_str})")
        for sub in node["subfolders"]:
            render_tree_md(sub, depth + 1)

    for tree in trees:
        render_tree_md(tree, depth=0)
        lines.append("")

    lines.append("## 📋 Daftar Lengkap Berkas (Tabel)")
    lines.append("")
    lines.append("| No | Nama Berkas | Tipe | Folder / Lokasi Relatif | Ukuran | Status Unduh | Tautan Drive |")
    lines.append("|:---|:---|:---|:---|:---|:---:|:---:|")

    for idx, fl in enumerate(flat_files, 1):
        local_p = os.path.join(BASE_OUTPUT_DIR, fl["local_rel_path"])
        is_downloaded = os.path.exists(local_p) and os.path.getsize(local_p) > 0
        size_str = f"{os.path.getsize(local_p)/1024:.1f} KB" if is_downloaded else "-"
        status_icon = "✅ Siap" if is_downloaded else "❌ Gagal"
        folder_dir = os.path.dirname(fl["local_rel_path"])
        lines.append(f"| {idx} | `{fl['name']}` | {fl['type']} | `{folder_dir}` | {size_str} | {status_icon} | [Buka Dokumen]({fl['view_url']}) |")

    with open(output_md_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    print(f"📄 Berkas indeks Markdown disimpan: {output_md_path}")

def main():
    print("=" * 65)
    print("🚀 MEMULAI RECURSIVE INDEX & SINKRONISASI GOOGLE DRIVE")
    print("=" * 65)

    # 1. Parse target IDs from .env
    env_folder_1 = os.getenv("PERTUMBUHAN_EKONOMI_ID_FOLDER", "")
    env_folder_2 = os.getenv("PERTUMBUHAN_EKONOMI_KABUPATEN_KOTA_ID_FOLDER", "")

    id_1 = env_folder_1.rstrip("/").split("/")[-1] if env_folder_1 else ""
    id_2 = env_folder_2.rstrip("/").split("/")[-1] if env_folder_2 else ""

    if not id_1 and not id_2:
        print("❌ Error: PERTUMBUHAN_EKONOMI_ID_FOLDER atau PERTUMBUHAN_EKONOMI_KABUPATEN_KOTA_ID_FOLDER tidak ditemukan di .env", file=sys.stderr)
        sys.exit(1)

    targets = []
    if id_1:
        targets.append(("PERTUMBUHAN_EKONOMI_ID_FOLDER", id_1))
    if id_2:
        targets.append(("PERTUMBUHAN_EKONOMI_KABUPATEN_KOTA_ID_FOLDER", id_2))

    os.makedirs(BASE_OUTPUT_DIR, exist_ok=True)

    trees = []
    all_flat_files = []
    all_flat_folders = []

    print("\n--- TAHAP 1: PENGINDEKSAN REKURSIF ---")
    for key, folder_id in targets:
        print(f"\n📂 Memindai root target: {key} (ID: {folder_id})...")
        tree = scan_tree_recursive(folder_id, current_path="")
        if tree:
            trees.append(tree)
            flat_f, flat_d = flatten_tree(tree)
            all_flat_files.extend(flat_f)
            all_flat_folders.extend(flat_d)

    print(f"\n✨ Selesai Pengindeksan:")
    print(f"   • Total Folder Terdeteksi: {len(all_flat_folders)}")
    print(f"   • Total Berkas Terdeteksi: {len(all_flat_files)}")

    # 2. Save JSON Index
    index_json_path = os.path.join(BASE_OUTPUT_DIR, "index.json")
    index_data = {
        "sync_timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
        "base_directory": BASE_OUTPUT_DIR,
        "total_folders": len(all_flat_folders),
        "total_files": len(all_flat_files),
        "trees": trees,
        "flat_files": all_flat_files,
        "flat_folders": all_flat_folders
    }
    with open(index_json_path, "w", encoding="utf-8") as f:
        json.dump(index_data, f, indent=2, ensure_ascii=False)
    print(f"💾 Indeks JSON disimpan: {index_json_path}")

    # 3. Download Files
    print("\n--- TAHAP 2: PENGUNDUHAN BERKAS ---")
    success_count = 0
    fail_count = 0

    for idx, f_info in enumerate(all_flat_files, 1):
        target_path = os.path.join(BASE_OUTPUT_DIR, f_info["local_rel_path"])
        print(f"[{idx}/{len(all_flat_files)}] ", end="")
        ok = download_file(f_info, target_path)
        if ok:
            success_count += 1
        else:
            fail_count += 1

    # 4. Generate Markdown Index
    print("\n--- TAHAP 3: PEMBUATAN DOKUMENTASI INDEKS (MARKDOWN) ---")
    index_md_path = os.path.join(BASE_OUTPUT_DIR, "INDEX.md")
    generate_index_markdown(trees, all_flat_files, all_flat_folders, index_md_path)

    # Also generate a README.md in Pertumbuhan-ekonomi
    readme_path = os.path.join(BASE_OUTPUT_DIR, "README.md")
    generate_index_markdown(trees, all_flat_files, all_flat_folders, readme_path)

    print("\n" + "=" * 65)
    print("🎉 SINKRONISASI & PENGINDEKSAN SELESAI!")
    print(f"   • Berhasil diunduh : {success_count}")
    print(f"   • Gagal diunduh    : {fail_count}")
    print(f"   • Lokasi Berkas    : {BASE_OUTPUT_DIR}")
    print(f"   • Berkas Indeks    : {index_md_path}")
    print("=" * 65)

if __name__ == "__main__":
    main()
