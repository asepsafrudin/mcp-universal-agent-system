
import os
import sys
import asyncio
import json
import psycopg2
from datetime import datetime

# Setup Paths
sys.path.append("/home/aseps/MCP")
sys.path.append("/home/aseps/MCP/core/mcp-unified")

DB_CONFIG = f"postgresql://mcp_user:{os.getenv('PG_PASSWORD') or os.getenv('POSTGRES_PASSWORD')}@localhost:5433/mcp_knowledge"

def sync_vision_to_unified():
    print("🔄 Starting Sync: Vision Results -> Unified Correspondence...")
    
    conn = psycopg2.connect(DB_CONFIG)
    cur = conn.cursor()
    
    # 1. Fetch records from vision_results (focus on our new high-fidelity namespace)
    # We look for records that are NOT already in unified
    cur.execute("""
        SELECT 
            file_name, file_hash, extracted_entities, gdrive_url, 
            confidence_score, processing_method, processed_at
        FROM vision_results
        WHERE namespace = 'GDRIVE_ARSIP_AUDIT'
          AND status = 'success'
          AND file_hash NOT IN (SELECT file_hash FROM mcp_korespondensi_unified)
***REMOVED***)
    
    records = cur.fetchall()
    if not records:
        print("📊 No new records to sync.")
        return

    print(f"📦 Found {len(records)} new records to sync.")
    
    sync_count = 0
    for row in records:
        file_name, f_hash, entities, gdrive_url, confidence, method, processed_at = row
        
        # Prepare metadata for unified table
        # Map fields from extracted_entities
        nomor = entities.get("nomor", "")
        tanggal = entities.get("tanggal", "")
        hal = entities.get("hal", "")
        jenis = entities.get("jenis_naskah", "Nota Dinas")
        signer = entities.get("signer", "") or entities.get("dari", "")
        
        # Create doc_id from file_name
        doc_id = os.path.splitext(file_name)[0]
        
        # Basic Date Parsing for tanggal_iso
        tanggal_iso = None
        if tanggal:
    ***REMOVED***
                import re
                months = {
                    "januari": "01", "februari": "02", "maret": "03", "april": "04",
                    "mei": "05", "juni": "06", "juli": "07", "agustus": "08",
                    "september": "09", "oktober": "10", "november": "11", "desember": "12"
                }
                # Example: "24 April 2026"
                match = re.search(r'(\d{1,2})\s+([A-Za-z]+)\s+(\d{4})', tanggal)
                if match:
                    d = int(match.group(1))
                    m = months.get(match.group(2).lower(), "01")
                    y = match.group(3)
                    tanggal_iso = f"{y}-{m}-{d:02d}"
            except Exception:
                pass
                
        # Insert into mcp_korespondensi_unified
***REMOVED***
            cur.execute("""
                INSERT INTO mcp_korespondensi_unified (
                    doc_id, status, jenis_naskah, nomor_surat, tanggal, hal, 
                    signer_name, metadata_detail, source_url, file_hash, 
                    confidence_score, ocr_method, processed_at, tanggal_iso
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT (file_hash) DO UPDATE SET
                    nomor_surat = EXCLUDED.nomor_surat,
                    tanggal = EXCLUDED.tanggal,
                    tanggal_iso = EXCLUDED.tanggal_iso,
                    hal = EXCLUDED.hal,
                    metadata_detail = EXCLUDED.metadata_detail,
                    confidence_score = EXCLUDED.confidence_score
        ***REMOVED***, (
                doc_id, "FINAL", jenis, nomor, tanggal, hal, 
                signer, json.dumps(entities), gdrive_url, f_hash,
                float(confidence) if confidence else 0.0, method, processed_at, tanggal_iso
            ))
            sync_count += 1
            print(f"   ✅ Synced: {file_name}")
        except Exception as e:
            print(f"   ❌ Failed to sync {file_name}: {e}")
            conn.rollback()
            continue

    conn.commit()
    cur.close()
    conn.close()
    print(f"🏁 Sync Complete. Total records synced: {sync_count}")

if __name__ == "__main__":
    sync_vision_to_unified()
