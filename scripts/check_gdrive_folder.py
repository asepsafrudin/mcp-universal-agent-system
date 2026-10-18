#!/usr/bin/env python3
import os, sys, json
sys.path.append("/home/aseps/MCP/workspace/Gdrive-sync/shared")
from dotenv import load_dotenv
load_dotenv("/home/aseps/MCP/workspace/Gdrive-sync/.env")
from gdrive_ops import GoogleWorkspaceOps

ops = GoogleWorkspaceOps()

def list_recursive(folder_id, prefix=''):
    results = []
    try:
        files = ops.list_files(folder_id=folder_id)
        for f in files:
            if f.get('mimeType') == 'application/vnd.google-apps.folder':
                sub = list_recursive(f.get('id'), prefix + f.get('name') + '/')
                results.extend(sub)
            else:
                results.append({
                    'name': prefix + f.get('name'),
                    'id': f.get('id'),
                    'mimeType': f.get('mimeType')
                })
    except Exception as e:
        print(f"Error listing folder {folder_id}: {e}")
    return results

for fid, desc in [
    ("1IImC7lLobDnHoKPaYhmfpUjB951rki4R", "Folder Lama (README.md)"),
    ("1Me3rq8ofC9ft5YcGCKQTv7Sn4-aZ3GCm", "Folder URL User (1Me3rq8ofC9ft5YcGCKQTv7Sn4-aZ3GCm)")
]:
    print("\n" + "=" * 70)
    print(f"Mengecek {desc}: {fid}")
    print("=" * 70)
    res = list_recursive(fid)
    print(f"Total file ditemukan: {len(res)}")
    for r in res[:25]:
        print(f"  - {r['name']} ({r['id']})")
    if len(res) > 25:
        print(f"  ... dan {len(res) - 25} file lainnya.")
