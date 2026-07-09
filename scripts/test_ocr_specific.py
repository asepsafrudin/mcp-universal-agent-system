import sys
import os
import asyncio
from dotenv import load_dotenv

sys.path.insert(0, "/home/aseps/MCP")
sys.path.insert(0, "/home/aseps/MCP/core/mcp-unified")
sys.path.insert(0, "/home/aseps/MCP/workspace/korespondensi-server")

load_env()

from scripts.process_arsip_to_vision import ArsipVisionIngestor

async def main():
    file_id = "1DVefctWwSABof9M9vwWfg7FwgskpkrWl"
    kode_surat = "0036/L"
    
    ingestor = ArsipVisionIngestor()
    
    try:
        drive_meta = ingestor.service.files().get(fileId=file_id, fields="id, name, mimeType, md5Checksum, size").execute()
    except Exception as e:
        print(f"Failed to access {file_id}: {e}")
        return
        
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
