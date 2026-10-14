#!/usr/bin/env python3
"""
check_all_available_keys.py — Health check API key dari config/env/ (tanpa hardcode).

Memuat kredensial dari config/env/ (hierarkis) via scripts.load_env, lalu menguji
tiap penyedia. TIDAK ada nilai rahasia di dalam berkas ini.

Untuk NVIDIA NIM, selain uji koneksi, skrip juga menampilkan katalog model lengkap
beserta metadata: context window (tabel kurasi lokal), penanda vision (heuristik
nama), dan status FREE = terjangkau menggunakan key ini (probing langsung).

Usage:
    python3 scripts/check_all_available_keys.py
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


# ============================================
# Metadata katalog NVIDIA NIM (kurasi lokal)
# ============================================
# Context window (token) per keluarga model — first-match menang.
# Acuan: model card NVIDIA NIM / Hugging Face. Nilai di luar tabel = "?".
NVIDIA_CONTEXT_TABLE = [
    ("qwen2.5-vl", 131072),
    ("qwen2-vl", 32768),
    ("llama-3.2", 131072),
    ("llama-3.3", 131072),
    ("llama-3.1", 131072),
    ("llama-3", 8192),
    ("llama-2", 4096),
    ("llama2", 4096),
    ("codellama", 16384),
    ("nemotron", 131072),
    ("mixtral", 32768),
    ("mistral-nemo", 131072),
    ("mistral-large", 131072),
    ("mistral-7b", 32768),
    ("mistral", 32768),
    ("gemma-3", 131072),
    ("gemma-2", 8192),
    ("gemma", 8192),
    ("phi-3.5", 131072),
    ("phi-3", 131072),
    ("phi-4", 16384),
    ("deepseek-coder", 16384),
    ("deepseek", 65536),
    ("yi-large", 32768),
    ("yi-", 4096),
    ("jamba", 262144),
    ("command-r", 131072),
    ("granite", 131072),
    ("starcoder", 16384),
    ("recurrentgemma", 8192),
    ("dbrx", 32768),
    ("solar", 32768),
    ("smaug", 32768),
    ("stablelm", 4096),
    ("mamba", 4096),
    ("arctic", 4096),
    ("sea-lion", 4096),
    ("fuyu", 4096),
    ("deplot", 2048),
    ("kosmos-2", 4096),
]

# Penanda model multimodal/vision (heuristik dari id model).
NVIDIA_VISION_MARKERS = (
    "vision", "-vl", "vl-", "/vl", "llava", "fuyu", "vila", "neva",
    "nvila", "kosmos-2", "paligemma", "pixtral", "internvl", "deplot",
    "multimodal", "video", "vlm",
)

# Model yang bukan chat teks (tidak cocok untuk benchmark generatif).
NVIDIA_NON_CHAT = (
    "embed", "rerank", "asr", "tts", "whisper", "clip", "bge", "deplot",
    "guard", "reward", "riva", "parakeet", "sentence",
)

NVIDIA_BASE_URL = "https://integrate.api.nvidia.com/v1"


def _nvidia_context(model_id: str):
    m = model_id.lower()
    for token, ctx in NVIDIA_CONTEXT_TABLE:
        if token in m:
            return ctx
    return None


def _nvidia_is_vision(model_id: str) -> bool:
    m = model_id.lower()
    return any(marker in m for marker in NVIDIA_VISION_MARKERS)


def _nvidia_is_chat(model_id: str) -> bool:
    m = model_id.lower()
    return not _nvidia_is_vision(m) and not any(x in m for x in NVIDIA_NON_CHAT)


async def test_nvidia_puu():
    api_key = os.environ.get("NVIDIA_API_KEY_PUU")
    if not api_key:
        return _missing("NVIDIA NIM (PUU Key)", "config/env", "NVIDIA_API_KEY_PUU")

    name = "NVIDIA NIM (PUU Key)"
    auth = {"Authorization": f"Bearer {api_key}"}

    async with httpx.AsyncClient(
        base_url=NVIDIA_BASE_URL, headers=auth, timeout=8.0
    ) as hc:
        # 1) Ambil katalog model
        try:
            r = await hc.get("/models")
            r.raise_for_status()
            catalog = sorted(m["id"] for m in r.json().get("data", []))
        except Exception as e:
            results.append({
                "name": name, "source": "config/env", "model": "-",
                "status": "❌ FAIL", "latency": "-",
                "sample": f"katalog gagal: {type(e).__name__}: {str(e)[:70]}",
            })
            return

        # 2) Probe keterjangkauan: FREE = bisa dipanggil dgn key ini
        sem = asyncio.Semaphore(16)

        async def probe(mid):
            async with sem:
                try:
                    rr = await hc.post("/chat/completions", json={
                        "model": mid,
                        "messages": [{"role": "user", "content": "hi"}],
                        "max_tokens": 1,
                    })
                    return mid, rr.status_code
                except Exception:
                    return mid, None

        probed = dict(await asyncio.gather(*(probe(m) for m in catalog)))

    def reachable(mid) -> bool:
        st = probed.get(mid)
        # 401/403 tidak berwenang, 404/410 = belum di-provision / EOL
        return st is not None and st not in (401, 403, 404, 410)

    # 3) Bagikan katalog beranotasi (context / vision / free)
    rows = []
    for mid in catalog:
        st = probed.get(mid)
        if st is None:
            free = "✖ timeout"
        elif reachable(mid):
            free = "✅"
        else:
            free = f"✖ {st}"
        ctx = _nvidia_context(mid)
        rows.append((
            mid,
            mid.split("/", 1)[0] if "/" in mid else "-",
            f"{ctx:,}" if ctx else "?",
            "👁" if _nvidia_is_vision(mid) else "·",
            free,
        ))

    free_n = sum(1 for row in rows if row[4] == "✅")
    vis_n = sum(1 for row in rows if row[3] == "👁")
    print("\n" + "─" * 141)
    print(f"📚 KATALOG NVIDIA NIM — {len(catalog)} model "
          f"(FREE = terjangkau dgn key ini · CTX = context window (token))")
    print("─" * 141)
    print(f"{'MODEL ID':<48} | {'PUBLISHER':<14} | {'CTX':>9} | VIS | FREE")
    print("-" * 141)
    for mid, pub, ctx, vis, free in rows:
        print(f"{mid:<48} | {pub:<14} | {ctx:>9} | {vis:>3} | {free}")
    print("-" * 141)
    print(f"Ringkasan: {free_n}/{len(rows)} FREE (ter-provision) · "
          f"{vis_n} vision · {len({row[1] for row in rows})} publisher")
    print("─" * 141)

    # 4) Benchmark chat: utamakan model chat teks yang terjangkau
    live_chat = [m for m in catalog if reachable(m) and _nvidia_is_chat(m)]
    candidates = (live_chat or [m for m in catalog if reachable(m)] or catalog)[:6]

    client = AsyncOpenAI(api_key=api_key, base_url=NVIDIA_BASE_URL, timeout=20.0, max_retries=0)
    last_err = None
    for model in candidates:
        try:
            t0 = time.perf_counter()
            resp = await client.chat.completions.create(
                model=model,
                messages=[{"role": "user", "content": BENCHMARK_PROMPT}],
                max_tokens=100,
            )
            latency = round(time.perf_counter() - t0, 3)
            results.append({
                "name": name,
                "source": "config/env",
                "model": model,
                "status": "✅ ACTIVE (PASS)",
                "latency": f"{latency}s",
                "sample": resp.choices[0].message.content.strip().replace("\n", " ")[:120] + "...",
            })
            return
        except Exception as e:
            last_err = e
            continue
    results.append({
        "name": name,
        "source": "config/env",
        "model": "multiple",
        "status": "❌ FAIL",
        "latency": "-",
        "sample": f"{free_n}/{len(rows)} free · chat err: "
                  f"{type(last_err).__name__ + ': ' + str(last_err)[:60] if last_err else 'tidak ada model chat'}",
    })


async def main():
    print("=" * 151)
    print("🔍 AUDIT & VERIFIKASI API KEY (sumber: config/env/, tanpa hardcode)")
    print("=" * 151)

    await asyncio.gather(
        test_deepseek(),
        test_openai_agentic(),
        test_groq_whatsapp_key(),
        test_kimi_keys(),
        test_nvidia_puu(),
    )

    print(f"\n{'PROVIDER / KEY NAME':<24} | {'SOURCE FILE':<22} | {'MODEL':<42} | {'STATUS':<15} | {'LATENCY':<8} | {'SAMPLE OUTPUT'}")
    print("-" * 151)
    for r in results:
        print(f"{r['name']:<24} | {r['source']:<22} | {r['model']:<42} | {r['status']:<15} | {r['latency']:<8} | {r['sample']}")
    print("=" * 151)


if __name__ == "__main__":
    asyncio.run(main())
