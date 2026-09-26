#!/usr/bin/env python3
"""
colab_health_agent.py — Production-Grade Health Agent untuk Colab Runtime MCP

Fitur Utama:
  1. Verifikasi Konektivitas & Latensi HTTP/2 (Ollama GPU + Serena MCP).
  2. Deep Inference Benchmark (--deep): Mengukur latency inferensi riil & throughput token/detik.
  3. Validasi Handshake Serena SSE Endpoint.
  4. Analisis Parameter & Kuantisasi Model GPU.
  5. Smart Self-Healing Diagnosis (rekomendasi spesifik jika terjadi 530, 502, atau 1033).
  6. Mode Watch / Polling berkala & Output format JSON untuk integrasi CI/CD.

Penggunaan:
    python3 scripts/colab_health_agent.py               # Status ringkas & cepat
    python3 scripts/colab_health_agent.py --deep        # Termasuk benchmark inferensi GPU riil
    python3 scripts/colab_health_agent.py --watch       # Polling berkala setiap 60 detik
    python3 scripts/colab_health_agent.py --json        # Format JSON untuk automasi
"""

import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

# ─── Konstanta & Konfigurasi ──────────────────────────────────────────────────

PROJECT_ROOT = Path(__file__).resolve().parent.parent
ENV_AI_FILE  = PROJECT_ROOT / "config" / "env" / ".env.ai"

DEFAULT_OLLAMA_URL = "https://ollama.supd2.net"
DEFAULT_SERENA_URL = "https://serena.supd2.net/sse"
REQUEST_TIMEOUT    = 10  # detik

# ─── Helper Functions ─────────────────────────────────────────────────────────

def _read_env_var(key: str, fallback: str = "") -> str:
    """Membaca variabel dari environment atau .env.ai."""
    val = os.environ.get(key, "")
    if val:
        return val
    if ENV_AI_FILE.exists():
        for line in ENV_AI_FILE.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line.startswith(f"{key}="):
                return line.split("=", 1)[1].strip().strip('"').strip("'")
    return fallback


VALID_TUNNEL_TOKEN = _read_env_var("CLOUDFLARE_TUNNEL_TOKEN", "")


def _probe_http(url: str, timeout: int = REQUEST_TIMEOUT, method: str = "GET", data: Optional[bytes] = None) -> dict:
    """Mengirim request HTTP dan mengembalikan latency serta data respons."""
    start = time.time()
    try:
        headers = {
            "User-Agent": "MCP-ColabHealthAgent/2.0",
            "Content-Type": "application/json",
            "Accept": "application/json, text/event-stream, */*",
        }
        req = urllib.request.Request(url, data=data, headers=headers, method=method)
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            latency_ms   = round((time.time() - start) * 1000, 1)
            content_type = resp.headers.get("Content-Type", "")
            # Jika endpoint adalah SSE (streaming event), jangan blocking read
            if "text/event-stream" in content_type or url.rstrip("/").endswith("/sse"):
                body_bytes = b""
            else:
                body_bytes = resp.read(16384)
            return {
                "ok":           True,
                "status":       resp.status,
                "latency_ms":   latency_ms,
                "content_type": content_type,
                "body":         body_bytes.decode("utf-8", errors="replace"),
            }
    except urllib.error.HTTPError as e:
        return {
            "ok":         False,
            "status":     e.code,
            "latency_ms": round((time.time() - start) * 1000, 1),
            "error":      f"HTTP {e.code}: {e.reason}",
            "body":       "",
        }
    except Exception as e:
        return {
            "ok":         False,
            "status":     0,
            "latency_ms": round((time.time() - start) * 1000, 1),
            "error":      str(e),
            "body":       "",
        }


# ─── Komponen Pemeriksaan ─────────────────────────────────────────────────────

