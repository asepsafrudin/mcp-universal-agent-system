import asyncio
import os
import sys
import time
from datetime import datetime, timedelta
import requests

def send_telegram_report(success, error, skipped, status="Progress"):
    try:
        from dotenv import load_dotenv
        load_env()
        bot_token = os.getenv("TELEGRAM_BOT_TOKEN")
        chat_id = os.getenv("TELEGRAM_CHAT_ID")
        if bot_token and chat_id:
            message = (
                f"🤖 *Update Vektorisasi RAG Arsip 2025 ({status})*\n\n"
                f"✅ Berhasil di-embed: {success} Dokumen\n"
                f"❌ Gagal: {error} Dokumen\n"
                f"⏭️ Dilewati: {skipped} Dokumen\n"
                f"Waktu: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"
            )
            url = f"https://api.telegram.org/bot{bot_token}/sendMessage"
            requests.post(url, json={"chat_id": chat_id, "text": message, "parse_mode": "Markdown"})
    except Exception as e:
        print(f"Gagal kirim telegram: {e}")

async def main():
    # 1. Tunggu sampai jam 21:00
    now = datetime.now()
    target = now.replace(hour=21, minute=0, second=0, microsecond=0)
    if now >= target:
        target += timedelta(days=1)
    
    wait_seconds = (target - now).total_seconds()
    print(f"Sekarang jam {now.strftime('%H:%M:%S')}. Menunggu {wait_seconds} detik sampai jam 21:00...")
    
    # Tunggu
    await asyncio.sleep(wait_seconds)
    print("Jam 21:00! Memulai proses Vektorisasi RAG...")
    
    # 2. Jalankan Vektorisasi
    sys.path.insert(0, "/home/aseps/MCP")
    sys.path.insert(0, "/home/aseps/MCP/core/mcp-unified")
    
    import psycopg
    from agents.profiles.legal.connectors.agent_knowledge_bridge import get_knowledge_bridge
    from scripts.generate_arsip_vectors import extract_drive_id
from scripts.load_env import load_env
    
    DB_HOST = os.getenv("PG_HOST", "localhost")
    DB_PORT = os.getenv("PG_PORT", "5433")
    DB_NAME = os.getenv("PG_DATABASE", "mcp_knowledge")
    DB_USER = os.getenv("PG_USER", "mcp_user")
    DB_PASSWORD = os.getenv("PG_PASSWORD") or os.getenv("POSTGRES_PASSWORD")
    
    conn = psycopg.connect(
        host=DB_HOST, port=int(DB_PORT),
        dbname=DB_NAME, user=DB_USER, password=DB_PASSWORD
    )
    cur = conn.cursor()
    
    cur.execute("SELECT kode_surat, no_surat, tgl_surat, pengirim, perihal, disposisi_awal, file_link FROM arsip.surat_masuk WHERE file_link IS NOT NULL AND file_link != ''")
    arsip_rows = cur.fetchall()
    
    cur.execute("SELECT gdrive_url, extracted_text, summary_ai, signer_name, confidence_score FROM vision_results WHERE status = 'success' AND confidence_score >= 0.85")
    vision_rows = cur.fetchall()
    
    vision_lookup = {}
    for v_url, text, summary, signer, conf in vision_rows:
        v_id = extract_drive_id(v_url)
        if v_id:
            vision_lookup[v_id] = {"text": text, "summary": summary, "signer": signer, "confidence": conf}
            
    bridge = get_knowledge_bridge()
    await bridge.initialize()
    
    success_count = 0
    error_count = 0
    filtered_out = 0
    
    # Kirim notifikasi mulai
    send_telegram_report(0, 0, 0, "DIMULAI")
    
    last_report_time = datetime.now()
    
    for i, row in enumerate(arsip_rows):
        kode_surat, no_surat, tgl_surat, pengirim, perihal, disposisi_awal, file_link = row
        drive_id = extract_drive_id(file_link)
        
        vision_data = vision_lookup.get(drive_id)
        if not vision_data:
            filtered_out += 1
            continue
            
        summary = vision_data["summary"]
        text = vision_data["text"] or ""
        
        if not summary or len(summary) < 20 or "timeout" in summary.lower() or "failed" in summary.lower() or "unavailable" in summary.lower():
            filtered_out += 1
            continue
            
        clean_text = text[:3000]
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
        
***REMOVED***
            ok = await bridge.add_regulation(
                regulation_id="arsip_masuk_2025",
                title=f"Arsip Masuk 2025: {perihal}",
                content=context,
                regulation_type="arsip",
                year=2025,
                pasal=kode_surat,
                namespace="arsip_knowledge"
            )
            if ok:
                success_count += 1
            else:
                error_count += 1
        except Exception as e:
            error_count += 1
            
        # Cek apakah sudah 2 jam berlalu sejak laporan terakhir
        if (datetime.now() - last_report_time).total_seconds() >= 7200:
            send_telegram_report(success_count, error_count, filtered_out, "PROGRESS RUTIN 2 JAM")
            last_report_time = datetime.now()
            
    # Laporan Selesai
    send_telegram_report(success_count, error_count, filtered_out, "SELESAI")
    
    await bridge.close()
    cur.close()
    conn.close()

if __name__ == "__main__":
    asyncio.run(main())
