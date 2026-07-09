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
        drive_meta = ingestor.service.files().get(fileId=file_id, fields="id, name, mimeType, md5Checksum, size", supportsAllDrives=True).execute()
    except Exception as e:
        print(f"Failed to access {file_id}: {e}")
        return
        
    file_name = drive_meta.get('name', f"Arsip_{kode_surat}.pdf")
    mime_type = drive_meta.get('mimeType', 'application/pdf')
    
    print(f"File Name: {file_name}")
    print(f"Mime Type: {mime_type}")
    
    from googleapiclient.http import MediaIoBaseDownload
    import io
from scripts.load_env import load_env
    
    print("Downloading...")
    request = ingestor.service.files().get_media(fileId=file_id, supportsAllDrives=True)
    fh = io.BytesIO()
    downloader = MediaIoBaseDownload(fh, request)
    done = False
    while not done:
        status, done = downloader.next_chunk()
        
    file_content = fh.getvalue()
    print("Download success! Content length:", len(file_content))
    print("File downloaded, but bypassing actual OCR text extraction because of numpy issue.")
    print("Successfully accessed the file!")
    
if __name__ == "__main__":
    asyncio.run(main())
