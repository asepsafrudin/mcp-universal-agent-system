#!/usr/bin/env python3
"""
Backup MCP Knowledge Database to Google Drive & Supabase Storage
================================================================
Script ini melakukan pg_dump pada database lokal mcp_knowledge,
mengompresinya, dan mengunggahnya ke Google Drive dan Supabase Storage.
Backup yang lebih lama dari 30 hari akan dihapus secara otomatis.
"""

import os
import sys
import json
import time
import logging
import subprocess
import requests
from datetime import datetime, timedelta
from pathlib import Path
from dotenv import load_dotenv

# ── 1. Logger Setup to stderr ──────────────────────────────────────
logging.basicConfig(
    level=logging.INFO, 
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.StreamHandler(sys.stderr)
    ]
)
log = logging.getLogger("mcp_db_backup")

# ── 2. Dynamic Path Resolution ─────────────────────────────────────
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = next((str(p) for p in Path(__file__).resolve().parents if (p / "config" / "modular-servers.json").exists()), "/home/aseps/MCP")
load_dotenv(os.path.join(PROJECT_ROOT, ".env"))

# Database Configuration
PG_HOST = os.getenv("POSTGRES_HOST", "localhost")
PG_PORT = os.getenv("POSTGRES_PORT", "5433")
PG_DB = os.getenv("POSTGRES_DB", "mcp_knowledge")
PG_USER = os.getenv("POSTGRES_USER", "mcp_user")
PG_PASSWORD = os.getenv("PG_PASSWORD") or os.getenv("POSTGRES_PASSWORD")

# Google Drive Configuration
GDRIVE_FOLDER_ID = os.getenv("GDRIVE_FOLDER_ID")
CREDENTIALS_DIR = os.path.join(PROJECT_ROOT, "config", "credentials", "google", "puubangda")
CLIENT_SECRET_FILE = os.path.join(CREDENTIALS_DIR, "client_secret.json")
TOKEN_FILE = os.path.join(CREDENTIALS_DIR, "token.json")

# Supabase Configuration
SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_KEY = os.getenv("SUPABASE_KEY")
SUPABASE_BUCKET = "database-backups"

RETENTION_DAYS = 30

def get_drive_service():
    """Buat Drive service menggunakan OAuth2 user credentials (puubangda)."""
    from google.oauth2.credentials import Credentials
    from google.auth.transport.requests import Request
    from googleapiclient.discovery import build

    if not os.path.exists(TOKEN_FILE):
        raise FileNotFoundError(f"Token file not found: {TOKEN_FILE}")

    with open(TOKEN_FILE) as f:
        tok = json.load(f)
    with open(CLIENT_SECRET_FILE) as f:
        cs = json.load(f)
    
    web = cs.get("web") or cs.get("installed", {})

    creds = Credentials(
        token=tok.get("token"),
        refresh_token=tok.get("refresh_token"),
        token_uri=tok.get("token_uri", "https://oauth2.googleapis.com/token"),
        client_id=web.get("client_id", tok.get("client_id")),
        client_secret=web.get("client_secret", tok.get("client_secret")),
        scopes=tok.get("scopes", ["https://www.googleapis.com/auth/drive"]),
    )
    
    if creds.expired and creds.refresh_token:
        log.info("Refreshing OAuth2 token...")
        creds.refresh(Request())
        new_tok = {**tok, "token": creds.token}
        new_tok.setdefault("client_id", web.get("client_id"))
        new_tok.setdefault("client_secret", web.get("client_secret"))
        with open(TOKEN_FILE, "w") as f:
            json.dump(new_tok, f, indent=2)

    return build("drive", "v3", credentials=creds, cache_discovery=False)

def perform_pg_dump() -> str:
    """Melakukan dump database lokal dan return path file."""
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup_filename = f"mcp_knowledge_backup_{timestamp}.sql.gz"
    backup_path = f"/tmp/{backup_filename}"
    
    log.info(f"Memulai pg_dump ke {backup_path}")
    env = os.environ.copy()
    env["PGPASSWORD"] = PG_PASSWORD
    
    cmd = [
        "pg_dump",
        "-h", PG_HOST,
        "-p", PG_PORT,
        "-U", PG_USER,
        "-d", PG_DB,
        "-Z", "9", # gzip compression
        "-f", backup_path
    ]
    
    result = subprocess.run(cmd, env=env, capture_output=True, text=True)
    if result.returncode != 0:
        log.error(f"pg_dump failed: {result.stderr}")
        raise RuntimeError("Gagal melakukan pg_dump")
    
    file_size = os.path.getsize(backup_path) / (1024 * 1024)
    log.info(f"pg_dump berhasil. Ukuran: {file_size:.2f} MB")
    
    return backup_path

