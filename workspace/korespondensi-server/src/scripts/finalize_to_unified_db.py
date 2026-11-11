import os
import json
import re
import psycopg2
from pathlib import Path
from datetime import datetime
import sys

# Add project root to path
PROJECT_ROOT = "/home/aseps/MCP"
sys.path.insert(0, os.path.join(PROJECT_ROOT, "workspace", "korespondensi-server"))
from src.services.logic_service import CorrespondenceLogicService

# Integrasi MemForge Native
sys.path.insert(0, os.path.join(PROJECT_ROOT, "services", "ai-orchestrator"))
from memory.native_memory_client import memory_client

# Database connection
DB_CONFIG = "postgresql://mcp_user:mcp_password_2024@localhost:5433/mcp_knowledge"

def migrate():
    conn = psycopg2.connect(DB_CONFIG)
    cur = conn.cursor()
    logic = CorrespondenceLogicService()
    
    # Check both directories
    results_dirs = [
        Path("test_results/parser_v3_context"),
        Path("scratch/audit_results/annotations"),
        Path("training_data/annotations"),
        Path("scratch/test_puu_results")
    ]
    
    count = 0
    for r_dir in results_dirs:
        if not r_dir.exists():
            continue
            
        print(f"Scanning {r_dir}...")
        for json_file in r_dir.glob("*.json"):
            with open(json_file, 'r') as f:
                data = json.load(f)
            
            if not isinstance(data, dict):
                print(f"   Skipping invalid JSON structure in {json_file.name}")
                continue
            
            signer = None
            source_url = None
            entities = data.get("entities", [])
            doc_id = data.get("document_id") or data.get("source_file") or json_file.stem
            f_hash = data.get("file_hash")
            
            # Improved Hash Resolution: Link JSON results back to the original document hash (PDF)
            # We always try this to ensure data from PNG pages aggregates on the PDF record
            base_name = Path(doc_id).stem
            base_name = re.sub(r'(_p\d+|_page\d+)$', '', base_name, flags=re.IGNORECASE)
            cur.execute("SELECT file_hash, gdrive_url, signer_name FROM vision_results WHERE file_name ILIKE %s AND LENGTH(file_hash) = 64 LIMIT 1", (f"%{base_name}%",))
            res = cur.fetchone()
            if res:
                f_hash = res[0]
                source_url = res[1]
                if not signer: signer = res[2]
            
            # Fallback for missing file_hash to prevent NotNullViolation
            if not f_hash:
                import hashlib
                f_hash = hashlib.sha256(json_file.name.encode()).hexdigest()

            # Skip records without file_hash (safety check - should not happen with fallback)
            if not f_hash:
                print(f"   Skipping {doc_id} - no file_hash available")
                continue

            if not entities and "metadata" in data:
                print(f"   Converting Format B for {doc_id} with hash {f_hash}")
                # Convert Format B to a compatible single-entity list
                entities = [{
                    "status": data.get("status_label", "FINAL"),
                    "metadata": data.get("metadata", {}),
                    "context": data.get("context", {}),
                    "file_hash": f_hash
                }]

            # Robust mapping for unknown values
            def clean_val(v):
                if not v or str(v).lower() in ["unknown", "none", "null", ""] or str(v).startswith("$"):
                    return None
                return v

            for entity in entities:
                if "error" in entity: continue
                
                status = entity.get("status")
                print(f"   Processing entity: status={status}, has_metadata={'metadata' in entity}")
                if status not in ["FINAL", "DRAFT"]:
                    status = "DRAFT"
                    
                metadata = entity.get("metadata", {})
                context = entity.get("context", {})
                
                # Common Fields
                m_global = metadata.get("metadata_global", {})
                m_nd = metadata.get("nd_attributes", {})

                jenis = clean_val(metadata.get("jenis_naskah", "Nota Dinas")) 
                nomor = clean_val(metadata.get("nomor") or m_global.get("nomor_dokumen"))
                tanggal = clean_val(metadata.get("tanggal") or metadata.get("date") or m_global.get("tanggal_dokumen"))
                hal = clean_val(metadata.get("hal") or m_nd.get("nd_hal"))
                # If hal is still missing or looks like a filename, try to keep it as is 
                # but we prefer metadata.hal
                if not hal or hal.lower().endswith('.pdf'):
                    hal = metadata.get("hal") or hal

                signer = clean_val(metadata.get("signer_name") or metadata.get("penandatangan"))

                # AUTOMATIC ANOMALY REDIRECTION:
                # If 'Rangkuman' or summary text leaked into signer or hal, redirect it to context_summary
                summary_leaked = ""
                if signer and "Rangkuman" in signer:
                    summary_leaked = signer
                    signer = None
                elif hal and "Rangkuman" in hal:
                    summary_leaked = hal
                    hal = None
                
                # Metadata Detail
                detail = {k: v for k, v in metadata.items() if k not in ["nomor", "tanggal", "hal", "signer_name", "jenis_naskah"]}
                detail["menindaklanjuti"] = context.get("menindaklanjuti")
                detail["tindakan_berikutnya"] = context.get("tindakan_berikutnya")
                
                context_final = summary_leaked or context.get("ringkasan") or context.get("summary") or context.get("ringkasan_eksekutif")

                # Extract placeholders
                placeholders = []
                for k, v in metadata.items():
                    if v and isinstance(v, str) and (v.startswith("${") or v.startswith("$")):
                        placeholders.append(v)
                
                # Try to find source_url if not already found during hash resolution
                if not source_url and f_hash:
                    cur.execute("SELECT gdrive_url FROM vision_results WHERE file_hash = %s AND gdrive_url IS NOT NULL LIMIT 1", (f_hash,))
                    res = cur.fetchone()
                    if res: source_url = res[0]
                
                if not source_url:
                    # Fallback to name-based lookup
                    base_name = Path(doc_id).stem
                    base_name = re.sub(r'(_p\d+|_page\d+)$', '', base_name, flags=re.IGNORECASE)
                    cur.execute("SELECT gdrive_url, signer_name FROM vision_results WHERE file_name ILIKE %s AND gdrive_url IS NOT NULL LIMIT 1", (f"%{base_name}%",))
                    res = cur.fetchone()
                    if res:
                        source_url = res[0]
                        if not signer: signer = res[1]

                # Normalize date for sorting
                tanggal_iso = logic.parse_indonesian_date(tanggal)
                # Fallback to filename if parsing fails
                if not tanggal_iso and doc_id.startswith("PUU"):
                    try:
                        # PUUDDMMYYYY
                        day = doc_id[3:5]
                        month = doc_id[5:7]
                        year = doc_id[7:11]
                        if day.isdigit() and month.isdigit() and year.isdigit():
                            tanggal_iso = f"{year}-{month}-{day}"
                    except: pass

                # NEW: Source-URL based Deduplication
                # If we have a source_url, check if it already exists in the unified table.
                # If it does, we use the existing file_hash to ensure we UPDATE the same record
                # instead of creating a duplicate with a PNG hash.
                if source_url:
                    cur.execute("SELECT file_hash FROM mcp_korespondensi_unified WHERE source_url = %s ORDER BY (doc_id ILIKE '%%.pdf') DESC, processed_at DESC LIMIT 1", (source_url,))
                    existing_hash = cur.fetchone()
                    if existing_hash:
                        print(f"   Deduplication: Linking {doc_id} to existing record with hash {existing_hash[0][:10]}...")
                        f_hash = existing_hash[0]

                # UPSERT logic: If file_hash exists, update. Otherwise insert.
                cur.execute("""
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
                    doc_id, status, jenis, nomor, tanggal, tanggal_iso, hal, signer, 
                    json.dumps(detail), context_final, 
                    json.dumps(placeholders), str(json_file.name), source_url, f_hash, 'ocr'
                ))
                
                # --- INTEGRASI MEMFORGE NATIVE (TASK-116) ---
                # Merangkum data untuk dikuantisasi oleh RAG agent_remember
                memory_content = f"Dokumen Korespondensi (Status: {status})\n"
                memory_content += f"Jenis: {jenis}\nNomor: {nomor}\nTanggal: {tanggal_iso}\nHal: {hal}\nPenandatangan: {signer}\n"
                if context_final:
                    memory_content += f"Ringkasan/Konteks: {context_final}\n"
                
                print(f"   [MemForge] Mengirim {doc_id} ke agent_remember (namespace: puu:korespondensi:koordinator)...")
                try:
                    memory_client.remember_sync(
                        content=memory_content,
                        agent_name="korespondensi_koordinator",
                        importance=0.8 if status == "FINAL" else 0.5,
                        namespace="puu:korespondensi:koordinator"
                    )
                except Exception as e:
                    print(f"   [MemForge] Gagal mengingat dokumen: {e}")
                
                count += 1
            
    conn.commit()
    cur.close()
    conn.close()
    print(f"Migrated/Updated {count} records in mcp_korespondensi_unified.")

if __name__ == "__main__":
    migrate()
