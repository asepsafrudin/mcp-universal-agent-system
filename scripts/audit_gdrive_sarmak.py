#!/usr/bin/env python3
"""Audit folder Google Drive 'Sarmak Pemerintah Daerah' (1Me3rq8ofC9ft5YcGCKQTv7Sn4-aZ3GCm)."""
import subprocess
import json
import os

AUDIT_JSON_PATH = '/home/aseps/MCP/storage/admin_data/gdrive_audit_1Me3.json'
OUT_REPORT_PATH = '/home/aseps/MCP/storage/admin_data/gdrive_sarmak_full_inventory.json'

with open(AUDIT_JSON_PATH) as f:
    items = json.load(f)

dirs = [x for x in items if x.get('IsDir')]

inventory = []

print(f"Mengaudit {len(dirs)} subfolder di Google Drive 'Sarmak Pemerintah Daerah'...")

for d in sorted(dirs, key=lambda x: x['Name']):
    d_name = d['Name']
    d_id = d['ID']
    cmd = ['timeout', '10s', 'rclone', 'lsjson', 'gdrive:', '--drive-root-folder-id', d_id]
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0:
        print(f"⚠️ Gagal membaca folder {d_name}: {res.stderr.strip()}")
        continue
    try:
        sub_items = json.loads(res.stdout)
        files = [x for x in sub_items if not x.get('IsDir')]
        print(f"📁 {d_name} ({len(files)} file):")
        for f in files:
            file_entry = {
                'folder_name': d_name,
                'folder_id': d_id,
                'file_name': f['Name'],
                'file_id': f.get('ID', ''),
                'size_bytes': f.get('Size', 0),
                'mime_type': f.get('MimeType', ''),
                'mod_time': f.get('ModTime', '')
            }
            inventory.append(file_entry)
            print(f"   - {f['Name']} ({f.get('Size', 0):,} bytes)")
    except Exception as e:
        print(f"⚠️ JSON parse error pada {d_name}: {e}")

with open(OUT_REPORT_PATH, 'w') as f:
    json.dump(inventory, f, indent=2, ensure_ascii=False)

print(f"\n✅ Total file teridentifikasi: {len(inventory)}")
print(f"✅ Disimpan ke {OUT_REPORT_PATH}")
