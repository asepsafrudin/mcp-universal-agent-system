import os
import sys
import json
import hashlib
import tempfile
import asyncio
from pathlib import Path
from datetime import datetime
from google.oauth2 import service_account
from googleapiclient.discovery import build
from googleapiclient.http import MediaIoBaseDownload
import io

PROJECT_ROOT = "/home/aseps/MCP"
sys.path.insert(0, os.path.join(PROJECT_ROOT, "mcp-unified"))
sys.path.insert(0, os.path.join(PROJECT_ROOT, "korespondensi-server"))
sys.path.insert(0, "/home/aseps/MCP/workspace/korespondensi-server/src")

from ollama_service import generate_document_summary
from parser_nomor_nd import NomorNDParser
from core.vision_config import get_config, classify_document_type, calculate_content_quality
from memory.vision_repository import save_vision_result, check_duplicate
from core.vision_config import ProcessingResult

try:
    import fitz
    PYMUPDF_AVAILABLE = True
except:
    PYMUPDF_AVAILABLE = False

try:
    import pytesseract
    from pdf2image import convert_from_path
    OCR_AVAILABLE = True
except:
    OCR_AVAILABLE = False

try:
    from paddleocr import PaddleOCR
    PADDLE_AVAILABLE = True
except:
    PADDLE_AVAILABLE = False

try:
    from docx import Document
    PYTHON_DOCX_AVAILABLE = True
except:
    PYTHON_DOCX_AVAILABLE = False

SERVICE_ACCOUNT_FILE = "/home/aseps/MCP/config/credentials/google/mcp-gmail-482015-682b788ee191.json"

class GDriveVisionIngestor:
    def __init__(self, folder_id, namespace, limit=999, tone="formal", force_paddle=False, paddle_dpi=300, paddle_pages=3):
        self.folder_id = folder_id
        self.namespace = namespace
        self.tone = tone
        self.limit = min(limit, 100)
        self.force_paddle = force_paddle
        self.paddle_dpi = paddle_dpi
        self.paddle_pages = paddle_pages
        self.config = get_config()
        self.creds = service_account.Credentials.from_service_account_file(
            SERVICE_ACCOUNT_FILE,
            scopes=["https://www.googleapis.com/auth/drive.readonly"]
        )
        self.service = build("drive", "v3", credentials=self.creds)
        self.stats = {'found': 0, 'processed': 0, 'skipped': 0, 'errors': 0}
        self.parser = NomorNDParser()
        self.processed_count = 0
        
        if PADDLE_AVAILABLE:
            self.paddle_ocr = PaddleOCR(
                use_textline_orientation=True,
                lang='en',
                text_det_thresh=0.3
            )
            print(f"   🚀 PaddleOCR ready (DPI={self.paddle_dpi}, pages={self.paddle_pages}, force={force_paddle})")

    def list_files_recursive(self, folder_id, path_prefix=""):
        files = []
        page_token = None
        while True:
            query = f"'{folder_id}' in parents and trashed = false"
            results = self.service.files().list(
                q=query,
                fields="nextPageToken, files(id, name, mimeType, webViewLink)",
                pageToken=page_token
            ).execute()
            
            for f in results.get('files', []):
                if self.processed_count >= self.limit:
                    return files
                if f['mimeType'] == 'application/vnd.google-apps.folder':
                    files.extend(self.list_files_recursive(f['id'], f"{path_prefix}{f['name']}/"))
                    if len(files) >= self.limit:
                        return files[:self.limit]
                elif f['mimeType'] in ['application/pdf', 'application/vnd.openxmlformats-officedocument.wordprocessingml.document']:
                    f['full_path'] = f"{path_prefix}{f['name']}"
                    files.append(f)
                    self.processed_count += 1
                    if len(files) >= self.limit:
                        return files
            
            page_token = results.get('nextPageToken')
            if not page_token:
                break
        return files[:self.limit]

    async def process_file(self, file_meta):
        file_id = file_meta['id']
        file_name = file_meta['name']
        mime_type = file_meta['mimeType']
        display_path = file_meta['full_path']
        web_link = file_meta.get('webViewLink', '')

        print(f"🔄 Processing: {display_path}...")

