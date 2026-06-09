#!/usr/bin/env python3
"""
Uploads the local OCR dataset to Google Drive for Colab Processing.
"""
import os
import zipfile
import logging
from pathlib import Path
from google.oauth2 import service_account
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger("upload_to_colab")

BASE_DIR = Path("/home/aseps/MCP")
DATA_DIR = BASE_DIR / "data" / "downloads" / "gdrive_data"
ZIP_OUT_PATH = BASE_DIR / "scratch" / "batch_ocr_input.zip"

SERVICE_ACCOUNT_FILE = "/home/aseps/MCP/config/credentials/google/mcp-gmail-482015-682b788ee191.json"
COLAB_OUTPUT_FOLDER = "1UJ4yIGiY7I-V4fwHxCePzGFkX4O5Mv29"

ALLOWED_EXTENSIONS = {'.pdf', '.png', '.jpg', '.jpeg'}

def zip_dataset():
    logger.info("Zipping dataset (excluding _processed folders)...")
    with zipfile.ZipFile(ZIP_OUT_PATH, 'w', zipfile.ZIP_DEFLATED) as zipf:
        for root, dirs, files in os.walk(DATA_DIR):
            dirs[:] = [d for d in dirs if not d.endswith('_processed')]
            for file in files:
                if Path(file).suffix.lower() in ALLOWED_EXTENSIONS:
                    file_path = Path(root) / file
                    arcname = file_path.relative_to(DATA_DIR)
                    zipf.write(file_path, arcname)
    logger.info(f"Dataset zipped successfully to: {ZIP_OUT_PATH}")
    return ZIP_OUT_PATH

def upload_to_drive(zip_file_path: Path):
    logger.info("Connecting to Google Drive...")
    creds = service_account.Credentials.from_service_account_file(
        SERVICE_ACCOUNT_FILE,
        scopes=["https://www.googleapis.com/auth/drive"]
    )
    service = build("drive", "v3", credentials=creds)

    # Check for existing file
    query = f"'{COLAB_OUTPUT_FOLDER}' in parents and name = 'batch_ocr_input.zip' and trashed = false"
    results = service.files().list(q=query, fields="files(id, name)").execute()
    for f in results.get("files", []):
        logger.info(f"Deleting old file: {f['name']} (ID: {f['id']})")
        service.files().delete(fileId=f['id']).execute()

    logger.info("Uploading batch_ocr_input.zip to Drive...")
    file_metadata = {
        'name': 'batch_ocr_input.zip',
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
    
    logger.info("UPLOAD SUCCESSFUL!")
    logger.info(f"File ID: {uploaded_file.get('id')}")
    return uploaded_file.get('id')

if __name__ == "__main__":
    if not DATA_DIR.exists():
        logger.error(f"Directory {DATA_DIR} not found.")
        exit(1)
        
    zip_path = zip_dataset()
    upload_to_drive(zip_path)