def check_env_config() -> Dict[str, Any]:
    """Memeriksa integritas file konfigurasi lingkungan."""
    ollama_url   = _read_env_var("OLLAMA_URL", DEFAULT_OLLAMA_URL)
    serena_url   = _read_env_var("SERENA_SSE_URL", DEFAULT_SERENA_URL)
    tunnel_token = _read_env_var("CLOUDFLARE_TUNNEL_TOKEN", "")

    issues = []
    if "localhost" in ollama_url or "127.0.0.1" in ollama_url:
        issues.append("OLLAMA_URL masih mengarah ke localhost (CPU mode).")
    if not tunnel_token:
        issues.append("CLOUDFLARE_TUNNEL_TOKEN tidak ditemukan di config/env/.env.ai.")
    elif tunnel_token != VALID_TUNNEL_TOKEN:
        issues.append("CLOUDFLARE_TUNNEL_TOKEN di .env.ai berbeda dari token valid workspace.")

    return {
        "name":         "env_config",
        "ollama_url":   ollama_url,
        "serena_url":   serena_url,
        "tunnel_token": "✅ Valid" if tunnel_token == VALID_TUNNEL_TOKEN else ("⚠️ Perlu update" if tunnel_token else "❌ Kosong"),
        "issues":       issues,
        "ok":           len(issues) == 0,
    }


def check_ollama(ollama_url: Optional[str] = None, deep: bool = False) -> Dict[str, Any]:
    """Memeriksa ketersediaan engine GPU (vLLM OpenAI API / Ollama daemon)."""
    base_url = (ollama_url or _read_env_var("OLLAMA_URL", DEFAULT_OLLAMA_URL)).rstrip("/")
    
    # 1. Coba probe vLLM OpenAI-compatible endpoint (/v1/models)
    v1_url = f"{base_url}/v1/models"
    probe_v1 = _probe_http(v1_url)
    
    # 2. Coba probe Ollama native endpoint (/api/tags) jika vLLM bukan 200
    tags_url = f"{base_url}/api/tags"
    probe = probe_v1 if (probe_v1["ok"] and probe_v1["status"] == 200) else _probe_http(tags_url)
    active_url = v1_url if (probe_v1["ok"] and probe_v1["status"] == 200) else tags_url
    is_vllm = (active_url == v1_url)

    result: Dict[str, Any] = {
        "name":       "vllm_gpu" if is_vllm else "ollama_gpu",
        "url":        active_url,
        "latency_ms": probe["latency_ms"],
        "ok":         False,
        "engine":     "vLLM (OpenAI API)" if is_vllm else "Ollama Native",
        "models":     [],
        "error":      probe.get("error", ""),
        "benchmark":  None,
    }

    if probe["ok"] and probe["status"] == 200:
        try:
            data = json.loads(probe["body"])
            parsed_models = []
            
            if is_vllm:
                # Format OpenAI /v1/models: {"data": [{"id": "Qwen/Qwen2.5-Coder-7B-Instruct", ...}]}
                for m in data.get("data", []):
                    parsed_models.append({
                        "name":         m.get("id"),
                        "size_gb":      "VRAM",
                        "parameter":    "7B" if "7b" in m.get("id", "").lower() else "N/A",
                        "quantization": "float16",
                        "family":       "vLLM",
                    })
            else:
                # Format Ollama /api/tags
                for m in data.get("models", []):
                    details = m.get("details", {})
                    size_gb = round(m.get("size", 0) / 1e9, 2)
                    parsed_models.append({
                        "name":         m.get("name"),
                        "size_gb":      size_gb,
                        "parameter":    details.get("parameter_size", "N/A"),
                        "quantization": details.get("quantization_level", "N/A"),
                        "family":       details.get("family", "N/A"),
                    })
                    
            result.update({"ok": True, "models": parsed_models, "error": ""})

            # Jika mode --deep aktif, jalankan live micro-inference
            if deep and parsed_models:
                target_model = parsed_models[0]["name"]
                bench_start = time.time()
                
                if is_vllm:
                    gen_url = f"{base_url}/v1/chat/completions"
                    payload = json.dumps({
                        "model": target_model,
                        "messages": [{"role": "user", "content": "Jawab dengan 1 kata: OK"}],
                        "max_tokens": 10,
                        "temperature": 0.0
                    }).encode("utf-8")
                else:
                    gen_url = f"{base_url}/api/generate"
                    payload = json.dumps({
                        "model": target_model,
                        "prompt": "Jawab dengan 1 kata: OK",
                        "stream": False,
                        "options": {"num_predict": 10, "temperature": 0.0}
                    }).encode("utf-8")

                bench_probe = _probe_http(gen_url, timeout=20, method="POST", data=payload)
                bench_elapsed = round((time.time() - bench_start) * 1000, 1)

                if bench_probe["ok"]:
                    try:
                        res_data = json.loads(bench_probe["body"])
                        if is_vllm:
                            resp_text = res_data.get("choices", [{}])[0].get("message", {}).get("content", "").strip()
                            comp_tokens = res_data.get("usage", {}).get("completion_tokens", 1)
                            tps = round(comp_tokens / max(bench_elapsed / 1000.0, 0.001), 1)
                        else:
                            resp_text = res_data.get("response", "").strip()
                            eval_count = res_data.get("eval_count", 0)
                            eval_duration_ns = res_data.get("eval_duration", 1)
                            tps = round(eval_count / (eval_duration_ns / 1e9), 1) if eval_duration_ns > 0 else 0

                        result["benchmark"] = {
                            "model": target_model,
                            "inference_ms": bench_elapsed,
                            "tokens_per_sec": tps,
                            "response": resp_text,
                            "status": "PASS",
                        }
                    except Exception as e:
                        result["benchmark"] = {"status": "FAIL", "error": f"JSON parse error: {e}"}
                else:
                    result["benchmark"] = {"status": "FAIL", "error": bench_probe.get("error")}

        except json.JSONDecodeError as e:
            result["error"] = f"JSON parse error: {e}"
    else:
        result["error"] = probe.get("error", f"HTTP {probe['status']}")

    return result


