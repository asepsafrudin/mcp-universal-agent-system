#!/usr/bin/env python3
"""
docTR Dataset Uploader
========================================================================
Zips the prepared docTR fine-tuning dataset and uploads it to Google Drive
using the workspace service account credentials. Prints the File ID so it
can be seamlessly downloaded in Google Colab.
"""

import os
import sys
import shutil
import logging
from pathlib import Path
from google.oauth2 import service_account
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

# Setup logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger("doctr_dataset_uploader")

BASE_DIR = Path("/home/aseps/MCP/korespondensi-server")
TARGET_DIR = BASE_DIR / "dataset" / "doctr_finetune"
ZIP_OUT_PATH = BASE_DIR / "dataset" / "doctr_finetune"

SERVICE_ACCOUNT_FILE = "/home/aseps/MCP/config/credentials/google/mcp-gmail-482015-682b788ee191.json"
COLAB_OUTPUT_FOLDER = "1UJ4yIGiY7I-V4fwHxCePzGFkX4O5Mv29"

def zip_dataset():
    """Zips target fine-tune dataset."""
    logger.info("⚡ Zipping dataset/doctr_finetune folder...")
    zip_file = shutil.make_archive(str(ZIP_OUT_PATH), 'zip', str(TARGET_DIR))
    logger.info(f"✅ Dataset zipped successfully to: {zip_file}")
    return Path(zip_file)

def upload_to_drive(zip_file_path: Path):
    """Uploads zip dataset to GDrive folder."""
    logger.info("🔄 Connecting to Google Drive via Service Account...")
    creds = service_account.Credentials.from_service_account_file(
        SERVICE_ACCOUNT_FILE,
        scopes=["https://www.googleapis.com/auth/drive"]
    )
    service = build("drive", "v3", credentials=creds)
    
    # Check if a previous doctr_finetune.zip exists in the folder and delete/overwrite it to avoid bloat
    logger.info("🔍 Checking for existing doctr_finetune.zip in Drive...")
    query = f"'{COLAB_OUTPUT_FOLDER}' in parents and name = 'doctr_finetune.zip' and trashed = false"
    results = service.files().list(q=query, fields="files(id, name)").execute()
    files = results.get("files", [])
    for f in files:
        logger.info(f"   🗑️ Deleting old file: {f['name']} (ID: {f['id']})")
        service.files().delete(fileId=f['id']).execute()
        
    logger.info("⏳ Uploading doctr_finetune.zip to Drive...")
    file_metadata = {
        'name': 'doctr_finetune.zip',
        'parents': [COLAB_OUTPUT_FOLDER]
    }
    
    media = MediaFileUpload(
        str(zip_file_path),
        mimetype='application/zip',
        resumable=True
    )
    
    uploaded_file = service.files().create(
        body=file_metadata,
        media_body=media,
        fields='id, name, webViewLink'
    ).execute()
    
    file_id = uploaded_file.get('id')
    logger.info(f"\n🎉 UPLOAD SUCCESSFUL!")
    logger.info(f"   - File Name: {uploaded_file.get('name')}")
    logger.info(f"   - File ID: {file_id}")
    logger.info(f"   - Link: {uploaded_file.get('webViewLink')}")
    
    return file_id

def main():
    if not TARGET_DIR.exists():
        logger.error(f"Target directory {TARGET_DIR} does not exist. Run prepare_doctr_dataset.py first!")
        sys.exit(1)
        
    zip_path = zip_dataset()
    file_id = upload_to_drive(zip_path)
    
    # Store the file ID locally so our updater script can read it and inject it directly into the Colab notebook!
    id_file = BASE_DIR / "dataset" / "doctr_finetune_id.txt"
    id_file.write_text(file_id)
    logger.info(f"💾 File ID saved locally to: {id_file}")

if __name__ == "__main__":
    main()
