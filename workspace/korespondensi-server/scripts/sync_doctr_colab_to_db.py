import os
import sys
import json
import io
import asyncio
import re
from datetime import datetime
from google.oauth2 import service_account
from googleapiclient.discovery import build
from googleapiclient.http import MediaIoBaseDownload

# Add project root and core/mcp-unified paths
PROJECT_ROOT = "/home/aseps/MCP"
sys.path.insert(0, os.path.join(PROJECT_ROOT, "core/mcp-unified"))
sys.path.insert(0, os.path.join(PROJECT_ROOT, "korespondensi-server"))

from src.ollama_service import generate_document_summary
from src.services.logic_service import CorrespondenceLogicService
from core.vision_config import get_config, classify_document_type, ProcessingResult
from memory.vision_repository import save_vision_result, check_duplicate, check_duplicate_by_gdrive_id, get_pool

SERVICE_ACCOUNT_FILE = "/home/aseps/MCP/config/credentials/google/mcp-gmail-482015-682b788ee191.json"
COLAB_OUTPUT_FOLDER = "1UJ4yIGiY7I-V4fwHxCePzGFkX4O5Mv29"
NAMESPACE = "STRICT_ARSIP_PUU"

class ColabDoctrSync:
    def __init__(self):
        os.environ["GOOGLE_APPLICATION_CREDENTIALS"] = SERVICE_ACCOUNT_FILE
        self.creds = service_account.Credentials.from_service_account_file(
            SERVICE_ACCOUNT_FILE,
            scopes=["https://www.googleapis.com/auth/drive"]
        )
        self.service = build("drive", "v3", credentials=self.creds)
        self.config = get_config()
        self.logic = CorrespondenceLogicService()
        self.stats = {'found': 0, 'processed': 0, 'skipped': 0, 'errors': 0}

    def to_layout_text(self, export: dict) -> str:
        """Anti-Bleeding layout reconstruction from docTR JSON"""
        full_text = []
        for page in export.get('pages', []):
            page_text = []
            for block in page.get('blocks', []):
                block_text = []
                for line in block.get('lines', []):
                    line_text = ' '.join(word['value'] for word in line.get('words', []))
                    block_text.append(line_text)
                page_text.append('\n'.join(block_text))
            full_text.append('\n\n'.join(page_text))
        return '\n\n'.join(full_text)

    def extract_spatial_from_doctr(self, export: dict, file_name: str = "") -> dict:
        """Extract spatial features like nomor, tanggal, and hal from docTR structure with smart fallbacks"""
        flat_text = self.to_layout_text(export)
        lines = [line.strip() for line in flat_text.split('\n') if line.strip()]
        
        nomor = "N/A"
        tanggal = "N/A"
        hal = "N/A"
        
        # Simple proximity layout scanning (standard Ministry headers)
        for i, line in enumerate(lines[:15]):
            line_lower = line.lower().strip()
            
            if "nomor" in line_lower and nomor == "N/A":
                if ":" in line:
                    val = line.split(":", 1)[1].strip()
                    if val and val.lower() not in ["nomor", "no", "no."]:
                        nomor = val
                if (nomor == "N/A" or nomor.strip().lower() in ["nomor", "no", "no."]) and i + 1 < len(lines):
                    next_line = lines[i+1].strip()
                    if next_line and not any(k in next_line.lower() for k in ["tanggal", "nomor", "hal", "lampiran"]):
                        nomor = next_line
                        
            elif "tanggal" in line_lower and tanggal == "N/A":
                if ":" in line:
                    val = line.split(":", 1)[1].strip()
                    if val and val.lower() != "tanggal":
                        tanggal = val
                if (tanggal == "N/A" or tanggal.strip().lower() == "tanggal") and i + 1 < len(lines):
                    next_line = lines[i+1].strip()
                    if next_line and not any(k in next_line.lower() for k in ["tanggal", "nomor", "hal", "lampiran"]):
                        tanggal = next_line
                        
            elif "hal" in line_lower and hal == "N/A":
                if ":" in line:
                    val = line.split(":", 1)[1].strip()
                    if val and val.lower() != "hal":
                        hal = val
                if (hal == "N/A" or hal.strip().lower() == "hal") and i + 1 < len(lines):
                    next_line = lines[i+1].strip()
                    if next_line and not any(k in next_line.lower() for k in ["tanggal", "nomor", "hal", "lampiran"]):
                        hal = next_line

        # 1. Better nomor scanner fallback
        if nomor == "N/A" or nomor.strip().lower() in ["nomor", "no", "no.", "n/a", ""]:
            for line in lines[:25]:
                # ND pattern: e.g. "ND-123/Set/2026" or "12.34/56/Set/2026" or "02.04/12/PUU/2026"
                nd_match = re.search(r'(?:ND[-–\s]*)?\d+[\d\.]*/[A-Z0-9\-\.]+/\d{4}', line, re.IGNORECASE)
                if nd_match:
                    nomor = nd_match.group(0).strip()
                    break

        # 2. Smart fallback from filename for Date if extracted is empty, N/A or generic
        if file_name:
            date_match = re.search(r'PUU(\d{2})(\d{2})(\d{4})', file_name, re.IGNORECASE)
            if date_match:
                day, month, year = date_match.group(1), date_match.group(2), date_match.group(3)
                months_id_rev = {
                    '01': 'Januari', '02': 'Februari', '03': 'Maret', '04': 'April',
                    '05': 'Mei', '06': 'Juni', '07': 'Juli', '08': 'Agustus',
                    '09': 'September', '10': 'Oktober', '11': 'November', '12': 'Desember'
                }
                if month in months_id_rev:
                    fallback_tanggal = f"{int(day)} {months_id_rev[month]} {year}"
                    if tanggal == "N/A" or tanggal.strip().lower() in ["tanggal", "tgl", "tgl.", "n/a", ""]:
                        tanggal = fallback_tanggal

        # 3. Clean up hal if it is empty, N/A or generic
        if hal == "N/A" or hal.strip().lower() in ["hal", "perihal", "h a l", "n/a", ""]:
            hal = file_name.replace("doctr_ocr_", "").replace(".json", "").replace(".pdf", "")
            
        return {
            "nomor": nomor,
            "tanggal": tanggal,
            "hal": hal
        }

    async def sync_json_file(self, file_meta):
        file_id = file_meta['id']
        file_name = file_meta['name']
        
        print(f"\n🔄 Syncing docTR result: {file_name}...")
        
        # 1. Download the JSON content
        request = self.service.files().get_media(fileId=file_id)
        fh = io.BytesIO()
        downloader = MediaIoBaseDownload(fh, request)
        done = False
        while not done:
            _, done = downloader.next_chunk()
            
        json_data = json.loads(fh.getvalue().decode('utf-8'))
        
        source_meta = json_data.get('source_metadata')
        if not source_meta:
            print("   ⚠️ Skipped: JSON is missing source metadata.")
            self.stats['skipped'] += 1
            return
            
        gdrive_id = source_meta.get('gdrive_id')
        gdrive_md5 = source_meta.get('md5Checksum')
        original_name = source_meta.get('name')
        file_size = source_meta.get('size', 0)
        
        # 2. Check for duplicate in database
        if gdrive_md5:
            dup = await check_duplicate(gdrive_md5, NAMESPACE)
            if not dup.get('exists'):
                dup = await check_duplicate_by_gdrive_id(gdrive_id, NAMESPACE)
            if dup.get('exists'):
                print(f"   ⏭️ Skipped: Document already processed (Hash: {gdrive_md5 or gdrive_id})")
                self.stats['skipped'] += 1
                return
                
        # 3. Process text and layout
        print("   📝 Reconstructing anti-bleeding text...")
        extracted_text = self.to_layout_text(json_data)
        doc_type, _ = classify_document_type(extracted_text)
        spatial_data = self.extract_spatial_from_doctr(json_data, original_name)
        
        # 4. Local AI Refinement (Ollama Llama 3.2: 3B)
        print("   👤 Extracting signer name via Ollama...")
        signer_prompt = (
            "Berdasarkan teks dokumen di bawah, siapa nama pejabat yang menandatangani dokumen ini? "
            "Ciri-cirinya: Biasanya ada di bagian akhir, di atas NIP atau pangkat. "
            "Keluarkan HANYA nama lengkap pejabat tersebut tanpa gelar jabatan. "
            f"Teks:\n\n{extracted_text[-2000:]}"
        )
        signer = generate_document_summary(signer_prompt, "custom", "ollama")
        
        print("   👁️ Summarizing document...")
        summary_prompt = (
            "Berikan ringkasan resmi dokumen ini dalam 1-2 kalimat deskriptif formal."
            f"Teks:\n\n{extracted_text[:3000]}"
        )
        summary = generate_document_summary(summary_prompt, "formal", "ollama")
        
        # 5. Build entities dictionary
        entities = {
            "has_signature": True, # Assume signed if processed
            "has_stamp": True,
            **spatial_data,
            "gdrive_path": f"PUU/{original_name}"
        }
        
        # 6. Save result to SQL
        result = ProcessingResult(
            file_name=original_name,
            file_path=f"gdrive://{gdrive_id}",
            file_hash=gdrive_md5 or f"doctr_{gdrive_id}",
            file_size_bytes=file_size,
            mime_type="application/pdf",
            extracted_text=extracted_text,
            confidence_score=0.95, # docTR provides highly accurate layouts
            processing_method="pdf+ocr+doctr",
            model_used="google_colab/doctr_mindee",
            processing_time_ms=0,
            document_type=doc_type,
            status="success",
            extracted_entities=entities,
            processing_metadata={
                "gdrive_id": gdrive_id,
                "ingested_at": datetime.now().isoformat(),
                "colab_json_id": file_id,
                "gdrive_md5": gdrive_md5
            },
            namespace=NAMESPACE,
            tenant_id="default",
            ltm_key="",
            gdrive_url=f"https://drive.google.com/file/d/{gdrive_id}/view",
            summary_ai=summary,
            signer_name=signer or ""
        )
        
        save_res = await save_vision_result(result, self.config)
        print(f"   ✅ SUCCESS! Saved to database with ID: {save_res.get('id')}")
        
        # --- Direct Replication to mcp_korespondensi_unified ---
        try:
            print("   🔗 Replicating to mcp_korespondensi_unified...")
            doc_id = os.path.splitext(original_name)[0]
            tanggal_iso = self.logic.parse_indonesian_date(spatial_data.get("tanggal", ""))
            
            # Fallback to name-based date if parsing fails
            if not tanggal_iso and doc_id.startswith("PUU"):
                try:
                    day = doc_id[3:5]
                    month = doc_id[5:7]
                    year = doc_id[7:11]
                    if day.isdigit() and month.isdigit() and year.isdigit():
                        tanggal_iso = f"{year}-{month}-{day}"
                        months_id_rev = {
                            '01': 'Januari', '02': 'Februari', '03': 'Maret', '04': 'April',
                            '05': 'Mei', '06': 'Juni', '07': 'Juli', '08': 'Agustus',
                            '09': 'September', '10': 'Oktober', '11': 'November', '12': 'Desember'
                        }
                        if month in months_id_rev:
                            spatial_data['tanggal'] = f"{int(day)} {months_id_rev[month]} {year}"
                except:
                    pass

            detail_dict = {
                "has_signature": True,
                "has_stamp": True,
                "gdrive_path": f"PUU/{original_name}",
                "colab_json_id": file_id,
                "gdrive_id": gdrive_id
            }

            pool = await get_pool()
            async with pool.connection() as db_conn:
                async with db_conn.cursor() as db_cur:
                    await db_cur.execute("""
                        INSERT INTO mcp_korespondensi_unified 
                        (doc_id, status, jenis_naskah, nomor_surat, tanggal, tanggal_iso, hal, signer_name, metadata_detail, context_summary, placeholders_found, source_path, source_url, file_hash, ocr_method)
                        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                        ON CONFLICT (file_hash) WHERE file_hash IS NOT NULL DO UPDATE SET
                            status = CASE 
                                WHEN mcp_korespondensi_unified.is_human_corrected = true THEN mcp_korespondensi_unified.status
                                WHEN EXCLUDED.status = 'FINAL' THEN 'FINAL'
                                ELSE mcp_korespondensi_unified.status
                            END,
                            nomor_surat = CASE 
                                WHEN mcp_korespondensi_unified.is_human_corrected = true THEN mcp_korespondensi_unified.nomor_surat
                                WHEN EXCLUDED.status = 'FINAL' AND EXCLUDED.nomor_surat != '' AND EXCLUDED.nomor_surat NOT LIKE '%%${%%' THEN EXCLUDED.nomor_surat
                                WHEN mcp_korespondensi_unified.status = 'FINAL' AND mcp_korespondensi_unified.nomor_surat != '' AND mcp_korespondensi_unified.nomor_surat NOT LIKE '%%${%%' THEN mcp_korespondensi_unified.nomor_surat
                                ELSE COALESCE(NULLIF(EXCLUDED.nomor_surat, ''), mcp_korespondensi_unified.nomor_surat)
                            END,
                            tanggal = CASE 
                                WHEN mcp_korespondensi_unified.is_human_corrected = true THEN mcp_korespondensi_unified.tanggal
                                WHEN EXCLUDED.status = 'FINAL' AND EXCLUDED.tanggal != '' AND EXCLUDED.tanggal NOT LIKE '%%${%%' THEN EXCLUDED.tanggal
                                WHEN mcp_korespondensi_unified.status = 'FINAL' AND mcp_korespondensi_unified.tanggal != '' AND mcp_korespondensi_unified.tanggal NOT LIKE '%%${%%' THEN mcp_korespondensi_unified.tanggal
                                ELSE COALESCE(NULLIF(EXCLUDED.tanggal, ''), mcp_korespondensi_unified.tanggal)
                            END,
                            tanggal_iso = CASE 
                                WHEN mcp_korespondensi_unified.is_human_corrected = true THEN mcp_korespondensi_unified.tanggal_iso
                                ELSE COALESCE(EXCLUDED.tanggal_iso, mcp_korespondensi_unified.tanggal_iso)
                            END,
                            hal = CASE 
                                WHEN mcp_korespondensi_unified.is_human_corrected = true THEN mcp_korespondensi_unified.hal
                                WHEN EXCLUDED.status = 'FINAL' AND EXCLUDED.hal != '' AND EXCLUDED.hal NOT LIKE '%%${%%' THEN EXCLUDED.hal
                                WHEN mcp_korespondensi_unified.status = 'FINAL' AND mcp_korespondensi_unified.hal != '' AND mcp_korespondensi_unified.hal NOT LIKE '%%${%%' THEN mcp_korespondensi_unified.hal
                                ELSE COALESCE(NULLIF(EXCLUDED.hal, ''), mcp_korespondensi_unified.hal)
                            END,
                            signer_name = CASE
                                WHEN mcp_korespondensi_unified.is_human_corrected = true THEN mcp_korespondensi_unified.signer_name
                                ELSE COALESCE(NULLIF(EXCLUDED.signer_name, ''), mcp_korespondensi_unified.signer_name)
                            END,
                            metadata_detail = CASE
                                WHEN mcp_korespondensi_unified.is_human_corrected = true THEN mcp_korespondensi_unified.metadata_detail
                                ELSE mcp_korespondensi_unified.metadata_detail || EXCLUDED.metadata_detail
                            END,
                            context_summary = CASE 
                                WHEN mcp_korespondensi_unified.is_human_corrected = true THEN mcp_korespondensi_unified.context_summary
                                WHEN mcp_korespondensi_unified.context_summary IS NULL OR mcp_korespondensi_unified.context_summary = '' THEN EXCLUDED.context_summary
                                WHEN EXCLUDED.context_summary IS NOT NULL AND EXCLUDED.context_summary != '' AND mcp_korespondensi_unified.context_summary != EXCLUDED.context_summary 
                                THEN mcp_korespondensi_unified.context_summary || ' | ' || EXCLUDED.context_summary
                                ELSE mcp_korespondensi_unified.context_summary
                            END,
                            source_url = COALESCE(EXCLUDED.source_url, mcp_korespondensi_unified.source_url),
                            ocr_method = EXCLUDED.ocr_method,
                            processed_at = CASE 
                                WHEN mcp_korespondensi_unified.is_human_corrected = true THEN mcp_korespondensi_unified.processed_at
                                WHEN mcp_korespondensi_unified.status != EXCLUDED.status AND EXCLUDED.status = 'FINAL' THEN NOW()
                                ELSE mcp_korespondensi_unified.processed_at
                            END
                    """, (
                        doc_id, "FINAL", doc_type, spatial_data.get("nomor", ""), spatial_data.get("tanggal", ""), tanggal_iso, spatial_data.get("hal", ""), signer or "", 
                        json.dumps(detail_dict), summary, json.dumps([]), original_name, f"https://drive.google.com/file/d/{gdrive_id}/view", gdrive_md5 or f"doctr_{gdrive_id}", 'pdf+ocr+doctr'
                    ))
            print("   ✅ SUCCESS! Replicated to mcp_korespondensi_unified.")
        except Exception as sync_err:
            print(f"   ❌ Replication Failed: {sync_err}")

        self.stats['processed'] += 1

    async def run(self):
        print(f"🔍 Polling Colab results folder: {COLAB_OUTPUT_FOLDER}...")
        
        results = self.service.files().list(
            q=f"'{COLAB_OUTPUT_FOLDER}' in parents and trashed = false and name contains 'doctr_ocr_'",
            fields="files(id, name, mimeType)",
            pageSize=1000
        ).execute()
        
        json_files = results.get("files", [])
        self.stats['found'] = len(json_files)
        print(f"📊 Found {len(json_files)} docTR OCR results in Drive.")
        
        for idx, f in enumerate(json_files):
            try:
                await self.sync_json_file(f)
            except Exception as e:
                print(f"   ❌ Error processing {f['name']}: {e}")
                self.stats['errors'] += 1
                
        print(f"\n✨ Sync completed. Stats: {self.stats}")

if __name__ == "__main__":
    import io
    sync_agent = ColabDoctrSync()
    asyncio.run(sync_agent.run())