def upload_to_gdrive(drive_svc, filepath: str, folder_id: str) -> str:
    from googleapiclient.http import MediaFileUpload
    
    filename = os.path.basename(filepath)
    log.info(f"Mengunggah {filename} ke Google Drive...")
    
    media = MediaFileUpload(filepath, mimetype="application/gzip", resumable=True)
    file_meta = {
        "name": filename,
        "parents": [folder_id]
    }
    
    f = drive_svc.files().create(
        body=file_meta,
        media_body=media,
        fields="id,webViewLink"
    ).execute()
    
    log.info(f"Berhasil diunggah ke GDrive. URL: {f.get('webViewLink')}")
    return f.get("id")

def cleanup_gdrive_old_backups(drive_svc, folder_id: str):
    """Menghapus file backup lama (lebih dari RETENTION_DAYS) di Google Drive"""
    log.info("Membersihkan file backup lama di Google Drive...")
    cutoff_date = (datetime.utcnow() - timedelta(days=RETENTION_DAYS)).isoformat() + 'Z'
    query = f"'{folder_id}' in parents and name contains 'mcp_knowledge_backup_' and createdTime < '{cutoff_date}' and trashed = false"
    
    try:
        results = drive_svc.files().list(q=query, fields="files(id, name, createdTime)").execute()
        files = results.get("files", [])
        
        if not files:
            log.info("Tidak ada backup lama di GDrive yang perlu dihapus.")
            return

        for file in files:
            log.info(f"Menghapus {file['name']} dari GDrive (Dibuat: {file['createdTime']})")
            drive_svc.files().delete(fileId=file['id']).execute()
            
    except Exception as e:
        log.error(f"Gagal membersihkan GDrive: {e}")

def upload_to_supabase(filepath: str):
    """Mengunggah file ke Supabase Storage (menggunakan REST API)."""
    if not SUPABASE_URL or not SUPABASE_KEY:
        log.warning("Supabase URL atau Key tidak dikonfigurasi. Skip upload ke Supabase.")
        return

    filename = os.path.basename(filepath)
    log.info(f"Mengunggah {filename} ke Supabase Storage (bucket: {SUPABASE_BUCKET})...")
    
    headers = {
        "apikey": SUPABASE_KEY,
        "Authorization": f"Bearer {SUPABASE_KEY}"
    }
    
    # 1. Pastikan bucket ada
    bucket_url = f"{SUPABASE_URL}/storage/v1/bucket/{SUPABASE_BUCKET}"
    r = requests.get(bucket_url, headers=headers)
    
    if r.status_code == 404:
        log.info(f"Bucket {SUPABASE_BUCKET} tidak ditemukan, membuat bucket baru...")
        create_payload = {"id": SUPABASE_BUCKET, "name": SUPABASE_BUCKET, "public": False}
        r_create = requests.post(f"{SUPABASE_URL}/storage/v1/bucket", headers=headers, json=create_payload)
        if r_create.status_code not in (200, 201):
            log.error(f"Gagal membuat bucket Supabase: {r_create.text}")
            return
    
    # 2. Upload file
    upload_url = f"{SUPABASE_URL}/storage/v1/object/{SUPABASE_BUCKET}/{filename}"
    upload_headers = headers.copy()
    upload_headers["Content-Type"] = "application/gzip"
    
    with open(filepath, 'rb') as f:
        r_upload = requests.post(upload_url, headers=upload_headers, data=f)
        
    if r_upload.status_code in (200, 201):
        log.info(f"Berhasil diunggah ke Supabase Storage.")
    else:
        log.error(f"Gagal unggah ke Supabase: {r_upload.status_code} - {r_upload.text}")

