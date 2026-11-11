import asyncio
import os
import sys

# Load environment variables
from dotenv import load_dotenv
load_dotenv("/home/aseps/MCP/services/ai-orchestrator/.env")

sys.path.append('/home/aseps/MCP/services/ai-orchestrator')
from graph import run_orchestrator

async def main():
    print("Mencoba Persona ECC (code-reviewer) dan Redis STM Tools...")
    # Menggunakan persona "code-reviewer"
    prompt = "Tolong periksa sistem Redis STM kita. Buat satu kunci 'test_dari_ecc' dengan nilai 'berhasil_disimpan_oleh_agen' dan tampilkan kembali isinya."
    
    # User ID "superadmin" (misalnya 628999999999) agar dapat akses penuh
    res = await run_orchestrator(
        user_id="628999999999", 
        platform="whatsapp", 
        message=prompt, 
        persona="code-reviewer",
        conversation_id="test_sess_123"
    )
    print("\n--- RESPON DARI Llama 3 (ECC Persona) ---")
    print(res)
    print("-----------------------------------------")

if __name__ == "__main__":
    asyncio.run(main())
