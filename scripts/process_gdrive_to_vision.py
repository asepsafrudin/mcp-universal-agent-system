import os
import sys
import json
import hashlib
import asyncio
from pathlib import Path
from datetime import datetime
from google.oauth2 import service_account
from googleapiclient.discovery import build
from googleapiclient.http import MediaIoBaseDownload
import io

# Add project root to path
PROJECT_ROOT = "/home/aseps/MCP"
sys.path.insert(0, os.path.join(PROJECT_ROOT, "core/mcp-unified"))
sys.path.insert(0, os.path.join(PROJECT_ROOT, "korespondensi-server"))

from src.ollama_service import generate_document_summary
from src.services.logic_service import CorrespondenceLogicService
from core.vision_config import get_config, classify_document_type, calculate_content_quality
from memory.vision_repository import save_vision_result, check_duplicate, check_duplicate_by_gdrive_id
from core.vision_config import ProcessingResult

# Import Centralized OCR Skill
from skills.ocr.processor import OCRProcessor

# Configuration
SERVICE_ACCOUNT_FILE = "/home/aseps/MCP/config/credentials/google/mcp-gmail-482015-682b788ee191.json"
FOLDER_ID = "1c5yrZO4o6DW_R_cFtRl1EVBedfcVCNCl"
NAMESPACE = "GDRIVE_ARSIP_AUDIT"

class GDriveVisionIngestor:
    def __init__(self, folder_id=FOLDER_ID, namespace=NAMESPACE, days=0, ai_provider="auto"):
        self.folder_id = folder_id
        self.namespace = namespace
        self.days = days
        self.ai_provider = ai_provider
        self.config = get_config()
        # Set Google Vision Credentials Environment Variable
        os.environ["GOOGLE_APPLICATION_CREDENTIALS"] = SERVICE_ACCOUNT_FILE
        self.creds = service_account.Credentials.from_service_account_file(
            SERVICE_ACCOUNT_FILE,
            scopes=["https://www.googleapis.com/auth/drive.readonly"]
        )
        self.service = build("drive", "v3", credentials=self.creds)
        self.stats = {'found': 0, 'processed': 0, 'skipped': 0, 'errors': 0}
        self.logic = CorrespondenceLogicService()
        self.ocr = OCRProcessor() # Use Shared Skill

    def list_files_recursive(self, folder_id, path_prefix=""):
        files = []
        page_token = None
        
        # Strategy 2: Date Filtering (Modified Time)
        q_date = ""
        if self.days > 0:
            past_date = (datetime.now() - timedelta(days=self.days)).strftime('%Y-%m-%dT%H:%M:%SZ')
            q_date = f" and modifiedTime > '{past_date}'"

        while True:
            # Strategy 1 & 3: Field Selection (md5Checksum) and recursive logic
            query = f"'{folder_id}' in parents and trashed = false{q_date}"
            results = self.service.files().list(
                q=query,
                fields="nextPageToken, files(id, name, mimeType, webViewLink, md5Checksum, modifiedTime, size)",
                pageToken=page_token
            ).execute()
            
            for f in results.get('files', []):
                if f['mimeType'] == 'application/vnd.google-apps.folder':
                    files.extend(self.list_files_recursive(f['id'], f"{path_prefix}{f['name']}/"))
                elif f['mimeType'] in ['application/pdf', 'application/vnd.openxmlformats-officedocument.wordprocessingml.document']:
                    f['full_path'] = f"{path_prefix}{f['name']}"
                    files.append(f)
            
            page_token = results.get('nextPageToken')
            if not page_token:
                break
        return files

    async def process_file(self, file_meta):
        file_id = file_meta['id']
        file_name = file_meta['name']
        mime_type = file_meta['mimeType']
        display_path = file_meta['full_path']
        web_link = file_meta.get('webViewLink', '')
        gdrive_md5 = file_meta.get('md5Checksum')

        print(f"🔄 Processing: {display_path}...")

        # Strategy 1: Duplicate check BEFORE download using GDrive MD5
        if gdrive_md5:
            dup = await check_duplicate(gdrive_md5, self.namespace)
            if not dup.get('exists'):
                # Fallback: Check by GDrive ID (handles legacy records with SHA256)
                dup = await check_duplicate_by_gdrive_id(file_id, self.namespace)
            
            if dup.get('exists'):
                print(f"   ⏭️  Skipped (Duplicate via MD5/ID: {gdrive_md5 or file_id})")
                self.stats['skipped'] += 1
                return
        else:
            print(f"   ⚠️  No MD5 metadata found, falling back to download check.")

        # 1. Download (Only if new/different)
        request = self.service.files().get_media(fileId=file_id)
        fh = io.BytesIO()
        downloader = MediaIoBaseDownload(fh, request)
        done = False
        while not done:
            status, done = downloader.next_chunk()
        
        file_content = fh.getvalue()
        # Use MD5 if available, fallback to SHA256
        file_hash = gdrive_md5 if gdrive_md5 else self.ocr.get_file_hash(file_content)

        # 2. Final Duplicate check (in case MD5 was missing)
        if not gdrive_md5:
            dup = await check_duplicate(file_hash, self.namespace)
            if dup.get('exists'):
                print(f"   ⏭️  Skipped (Duplicate via Hash)")
                self.stats['skipped'] += 1
                return

        # 3. Extract Text via Shared Skill
        print(f"   📷 Extracting text...")
