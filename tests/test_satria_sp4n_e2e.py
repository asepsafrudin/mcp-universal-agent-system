#!/usr/bin/env python3
"""
Test simulasi end-to-end penanganan tangkapan layar SP4N-LAPOR!
oleh SATRIA Legal Agent via WhatsApp Handler.
"""
import sys
import asyncio
from pathlib import Path

sys.path.insert(0, '/home/aseps/MCP')
sys.path.insert(0, '/home/aseps/MCP/core/mcp-unified')

from scripts.load_env import load_env
load_env()

from integrations.whatsapp.legal_madya_handler import legal_madya_handler

async def main():
    phone = "+6285717223889" # Asep Safrudin, S.Kom
    img_path = "/home/aseps/MCP/storage/admin_data/incoming_docs/1788406072066_img_1788406072066.jpg"

    print(f"\n🚀 Memulai simulasi pemrosesan gambar SP4N-LAPOR! via legal_madya_handler...")
    print(f"   Pengguna: Asep Safrudin ({phone})")
    print(f"   Berkas: {img_path}")
    print(f"   Pesan Pengguna: 'Tolong siapkan telaah dan draf jawaban untuk pertanyaan SP4N-LAPOR! ini.'\n")

    response = await legal_madya_handler.handle_incoming_message(
        sender_phone=phone,
        message_text="Tolong siapkan telaah dan draf jawaban untuk pertanyaan SP4N-LAPOR! ini.",
        media_path=img_path
    )

    print("=" * 80)
    print("HASIL RESPON SATRIA DI WHATSAPP:")
    print("=" * 80)
    print(response)
    print("=" * 80)

if __name__ == "__main__":
    asyncio.run(main())
