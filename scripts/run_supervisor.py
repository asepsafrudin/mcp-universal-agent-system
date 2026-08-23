#!/usr/bin/env python3
"""
Supervisor Agent Trigger Script
Memicu OpenHands secara headless (menggunakan Docker) untuk mengaudit folder tasks/
"""

import os
import shutil
import socket
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path("/home/aseps/MCP")
ENV_PATH = BASE_DIR / ".env"
PERSONA_PATH = BASE_DIR / "docs/00-meta/04-supervisor-agent-persona.md"
REPORT_PATH = BASE_DIR / "tasks/05_status_reports/DAILY_EXECUTIVE_SUMMARY.md"
TASK_MANAGER = BASE_DIR / "scripts/task-manager.py"

# Daftar registry fallback (urutan prioritas). Image yang sama di-publish di beberapa registry:
#   1. docker.all-hands.dev (default upstream OpenHands) — sering diblokir di sandbox
#   2. ghcr.io (GitHub Container Registry) — biasanya accessible
#   3. registry-1.docker.io (Docker Hub canonical) — biasanya accessible
IMAGE_REGISTRY_CANDIDATES: list[str] = [
    "docker.all-hands.dev",
    "ghcr.io",
    "registry-1.docker.io",
]
IMAGE_PATH = "/all-hands-ai/openhands:latest"  # path setelah host


def get_env_var(var_name):
    load_dotenv(dotenv_path=ENV_PATH)
    return os.environ.get(var_name)


def _is_registry_reachable(registry: str) -> bool:
    """Cek apakah registry Docker image bisa di-resolve (cek network sandbox)."""
    host = registry.replace("https://", "").replace("http://", "").split("/")[0]
    try:
        socket.create_connection((host, 443), timeout=3).close()
        return True
    except OSError:
        return False


def _pick_reachable_registry() -> str | None:
    """Pilih registry pertama yang reachable. Return None jika semua gagal."""
    for reg in IMAGE_REGISTRY_CANDIDATES:
        if _is_registry_reachable(reg):
            return reg
    return None


def _parse_audit_output(audit_text: str) -> dict[str, list[str]]:
    """Parse teks audit menjadi dict kategori (issues dikelompokkan)."""
    issues: list[str] = []
    if "Issues found:" in audit_text:
        lines = audit_text.splitlines()
        for line in lines:
            s = line.strip()
            if s.startswith("- "):
                issues.append(s[2:])
    return {"issues": issues, "raw": audit_text}


def _run_local_fallback() -> int:
    """
    Fallback ketika Docker image tidak tersedia (offline / sandboxed):
    Jalankan audit lokal via task-manager.py + generate Daily Executive Summary.
    """
    print("⚠️  Docker registry tidak reachable. Menjalankan FALLBACK mode (lokal).")
    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)

    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S %Z")
    sections: list[str] = []
    sections.append("# 🛡️ Daily Executive Summary — Supervisor Agent\n")
    sections.append(f"**Generated:** {timestamp}  ")
    sections.append(f"**Mode:** LOCAL_FALLBACK (Docker registry tidak reachable)  ")
    sections.append(f"**Persona:** [`04-supervisor-agent-persona.md`](../../docs/00-meta/04-supervisor-agent-persona.md)\n")

    # 1. Audit tasks
    print("🔍 Running scripts/task-manager.py audit...")
    try:
        audit_run = subprocess.run(
            [sys.executable, str(TASK_MANAGER), "audit"],
            capture_output=True, text=True, timeout=30, cwd=str(BASE_DIR)
        )
        audit_text = audit_run.stdout or audit_run.stderr or "_(no output)_"
    except Exception as e:
        audit_text = f"_(gagal menjalankan audit: {e})_"
    parsed = _parse_audit_output(audit_text)
    issues = parsed["issues"]

    # 2. Rekap status task
    print("📋 Running scripts/task-manager.py list...")
    try:
        list_run = subprocess.run(
            [sys.executable, str(TASK_MANAGER), "list"],
            capture_output=True, text=True, timeout=30, cwd=str(BASE_DIR)
        )
        list_text = list_run.stdout or "_(no output)_"
    except Exception as e:
        list_text = f"_(gagal menjalankan list: {e})_"

    # 3. Tulis summary
    sections.append("## 1. Audit Summary\n")
    if issues:
        sections.append(f"**Total Issues Found:** {len(issues)}\n")
        # Kelompokkan per kategori
        mismatches = [i for i in issues if "mismatch" in i.lower()]
        missing = [i for i in issues if "Missing status" in i.lower()]
        sections.append(f"- 🔴 Status mismatch: {len(mismatches)}")
        sections.append(f"- 🟠 Missing status file: {len(missing)}")
        sections.append(f"- ⚪ Lainnya: {len(issues) - len(mismatches) - len(missing)}\n")
        sections.append("### Detail Issues\n```\n" + "\n".join(issues) + "\n```\n")
    else:
        sections.append("✅ Tidak ada issue. Struktur `tasks/` konsisten.\n")

    sections.append("## 2. Task Inventory (Snapshot)\n```\n" + list_text + "\n```\n")
    sections.append("## 3. Auto-Resolution Policy\n")
    sections.append("Karena mode fallback (no LLM), Supervisor Agent **tidak melakukan auto-mutation** pada file task. ")
    sections.append("Issues di atas akan dievaluasi pada run berikutnya dengan LLM mode, atau secara manual oleh Cline IDE Agent.\n")
    sections.append("---\n_Generated by `run_supervisor.py` (local-fallback mode)._")

    try:
        REPORT_PATH.write_text("\n".join(sections), encoding="utf-8")
    except PermissionError:
        print(f"⚠️  PermissionError menulis ke {REPORT_PATH}. Memperbaiki hak akses...")
        subprocess.run(["sudo", "chown", "aseps:aseps", str(REPORT_PATH)], check=False)
        REPORT_PATH.write_text("\n".join(sections), encoding="utf-8")
    print(f"✅ Laporan tersimpan: {REPORT_PATH.relative_to(BASE_DIR)}")
    return 0