***REMOVED***
            text, page_count = await self.ocr.extract_text(file_content, mime_type, file_name)
            print(f"   ✨ Extraction complete: {len(text)} chars, {page_count} pages")
        except Exception as e:
            print(f"   ❌ Extraction Error: {e}")
            self.stats['errors'] += 1
            return

        if not text.strip():
            print(f"   ⚠️  No text found")
            self.stats['errors'] += 1
            return

        # 3.5 Extract Metadata Spatially (NEW: Anti-Bleeding Logic)
        print(f"   📐 Extracting Spatial Metadata (Anti-Bleeding)...")
        # For simplicity, we assume we want page 0. In a real scenario, we might iterate.
        # Note: extract_text needs to return the raw response for spatial to work, or we re-call.
        # Since extract_text in OCRProcessor usually returns text, we call a more specialized method.
        spatial_metadata = {}
***REMOVED***
            # We re-run vision with spatial return
            spatial_res = await self.ocr.extract_text_vision(file_content)
            spatial_metadata = self.ocr.extract_metadata_spatially(spatial_res)
            print(f"      - Nomor: {spatial_metadata.get('nomor', '❌')}")
            print(f"      - Tanggal: {spatial_metadata.get('tanggal', '❌')}")
            print(f"      - Hal: {spatial_metadata.get('hal', '❌')[:50]}...")
        except Exception as e:
            print(f"   ⚠️  Spatial Extraction error: {e}")

        # 4. Visual Analysis via Shared Skill
        print(f"   👁️  Analyzing Visuals (Signature/Stamp)...")
        viz_res = {"has_signature": False, "has_stamp": False}
