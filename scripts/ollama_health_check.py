#!/usr/bin/env python3
"""
ollama_health_check.py — Centralized Health Check Module untuk Ollama GPU Server (Colab/Remote).

Dipakai oleh:
  - switch_runtime_mode.py        → validasi sebelum switch ke Colab mode
  - sync_antigravity_brain_to_db  → pre-flight check sebelum batch embedding
  - MCP tools                     → runtime observability
  - Background health monitoring  → status & failover reporting

Fitur:
  1. HTTP endpoint liveness & latency measurement (/api/tags)
  2. Model availability probe (nomic-embed-text, qwen2.5-coder, dll)
  3. Mini embedding probe test (/api/embed)
  4. Structured OllamaHealthStatus dataclass
  5. CLI mode untuk automasi bash dan integrasi JSON
"""

import argparse
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import sys
import time
from typing import List, Optional
import urllib.error
import urllib.request

PROJECT_ROOT = Path(__file__).resolve().parent.parent
ENV_AI_FILE = PROJECT_ROOT / "config" / "env" / ".env.ai"
ENV_FILE = PROJECT_ROOT / ".env"

DEFAULT_OLLAMA_URL = "https://ollama.supd2.net"
DEFAULT_TIMEOUT = 10
HTTP_TIMEOUT = 8


def _read_env(key: str, fallback: str = "") -> str:
    """Baca env var dari environment atau file .env / .env.ai."""
    val = os.environ.get(key, "")
    if val:
        return val
    for env_file in [ENV_AI_FILE, ENV_FILE]:
        if env_file.exists():
            for line in env_file.read_text(encoding="utf-8").splitlines():
                line = line.strip()
                if line.startswith(f"{key}=") and not line.startswith("#"):
                    return line.split("=", 1)[1].strip().strip('"').strip("'")
    return fallback


@dataclass
class OllamaHealthStatus:
    """Status kesehatan Ollama server."""
    alive: bool
    url: str
    status_code: int = 0
    latency_ms: float = 0.0
    models: List[str] = field(default_factory=list)
    has_embedding_model: bool = False
    embedding_working: bool = False
    error: str = ""
    checked_at: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )

    def to_dict(self) -> dict:
        return asdict(self)


def check_ollama_health(
    url: Optional[str] = None,
    test_embed: bool = True,
    timeout: int = HTTP_TIMEOUT
) -> OllamaHealthStatus:
    """
    Periksa status kesehatan Ollama endpoint secara menyeluruh.
    """
    target_url = (url or _read_env("OLLAMA_URL", DEFAULT_OLLAMA_URL)).rstrip("/")
    tags_url = f"{target_url}/api/tags"

    start_time = time.time()
    try:
        req = urllib.request.Request(
            tags_url,
            headers={
                "User-Agent": "OllamaHealthCheck/1.0",
                "Accept": "application/json, */*"
            }
        )
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            latency_ms = round((time.time() - start_time) * 1000, 1)
            status_code = resp.status

            if status_code == 200:
                data = json.loads(resp.read().decode("utf-8"))
                models = [m.get("name", "") for m in data.get("models", [])]
                has_embed = any("nomic-embed" in m or "embed" in m for m in models)
                
                embed_ok = False
                if test_embed and has_embed:
                    # Quick embedding probe
                    embed_model = next((m for m in models if "nomic-embed" in m), models[0])
                    embed_ok = _probe_embedding(target_url, embed_model, timeout=timeout)

                return OllamaHealthStatus(
                    alive=True,
                    url=target_url,
                    status_code=status_code,
                    latency_ms=latency_ms,
                    models=models,
                    has_embedding_model=has_embed,
                    embedding_working=embed_ok,
                    error=""
                )
            else:
                return OllamaHealthStatus(
                    alive=False,
                    url=target_url,
                    status_code=status_code,
                    latency_ms=latency_ms,
                    error=f"HTTP {status_code}"
                )

    except urllib.error.HTTPError as e:
        latency_ms = round((time.time() - start_time) * 1000, 1)
        return OllamaHealthStatus(
            alive=False,
            url=target_url,
            status_code=e.code,
            latency_ms=latency_ms,
            error=f"HTTP {e.code}: {e.reason}"
        )
    except Exception as e:
        latency_ms = round((time.time() - start_time) * 1000, 1)
        return OllamaHealthStatus(
            alive=False,
            url=target_url,
            status_code=0,
            latency_ms=latency_ms,
            error=str(e)
        )