***REMOVED***
            request = self.service.files().get_media(fileId=file_id)
            fh = io.BytesIO()
            downloader = MediaIoBaseDownload(fh, request)
            done = False
            while not done:
                status, done = downloader.next_chunk()
            
            file_content = fh.getvalue()
            file_hash = hashlib.sha256(file_content).hexdigest()

            dup = await check_duplicate(file_hash, self.namespace)
            if dup.get('exists'):
                print(f"   ⏭️ Duplicate skipped")
                self.stats['skipped'] += 1
                return

            # FIXED: Manual tempfile management
            tmp_path = Path(tempfile.mktemp(suffix=Path(file_name).suffix))
            tmp_path.write_bytes(file_content)
            print(f"   📁 tmp={tmp_path} ({len(file_content)} bytes)")

            text = ""
            if mime_type == 'application/pdf' and PYMUPDF_AVAILABLE:
                doc = fitz.open(tmp_path)
                text = "\n\n".join([page.get_text() for page in doc])
                doc.close()
            
            if len(text.strip()) < 100 and OCR_AVAILABLE and tmp_path.exists():
                print(f"   📷 OCR lightweight...")
        ***REMOVED***
                    images = convert_from_path(str(tmp_path), first_page=1, last_page=1, dpi=150)
                    if images:
                        text += "\n" + pytesseract.image_to_string(images[0], config='--psm 6')
                        print(f"   ✨ OCR added")
                except Exception as ocr_err:
                    print(f"   ⚠️ OCR fail: {ocr_err}")

            # Handwriting pipeline with PaddleOCR (CPU)
            paddle_handwriting = False
            if PADDLE_AVAILABLE and self.paddle_ocr and len(text.strip()) < 500:  # Low text → potential handwriting
                print(f"   ✍️ PaddleOCR handwriting detection...")
        ***REMOVED***
                    images = convert_from_path(str(tmp_path), first_page=1, last_page=2, dpi=200)
                    paddle_text = ""
                    for i, img in enumerate(images):
                        result = self.paddle_ocr.ocr(img, cls=True)
                        if result and result[0]:
                            for line in result[0]:
                                if line and line[1] and line[1][0]:
                                    paddle_text += line[1][0][0][0] + "\n"
                    if paddle_text.strip():
                        text += "\n\n[PADDLE_HANDWRITING_PAGE_" + str(i+1) + "] " + paddle_text
                        paddle_handwriting = True
                        print(f"   ✨ Paddle handwriting extracted ({len(paddle_text)} chars)")
                except Exception as paddle_err:
                    print(f"   ⚠️ PaddleOCR fail: {paddle_err}")

            # Cleanup tmp file (AFTER PaddleOCR)
            if tmp_path.exists():
                tmp_path.unlink(missing_ok=True)
                print(f"   🧹 tmp cleaned")

            if not text.strip():
                print(f"   ⚠️ No text extracted")
                self.stats['errors'] += 1
                return

            print(f"   🤖 AI Summary (iterative)...")
            truncated_text = text[:4000]
            tone = self.tone
            
            if tone == "eksekutif":
                prompt = f"Sebagai asisten pimpinan pemerintahan, Ringkasan Eksekutif (3 kalimat) dari:\n\n{truncated_text}"
            elif tone == "kritis":
                prompt = f"Auditor tata naskah: Analisis & soroti masalah dari:\n\n{truncated_text}"
            else:
                prompt = "Rangkuman formal 1 paragraf. Prioritas: Rujukan surat lain di paragraf awal (Jenis/Nomor/Tgl/Hal).\n" f"Teks:\n\n{truncated_text}"
            summary = generate_document_summary(prompt, "formal", "groq")
            print(f"   ✨ Summary ({tone}): {len(summary or 'N/A')} chars")

            print(f"   👤 Signer...")
            signer_prompt = f"Nama penandatangan? HANYA NAMA:\n{text[-2000:]}"
            signer = generate_document_summary(signer_prompt, "formal", "groq")

            confidence = 0.8
            doc_type = "surat_puu"

            result = ProcessingResult(
                file_name=file_name,
                file_path=f"gdrive://{file_id}",
                file_hash=file_hash,
                file_size_bytes=len(file_content),
                mime_type=mime_type,
                extracted_text=text[:10000],
                confidence_score=confidence,
                processing_method="pdf+ocr+paddle" if paddle_handwriting else "pdf+ocr",
                model_used="pymupdf+pytesseract+paddleocr-cpu" if paddle_handwriting else "pymupdf+groq",
                processing_time_ms=0,
                document_type=doc_type,
                status="success",
                extracted_entities={"path": display_path, "handwriting_detected": paddle_handwriting},
                processing_metadata={"gdrive_id": file_id},
                namespace=self.namespace,
                tenant_id="default",
                ltm_key="",
                gdrive_url=web_link,
                summary_ai=summary,
                signer_name=signer
            )

            save_res = await save_vision_result(result, self.config)
            print(f"   ✅ SAVED: {save_res.get('id', 'OK')}")
            self.stats['processed'] += 1

        except Exception as e:
            print(f"   💥 Error: {e}")
            self.stats['errors'] += 1

    async def run(self):
        print(f"🔍 TEST: {self.folder_id} | {self.namespace} | LIMIT {self.limit}")
        files = self.list_files_recursive(self.folder_id)
        self.stats['found'] = len(files)
        print(f"📊 Found {len(files)} files")
        
        for f in files:
            await self.process_file(f)
        
        print(f"🎉 STATS: {self.stats}")

if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--folder_id", required=True)
    parser.add_argument("--namespace", required=True)
    parser.add_argument("--limit", type=int, default=3)
    parser.add_argument("--tone", choices=["formal", "eksekutif", "kritis"], default="formal", help="Tone summary")
    parser.add_argument("--force-paddle", action="store_true", help="Force full PaddleOCR handwriting test")
    parser.add_argument("--paddle-dpi", type=int, default=300, help="DPI for PaddleOCR handwriting")
    parser.add_argument("--paddle-pages", type=int, default=3, help="Max pages for PaddleOCR")
    args = parser.parse_args()
    
    ingestor = GDriveVisionIngestor(args.folder_id, args.namespace, args.limit, args.tone, args.force_paddle, args.paddle_dpi, args.paddle_pages)
    asyncio.run(ingestor.run())

