import asyncio
import os
import sys
from dotenv import load_dotenv

sys.path.insert(0, "/home/aseps/MCP")
sys.path.insert(0, "/home/aseps/MCP/core/mcp-unified")
sys.path.insert(0, "/home/aseps/MCP/workspace/korespondensi-server")

load_env()

from scripts.process_arsip_to_vision import ArsipVisionIngestor
from scripts.load_env import load_env

async def main():
    ingestor = ArsipVisionIngestor()
    pending_files = await ingestor.get_pending_files()
    
    print(f"Total pending files: {len(pending_files)}")
    
    success_file = None
    for f in pending_files:
        if "0001" in f['kode_surat'] or "0003" in f['kode_surat'] or "0004" in f['kode_surat'] or "0005" in f['kode_surat'] or "0006" in f['kode_surat']:
            continue # skip the ones we know are 404
            
        file_id = f['id']
        kode_surat = f['kode_surat']
        print(f"Mencoba {kode_surat} (ID: {file_id})...")
***REMOVED***
            drive_meta = ingestor.service.files().get(fileId=file_id, fields="id, name, mimeType", supportsAllDrives=True).execute()
            print(f"✅ Ditemukan! Nama file: {drive_meta.get('name')}")
            success_file = f
            break
        except Exception as e:
            pass # 404, try next
            
    if not success_file:
        print("Tidak menemukan file yang bisa diakses di antrean awal.")
        return
        
    print("\nMengekstrak OCR...")
    await ingestor.process_file(success_file)

asyncio.run(main())
