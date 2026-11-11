import asyncio
import psycopg
import os
import json

DB_PARAMS = {
    'host': os.getenv('POSTGRES_HOST') or os.getenv('PG_HOST', 'localhost'),
    'port': int(os.getenv('POSTGRES_PORT') or os.getenv('PG_PORT', '5433')),
    'dbname': os.getenv('POSTGRES_DB') or os.getenv('PG_DATABASE', 'mcp_knowledge'),
    'user': os.getenv('POSTGRES_USER') or os.getenv('PG_USER', 'mcp_user'),
    'password': os.getenv('POSTGRES_PASSWORD') or os.getenv('PG_PASSWORD', ''),
    'autocommit': True
}

async def update_doc():
    conn = await psycopg.AsyncConnection.connect(**DB_PARAMS)
    
    # 1. Fetch file hash to make sure we target the correct row
    async with conn.cursor() as cur:
        await cur.execute("""
            SELECT file_hash, file_name 
            FROM vision_results 
            WHERE file_name LIKE '%PUU08052026_0003%'
        """)
        row = await cur.fetchone()
        if not row:
            print("❌ Document not found in database.")
            await conn.close()
            return
            
        file_hash, file_name = row
        print(f"🎯 Targeted Document Name: {file_name}")
        print(f"🔑 Targeted File Hash: {file_hash}")

        # Corrected entities
        nomor_surat = "Und-160/900"
        tanggal = "7 Mei 2026"
        tanggal_iso = "2026-05-07"
        hal = "Undangan Rapat Koordinasi"
        signer_name = "Lady Diana Handayani, MH"

        # 2. Update vision_results
        await cur.execute("""
            UPDATE vision_results
            SET signer_name = %s,
                extracted_entities = %s::jsonb
            WHERE file_hash = %s
        """, (signer_name, json.dumps({'nomor': nomor_surat, 'tanggal': tanggal, 'hal': hal}), file_hash))
        print("   ✅ Updated vision_results.")

        # 3. Update mcp_korespondensi_unified and set is_human_corrected = TRUE
        await cur.execute("""
            UPDATE mcp_korespondensi_unified
            SET nomor_surat = %s,
                tanggal = %s,
                tanggal_iso = %s,
                hal = %s,
                signer_name = %s,
                is_human_corrected = TRUE,
                processed_at = NOW()
            WHERE file_hash = %s
        """, (nomor_surat, tanggal, tanggal_iso, hal, signer_name, file_hash))
        print("   ✅ Updated mcp_korespondensi_unified and locked with is_human_corrected = TRUE.")

    await conn.close()
    print("🎉 Success! PUU08052026_0003 has been beautifully healed and locked in the database.")

if __name__ == "__main__":
    asyncio.run(update_doc())
