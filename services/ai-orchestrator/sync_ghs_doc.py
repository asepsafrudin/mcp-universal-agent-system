import os
import sys
import json
from pathlib import Path

# Setup paths (prioritaskan direktori ai-orchestrator untuk paket shared/ lokal)
_ORCH_DIR = str(Path(__file__).resolve().parent)
if _ORCH_DIR not in sys.path:
    sys.path.insert(0, _ORCH_DIR)
if '/home/aseps/MCP/core/mcp-unified' not in sys.path:
    sys.path.append('/home/aseps/MCP/core/mcp-unified')
if '/home/aseps/MCP' not in sys.path:
    sys.path.append('/home/aseps/MCP')

from shared.llm_provider import MAFChatClientWrapper  # noqa: E402
from shared.maf_harness import HumanMessage  # noqa: E402

from core.secrets import load_runtime_secrets  # noqa: E402
load_runtime_secrets()

# We can get GROQ_API_KEY from environment
api_key = os.getenv("GROQ_API_KEY") or os.getenv("GROQ_API_KEY_BOT_WHATSAPP")

def parse_ghs_document(text_content: str) -> dict:
    if not api_key:
        raise ValueError("GROQ_API_KEY not found in environment.")

    llm = MAFChatClientWrapper(
        candidates=[
            {
                "provider": "groq",
                "api_key": api_key,
                "base_url": "https://api.groq.com/openai/v1",
                "model": "llama-3.3-70b-versatile",
                "temperature": 0.0,
                "timeout": 30,
                "max_retries": 2,
            }
        ]
    )
    
    prompt = f"""Kamu adalah asisten AI yang ahli dalam mengekstrak data tidak terstruktur menjadi JSON.
Tugasmu adalah menganalisis teks di bawah ini yang merupakan salinan informasi perumahan Griya Hasanah (GHS).

Ekstrak informasi tersebut ke dalam format JSON berikut secara presisi. Jangan menambahkan penjelasan atau teks markdown lainnya selain format JSON mentah.

Format JSON yang diharapkan:
{{
  "dues": {{
    "<whatsapp_id_atau_nama>": {{
      "name": "<Nama Warga>",
      "block": "<Blok Rumah, misal: B-12>",
      "status": "<LUNAS/BELUM BAYAR>",
      "last_paid": "<YYYY-MM-DD atau null>",
      "amount": <Jumlah iuran, integer, default 150000>
    }}
  }},
  "ronda_schedule": {{
    "Senin": ["<Nama Petugas 1>", "<Nama Petugas 2>"],
    "Selasa": [...],
    "Rabu": [...],
    "Kamis": [...],
    "Jumat": [...],
    "Sabtu": [...],
    "Minggu": [...]
  }},
  "announcements": [
    {{
      "date": "<YYYY-MM-DD atau null>",
      "title": "<Judul Pengumuman>",
      "content": "<Isi detail pengumuman>"
    }}
  ],
  "emergency_contacts": {{
    "<Nama Pos/Petugas>": "<Nomor Telepon>"
  }}
}}

PENTING:
- Jika nomor WhatsApp warga tersedia, gunakan nomor WhatsApp sebagai key di "dues". Jika tidak ada, gunakan nama warga yang di-lowercase tanpa spasi (misal: "pakbudi").
- Hapus semua backticks markdown (seperti ```json ... ```) dari output Anda, kembalikan HANYA string JSON yang valid.

Teks untuk di-parse:
---
{text_content}
---
"""
    response = llm.invoke([HumanMessage(content=prompt)])
    content = response.content.strip()
    
    # Clean up markdown if LLM returned it
    if content.startswith("```json"):
        content = content[7:]
    if content.endswith("```"):
        content = content[:-3]
    content = content.strip()
    
    return json.loads(content)

def main():
    doc_path = Path("/home/aseps/MCP/storage/admin_data/ghs_doc.txt")
    out_path = Path("/home/aseps/MCP/storage/admin_data/ghs_info.json")
    
    if not doc_path.exists():
        print(f"❌ Error: File {doc_path} tidak ditemukan.")
        # Buat dummy info agar tidak crash jika di-sync tanpa file
        dummy_data = {
            "dues": {},
            "ronda_schedule": {d: [] for d in ["Senin", "Selasa", "Rabu", "Kamis", "Jumat", "Sabtu", "Minggu"]},
            "announcements": [],
            "emergency_contacts": {}
        }
        with open(out_path, 'w') as f:
            json.dump(dummy_data, f, indent=2)
        print(f"✅ Menulis data GHS default kosong ke {out_path}.")
        return

    print(f"🔄 Membaca berkas {doc_path}...")
    with open(doc_path, 'r') as f:
        text_content = f.read()

    print("🤖 Memanggil AI Parser (Groq llama-3.3-70b-versatile)...")
    try:
        parsed_data = parse_ghs_document(text_content)
        with open(out_path, 'w') as f:
            json.dump(parsed_data, f, indent=2)
        print(f"✅ Berhasil mengekstrak dan menyimpan data ke {out_path}!")
    except Exception as e:
        print(f"❌ Error saat memproses dokumen: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()
