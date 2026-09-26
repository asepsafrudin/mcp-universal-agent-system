#!/usr/bin/env python3
"""
Pemeriksaan & Pemindaian Ulang Folder PERMENDAGRI setelah update oleh Pengguna
"""
import os
import sys
import json

sys.path.append(os.path.join(os.path.dirname(__file__), '..', 'workspace', 'Gdrive-sync', 'shared'))
from gdrive_ops import GoogleWorkspaceOps

ops = GoogleWorkspaceOps()
PERM_ID = "1aDgqXNJU9E_J8CCQfx-kdmEIgVzNo3XI"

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
                results.extend(list_folder_recursive(f['id'], curr_path))
            else:
                f['folder_path'] = path_prefix
                results.append(f)
        page_token = resp.get('nextPageToken')
        if not page_token:
            break
    return results

def main():
    print("Memindai struktur folder PERMENDAGRI terbaru...")
    all_files = list_folder_recursive(PERM_ID)
    print(f"Total files di PERMENDAGRI: {len(all_files)}")
    
    # Filter 2020-2026
    target_years = ['2020', '2021', '2022', '2023', '2024', '2025', '2026']
    recent = []
    for f in all_files:
        fp = f.get('folder_path', '')
        fn = f.get('name', '')
        if any(yr in fp for yr in target_years) or any(yr in fn for yr in target_years):
            recent.append(f)

    print(f"\nBerkas terdeteksi dalam rentang 2020 - 2026 ({len(recent)}):")
    for r in sorted(recent, key=lambda x: (x.get('folder_path'), x.get('name'))):
        print(f" - [{r.get('folder_path')}] {r.get('name')} ({r.get('mimeType')})")

    with open("/home/aseps/MCP/storage/reports/permendagri_scan_latest.json", "w") as out:
        json.dump(recent, out, indent=2)

if __name__ == '__main__':
    main()
