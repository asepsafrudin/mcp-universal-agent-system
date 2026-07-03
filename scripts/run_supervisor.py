#!/usr/bin/env python3
"""
Supervisor Agent Trigger Script
Memicu OpenHands secara headless (menggunakan Docker) untuk mengaudit folder tasks/
"""

import os
import subprocess
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path("/home/aseps/MCP")
ENV_PATH = BASE_DIR / ".env"
PERSONA_PATH = BASE_DIR / "docs/00-meta/04-supervisor-agent-persona.md"

def get_env_var(var_name):
    load_dotenv(dotenv_path=ENV_PATH)
    return os.environ.get(var_name)

def main():
    print("🚀 Starting Supervisor Agent Trigger...")
    
    # 1. Read API Key
    api_key = get_env_var("OPENAI_API_KEY_AGENTIC_SHEDULER")
    if not api_key:
        print("❌ Error: OPENAI_API_KEY_AGENTIC_SHEDULER not found in .env")
        return

    # 2. Read Persona & Prompt
    try:
        persona = PERSONA_PATH.read_text()
    except Exception as e:
        print(f"❌ Error reading persona: {e}")
        return

    prompt = f"""
Anda adalah Supervisor Agent. Berikut adalah persona dan instruksi inti Anda:
{persona}

TUGAS HARI INI:
1. Jalankan `python3 scripts/task-manager.py audit --json` untuk melihat daftar masalah.
2. Jika ada masalah (status mismatch, salah folder), perbaiki secara otomatis menggunakan command `mv` atau `python3 scripts/task-manager.py create-status`.
3. Laporkan hasilnya dengan membuat/mengupdate `tasks/05_status_reports/DAILY_EXECUTIVE_SUMMARY.md`.
4. Jangan menyentuh file di luar folder `tasks/`.
"""

    # 3. Construct Docker Command for OpenHands Headless
    # Asumsikan OpenHands dijalankan via Docker untuk keamanan dan stabilitas
    workspace_mount = str(BASE_DIR)
    
    docker_cmd = [
        "docker", "run", "--rm",
        "-e", f"WORKSPACE_MOUNT_PATH={workspace_mount}",
        "-e", f"LLM_API_KEY={api_key}",
        "-e", "LLM_MODEL=gpt-4o-mini",
        "-e", "MAX_ITERATIONS=10", # Membatasi agen max 10 langkah (menghemat token)
        "-v", f"{workspace_mount}:/workspace",
        "-v", "/var/run/docker.sock:/var/run/docker.sock",
        "docker.all-hands.dev/all-hands-ai/openhands:latest",
        "python", "-m", "openhands.core.main",
        "-t", prompt,
        "-d", "/workspace"
    ]

    print("⏳ Menjalankan OpenHands Docker Sandbox (Headless Mode)...")
    try:
        # Panggil OpenHands (ini bisa memakan waktu beberapa menit tergantung kerumitan task)
        result = subprocess.run(
            docker_cmd,
            check=True,
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT
        )
        print("\n✅ Supervisor Agent Selesai Beroperasi!")
        print("--- Output ---")
        print(result.stdout)
    except subprocess.CalledProcessError as e:
        print("\n❌ Supervisor Agent Gagal Beroperasi!")
        print("--- Error Output ---")
        print(e.stdout)

if __name__ == "__main__":
    main()