***REMOVED***
            # We use first page for visual analysis
            import fitz
            if mime_type == 'application/pdf':
                doc = fitz.open(stream=file_content, filetype="pdf")
                page = doc.load_page(0)
                pix = page.get_pixmap()
                viz_res = self.ocr.analyze_visuals(pix.tobytes())
                doc.close()
            print(f"      - Signature: {'✅' if viz_res['has_signature'] else '❌'}")
            print(f"      - Stamp: {'✅' if viz_res['has_stamp'] else '❌'}")
        except Exception as e:
            print(f"   ⚠️  Visual Analysis error: {e}")

        # 3. AI Summary (Optional/Non-blocking)
        summary = ""
        if self.ai_provider != "none":
    ***REMOVED***
                summary = generate_document_summary(text, "formal", self.ai_provider)
            except Exception as e:
                print(f"   ⚠️ AI Summary failed (skipping): {e}")
                summary = "AI Summary unavailable."
        
        # 6. Extract Signer
        print(f"   👤 Extracting Signer via AI...")
        signer_prompt = (
            "Berdasarkan teks dokumen di bawah, siapa nama pejabat yang menandatangani dokumen ini? "
            "Ciri-cirinya: Biasanya ada di bagian akhir, di atas NIP atau pangkat. "
            "Keluarkan HANYA nama lengkap pejabat tersebut tanpa gelar jabatan. "
            f"Teks:\n\n{text[-2000:]}"
        )
        signer = generate_document_summary(signer_prompt, "formal", args.ai_provider)
        
        # 7. Analyze & Save
        confidence = self.calculate_confidence(text, mime_type)
        doc_type, _ = classify_document_type(text)
        
        # Merge spatial metadata with visual results
        entities = {**viz_res, **spatial_metadata}
        entities["gdrive_path"] = display_path
        
        result = ProcessingResult(
            file_name=file_name,
            file_path=f"gdrive://{file_id}",
            file_hash=file_hash,
            file_size_bytes=len(file_content),
            mime_type=mime_type,
            extracted_text=text,
            confidence_score=confidence,
            processing_method="vision",
            model_used="shared_skill/ocr_processor",
            processing_time_ms=0,
            document_type=doc_type,
            status="success",
            extracted_entities=entities,
            processing_metadata={
                "gdrive_id": file_id, 
                "ingested_at": datetime.now().isoformat(),
                "visual_audit": viz_res,
                "gdrive_md5": gdrive_md5
            },
            namespace=self.namespace,
            tenant_id="default",
            ltm_key="",
            gdrive_url=web_link,
            summary_ai=summary,
            signer_name=signer or ""
        )

        save_res = await save_vision_result(result, self.config)
        print(f"   ✅ Saved to SQL (ID: {save_res.get('id')}) | Confidence: {confidence:.2f}")
        self.stats['processed'] += 1

    def calculate_confidence(self, text, mime_type):
        base = 0.7 if 'pdf' in mime_type else 0.6
        quality = calculate_content_quality(text)
        return min(1.0, base + (quality['quality_score'] * 0.3))

    async def run(self):
        print(f"🔍 Scanning GDrive folder: {self.folder_id} (Days filter: {self.days if self.days > 0 else 'None'})...")
        files = self.list_files_recursive(self.folder_id)
        self.stats['found'] = len(files)
        
        if args.limit and args.limit > 0:
            print(f"✂️ Limiting to first {args.limit} files.")
            files = files[:args.limit]
            
        print(f"📊 Found {len(files)} files to process.")
        
        for f in files:
    ***REMOVED***
                await self.process_file(f)
            except Exception as e:
                print(f"   💥 Fatal error processing {f['name']}: {e}")
                self.stats['errors'] += 1
        
        print(f"\n✨ Done. Stats: {self.stats}")

if __name__ == "__main__":
    import argparse
    from datetime import timedelta
    parser = argparse.ArgumentParser(description="GDrive to Vision Ingestor (Optimized)")
    parser.add_argument("--ai-provider", type=str, choices=["auto", "ollama", "groq", "anthropic", "gemini", "none"], default="auto", help="AI provider")
    parser.add_argument("--limit", type=int, default=0, help="Limit number of files")
    parser.add_argument("--days", type=int, default=0, help="Scan only files modified in the last N days")
    parser.add_argument("--folder-id", type=str, default=FOLDER_ID, help="GDrive Folder ID to scan")
    
    args = parser.parse_args()
    
    ingestor = GDriveVisionIngestor(folder_id=args.folder_id, days=args.days)
    asyncio.run(ingestor.run())