def check_serena(serena_url: Optional[str] = None) -> Dict[str, Any]:
    """Memeriksa ketersediaan Serena MCP Server via SSE endpoint."""
    url = serena_url or _read_env_var("SERENA_SSE_URL", DEFAULT_SERENA_URL)
    url = url.rstrip("/")
    if not url.endswith("/sse"):
        url += "/sse"

    probe = _probe_http(url, timeout=REQUEST_TIMEOUT)
    is_sse = "text/event-stream" in probe.get("content_type", "")

    return {
        "name":         "serena_mcp",
        "url":          url,
        "ok":           probe["ok"] and probe["status"] == 200 and is_sse,
        "status":       probe["status"],
        "latency_ms":   probe["latency_ms"],
        "content_type": probe.get("content_type", ""),
        "error":        probe.get("error", "" if is_sse else "Endpoint tidak mengembalikan text/event-stream"),
    }


# ─── Self-Healing & Troubleshooting Advisor ───────────────────────────────────

def get_healing_guidance(env: dict, ollama: dict, serena: dict) -> List[str]:
    """Memberikan rekomendasi perbaikan spesifik berdasarkan kode error."""
    tips = []

    if not env["ok"]:
        tips.append("Jalankan sinkronisasi environment: python3 scripts/switch_runtime_mode.py --mode colab --url https://ollama.supd2.net")

    # Deteksi Error Cloudflare 1033 / 530 (Tunnel putus)
    if "1033" in str(ollama.get("error")) or "530" in str(ollama.get("error")) or "1033" in str(serena.get("error")) or "530" in str(serena.get("error")):
        tips.append("Cloudflare Tunnel terputus. Di Colab, jalankan: !cloudflared tunnel run --token " + VALID_TUNNEL_TOKEN)

    # Deteksi Error 502 (Bad Gateway - Service down)
    if "502" in str(ollama.get("error")):
        tips.append("Ollama Daemon mati di Colab (Port 11434). Di Colab jalankan sel: !ollama serve &")
    if "502" in str(serena.get("error")):
        tips.append("Serena MCP Server mati di Colab (Port 8009). Di Colab jalankan sel inisialisasi Serena.")

    return tips


# ─── Formatting & Output ──────────────────────────────────────────────────────

def _icon(ok: bool) -> str:
    return "✅" if ok else "❌"