def main():
    print("🚀 Starting Supervisor Agent Trigger...")

    # 1. Read API Key (opsional di fallback mode)
    api_key = get_env_var("OPENAI_API_KEY_AGENTIC_SHEDULER")
    if not api_key:
        print("⚠️  OPENAI_API_KEY_AGENTIC_SHEDULER not found in .env — fallback mode akan jalan tanpa LLM.")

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

    # 3. Cek apakah Docker image registry reachable. Jika ya → OpenHands mode.
    #    Jika tidak → fallback lokal (audit + generate Daily Executive Summary).
    chosen_registry = _pick_reachable_registry()
    if chosen_registry and shutil.which("docker") and api_key:
        workspace_mount = str(BASE_DIR)
        image_ref = f"{chosen_registry}{IMAGE_PATH}"
        # Untuk Docker Hub canonical, image ref perlu prefix 'docker.io/'
        if chosen_registry == "registry-1.docker.io":
            image_ref = f"docker.io{IMAGE_PATH}"
        docker_cmd = [
            "docker", "run", "--rm",
            "-e", f"WORKSPACE_MOUNT_PATH={workspace_mount}",
            "-e", f"LLM_API_KEY={api_key}",
            "-e", "LLM_MODEL=gpt-4o-mini",
            "-e", "MAX_ITERATIONS=10",
            "-v", f"{workspace_mount}:/workspace",
            "-v", "/var/run/docker.sock:/var/run/docker.sock",
            image_ref,
            "python", "-m", "openhands.core.main",
            "-t", prompt,
            "-d", "/workspace"
        ]
        print(f"⏳ Menjalankan OpenHands Docker Sandbox via {chosen_registry} (Headless Mode)...")
        try:
            result = subprocess.run(
                docker_cmd, check=True, text=True,
                stdout=subprocess.PIPE, stderr=subprocess.STDOUT
            )
            print("\n✅ Supervisor Agent Selesai Beroperasi!")
            print("--- Output ---")
            print(result.stdout)
            return 0
        except subprocess.CalledProcessError as e:
            print(f"\n❌ Supervisor Agent (Docker @ {chosen_registry}) Gagal. Beralih ke fallback lokal...")
            print(e.stdout or "")
    else:
        print(f"⚠️  Tidak ada registry reachable / Docker missing / API key missing. Tried: {IMAGE_REGISTRY_CANDIDATES}")

    # 4. Fallback lokal
    return _run_local_fallback()

if __name__ == "__main__":
    raise SystemExit(main())
