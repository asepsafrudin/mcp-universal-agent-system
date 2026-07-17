#!/usr/bin/env python3
"""
process_arsip_to_vision.py

Skrip ini membaca `file_link` dari tabel `arsip.surat_masuk`, mengekstrak Google Drive ID, 
dan mendownload file tersebut untuk diproses oleh OCR (vision_results). 
Ini menggantikan process_gdrive_to_vision.py yang hanya mencari di folder spesifik.
"""

import os
import sys
import asyncio
import psycopg
import re
from datetime import datetime
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from google.auth.transport.requests import Request
from googleapiclient.discovery import build
from googleapiclient.http import MediaIoBaseDownload
import io

PROJECT_ROOT = "/home/aseps/MCP"
sys.path.insert(0, os.path.join(PROJECT_ROOT, "core/mcp-unified"))
sys.path.insert(0, os.path.join(PROJECT_ROOT, "korespondensi-server"))

from dotenv import load_dotenv
load_dotenv(os.path.join(PROJECT_ROOT, ".env"))

from src.ollama_service import generate_document_summary
from core.vision_config import get_config, classify_document_type, calculate_content_quality
from memory.vision_repository import save_vision_result, check_duplicate, check_duplicate_by_gdrive_id
from core.vision_config import ProcessingResult
from skills.ocr.processor import OCRProcessor

DB_HOST = os.getenv("PG_HOST", "localhost")
DB_PORT = os.getenv("PG_PORT", "5433")
DB_NAME = os.getenv("PG_DATABASE", "mcp_knowledge")
DB_USER = os.getenv("PG_USER", "mcp_user")
DB_PASSWORD = os.getenv("PG_PASSWORD") or os.getenv("POSTGRES_PASSWORD")

TOKEN_FILE = "/home/aseps/MCP/config/credentials/google/token_user.json"
CLIENT_SECRET_FILE = "/home/aseps/MCP/config/credentials/google/client_secret_501243520118-u0oressl06tm82ai5m9ukpbtsosr4s0v.apps.googleusercontent.com.json"
NAMESPACE = "GDRIVE_ARSIP_AUDIT"

def extract_drive_id(url):
    if not url:
        return ""
    m = re.search(r'id=([^&]+)', url)
    if m: return m.group(1)
    m = re.search(r'/d/([^/]+)', url)
    if m: return m.group(1)
    return ""

class ArsipVisionIngestor:
    def __init__(self, limit=0, ai_provider="auto"):
        self.limit = limit
        self.ai_provider = ai_provider
        self.namespace = NAMESPACE
        self.config = get_config()
        
        self.creds = None
        SCOPES = ["https://www.googleapis.com/auth/drive.readonly", "https://www.googleapis.com/auth/drive.metadata.readonly", "https://www.googleapis.com/auth/drive"]
        
        if os.path.exists(TOKEN_FILE):
            self.creds = Credentials.from_authorized_user_file(TOKEN_FILE, SCOPES)
            
        if not self.creds or not self.creds.valid:
            if self.creds and self.creds.expired and self.creds.refresh_token:
        ***REMOVED***
                    self.creds.refresh(Request())
                except Exception:
                    flow = InstalledAppFlow.from_client_secrets_file(CLIENT_SECRET_FILE, SCOPES)
                    self.creds = flow.run_local_server(port=0)
            else:
                flow = InstalledAppFlow.from_client_secrets_file(CLIENT_SECRET_FILE, SCOPES)
                self.creds = flow.run_local_server(port=0)
                
            with open(TOKEN_FILE, "w") as token:
                token.write(self.creds.to_json())

        self.service = build("drive", "v3", credentials=self.creds)
        self.ocr = OCRProcessor()
        self.stats = {'found': 0, 'processed': 0, 'skipped': 0, 'errors': 0}

    async def get_pending_files(self):
        conn = psycopg.connect(
            host=DB_HOST, port=int(DB_PORT),
            dbname=DB_NAME, user=DB_USER, password=DB_PASSWORD
        )
        cur = conn.cursor()
        
        # Ambil arsip yang memiliki file_link
        cur.execute("SELECT kode_surat, file_link FROM arsip.surat_masuk WHERE file_link IS NOT NULL AND file_link != ''")
        arsip_rows = cur.fetchall()
        
        # Ambil id GDrive yang sudah sukses di-OCR dari vision_results
        cur.execute("SELECT gdrive_url FROM vision_results WHERE status = 'success'")
        vision_rows = cur.fetchall()
        
        processed_ids = set()
        for v in vision_rows:
            vid = extract_drive_id(v[0])
            if vid: processed_ids.add(vid)
            
        pending = []
        for kode, link in arsip_rows:
            file_id = extract_drive_id(link)
            if file_id and file_id not in processed_ids:
                pending.append({"kode_surat": kode, "id": file_id, "url": link})
                
        cur.close()
        conn.close()
        return pending

    async def process_file(self, file_meta):
        file_id = file_meta['id']
        web_link = file_meta['url']
        kode_surat = file_meta['kode_surat']

        print(f"🔄 Processing [{kode_surat}]: ID {file_id}...")

        # Get file metadata from Google Drive
