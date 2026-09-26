#!/usr/bin/env python3
"""
Runtime Mode Switcher for MCP Unified & Serena (TASK-121).
Allows seamless switching between local WSL2 Ollama and remote Google Colab GPU Runtime.
"""

import argparse
import os
from pathlib import Path
import re
import sys
import time
import urllib.request
import urllib.error
import json

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

ENV_AI_FILE = PROJECT_ROOT / "config" / "env" / ".env.ai"
DEFAULT_LOCAL_URL = "http://localhost:11434"

def get_current_ollama_url() -> str:
    """Read current OLLAMA_URL from .env.ai file."""
    if not ENV_AI_FILE.exists():
        return DEFAULT_LOCAL_URL
    
    with open(ENV_AI_FILE, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line.startswith("OLLAMA_URL="):
                return line.split("=", 1)[1].strip().strip('"').strip("'")
    return DEFAULT_LOCAL_URL

def test_endpoint(url: str, timeout: int = 5) -> dict:
    """Test if Transformers/vLLM/OpenAI or Ollama endpoint is reachable and list models."""
    url = url.rstrip("/")
    start_time = time.time()
    
    # 1. Try OpenAI-compatible / vLLM / HuggingFace endpoint (/v1/models)
    for path, is_v1 in [("/v1/models", True), ("/api/tags", False), ("/health", False)]:
        probe_url = f"{url}{path}"
        try:
            req = urllib.request.Request(
                probe_url,
                headers={"User-Agent": "MCP-Unified-Runtime-Switcher/1.0", "Accept": "application/json"}
            )
            with urllib.request.urlopen(req, timeout=timeout) as response:
                latency_ms = round((time.time() - start_time) * 1000, 2)
                if response.status == 200:
                    try:
                        data = json.loads(response.read().decode("utf-8"))
                        if is_v1 and "data" in data:
                            models = [m.get("id") for m in data.get("data", [])]
                            backend = "HuggingFace / vLLM (OpenAI-compatible)"
                        elif "models" in data:
                            models = [m.get("name") for m in data.get("models", [])]
                            backend = "Ollama / Model Server"
                        else:
                            models = []
                            backend = "HuggingFace Service"
                    except Exception:
                        models = []
                        backend = "HTTP Service"

                    return {
                        "healthy": True,
                        "latency_ms": latency_ms,
                        "models": models,
                        "backend": backend,
                        "error": None
                    }
        except Exception as e:
            continue

    latency_ms = round((time.time() - start_time) * 1000, 2)
    return {
        "healthy": False,
        "latency_ms": latency_ms,
        "models": [],
        "backend": "None",
        "error": "HTTP Error / Endpoint belum aktif di Colab"
    }

ENV_OPENHANDS_FILE = Path("/home/aseps/MCP/config/env/.env.openhands")

def update_env_file(new_url: str) -> bool:
    """Update OLLAMA_URL / LLM backend in .env.ai and OpenHands LLM backend in .env.openhands."""
    if not ENV_AI_FILE.exists():
        print(f"❌ Error: File not found: {ENV_AI_FILE}")
        return False
    
    # 1. Update .env.ai
    content = ENV_AI_FILE.read_text(encoding="utf-8")
    if re.search(r"^OLLAMA_URL=.*$", content, flags=re.MULTILINE):
        new_content = re.sub(
            r"^OLLAMA_URL=.*$",
            f"OLLAMA_URL={new_url}",
            content,
            flags=re.MULTILINE
        )
    else:
        new_content = content + f"\nOLLAMA_URL={new_url}\n"
    ENV_AI_FILE.write_text(new_content, encoding="utf-8")

    # 2. Update .env.openhands if it exists
    if ENV_OPENHANDS_FILE.exists():
        oh_content = ENV_OPENHANDS_FILE.read_text(encoding="utf-8")
        api_base = f"{new_url.rstrip('/')}/v1"
        
        # Replace LLM API Base
        oh_content = re.sub(r"^OH_LLM_API_BASE=.*$", f"OH_LLM_API_BASE={api_base}", oh_content, flags=re.MULTILINE)
        oh_content = re.sub(r"^LLM_API_BASE=.*$", f"LLM_API_BASE={api_base}", oh_content, flags=re.MULTILINE)
        
        ENV_OPENHANDS_FILE.write_text(oh_content, encoding="utf-8")
        print("   🔗 Konfigurasi OpenHands (.env.openhands) otomatis disinkronkan ke endpoint GPU!")

    return True

def print_status():
    """Print current runtime configuration and health for HuggingFace/Transformers/LLM and Serena."""
    current_url = get_current_ollama_url()
    mode = "Local WSL2" if ("localhost" in current_url or "127.0.0.1" in current_url) else "Remote Google Colab (Fixed Domain)"
    
    print("\n" + "=" * 65)
    print("📊 STATUS DUAL GPU RUNTIME (TRANSFORMERS / HF & SERENA)")
    print("=" * 65)
    print(f"🔹 Mode Aktif         : {mode}")
    print(f"🔹 LLM/Model Endpoint : {current_url}")
    
    # 1. Check HuggingFace / Transformers / Model Endpoint
    health = test_endpoint(current_url)
    if health["healthy"]:
        print(f"✅ Model Server Status: ONLINE ({health.get('backend', 'Active')}, Latency: {health['latency_ms']} ms)")
        if health["models"]:
            print(f"📦 Model Terpasang ({len(health['models'])}):")
            for m in health["models"]:
                print(f"   • {m}")
    else:
        print(f"ℹ️  Model Server Status: OFFLINE / Menunggu Service di Colab")
        print(f"⚠️  Detail Error       : {health['error']}")
        
    # 2. Check Serena
    print("-" * 65)
    try:
        from scripts.serena_health_check import check_sse_handshake, _read_env
        serena_url = _read_env("SERENA_SSE_URL", "https://serena.supd2.net/sse")
        serena_token = _read_env("SERENA_API_TOKEN", "")
        print(f"🔹 Serena Endpoint    : {serena_url}")
        s_status = check_sse_handshake(serena_url, serena_token)
        if s_status.alive:
            print(f"✅ Serena Status      : ONLINE (Latency: {s_status.latency_ms} ms, Auth: Valid)")
        else:
            print(f"❌ Serena Status      : OFFLINE ({s_status.error})")
    except Exception as e:
        print(f"⚠️ Serena Check       : Tidak dapat dicek ({e})")

    print("=" * 65 + "\n")

def main():
    parser = argparse.ArgumentParser(description="Switch MCP Ollama Runtime between Local and Colab Remote")
    parser.add_argument("--mode", choices=["local", "colab"], help="Runtime mode to activate")
    parser.add_argument("--url", help="Cloudflare Tunnel HTTPS URL for Colab (required if --mode colab)")
    parser.add_argument("--status", action="store_true", help="Display current runtime status")
    parser.add_argument("--test", help="Test a specific URL endpoint without saving")
    parser.add_argument("--force", action="store_true", help="Bypass interactive confirmation")
    
    args = parser.parse_args()
    
    if args.test:
        print(f"🔍 Testing endpoint: {args.test}")
        res = test_endpoint(args.test)
        print(json.dumps(res, indent=2))
        return
        
    if args.status or (not args.mode and not args.url):
        print_status()
        return
        
    if args.mode == "local":
        print("🔄 Mengalihkan runtime ke: Local WSL2 (http://localhost:11434)...")
        if update_env_file(DEFAULT_LOCAL_URL):
            print("✅ Konfigurasi .env.ai berhasil diperbarui.")
            print_status()
            
    elif args.mode == "colab":
        if not args.url:
            print("❌ Error: Parameter --url wajib disertakan saat menggunakan mode 'colab'.")
            print("Contoh: python3 scripts/switch_runtime_mode.py --mode colab --url https://your-id.trycloudflare.com")
            sys.exit(1)
            
        colab_url = args.url.strip().rstrip("/")
        if not colab_url.startswith("http://") and not colab_url.startswith("https://"):
            colab_url = "https://" + colab_url
            
        print(f"🔍 Memverifikasi konektivitas ke: {colab_url} ...")
        health = test_endpoint(colab_url)
        
        if not health["healthy"]:
            print(f"⚠️ Peringatan: Endpoint tidak merespons ({health['error']}).")
            if not args.force and sys.stdin.isatty():
                confirm = input("Apakah Anda tetap ingin menyimpan URL ini? [y/N]: ").strip().lower()
                if confirm != "y":
                    print("❌ Dibatalkan.")
                    sys.exit(1)
            else:
                print("⚡ Menerapkan konfigurasi URL secara langsung...")
        else:
            print(f"✅ Koneksi terverifikasi! Latensi: {health['latency_ms']} ms | Models: {', '.join(health['models'])}")
            
        if update_env_file(colab_url):
            print(f"✅ Runtime berhasil dialihkan ke Colab: {colab_url}")
            print_status()

if __name__ == "__main__":
    main()
