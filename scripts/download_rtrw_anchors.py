#!/usr/bin/env python3
"""
Skrip pengunduh dokumen evaluasi RTRW Jateng & DIY dari Google Drive
ke storage/admin_data/eval_anchors/domain_representative/rtrw_evaluasi/
"""
import os
import sys
import io
from pathlib import Path
from google.oauth2.credentials import Credentials
from google.auth.transport.requests import Request
from googleapiclient.discovery import build
from googleapiclient.http import MediaIoBaseDownload

TOKEN_PATH = "/home/aseps/MCP/config/credentials/google/asepsafrudin/token.json"
TARGET_DIR = "/home/aseps/MCP/storage/admin_data/eval_anchors/domain_representative/rtrw_evaluasi"

def get_drive_service():
    if not os.path.exists(TOKEN_PATH):
        print(f"❌ Token tidak ditemukan di: {TOKEN_PATH}")
        sys.exit(1)
        
    creds = Credentials.from_authorized_user_file(TOKEN_PATH)
    if creds.expired and creds.refresh_token:
        print("🔄 Memperbarui access token OAuth...")
        creds.refresh(Request())
        with open(TOKEN_PATH, 'w') as f:
            f.write(creds.to_json())
            
    return build('drive', 'v3', credentials=creds)

def search_and_download():
    os.makedirs(TARGET_DIR, exist_ok=True)
    service = get_drive_service()
    
    # Kueri spesifik untuk dokumen RTRW Jateng dan DIY
    query = (
        "trashed = false and ("
        "name contains 'RTRW JATENG' or "
        "name contains 'EVALUASI RTRW DIY' or "
        "name contains 'EVALUASI RTRWP DIY'"
        ")"
    )
    
    print(f"🔍 Mencari file dengan query: {query}...")
    resp = service.files().list(
        q=query,
        pageSize=50,
        fields="files(id, name, mimeType, size)",
        supportsAllDrives=True,
        includeItemsFromAllDrives=True
    ).execute()
    
    files = resp.get('files', [])
    print(f"📋 Ditemukan {len(files)} file yang cocok.")
    
    for f in files:
        file_id = f['id']
        name = f['name']
        size = f.get('size', 'N/A')
        print(f"⬇️ Mengunduh: {name} (ID: {file_id}, Size: {size} bytes)...")
        
        dest_path = os.path.join(TARGET_DIR, name)
        
        request = service.files().get_media(fileId=file_id)
        fh = io.FileIO(dest_path, 'wb')
        downloader = MediaIoBaseDownload(fh, request)
        
        done = False
        while not done:
            status, done = downloader.next_chunk()
            if status:
                print(f"   Progres {name}: {int(status.progress() * 100)}%")
        
        print(f"✅ Selesai: {dest_path}")

if __name__ == "__main__":
    search_and_download()
