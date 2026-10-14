#!/usr/bin/env python3
"""
test_all_available_keys.py — Health check API key dari config/env/ (tanpa hardcode).

Memuat kredensial dari config/env/ (hierarkis) via scripts.load_env, lalu menguji
tiap penyedia. TIDAK ada nilai rahasia di dalam berkas ini.

Usage:
    python3 scripts/test_all_available_keys.py
"""

import asyncio
import os
import sys
import time

import httpx
from openai import AsyncOpenAI

# Pastikan repo root ada di sys.path agar `from scripts.load_env import load_env` berhasil
REPO_ROOT = "/home/aseps/MCP"
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

from scripts.load_env import load_env  # noqa: E402

load_env(verbose=False)

BENCHMARK_PROMPT = "Jelaskan secara singkat (maks 2 kalimat): Apa asas penyelenggaraan pemerintahan daerah menurut UU No. 23 Tahun 2014?"

results = []


def _missing(name: str, source: str, env_var: str) -> None:
    results.append({
        "name": name,
        "source": source,
        "model": "-",
        "status": "⏭️ SKIP",
        "latency": "-",
        "sample": f"{env_var} tidak diset di config/env",
    })


async def test_deepseek():
    api_key = os.environ.get("DEEPSEEK_API_KEY")
    if not api_key:
        return _missing("DeepSeek Chat (V3)", "config/env", "DEEPSEEK_API_KEY")
    try:
        client = AsyncOpenAI(api_key=api_key, base_url="https://api.deepseek.com/v1")
        t0 = time.perf_counter()
        resp = await client.chat.completions.create(
            model="deepseek-chat",
            messages=[{"role": "user", "content": BENCHMARK_PROMPT}],
            max_tokens=100,
        )
        latency = round(time.perf_counter() - t0, 3)
        results.append({
            "name": "DeepSeek Chat (V3)",
            "source": "config/env",
            "model": "deepseek-chat",
            "status": "✅ ACTIVE (PASS)",
            "latency": f"{latency}s",
            "sample": resp.choices[0].message.content.strip().replace("\n", " ")[:120] + "...",
        })
    except Exception as e:
        results.append({
            "name": "DeepSeek Chat (V3)",
            "source": "config/env",
            "model": "deepseek-chat",
            "status": "❌ FAIL",
            "latency": "-",
            "sample": str(e)[:100],
        })


async def test_openai_agentic():
    api_key = os.environ.get("OPENAI_API_KEY_AGENTIC_SCHEDULER") or os.environ.get("OPENAI_API_KEY")
    if not api_key:
        return _missing("OpenAI (Agentic Key)", "config/env", "OPENAI_API_KEY")
    try:
        client = AsyncOpenAI(api_key=api_key)
        t0 = time.perf_counter()
        resp = await client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[{"role": "user", "content": BENCHMARK_PROMPT}],
            max_tokens=100,
        )
        latency = round(time.perf_counter() - t0, 3)
        results.append({
            "name": "OpenAI (Agentic Key)",
            "source": "config/env",
            "model": "gpt-4o-mini",
            "status": "✅ ACTIVE (PASS)",
            "latency": f"{latency}s",
            "sample": resp.choices[0].message.content.strip().replace("\n", " ")[:120] + "...",
        })
    except Exception as e:
        results.append({
            "name": "OpenAI (Agentic Key)",
            "source": "config/env",
            "model": "gpt-4o-mini",
            "status": "❌ FAIL",
            "latency": "-",
            "sample": str(e)[:100],
        })


async def test_groq_whatsapp_key():
    api_key = os.environ.get("GROQ_API_KEY")
    if not api_key:
        return _missing("Groq (WhatsApp Key)", "config/env", "GROQ_API_KEY")
    try:
        from groq import AsyncGroq

        client = AsyncGroq(api_key=api_key)
        for m in ["llama-3.1-8b-instant", "gemma2-9b-it", "mixtral-8x7b-32768"]:
            try:
                t0 = time.perf_counter()
                resp = await client.chat.completions.create(
                    model=m,
                    messages=[{"role": "user", "content": BENCHMARK_PROMPT}],
                    max_tokens=100,
                )
                latency = round(time.perf_counter() - t0, 3)
                results.append({
                    "name": "Groq (WhatsApp Key)",
                    "source": "config/env",
                    "model": m,
                    "status": "✅ ACTIVE (PASS)",
                    "latency": f"{latency}s",
                    "sample": resp.choices[0].message.content.strip().replace("\n", " ")[:120] + "...",
                })
                return
            except Exception:
                continue
        results.append({
            "name": "Groq (WhatsApp Key)",
            "source": "config/env",
            "model": "multiple",
            "status": "❌ PERM/LIMIT",
            "latency": "-",
            "sample": "Models need enablement on Groq console",
        })
    except Exception as e:
        results.append({
            "name": "Groq (WhatsApp Key)",
            "source": "config/env",
            "model": "groq",
            "status": "❌ FAIL",
            "latency": "-",
            "sample": str(e)[:100],
        })


async def test_kimi_keys():
    keys = [
        ("KIMI_API_KEY1", os.environ.get("KIMI_API_KEY1", "")),
        ("KIMI_API_KEY2", os.environ.get("KIMI_API_KEY2", "")),
    ]
    if not any(kval for _, kval in keys):
        return _missing("Kimi Moonshot", "config/env", "KIMI_API_KEY1/2")
    for kname, kval in keys:
        if not kval:
            continue
        try:
            client = AsyncOpenAI(api_key=kval, base_url="https://api.moonshot.cn/v1")
            t0 = time.perf_counter()
            resp = await client.chat.completions.create(
                model="moonshot-v1-8k",
                messages=[{"role": "user", "content": BENCHMARK_PROMPT}],
                max_tokens=100,
            )
            latency = round(time.perf_counter() - t0, 3)
            results.append({
                "name": f"Kimi Moonshot ({kname})",
                "source": "config/env",
                "model": "moonshot-v1-8k",
                "status": "✅ ACTIVE (PASS)",
                "latency": f"{latency}s",
                "sample": resp.choices[0].message.content.strip().replace("\n", " ")[:120] + "...",
            })
            return
        except Exception:
            continue
    results.append({
        "name": "Kimi Moonshot",
        "source": "config/env",
        "model": "moonshot-v1-8k",
        "status": "❌ INVALID KEY",
        "latency": "-",
        "sample": "Kimi keys expired or invalid",
    })


async def main():
    print("=" * 89)
    print("🔍 AUDIT & VERIFIKASI API KEY (sumber: config/env/, tanpa hardcode)")
    print("=" * 89)

    await asyncio.gather(
        test_deepseek(),
        test_openai_agentic(),
        test_groq_whatsapp_key(),
        test_kimi_keys(),
    )

    print(f"\n{'PROVIDER / KEY NAME':<24} | {'SOURCE FILE':<22} | {'MODEL':<16} | {'STATUS':<15} | {'LATENCY':<8} | {'SAMPLE OUTPUT'}")
    print("-" * 125)
    for r in results:
        print(f"{r['name']:<24} | {r['source']:<22} | {r['model']:<16} | {r['status']:<15} | {r['latency']:<8} | {r['sample']}")
    print("=" * 89)


if __name__ == "__main__":
    asyncio.run(main())