def _probe_embedding(base_url: str, model_name: str, timeout: int = 5) -> bool:
    """Uji embedding probe singkat ke endpoint /api/embed."""
    embed_url = f"{base_url}/api/embed"
    payload = json.dumps({"model": model_name, "input": "health probe test"}).encode("utf-8")
    try:
        req = urllib.request.Request(
            embed_url,
            data=payload,
            headers={"Content-Type": "application/json", "User-Agent": "OllamaHealthCheck/1.0"}
        )
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            if resp.status == 200:
                data = json.loads(resp.read().decode("utf-8"))
                return bool(data.get("embeddings"))
    except Exception:
        # Coba legacy /api/embeddings endpoint
        try:
            legacy_url = f"{base_url}/api/embeddings"
            payload_legacy = json.dumps({"model": model_name, "prompt": "health probe"}).encode("utf-8")
            req = urllib.request.Request(
                legacy_url,
                data=payload_legacy,
                headers={"Content-Type": "application/json", "User-Agent": "OllamaHealthCheck/1.0"}
            )
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                if resp.status == 200:
                    data = json.loads(resp.read().decode("utf-8"))
                    return bool(data.get("embedding"))
        except Exception:
            pass
    return False


def wait_until_ready(
    url: Optional[str] = None,
    timeout: int = 60,
    poll_interval: int = 2,
    verbose: bool = True
) -> OllamaHealthStatus:
    """Polling loop hingga Ollama siap atau timeout."""
    target_url = (url or _read_env("OLLAMA_URL", DEFAULT_OLLAMA_URL)).rstrip("/")
    start = time.time()
    attempt = 0

    while time.time() - start < timeout:
        attempt += 1
        status = check_ollama_health(target_url, test_embed=False, timeout=3)
        if status.alive:
            if verbose:
                print(f"[OllamaHealth] ✅ Ready on attempt {attempt} ({status.latency_ms}ms, {len(status.models)} models)")
            return status
        if verbose and attempt % 5 == 0:
            print(f"[OllamaHealth] ⏳ Waiting... ({attempt} attempts, error: {status.error})")
        time.sleep(poll_interval)

    return OllamaHealthStatus(
        alive=False,
        url=target_url,
        error=f"Timeout after {timeout}s"
    )


def main():
    parser = argparse.ArgumentParser(description="Health check untuk Ollama GPU Server endpoint.")
    parser.add_argument("--url", default=None, help=f"URL Ollama (default: $OLLAMA_URL atau {DEFAULT_OLLAMA_URL})")
    parser.add_argument("--timeout", type=int, default=HTTP_TIMEOUT, help="HTTP timeout detik (default: 8)")
    parser.add_argument("--wait", action="store_true", help="Polling loop hingga ready")
    parser.add_argument("--max-wait", type=int, default=60, help="Max wait timeout detik (default: 60)")
    parser.add_argument("--no-embed-test", action="store_true", help="Lewati test probe embedding")
    parser.add_argument("--quiet", action="store_true", help="Hanya exit code (0=healthy, 1=unhealthy)")
    parser.add_argument("--json", action="store_true", help="Output format JSON")

    args = parser.parse_args()

    if args.wait:
        status = wait_until_ready(args.url, timeout=args.max_wait, verbose=not args.quiet)
    else:
        status = check_ollama_health(args.url, test_embed=not args.no_embed_test, timeout=args.timeout)

    if args.quiet:
        sys.exit(0 if status.alive else 1)

    if args.json:
        print(json.dumps(status.to_dict(), indent=2, ensure_ascii=False))
    else:
        print("=" * 55)
        print("🦙 Ollama Health Check Report")
        print("=" * 55)
        print(f"Status   : {'✅ HEALTHY' if status.alive else '❌ UNHEALTHY'}")
        print(f"URL      : {status.url}")
        print(f"Latency  : {status.latency_ms} ms")
        print(f"Models   : {', '.join(status.models) if status.models else '(None)'}")
        print(f"Embeddings Working: {'✅ YES' if status.embedding_working else '⚠️ NO'}")
        if status.error:
            print(f"Error    : {status.error}")
        print("=" * 55)

    sys.exit(0 if status.alive else 1)


if __name__ == "__main__":
    main()
