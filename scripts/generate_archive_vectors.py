#!/usr/bin/env python3
import asyncio
import psycopg
import os
import sys

sys.path.insert(0, "/home/aseps/MCP/core/mcp-unified")
sys.path.insert(0, "/home/aseps/MCP")
from dotenv import load_dotenv
load_env()

from agents.profiles.legal.connectors.agent_knowledge_bridge import get_knowledge_bridge
from scripts.load_env import load_env

db_host = os.getenv("PG_HOST", "localhost")
db_port = os.getenv("PG_PORT", "5433")
db_name = os.getenv("PG_DATABASE", "mcp_knowledge")
db_user = os.getenv("PG_USER", "mcp_user")
db_password = os.getenv("PG_PASSWORD") or os.getenv("POSTGRES_PASSWORD")

async def main():
    print("=== Proses Vektorisasi Arsip Korespondensi 2025 ===")
    conn = psycopg.connect(
        host=db_host, port=int(db_port),
        dbname=db_name, user=db_user, password=db_password
    )
    
    cur = conn.cursor()
    cur.execute("""
        SELECT kode_surat, pengirim, no_surat, tgl_surat, perihal, file_link, 
               disposisi_awal, catatan_dirjen, disposisi_tupim, disposisi_ses 
        FROM arsip.v_korespondensi_utuh;
***REMOVED***)
    rows = cur.fetchall()
    print(f"Total data arsip untuk divektorisasi: {len(rows)} baris")
    
    bridge = get_knowledge_bridge()
    await bridge.initialize()
    
    success_count = 0
    error_count = 0
    
    print("Menghasilkan Vektor menggunakan Ollama (Lokal, Bebas Rate Limit)...")
    for i, row in enumerate(rows):
        kode_surat, pengirim, no_surat, tgl, perihal, link, d_awal, d_dirjen, d_tupim, d_ses = row
        
        # Susun narasi struktural agar AI mudah memahaminya
        teks_parts = [
            f"Dokumen Arsip Korespondensi Tahun 2025",
            f"Kode Surat: {kode_surat}",
            f"Pengirim: {pengirim}",
            f"No Surat: {no_surat}",
            f"Tanggal: {tgl}",
            f"Perihal: {perihal}",
            f"Disposisi Awal: {d_awal}",
            f"Catatan Dirjen: {d_dirjen}",
            f"Disposisi TU Pim: {d_tupim}",
            f"Disposisi Ses: {d_ses}"
        ]
        
        if link and str(link).startswith("http"):
            teks_parts.append(f"[Link Asli PDF/GDocs: {link}]")
            
        full_teks = "\n".join([str(p) for p in teks_parts if p and str(p) != 'None'])
        
        # Masukkan ke pgvector
***REMOVED***
            ok = await bridge.add_regulation(
                regulation_id=f"arsip_2025_{str(kode_surat).replace('/', '_')}",
                title=f"Arsip Surat 2025 - {pengirim}",
                content=full_teks,
                regulation_type="arsip",
                year=2025,
                pasal=str(kode_surat), # Pinjam parameter pasal sbg kode referensi
                namespace="archive_2025"
            )
            if ok:
                success_count += 1
            else:
                error_count += 1
        except Exception as e:
            error_count += 1
            
        if (i+1) % 50 == 0 or (i+1) == len(rows):
            print(f"Progress: {i+1}/{len(rows)} (Berhasil: {success_count}, Gagal: {error_count})")
            
    print(f"✅ Vektorisasi Selesai. Total embed berhasil: {success_count}")
    conn.close()
    await bridge.close()

if __name__ == "__main__":
    asyncio.run(main())
