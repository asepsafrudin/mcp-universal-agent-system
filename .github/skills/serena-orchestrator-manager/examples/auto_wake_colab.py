#!/usr/bin/env python3
"""
Contoh Alur Deteksi Offline & Auto-Wake Colab Runtime.
"""

import asyncio
from pathlib import Path
import sys

_MCP_ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(_MCP_ROOT))

from scripts.ollama_health_check import check_ollama_health
from scripts.serena_health_check import check_sse_handshake, _read_env
from scripts.colab_remote_activator import trigger_colab_run_all


def auto_heal_colab_runtime():
    print("🔍 [1/3] Memeriksa status Dual GPU Runtime di Colab...")
    o_status = check_ollama_health(timeout=4)
    serena_url = _read_env("SERENA_SSE_URL", "https://serena.supd2.net/sse")
    serena_token = _read_env("SERENA_API_TOKEN", "")
    s_status = check_sse_handshake(serena_url, serena_token)

    if o_status.alive and s_status.alive:
        print("✅ Dual GPU Runtime sudah ONLINE dan sehat:")
        print(f"   • Ollama: {o_status.latency_ms} ms")
        print(f"   • Serena: {s_status.latency_ms} ms")
        return True

    print("⚠️ [2/3] Terdeteksi layanan offline. Memulai Auto-Wake via Playwright Headless...")
    result = trigger_colab_run_all(headless=True, wait_ready=True, timeout=120)

    if result.get("success"):
        print("🎉 [3/3] Colab Runtime BERHASIL dibangunkan kembali!")
        print(f"   Waktu aktivasi: {result.get('elapsed_seconds')} detik.")
        return True
    else:
        print(f"❌ Gagal membangunkan Colab: {result.get('error')}")
        print("💡 Mengalihkan Orchestrator ke Mode Fallback Lokal / Cloud AI...")
        return False


if __name__ == "__main__":
    auto_heal_colab_runtime()