***REMOVED***
            drive_meta = self.service.files().get(fileId=file_id, fields="id, name, mimeType, md5Checksum, size", supportsAllDrives=True).execute()
        except Exception as e:
            print(f"   ❌ Gagal mendapatkan metadata GDrive: {e}")
            self.stats['errors'] += 1
            return

        file_name = drive_meta.get('name', f"Arsip_{kode_surat}.pdf")
        mime_type = drive_meta.get('mimeType', 'application/pdf')
        gdrive_md5 = drive_meta.get('md5Checksum')

        if gdrive_md5:
            dup = await check_duplicate(gdrive_md5, self.namespace)
            if dup.get('exists'):
                print(f"   ⏭️  Skipped (Duplicate via MD5: {gdrive_md5})")
                self.stats['skipped'] += 1
                return

        print(f"   📥 Downloading {file_name} ({mime_type})...")
        if mime_type.startswith('application/vnd.google-apps'):
            # Google Workspace documents must be exported
            request = self.service.files().export_media(fileId=file_id, mimeType='application/pdf')
            # Override mime_type to PDF for the OCR processor
            mime_type = 'application/pdf'
        else:
            # Binary files can be downloaded directly
            request = self.service.files().get_media(fileId=file_id, supportsAllDrives=True)
            
        fh = io.BytesIO()
        downloader = MediaIoBaseDownload(fh, request)
        done = False
***REMOVED***
            while not done:
                status, done = downloader.next_chunk()
        except Exception as e:
            print(f"   ❌ Gagal download: {e}")
            self.stats['errors'] += 1
            return
            
        file_content = fh.getvalue()
        file_hash = gdrive_md5 if gdrive_md5 else self.ocr.get_file_hash(file_content)

        print(f"   📷 Extracting text...")
***REMOVED***
            text, page_count = await self.ocr.extract_text(file_content, mime_type, file_name)
        except Exception as e:
            print(f"   ❌ Extraction Error: {e}")
            self.stats['errors'] += 1
            return

        if not text.strip():
            print(f"   ⚠️  No text found")
            self.stats['errors'] += 1
            return

        # Visual Analysis
        viz_res = {"has_signature": False, "has_stamp": False}
***REMOVED***
            import fitz
            if mime_type == 'application/pdf':
                doc = fitz.open(stream=file_content, filetype="pdf")
                page = doc.load_page(0)
                pix = page.get_pixmap()
                viz_res = self.ocr.analyze_visuals(pix.tobytes())
                doc.close()
        except Exception as e:
            pass

        # AI Summary
        summary = ""
***REMOVED***
            summary = generate_document_summary(text, "formal", self.ai_provider)
        except Exception as e:
            summary = "AI Summary unavailable."
            
        # Extract Signer
        signer_prompt = (
            "Berdasarkan teks dokumen di bawah, siapa nama pejabat yang menandatangani dokumen ini? "
            "Ciri-cirinya: Biasanya ada di bagian akhir, di atas NIP atau pangkat. "
            "Keluarkan HANYA nama lengkap pejabat tersebut tanpa gelar jabatan. "
            f"Teks:\n\n{text[-2000:]}"
        )
        signer = generate_document_summary(signer_prompt, "formal", self.ai_provider)
        
        confidence = 0.7 if 'pdf' in mime_type else 0.6
        quality = calculate_content_quality(text)
        confidence = min(1.0, confidence + (quality['quality_score'] * 0.3))
        doc_type, _ = classify_document_type(text)
        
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
            extracted_entities={**viz_res, "kode_surat": kode_surat},
            processing_metadata={"gdrive_id": file_id, "gdrive_md5": gdrive_md5},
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

    async def run(self):
        print(f"🔍 Mencari arsip yang belum di-OCR...")
        pending_files = await self.get_pending_files()
        self.stats['found'] = len(pending_files)
        
        if self.limit > 0:
            print(f"✂️ Limiting to first {self.limit} files.")
            pending_files = pending_files[:self.limit]
            
        print(f"📊 Menemukan {len(pending_files)} antrean arsip untuk di-OCR.")
        
        for f in pending_files:
    ***REMOVED***
                await self.process_file(f)
            except Exception as e:
                print(f"   💥 Fatal error processing {f['kode_surat']}: {e}")
                self.stats['errors'] += 1
        
        print(f"\n✨ Selesai. Statistik OCR Arsip: {self.stats}")

if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Arsip to Vision Ingestor")
    parser.add_argument("--limit", type=int, default=0, help="Limit number of files")
    args = parser.parse_args()
    
    ingestor = ArsipVisionIngestor(limit=args.limit)
    asyncio.run(ingestor.run())