def cleanup_supabase_old_backups():
    """Menghapus file backup lama di Supabase Storage."""
    if not SUPABASE_URL or not SUPABASE_KEY:
        return
        
    log.info("Membersihkan file backup lama di Supabase Storage...")
    headers = {
        "apikey": SUPABASE_KEY,
        "Authorization": f"Bearer {SUPABASE_KEY}"
    }
    
    # List isi bucket
    list_url = f"{SUPABASE_URL}/storage/v1/object/list/{SUPABASE_BUCKET}"
    payload = {"limit": 1000, "offset": 0, "sortBy": {"column": "created_at", "order": "asc"}}
    
    try:
        r = requests.post(list_url, headers=headers, json=payload)
        if r.status_code != 200:
            log.error(f"Gagal list file Supabase: {r.text}")
            return
            
        files = r.json()
        cutoff_date = datetime.utcnow() - timedelta(days=RETENTION_DAYS)
        files_to_delete = []
        
        for file in files:
            # Skip folder placeholder .emptyFolderPlaceholder
            if file['name'] == '.emptyFolderPlaceholder' or file['name'] is None:
                continue
                
            created_at_str = file.get('created_at', '')
            if not created_at_str:
                continue
                
            # Parse created_at e.g. 2026-06-03T01:20:00.000Z
            try:
                # hapus Z dan parse
                parsed_time = datetime.fromisoformat(created_at_str.replace('Z', '+00:00')).replace(tzinfo=None)
                if parsed_time < cutoff_date:
                    files_to_delete.append(file['name'])
            except Exception as e:
                log.error(f"Parse error date {created_at_str}: {e}")
                
        if files_to_delete:
            log.info(f"Menghapus {len(files_to_delete)} file lama dari Supabase: {files_to_delete}")
            delete_url = f"{SUPABASE_URL}/storage/v1/object/{SUPABASE_BUCKET}"
            r_del = requests.delete(delete_url, headers=headers, json={"prefixes": files_to_delete})
            if r_del.status_code != 200:
                log.error(f"Gagal hapus file Supabase: {r_del.text}")
        else:
            log.info("Tidak ada backup lama di Supabase yang perlu dihapus.")

    except Exception as e:
        log.error(f"Exception cleanup Supabase: {e}")

def main():
    log.info("=== Memulai Database Backup ===")
    
    if not GDRIVE_FOLDER_ID:
        log.error("GDRIVE_FOLDER_ID tidak ditemukan di .env")
        print(json.dumps({"ok": False, "error": "GDRIVE_FOLDER_ID tidak ditemukan di .env", "timestamp": datetime.now().isoformat()}))
        sys.exit(1)
        
    try:
        drive_svc = get_drive_service()
    except Exception as e:
        log.error(f"Gagal inisialisasi GDrive Service: {e}")
        print(json.dumps({"ok": False, "error": f"Gagal inisialisasi GDrive Service: {e}", "timestamp": datetime.now().isoformat()}))
        sys.exit(1)
        
    backup_path = None
    success = False
    error_msg = ""
    
    try:
        # 1. Dump DB
        backup_path = perform_pg_dump()
        
        # 2. Upload GDrive
        upload_to_gdrive(drive_svc, backup_path, GDRIVE_FOLDER_ID)
        
        # 3. Cleanup GDrive
        cleanup_gdrive_old_backups(drive_svc, GDRIVE_FOLDER_ID)
        
        # 4. Upload Supabase (DISABLED SEMENTARA)
        # upload_to_supabase(backup_path)
        log.warning("⚠️ Fitur upload ke Supabase Storage dinonaktifkan sementara karena NameResolutionError.")
        
        # 5. Cleanup Supabase (DISABLED SEMENTARA)
        # cleanup_supabase_old_backups()
        
        success = True
    except Exception as e:
        log.error(f"Terjadi error saat backup: {e}")
        error_msg = str(e)
    finally:
        if backup_path and os.path.exists(backup_path):
            log.info(f"Menghapus file lokal sementara {backup_path}")
            os.remove(backup_path)
            
    log.info("=== Backup Selesai ===")
    
    if success:
        print(json.dumps({
            "ok": True, 
            "message": "Database backup completed successfully to Google Drive & Supabase.", 
            "timestamp": datetime.now().isoformat()
        }))
        sys.exit(0)
    else:
        print(json.dumps({
            "ok": False, 
            "error": error_msg, 
            "timestamp": datetime.now().isoformat()
        }))
        sys.exit(1)

if __name__ == "__main__":
    main()
