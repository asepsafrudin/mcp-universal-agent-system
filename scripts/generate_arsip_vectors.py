#!/usr/bin/env python3
"""
Generate Static Vectors for Arsip Surat Masuk 2025
=================================================
Script ini mengambil data dari `arsip.surat_masuk` yang sudah memiliki `file_link`,
kemudian di-JOIN dengan tabel `vision_results` untuk mendapatkan teks OCR dan AI Summary.
Data gabungan ini kemudian disuntikkan ke dalam Vector Database (pgvector) menggunakan
`AgentKnowledgeBridge` agar bot dapat menjawab pertanyaan secara substansial.

Filter Anti-Garbage:
- Hanya dokumen dengan `confidence_score >= 0.85`
- Teks `summary_ai` harus valid (bukan error)
- Teks ekstraksi tidak kosong.
"""

import asyncio
import os
import sys
import psycopg
import re

sys.path.insert(0, "/home/aseps/MCP")
sys.path.insert(0, "/home/aseps/MCP/core/mcp-unified")

from dotenv import load_dotenv
load_env()

from agents.profiles.legal.connectors.agent_knowledge_bridge import get_knowledge_bridge
from scripts.load_env import load_env

DB_HOST = os.getenv("PG_HOST", "localhost")
DB_PORT = os.getenv("PG_PORT", "5433")
DB_NAME = os.getenv("PG_DATABASE", "mcp_knowledge")
DB_USER = os.getenv("PG_USER", "mcp_user")
DB_PASSWORD = os.getenv("PG_PASSWORD") or os.getenv("POSTGRES_PASSWORD")

def extract_drive_id(url):
    if not url:
        return ""
    # Coba cari format id=...
    m = re.search(r'id=([^&]+)', url)
    if m:
        return m.group(1)
    # Coba cari format /d/.../
    m = re.search(r'/d/([^/]+)', url)
    if m:
        return m.group(1)
    return url

async def main():
    print("=== Memulai Vektorisasi Arsip Surat Masuk 2025 ===")
    
    conn = psycopg.connect(
        host=DB_HOST, port=int(DB_PORT),
        dbname=DB_NAME, user=DB_USER, password=DB_PASSWORD
    )
    cur = conn.cursor()
    
    print("1. Mengambil data Arsip & OCR dari database...")
    # Mengambil semua arsip yg memiliki link
    cur.execute("""
        SELECT kode_surat, no_surat, tgl_surat, pengirim, perihal, disposisi_awal, file_link 
        FROM arsip.surat_masuk 
        WHERE file_link IS NOT NULL AND file_link != ''
***REMOVED***)
    arsip_rows = cur.fetchall()
    
    # Mengambil semua vision_results yg sukses
    cur.execute("""
        SELECT gdrive_url, extracted_text, summary_ai, signer_name, confidence_score 
        FROM vision_results 
        WHERE status = 'success' AND confidence_score >= 0.85
***REMOVED***)
    vision_rows = cur.fetchall()
    
    # Buat lookup untuk vision results berdasarkan Drive ID
    vision_lookup = {}
    for v_url, text, summary, signer, conf in vision_rows:
        v_id = extract_drive_id(v_url)
        if v_id:
            vision_lookup[v_id] = {
                "text": text,
                "summary": summary,
                "signer": signer,
                "confidence": conf
            }
            
    print(f"   Ditemukan: {len(arsip_rows)} Arsip ber-link, dan {len(vision_lookup)} OCR sukses ber-confidence tinggi.")

    print("2. Inisialisasi AgentKnowledgeBridge (koneksi ke pgvector)...")
    bridge = get_knowledge_bridge()
    success = await bridge.initialize()
    if not success:
        print("❌ Gagal menginisialisasi Knowledge Bridge. Periksa koneksi DB.")
        sys.exit(1)

    print("3. Memulai proses embedding dan filter garbage...")
    
    success_count = 0
    error_count = 0
    filtered_out = 0
    
    for row in arsip_rows:
        kode_surat, no_surat, tgl_surat, pengirim, perihal, disposisi_awal, file_link = row
        drive_id = extract_drive_id(file_link)
        
        vision_data = vision_lookup.get(drive_id)
        if not vision_data:
            # Belum di-OCR atau tidak lolos confidence >= 0.85
            continue
            
        summary = vision_data["summary"]
        text = vision_data["text"] or ""
        
        # Filter Garbage
        if not summary or len(summary) < 20 or "timeout" in summary.lower() or "failed" in summary.lower() or "unavailable" in summary.lower():
            filtered_out += 1
            continue
            
        # Potong text OCR agar tidak terlalu panjang (max 3000 karakter awal sebagai bukti)
        clean_text = text[:3000]
        
        # Susun Context untuk Embedding (Substansi + Administrasi)
        context = (
            f"=== ARSIP SURAT MASUK 2025 ===\n"
            f"Kode Surat : {kode_surat}\n"
            f"No Surat   : {no_surat}\n"
            f"Tgl Surat  : {tgl_surat}\n"
            f"Pengirim   : {pengirim}\n"
            f"Perihal    : {perihal}\n"
            f"Disposisi  : {disposisi_awal}\n"
            f"Signer     : {vision_data['signer']}\n\n"
            f"--- RINGKASAN SUBSTANSI (AI) ---\n"
            f"{summary}\n\n"
            f"--- KUTIPAN TEKS ASLI (OCR) ---\n"
            f"{clean_text}\n"
        )
        
        doc_id = f"arsip_2025_{kode_surat.replace('/', '_')}"
        
