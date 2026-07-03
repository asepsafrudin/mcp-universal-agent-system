#!/usr/bin/env python3
"""
Docs & LTM Maintainer Agent Trigger Script
Memicu OpenHands secara headless untuk mengaudit dokumentasi dan mensinkronkan LTM.
Dijadwalkan 1x/minggu setiap Minggu jam 02:00 dini hari.
"""

import os
import subprocess
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path("/home/aseps/MCP")
ENV_PATH = BASE_DIR / ".env"
PERSONA_PATH = BASE_DIR / "docs/00-meta/05-docs-maintainer-persona.md"
LOG_PATH = BASE_DIR / "logs/docs_agent.log"


def get_env_var(var_name):
    load_dotenv(dotenv_path=ENV_PATH)
    return os.environ.get(var_name)


def main():
    print("📚 Starting Docs & LTM Maintainer Agent...")

    # 1. Read API Key
    api_key = get_env_var("OPENAI_API_KEY_AGENTIC_SHEDULER")
    if not api_key:
        print("❌ Error: OPENAI_API_KEY_AGENTIC_SHEDULER not found in .env")
        return

    # 2. Read Persona
    try:
        persona = PERSONA_PATH.read_text()
    except Exception as e:
        print(f"❌ Error reading persona: {e}")
        return

    # 3. Construct Prompt
    prompt = f"""
Anda adalah Docs & LTM Maintainer Agent. Berikut adalah persona dan instruksi inti Anda:

{persona}

TUGAS MINGGU INI:
1. Jalankan `git -C /workspace diff --stat HEAD~7` untuk melihat perubahan kode dalam 7 hari terakhir.
2. Jika ada perubahan signifikan di folder `core/`, `scripts/`, atau `mcp-unified/`:
   a. Baca file-file yang berubah tersebut.
   b. Periksa apakah dokumentasi di `docs/02-architecture/` masih akurat.
   c. Update atau buat file dokumentasi baru jika diperlukan.
3. Jalankan `python3 scripts/sync_ltm_tasks.py --full-sync --verify` untuk sinkronisasi LTM.
4. Buat laporan ke `storage/reports/DOCS_SYNC_REPORT.md`.
5. JANGAN menyentuh file di luar folder `docs/` dan `storage/reports/` (kecuali untuk membaca).
"""

    # 4. Construct Docker Command
    workspace_mount = str(BASE_DIR)

    docker_cmd = [
        "docker", "run", "--rm",
        "-e", f"WORKSPACE_MOUNT_PATH={workspace_mount}",
        "-e", f"LLM_API_KEY={api_key}",
        "-e", "LLM_MODEL=gpt-4o-mini",
        "-e", "MAX_ITERATIONS=15",  # Lebih banyak dari Supervisor (tugas lebih berat)
        "-v", f"{workspace_mount}:/workspace",
        "-v", "/var/run/docker.sock:/var/run/docker.sock",
        "docker.all-hands.dev/all-hands-ai/openhands:latest",
        "python", "-m", "openhands.core.main",
        "-t", prompt,
        "-d", "/workspace"
    ]

    print("⏳ Menjalankan OpenHands Docker Sandbox (Docs Maintainer Mode)...")
    try:
        result = subprocess.run(
            docker_cmd,
            check=True,
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT
        )
        print("\n✅ Docs & LTM Maintainer Selesai Beroperasi!")
        print("--- Output ---")
        print(result.stdout)
    except subprocess.CalledProcessError as e:
        print("\n❌ Docs Agent Gagal Beroperasi!")
        print("--- Error Output ---")
        print(e.stdout)


if __name__ == "__main__":
    main()
