#!/usr/bin/env python3
import os
import sys
import json

sys.path.append(os.path.join(os.path.dirname(__file__), '..', 'workspace', 'Gdrive-sync', 'shared'))
from gdrive_ops import GoogleWorkspaceOps

ops = GoogleWorkspaceOps()
q = "trashed=false and modifiedTime > '2026-09-25T07:25:00'"
resp = ops.drive_service.files().list(
    q=q,
    pageSize=50,
    fields='files(id, name, mimeType, size, modifiedTime, parents, webViewLink)',
    orderBy='modifiedTime desc'
).execute()

files = resp.get('files', [])
print(f"Total file terdeteksi setelah 07:25 UTC: {len(files)}")
for f in files:
    print(f"[{f.get('modifiedTime')}] {f.get('name')} | Size: {f.get('size')} | Mime: {f.get('mimeType')}")
