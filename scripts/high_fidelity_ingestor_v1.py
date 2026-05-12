
import os
import sys
import asyncio
import argparse
from datetime import datetime, timedelta
from google.oauth2 import service_account
from googleapiclient.discovery import build
from googleapiclient.http import MediaIoBaseDownload
import io
import json

# Setup Paths
sys.path.append("/home/aseps/MCP")
sys.path.append("/home/aseps/MCP/core/mcp-unified")

from core.vision_config import get_config, ProcessingResult
from memory.vision_repository import save_vision_result, close_pool
from skills.ocr.processor import OCRProcessor

# Constants
FOLDER_ID = "1nOSdCYDqn2YD3D3tuMbgAtrE6f0_E064" # Default: PUU
NAMESPACE = "STRICT_ARSIP_PUU"
SERVICE_ACCOUNT_FILE = '/home/aseps/MCP/config/credentials/google/mcp-gmail-482015-682b788ee191.json'

class HighFidelityIngestor:
    def __init__(self, folder_id=FOLDER_ID, days=1):
        self.folder_id = folder_id
        self.days = days
        self.creds = service_account.Credentials.from_service_account_file(
            SERVICE_ACCOUNT_FILE,
            scopes=["https://www.googleapis.com/auth/drive.readonly"]
        )
        self.service = build("drive", "v3", credentials=self.creds)
        self.ocr = OCRProcessor()

    async def run(self):
        print(f"🔍 Scanning GDrive folder: {self.folder_id} (Last {self.days} days)...")
        
        past_date = (datetime.now() - timedelta(days=self.days)).strftime('%Y-%m-%dT%H:%M:%SZ')
        query = f"'{self.folder_id}' in parents and modifiedTime > '{past_date}' and trashed = false"
        results = self.service.files().list(q=query, fields="files(id, name, mimeType, md5Checksum, size)").execute()
        files = results.get('files', [])

        if not files:
            print("📊 No new files found.")
            return

        for f in files:
            file_id = f['id']
            file_name = f['name']
            mime_type = f['mimeType']
            file_size = int(f.get('size', 0))
            file_hash = f.get('md5Checksum', '')
            
            if mime_type != 'application/pdf':
                continue

            print(f"🔄 Processing: {file_name}...")
            
            # Download
            request = self.service.files().get_media(fileId=file_id)
            fh = io.BytesIO()
            downloader = MediaIoBaseDownload(fh, request)
            done = False
            while done is False:
                status, done = downloader.next_chunk()
            
            file_content = fh.getvalue()
            
            # High Fidelity Extraction (One-Shot)
    ***REMOVED***
                # 1. Get Vision Response
                print(f"   📷 Vision API Call (Spatial)...")
                vision_res = await self.ocr.extract_text_vision(file_content)
                raw_response = vision_res.get('raw_response')
                full_text = vision_res.get('text', '')

                if not raw_response:
                    print(f"      ⚠️ No raw response from Vision API")
                    continue

                # 2. Extract Metadata Spatially
                print(f"   📐 Spatial Metadata Extraction...")
                metadata = self.ocr.extract_metadata_spatially(raw_response)
                
                print(f"      - Nomor: {metadata.get('nomor', '❌')}")
                print(f"      - Tanggal: {metadata.get('tanggal', '❌')}")
                print(f"      - Hal: {metadata.get('hal', '❌')[:50] if metadata.get('hal') else '❌'}...")

                # 3. Prepare Result Object
                result = ProcessingResult(
                    file_name=file_name,
                    file_path=f"gdrive://{file_id}",
                    file_hash=file_hash,
                    file_size_bytes=file_size,
                    mime_type=mime_type,
                    namespace=NAMESPACE,
                    extracted_text=full_text,
                    confidence_score=0.9,
                    processing_method="vision-spatial",
                    model_used="google_vision_spatial",
                    document_type="Nota Dinas",
                    status="success",
                    extracted_entities={**metadata, "gdrive_id": file_id},
                    processing_metadata={"ingested_at": datetime.now().isoformat()},
                    ltm_key=f"gdrive://{file_id}",
                    tenant_id="default",
                    gdrive_url=f"https://drive.google.com/file/d/{file_id}/view",
                    summary_ai="Automated High-Fidelity Extraction",
                    signer_name=metadata.get("signer", "")
                )

                # 4. Save to DB
                db_res = await save_vision_result(result)
                if db_res.get('success'):
                    print(f"   ✅ Saved to Database. ID: {db_res.get('id')}")
                else:
                    print(f"   ❌ DB Save Failed: {db_res.get('error')}")

            except Exception as e:
                import traceback
                print(f"   ❌ Error processing {file_name}: {e}")
                traceback.print_exc()

        await close_pool()

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--folder-id", type=str, default=FOLDER_ID)
    parser.add_argument("--days", type=int, default=1)
    args = parser.parse_args()
    
    ingestor = HighFidelityIngestor(folder_id=args.folder_id, days=args.days)
    asyncio.run(ingestor.run())
