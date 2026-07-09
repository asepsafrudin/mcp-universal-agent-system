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
    file_id = "1d_wMAZfWiMwCLOVoWM7n3tMtU7OMgb31"
    ingestor = ArsipVisionIngestor()
    
    print(f"Mencoba membaca ID dari user: {file_id}")
    try:
        meta = ingestor.service.files().get(fileId=file_id, fields="id, name", supportsAllDrives=True).execute()
        print(f"✅ BISA DIAKSES! Nama file: {meta.get('name')}")
    except Exception as e:
        print(f"❌ GAGAL DIAKSES: {e}")

asyncio.run(main())
