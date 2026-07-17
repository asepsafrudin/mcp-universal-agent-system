import sys
import subprocess
import os

print("Fixing numpy version compatibility...")
subprocess.run([sys.executable, "-m", "pip", "install", "numpy<2", "pandas", "numexpr", "--user", "--quiet"])

print("Running OCR for 0036/L...")
import asyncio
import psycopg
from dotenv import load_dotenv

sys.path.insert(0, "/home/aseps/MCP")
sys.path.insert(0, "/home/aseps/MCP/core/mcp-unified")
sys.path.insert(0, "/home/aseps/MCP/workspace/korespondensi-server")

load_env()

from scripts.process_arsip_to_vision import ArsipVisionIngestor

async def main():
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
    cur.execute("SELECT kode_surat, file_link FROM arsip.surat_masuk WHERE kode_surat = '0036/L'")
    row = cur.fetchone()
    cur.close()
    conn.close()

    if not row:
        print("Data 0036/L tidak ditemukan.")
        return

    kode_surat, file_link = row
    
    import re
    def extract_drive_id(url):
        if not url: return ""
        m = re.search(r'id=([^&]+)', url)
        if m: return m.group(1)
        m = re.search(r'/d/([^/]+)', url)
        if m: return m.group(1)
        return ""
        
    file_id = extract_drive_id(file_link)
    
    file_meta = {
        "kode_surat": kode_surat,
        "id": file_id,
        "url": file_link
    }
    
    print(f"Target: {file_meta}")
    
    # We will override the save function to NOT save to DB, just print!
    ingestor = ArsipVisionIngestor()
    
    # Let's manually do the process file so we can intercept the result before it saves
    drive_meta = ingestor.service.files().get(fileId=file_id, fields="id, name, mimeType, md5Checksum, size").execute()
    file_name = drive_meta.get('name', f"Arsip_{kode_surat}.pdf")
    mime_type = drive_meta.get('mimeType', 'application/pdf')
    
    print(f"File Name: {file_name}")
    print(f"Mime Type: {mime_type}")
    
    from googleapiclient.http import MediaIoBaseDownload
    import io
    
    print("Downloading...")
    request = ingestor.service.files().get_media(fileId=file_id)
    fh = io.BytesIO()
    downloader = MediaIoBaseDownload(fh, request)
    done = False
    while not done:
        status, done = downloader.next_chunk()
        
    file_content = fh.getvalue()
    print("Extracting Text...")
    text, page_count = await ingestor.ocr.extract_text(file_content, mime_type, file_name)
    
    print("Generating AI Summary...")
    from src.ollama_service import generate_document_summary
from scripts.load_env import load_env
    summary = generate_document_summary(text, "formal", ingestor.ai_provider)
    
    print("Extracting Signer...")
    signer_prompt = (
        "Berdasarkan teks dokumen di bawah, siapa nama pejabat yang menandatangani dokumen ini? "
        "Ciri-cirinya: Biasanya ada di bagian akhir, di atas NIP atau pangkat. "
        "Keluarkan HANYA nama lengkap pejabat tersebut tanpa gelar jabatan. "
        f"Teks:\n\n{text[-2000:]}"
    )
    signer = generate_document_summary(signer_prompt, "formal", ingestor.ai_provider)
    
    print("\n" + "="*50)
    print("HASIL EKSTRAKSI TEKS (500 Karakter Pertama):")
    print("-" * 50)
    print(text[:500] + "...\n")
    
    print("="*50)
    print("HASIL AI SUMMARY:")
    print("-" * 50)
    print(summary + "\n")
    
    print("="*50)
    print("HASIL EKSTRAKSI NAMA PEJABAT (SIGNER):")
    print("-" * 50)
    print(signer)
    print("="*50)
    
if __name__ == "__main__":
    asyncio.run(main())