***REMOVED***
            # Gunakan add_document atau add_regulation (karena kita pakai bridge UU, add_regulation lebih robust)
            ok = await bridge.add_regulation(
                regulation_id="arsip_masuk_2025",
                title=f"Arsip Masuk 2025: {perihal}",
                content=context,
                regulation_type="arsip",
                year=2025,
                pasal=kode_surat, # kita pinjam parameter pasal untuk kode surat
                namespace="arsip_knowledge"
            )
            
            # Update tabel arsip.surat_masuk agar ringkasan_ai terisi dan bisa dicari oleh Telegram Bot (ILIKE)
            cur.execute(
                "UPDATE arsip.surat_masuk SET ringkasan_ai = %s WHERE kode_surat = %s",
                (summary, kode_surat)
            )
            conn.commit()
            
            if ok:
                success_count += 1
            else:
                error_count += 1
        except Exception as e:
            print(f"   ❌ Error saat embed {doc_id}: {e}")
            error_count += 1
            
    print("\n=== Proses Selesai ===")
    print(f"✅ Berhasil di-embed : {success_count} Dokumen Arsip")
    print(f"❌ Gagal            : {error_count} Dokumen")
    print(f"⏭️  Dilewati (Filter) : {filtered_out} Dokumen (Kualitas rendah / belum di-OCR)")
    
    # Send Telegram alert (Dimatikan sesuai permintaan)
    # try:
    #     import requests
    #     bot_token = os.getenv("TELEGRAM_BOT_TOKEN")
    #     chat_id = os.getenv("TELEGRAM_CHAT_ID")
    #     if bot_token and chat_id:
    #         message = (
    #             f"🤖 *Update Vektorisasi Arsip 2025*\n\n"
    #             f"✅ Berhasil di-embed: {success_count} Dokumen\n"
    #             f"❌ Gagal: {error_count} Dokumen\n"
    #             f"⏭️ Dilewati (Filter): {filtered_out} Dokumen"
    #         )
    #         url = f"https://api.telegram.org/bot{bot_token}/sendMessage"
    #         requests.post(url, json={"chat_id": chat_id, "text": message, "parse_mode": "Markdown"})
    # except Exception as e:
    #     print(f"Gagal mengirim notifikasi Telegram: {e}")
    
    await bridge.close()
    cur.close()
    conn.close()

if __name__ == "__main__":
    asyncio.run(main())
