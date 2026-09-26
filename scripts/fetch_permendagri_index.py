#!/usr/bin/env python3
"""
Ekstraksi Indeks Peraturan Menteri Dalam Negeri (PERMENDAGRI) Tahun 2020 - 2026
dari Google Drive Repositori Produk Hukum & Kebijakan
"""
import os
import sys
import json
import re

# Tambahkan path shared
sys.path.append(os.path.join(os.path.dirname(__file__), '..', 'workspace', 'Gdrive-sync', 'shared'))
from gdrive_ops import GoogleWorkspaceOps

ops = GoogleWorkspaceOps()
ROOT_ID = os.getenv('DOKUMENTASI_PRODUK_HUKUM_KEBIJAKAN_FOLDER_ID', '1eKdrcVBpTy53S6wGd20C2QZtAti0yuZy')
TARGET_YEARS = ['2020', '2021', '2022', '2023', '2024', '2025', '2026']

def list_folder_recursive(folder_id, path_prefix="PERMENDAGRI"):
    results = []
    page_token = None
    while True:
        resp = ops.drive_service.files().list(
            q=f"'{folder_id}' in parents and trashed=false",
            pageSize=1000,
            fields="nextPageToken, files(id, name, mimeType, size, modifiedTime, webViewLink)",
            pageToken=page_token
        ).execute()
        for f in resp.get('files', []):
            curr_path = f"{path_prefix}/{f['name']}"
            if f.get('mimeType') == 'application/vnd.google-apps.folder':
                # Masuk rekursif ke dalam subfolder
                results.extend(list_folder_recursive(f['id'], curr_path))
            else:
                f['folder_path'] = path_prefix
                results.append(f)
        page_token = resp.get('nextPageToken')
        if not page_token:
            break
    return results

def main():
    print("=" * 60)
    print("🔍 MENCARI FOLDER PERMENDAGRI DI GOOGLE DRIVE")
    print("=" * 60)
    
    # 1. Cari folder PERMENDAGRI di Root
    q = f"'{ROOT_ID}' in parents and name='PERMENDAGRI' and trashed=false"
    res = ops.drive_service.files().list(q=q, fields='files(id, name, mimeType)').execute().get('files', [])
    if not res:
        print("❌ Folder PERMENDAGRI tidak ditemukan di Root!")
        return

    perm_id = res[0]['id']
    print(f"✅ Folder PERMENDAGRI ditemukan. ID: {perm_id}")

    # 2. Cari subfolder tahun 2020-2026 atau berkas langsung di dalam PERMENDAGRI
    all_perm_files = list_folder_recursive(perm_id, "PERMENDAGRI")
    print(f"📊 Total seluruh file dalam PERMENDAGRI: {len(all_perm_files)}")

    # 3. Filter rentang tahun 2020 - 2026
    filtered = []
    for f in all_perm_files:
        fp = f.get('folder_path', '')
        name = f.get('name', '')
        
        # Cek kecocokan tahun
        is_matched = False
        matched_year = ""
        for yr in TARGET_YEARS:
            if f"/{yr}" in fp or f" {yr}" in fp or f" {yr}" in name or f"_{yr}" in name or f"-{yr}" in name or f".{yr}" in name or f"Tahun {yr}" in name or f"TAHUN {yr}" in name or f"Th {yr}" in name or f"Thn {yr}" in name:
                is_matched = True
                matched_year = yr
                break
        
        # Tambahan: cek jika folder path secara eksplisit adalah 2020-2026
        for yr in TARGET_YEARS:
            parts = fp.split('/')
            if len(parts) > 1 and parts[1] == yr:
                is_matched = True
                matched_year = yr
                break

        if is_matched:
            f['matched_year'] = matched_year
            filtered.append(f)

    # Urutkan berdasarkan tahun descending, lalu nama
    filtered.sort(key=lambda x: (x.get('matched_year', ''), x.get('name', '')), reverse=True)

    print(f"🎯 Dokumen PERMENDAGRI 2020 - 2026 yang berhasil dikurasi: {len(filtered)} dokumen")
    for f in filtered:
        print(f"  [{f['matched_year']}] {f['name']} ({f.get('folder_path')})")

    out_file = "/home/aseps/MCP/storage/reports/permendagri_2020_2026_raw.json"
    with open(out_file, 'w', encoding='utf-8') as out:
        json.dump(filtered, out, indent=2, ensure_ascii=False)
    print(f"\n💾 Data mentah berhasil disimpan ke: {out_file}")

if __name__ == '__main__':
    main()