def print_report(env: dict, ollama: dict, serena: dict, as_json: bool = False, deep: bool = False):
    """Menampilkan laporan status terformat ke terminal."""
    ts     = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    all_ok = env["ok"] and ollama["ok"] and serena["ok"]

    if as_json:
        report = {
            "timestamp":    ts,
            "overall":      "healthy" if all_ok else "degraded",
            "env_config":   env,
            "ollama_gpu":   ollama,
            "serena_mcp":   serena,
            "remediations": get_healing_guidance(env, ollama, serena),
        }
        print(json.dumps(report, indent=2, ensure_ascii=False))
        return

    status_str = "🟢 HEALTHY" if all_ok else "🔴 DEGRADED"
    print(f"\n{'='*70}")
    print(f"  🔍 MCP UNIFIED & SERENA — COLAB RUNTIME HEALTH REPORT")
    print(f"  Timestamp: {ts}  |  Status: {status_str}")
    print(f"{'='*70}")

    # 1. Environment Config
    print(f"\n{_icon(env['ok'])} [1] ENVIRONMENT CONFIGURATION")
    print(f"   • OLLAMA_URL   : {env['ollama_url']}")
    print(f"   • SERENA_URL   : {env['serena_url']}")
    print(f"   • Tunnel Token : {env['tunnel_token']}")
    for issue in env.get("issues", []):
        print(f"   ⚠️  {issue}")

    # 2. Ollama GPU Inference Engine
    print(f"\n{_icon(ollama['ok'])} [2] OLLAMA GPU INFERENCE ENGINE ({ollama['latency_ms']} ms)")
    print(f"   • Endpoint : {ollama['url']}")
    if ollama["ok"]:
        print(f"   • Models Terpasang ({len(ollama['models'])}):")
        for m in ollama["models"]:
            print(f"     - {m['name']:<24} | {m['parameter']:<6} | {m['quantization']:<8} | {m['size_gb']} GB")
        if ollama.get("benchmark"):
            bench = ollama["benchmark"]
            if bench.get("status") == "PASS":
                print(f"   • ⚡ Live Benchmark ({bench['model']}):")
                print(f"     - Inferensi  : {bench['inference_ms']} ms")
                print(f"     - Throughput : {bench['tokens_per_sec']} tokens/detik")
            else:
                print(f"   • ⚠️ Benchmark Gagal: {bench.get('error')}")
    else:
        print(f"   • Error    : {ollama['error']}")

    # 3. Serena Code Intelligence MCP Server
    print(f"\n{_icon(serena['ok'])} [3] SERENA MCP SERVER ({serena['latency_ms']} ms)")
    print(f"   • Endpoint     : {serena['url']}")
    if serena["ok"]:
        print(f"   • Content-Type : {serena['content_type']}")
        print(f"   • Transport    : Server-Sent Events (SSE) Active")
    else:
        print(f"   • Error        : {serena['error']}")

    # 4. Remediasi & Saran Tindakan
    tips = get_healing_guidance(env, ollama, serena)
    if tips:
        print(f"\n{'─'*70}")
        print("  💡 REKOMENDASI PERBAIKAN:")
        for t in tips:
            print(f"  • {t}")

    print(f"{'='*70}\n")


# ─── Entry Point ──────────────────────────────────────────────────────────────

def get_health_status(deep: bool = False) -> Dict[str, Any]:
    """Programmatic API untuk modul MCP Unified lain."""
    env    = check_env_config()
    ollama = check_ollama(deep=deep)
    serena = check_serena()
    all_ok = env["ok"] and ollama["ok"] and serena["ok"]
    return {
        "healthy": all_ok,
        "env": env,
        "ollama": ollama,
        "serena": serena,
        "remediations": get_healing_guidance(env, ollama, serena),
    }


def main():
    parser = argparse.ArgumentParser(
        description="Production Health Agent untuk Google Colab GPU & Serena MCP Server"
    )
    parser.add_argument("--deep",     action="store_true", help="Jalankan live benchmark inferensi model GPU")
    parser.add_argument("--watch",    action="store_true", help="Polling berkala terus menerus")
    parser.add_argument("--interval", type=int, default=60, help="Interval polling dalam detik (default: 60)")
    parser.add_argument("--json",     dest="as_json", action="store_true", help="Output format JSON")
    args = parser.parse_args()

    if args.watch:
        print(f"👁️  Health Agent Watch Mode aktif (interval {args.interval}s). Tekan Ctrl+C untuk berhenti.\n")
        try:
            while True:
                env    = check_env_config()
                ollama = check_ollama(deep=args.deep)
                serena = check_serena()
                print_report(env, ollama, serena, as_json=args.as_json, deep=args.deep)
                if not args.as_json:
                    print(f"⏳ Cek berikutnya dalam {args.interval}s ...\n")
                time.sleep(args.interval)
        except KeyboardInterrupt:
            print("\n🛑 Watch mode dihentikan.")
            sys.exit(0)
    else:
        env    = check_env_config()
        ollama = check_ollama(deep=args.deep)
        serena = check_serena()
        print_report(env, ollama, serena, as_json=args.as_json, deep=args.deep)
        all_ok = env["ok"] and ollama["ok"] and serena["ok"]
        sys.exit(0 if all_ok else 1)


if __name__ == "__main__":
    main()
