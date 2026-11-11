#!/usr/bin/env python3
import os
import sys
import json
import re
import asyncio
import psycopg
from datetime import datetime

PROJECT_ROOT = "/home/aseps/MCP"
sys.path.insert(0, os.path.join(PROJECT_ROOT, "core/mcp-unified"))
sys.path.insert(0, os.path.join(PROJECT_ROOT, "korespondensi-server"))

from src.ollama_service import generate_document_summary
from src.services.logic_service import CorrespondenceLogicService

DB_PARAMS = {
    'host': os.getenv('POSTGRES_HOST') or os.getenv('PG_HOST', 'localhost'),
    'port': int(os.getenv('POSTGRES_PORT') or os.getenv('PG_PORT', '5433')),
    'dbname': os.getenv('POSTGRES_DB') or os.getenv('PG_DATABASE', 'mcp_knowledge'),
    'user': os.getenv('POSTGRES_USER') or os.getenv('PG_USER', 'mcp_user'),
    'password': os.getenv('POSTGRES_PASSWORD') or os.getenv('PG_PASSWORD', ''),
    'autocommit': True
}

async def reprocess_existing_doctr():
    print("🔍 Connecting to database...")
    try:
        conn = await psycopg.AsyncConnection.connect(**DB_PARAMS)
    except Exception as e:
        print(f"❌ Cannot connect to database: {e}")
        return

    print("🔍 Fetching existing docTR records for metadata audit and healing...")
    
    async with conn.cursor() as cur:
        # Fetch all docTR records in STRICT_ARSIP_PUU namespace
        await cur.execute("""
            SELECT file_name, file_hash, extracted_text, signer_name, summary_ai
            FROM vision_results
            WHERE processing_method = 'pdf+ocr+doctr'
              AND namespace = 'STRICT_ARSIP_PUU'
        """)
        rows = await cur.fetchall()
        
    if not rows:
        print("ℹ️ No docTR records found to reprocess.")
        await conn.close()
        return

    print(f"📊 Found {len(rows)} docTR records to process. Starting healing loop...")
    
    for i, row in enumerate(rows):
        file_name, file_hash, extracted_text, orig_signer, orig_summary = row
        print(f"\n[{i+1}/{len(rows)}] 📄 Processing: {file_name}...")

        # --- 1. Robust Spatial Extraction ---
        lines = [line.strip() for line in extracted_text.split('\n') if line.strip()]
        
        nomor = "N/A"
        tanggal = "N/A"
        hal = "N/A"
        
        # Proximity layout scanning
        for idx, line in enumerate(lines[:15]):
            line_lower = line.lower().strip()
            
            if "nomor" in line_lower and nomor == "N/A":
                if ":" in line:
                    val = line.split(":", 1)[1].strip()
                    if val and val.lower() not in ["nomor", "no", "no."]:
                        nomor = val
                if (nomor == "N/A" or nomor.strip().lower() in ["nomor", "no", "no."]) and idx + 1 < len(lines):
                    next_line = lines[idx+1].strip()
                    if next_line and not any(k in next_line.lower() for k in ["tanggal", "nomor", "hal", "lampiran"]):
                        nomor = next_line
                        
            elif "tanggal" in line_lower and tanggal == "N/A":
                if ":" in line:
                    val = line.split(":", 1)[1].strip()
                    if val and val.lower() != "tanggal":
                        tanggal = val
                if (tanggal == "N/A" or tanggal.strip().lower() == "tanggal") and idx + 1 < len(lines):
                    next_line = lines[idx+1].strip()
                    if next_line and not any(k in next_line.lower() for k in ["tanggal", "nomor", "hal", "lampiran"]):
                        tanggal = next_line
                        
            elif "hal" in line_lower and hal == "N/A":
                if ":" in line:
                    val = line.split(":", 1)[1].strip()
                    if val and val.lower() != "hal":
                        hal = val
                if (hal == "N/A" or hal.strip().lower() == "hal") and idx + 1 < len(lines):
                    next_line = lines[idx+1].strip()
                    if next_line and not any(k in next_line.lower() for k in ["tanggal", "nomor", "hal", "lampiran"]):
                        hal = next_line

        # Nomor regex scanner fallback
        if nomor == "N/A" or nomor.strip().lower() in ["nomor", "no", "no.", "n/a", ""]:
            for line in lines[:25]:
                nd_match = re.search(r'(?:ND[-–\s]*)?\d+[\d\.]*/[A-Z0-9\-\.]+/\d{4}', line, re.IGNORECASE)
                if nd_match:
                    nomor = nd_match.group(0).strip()
                    break

        # Date filename fallback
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

        # Hal filename fallback
        if hal == "N/A" or hal.strip().lower() in ["hal", "perihal", "h a l", "n/a", ""]:
            hal = file_name.replace("doctr_ocr_", "").replace(".json", "").replace(".pdf", "")

        # Clean fields
        nomor = nomor.strip().strip(":").strip()
        tanggal = tanggal.strip().strip(":").strip()
        hal = hal.strip().strip(":").strip()

        # --- Smart Swap Anomaly Checking ---
        months_id = ["januari", "februari", "maret", "marei", "april", "mei", "juni", "juli", "agustus", "september", "oktober", "november", "desember"]
        is_nomor_date = any(m in nomor.lower() for m in months_id) or re.search(r'\d{1,2}\s+[a-zA-Z]+\s+\d{4}', nomor)
        is_tanggal_number = "/" in tanggal or any(k in tanggal.lower() for k in ["no", "nomor", "nd-"])
        
        if is_nomor_date or is_tanggal_number:
            print("      ⚠️ Anomaly detected: Swapping Nomor and Tanggal values.")
            nomor, tanggal = tanggal, nomor

        # --- 2. Local AI Signer Extraction with Custom Prompt ---
        needs_signer = (not orig_signer or 
                        orig_signer == "N/A" or 
                        len(orig_signer.strip()) > 60 or 
                        "laporan" in orig_signer.lower() or
                        "dokumen" in orig_signer.lower())
        
        signer = orig_signer
        if needs_signer:
            print("   👤 Extracting signer name via Ollama (Custom Tone)...")
            signer_prompt = (
                "Berdasarkan teks dokumen di bawah, siapa nama pejabat yang menandatangani dokumen ini? "
                "Ciri-cirinya: Biasanya ada di bagian akhir, di atas NIP atau pangkat. "
                "Keluarkan HANYA nama lengkap pejabat tersebut tanpa gelar jabatan. "
                f"Teks:\n\n{extracted_text[-2000:]}"
            )
            extracted_signer = generate_document_summary(signer_prompt, "custom", "ollama")
            if extracted_signer and len(extracted_signer.strip()) < 80:
                signer = extracted_signer.strip()
                print(f"   ✅ Clean Signer Name: {signer}")
            else:
                signer = "N/A"

        # --- 3. Database Sync and Write ---
        # Parse tanggal display to iso format
        logic = CorrespondenceLogicService()
        iso_tanggal = logic.parse_indonesian_date(tanggal)
        doc_id = file_name.replace("doctr_ocr_", "").replace(".json", "").replace(".pdf", "")
        
        # Check human corrected flag to respect lock
        async with conn.cursor() as cur:
            await cur.execute("SELECT is_human_corrected FROM mcp_korespondensi_unified WHERE file_hash = %s", [file_hash])
            unified_row = await cur.fetchone()
            
        is_human_corrected = unified_row[0] if unified_row else False
        
        if is_human_corrected:
            print("   🔒 Skipped: Document has been human corrected.")
            continue
            
        print(f"   💾 Healing database fields:")
        print(f"      - Nomor: {nomor}")
        print(f"      - Tanggal: {tanggal} (ISO: {iso_tanggal})")
        print(f"      - Hal: {hal}")
        print(f"      - Signer: {signer}")

        # Update vision_results
        async with conn.cursor() as cur:
            await cur.execute("""
                UPDATE vision_results 
                SET signer_name = %s,
                    extracted_entities = %s::jsonb
                WHERE file_hash = %s
            """, [signer, json.dumps({'nomor': nomor, 'tanggal': tanggal, 'hal': hal}), file_hash])
            
            # Upsert into mcp_korespondensi_unified
            await cur.execute("""
                INSERT INTO mcp_korespondensi_unified (
                    doc_id, status, jenis_naskah, nomor_surat, tanggal, tanggal_iso, hal, 
                    signer_name, context_summary, file_hash, ocr_method, is_human_corrected, processed_at
                )
                VALUES (%s, 'FINAL', 'PUU', %s, %s, %s, %s, %s, %s, %s, 'pdf+ocr+doctr', FALSE, NOW())
                ON CONFLICT (file_hash) DO UPDATE 
                SET nomor_surat = EXCLUDED.nomor_surat,
                    tanggal = EXCLUDED.tanggal,
                    tanggal_iso = EXCLUDED.tanggal_iso,
                    hal = EXCLUDED.hal,
                    signer_name = EXCLUDED.signer_name,
                    context_summary = COALESCE(mcp_korespondensi_unified.context_summary, EXCLUDED.context_summary),
                    processed_at = NOW()
            """, [doc_id, nomor, tanggal, iso_tanggal, hal, signer, orig_summary, file_hash])
            
        print("   ✅ SUCCESS! Record healed.")

    await conn.close()
    print("\n🎉 Self-healing reprocessing complete! All existing docTR record fields have been cleanly formatted.")

if __name__ == "__main__":
    asyncio.run(reprocess_existing_doctr())
