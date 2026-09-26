#!/usr/bin/env python3
"""
Colab Runtime Heartbeat & Liveness Monitor (TASK-121).
Continuously monitors connection health to remote Google Colab runtime.
"""

import argparse
import json
import logging
import os
import sys
import time
import urllib.request
from pathlib import Path

LOG_FILE = Path("/home/aseps/MCP/logs/colab_heartbeat.log")
ENV_AI_FILE = Path("/home/aseps/MCP/config/env/.env.ai")
LOG_FILE.parent.mkdir(parents=True, exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.FileHandler(LOG_FILE, encoding="utf-8"),
        logging.StreamHandler(sys.stdout)
    ]
)

def get_current_url() -> str:
    """Read current OLLAMA_URL from .env.ai."""
    if not ENV_AI_FILE.exists():
        return "http://localhost:11434"
    with open(ENV_AI_FILE, "r", encoding="utf-8") as f:
        for line in f:
            if line.strip().startswith("OLLAMA_URL="):
                return line.strip().split("=", 1)[1].strip().strip('"').strip("'")
    return "http://localhost:11434"

def ping_runtime(url: str, timeout: int = 5) -> dict:
    """Ping runtime tags endpoint."""
    url = url.rstrip("/")
    start = time.time()
    try:
        req = urllib.request.Request(
            f"{url}/api/tags",
            headers={"User-Agent": "MCP-Colab-Heartbeat/1.0"}
        )
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            latency_ms = round((time.time() - start) * 1000, 2)
            if resp.status == 200:
                data = json.loads(resp.read().decode("utf-8"))
                models = [m.get("name") for m in data.get("models", [])]
                return {"alive": True, "latency_ms": latency_ms, "models": models, "error": None}
    except Exception as e:
        latency_ms = round((time.time() - start) * 1000, 2)
        return {"alive": False, "latency_ms": latency_ms, "models": [], "error": str(e)}
    return {"alive": False, "latency_ms": 0, "models": [], "error": "Unknown"}

def run_heartbeat_loop(interval_sec: int = 60):
    """Run continuous heartbeat monitoring loop."""
    logging.info(f"🚀 Starting Colab Heartbeat Monitor (Interval: {interval_sec}s)...")
    
    consecutive_failures = 0
    while True:
        url = get_current_url()
        is_colab = "trycloudflare.com" in url or "ngrok" in url
        
        result = ping_runtime(url)
        if result["alive"]:
            consecutive_failures = 0
            logging.info(
                f"💚 [{url}] UP | Latency: {result['latency_ms']}ms | Models: {len(result['models'])}"
            )
        else:
            consecutive_failures += 1
            logging.warning(
                f"💔 [{url}] DOWN (Failure #{consecutive_failures}) | Error: {result['error']}"
            )
            if is_colab and consecutive_failures >= 3:
                logging.error(
                    "🚨 PERINGATAN: Remote Colab Runtime tidak merespons selama 3x berturut-turut. Sesi Colab mungkin telah terputus (Idle Timeout)."
                )
                
        time.sleep(interval_sec)

def main():
    parser = argparse.ArgumentParser(description="Colab Runtime Heartbeat & Liveness Checker")
    parser.add_argument("--check-once", action="store_true", help="Perform a single liveness check and exit")
    parser.add_argument("--interval", type=int, default=60, help="Heartbeat interval in seconds (default: 60)")
    args = parser.parse_args()
    
    if args.check_once:
        url = get_current_url()
        res = ping_runtime(url)
        print(json.dumps(res, indent=2))
        sys.exit(0 if res["alive"] else 1)
        
    run_heartbeat_loop(interval_sec=args.interval)

if __name__ == "__main__":
    main()
