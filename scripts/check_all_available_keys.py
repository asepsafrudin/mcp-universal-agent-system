#!/usr/bin/env python3
"""
check_all_available_keys.py — Health check API key dari config/env/ (tanpa hardcode).

Memuat kredensial dari config/env/ (hierarkis) via scripts.load_env, lalu menguji
tiap penyedia. TIDAK ada nilai rahasia di dalam berkas ini.

Untuk NVIDIA NIM, selain uji koneksi, skrip juga menampilkan katalog model lengkap
beserta metadata: context window (tabel kurasi lokal), penanda vision (heuristik
nama), dan status FREE = terjangkau menggunakan key ini (probing langsung).

Untuk Command Code, selain uji provider, skrip menguji capability vision: model
termurah + deteksi model yang hanya teks (text-only), termasuk seluruh model gratis.

Untuk OpenRouter, selain uji koneksi, skrip menampilkan statistik katalog (jumlah
model, model gratis, gratis+vision) dan menguji vision model gratis + termurah.

Untuk Hugging Face (HF_TOKEN), skrip menguji auth (whoami), hub read, dan inferensi
via Inference Providers (kredit habis terdeteksi sebagai HTTP 402).

Untuk endpoint Anthropic-compatible (ANTHROPIC_*, Xiaomi MiMo), skrip menguji auth
+ katalog model dan mendeteksi saldo habis (HTTP 402 insufficient_balance).

Untuk Google Gemini (GOOGLE_API_KEY), skrip menguji auth + katalog, lalu generasi
teks dan vision via Generative Language API.

Untuk OpenAI, skrip menguji semua varian key (OPENAI_API_KEY + varian agentic):
auth /v1/models dan deteksi kredit habis (HTTP 429 "no credits").

Usage:
    python3 scripts/check_all_available_keys.py
"""

import asyncio
import base64
import io
import os
import sys
import time
from urllib.parse import urlsplit

import httpx
from openai import AsyncOpenAI

# Pastikan repo root ada di sys.path agar `from scripts.load_env import load_env` berhasil
REPO_ROOT = "/home/aseps/MCP"
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

from scripts.load_env import load_env  # noqa: E402

load_env(verbose=False)

BENCHMARK_PROMPT = "Jelaskan secara singkat (maks 2 kalimat): Apa asas penyelenggaraan pemerintahan daerah menurut UU No. 23 Tahun 2014?"

# Command Code provider (endpoint OpenAI-compatible). Model vision termurah = MiMo V2.6 Flash
# ($0.14/$0.28 per 1M). Kandidat di bawah dipakai untuk memverifikasi vision + mendeteksi model
# yang hanya teks (text-only), termasuk seluruh model gratis.
COMMAND_CODE_PROVIDER_URL = "https://api.commandcode.ai/provider/v1"
COMMAND_CODE_VISION_CANDIDATES = (
    ("xiaomi/mimo-v2.6-flash", "$0.14/$0.28", "vision termurah (output)"),
    ("gpt-6-luna", "$0.10/$0.50", "vision termurah (input)"),
    ("poolside/laguna-s-2.1-free", "$0/$0", "gratis"),
    ("stealth/glyph-cluster:free", "$0/$0", "gratis"),
    ("inclusionai/ling-3.1-flash:free", "$0/$0", "gratis"),
)

# OpenRouter: base URL & model default diambil dari config/env (fallback bila tidak diset).
# Kandidat vision: model gratis (yang benar-benar melayani gambar) + model berbayar termurah.
OPENROUTER_VISION_CANDIDATES = (
    ("openrouter/free", "$0 (router)", "gratis · router"),
    ("google/gemma-4-31b-it:free", "$0/$0", "gratis · vision"),
    ("nvidia/nemotron-3-nano-omni-30b-a3b-reasoning:free", "$0/$0", "gratis · vision"),
    ("google/gemma-4-26b-a4b-it:free", "$0/$0", "gratis · vision"),
    ("nex-agi/nex-n2.5-mini", "$0.025/$0.100", "berbayar termurah"),
)
OPENROUTER_BENCH_FALLBACKS = (
    "google/gemma-4-31b-it:free",
    "nvidia/nemotron-3-nano-omni-30b-a3b-reasoning:free",
)

# Hugging Face: auth via /api/whoami-v2, hub read via /api/models, inferensi via
# Inference Providers router (OpenAI-compatible). Kredit habis -> HTTP 402.
HF_HUB_URL = "https://huggingface.co"
HF_ROUTER_URL = "https://router.huggingface.co/v1"
HF_INFERENCE_MODEL = "openai/gpt-oss-20b"

# Google Gemini (Generative Language API). Auth via header x-goog-api-key.
GOOGLE_GENAI_BASE = "https://generativelanguage.googleapis.com/v1beta"
GOOGLE_TEXT_MODELS = ("gemini-flash-lite-latest", "gemini-3.1-flash-lite")

# OpenAI (platform). Auth via /v1/models; kredit habis -> HTTP 429 "no credits".
OPENAI_API_BASE = "https://api.openai.com/v1"
OPENAI_CHAT_MODEL = "gpt-4o-mini"
OPENAI_KEY_VARS = (
    "OPENAI_API_KEY",
    "OPENAI_API_KEY_AGENTIC_SCHEDULER",
)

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


def _message_text(msg) -> str:
    """Ambil teks jawaban dari pesan OpenAI-compatible (dict atau objek SDK).

    Urutan: content → reasoning_content → reasoning. OpenRouter menaruh rantai
    penalaran di field `reasoning`, sebagian provider lain di `reasoning_content`.
    """
    is_dict = isinstance(msg, dict)

    def _get(key):
        if is_dict:
            return msg.get(key)
        val = getattr(msg, key, None)
        if val is None:
            val = (getattr(msg, "model_extra", None) or {}).get(key)
        return val

    for key in ("content", "reasoning_content", "reasoning"):
        val = _get(key)
        if isinstance(val, str) and val.strip():
            return val.strip()
    return ""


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
    """Uji key OpenAI (utama + varian agentic): auth /v1/models + deteksi kredit (429)."""
    present = [(v, os.environ.get(v)) for v in OPENAI_KEY_VARS]
    present = [(v, k) for v, k in present if k]
    if not present:
        return _missing("OpenAI (API_KEY)", "config/env", "OPENAI_API_KEY")

    async with httpx.AsyncClient(timeout=60.0) as hc:
        for var, key in present:
            name = f"OpenAI ({var.replace('OPENAI_API_KEY', 'API_KEY')})"
            headers = {"Authorization": f"Bearer {key}"}
            try:
                r = await hc.get(f"{OPENAI_API_BASE}/models", headers=headers)
            except Exception as e:
                results.append({
                    "name": name, "source": "config/env", "model": OPENAI_CHAT_MODEL,
                    "status": "❌ FAIL", "latency": "-",
                    "sample": f"auth exception: {type(e).__name__}",
                })
                continue
            if r.status_code != 200:
                results.append({
                    "name": name, "source": "config/env", "model": OPENAI_CHAT_MODEL,
                    "status": "❌ FAIL", "latency": "-",
                    "sample": f"auth {r.status_code}: {r.text[:80]}",
                })
                continue
            n_models = len(r.json().get("data", []))

            t0 = time.perf_counter()
            c = await hc.post(
                f"{OPENAI_API_BASE}/chat/completions",
                headers={**headers, "Content-Type": "application/json"},
                json={
                    "model": OPENAI_CHAT_MODEL,
                    "messages": [{"role": "user", "content": BENCHMARK_PROMPT}],
                    "max_tokens": 128,
                },
            )
            latency = round(time.perf_counter() - t0, 3)
            low = c.text.lower()
            if c.status_code == 200:
                text = _message_text(c.json()["choices"][0]["message"])
                status = "✅ ACTIVE (PASS)"
                detail = text.replace("\n", " ")[:90] + "..." if text else "(respons kosong)"
            elif c.status_code == 429 or "no credits" in low or "insufficient_quota" in low:
                status = "⚠️ AUTH OK (429)"
                detail = "chat: no remaining credits (perlu top-up)"
            else:
                status = f"⚠️ AUTH OK ({c.status_code})"
                detail = f"chat {c.status_code}: {c.text[:60]}"

            results.append({
                "name": name,
                "source": "config/env",
                "model": OPENAI_CHAT_MODEL,
                "status": status,
                "latency": f"{latency}s",
                "sample": f"auth OK · {n_models} model · {detail}",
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


async def test_command_code():
    api_key = os.environ.get("COMMAND_CODE_API_KEY")
    if not api_key:
        return _missing("Command Code (Provider)", "config/env", "COMMAND_CODE_API_KEY")
    name = "Command Code (Provider)"
    model = "deepseek/deepseek-v4-flash"
    try:
        client = AsyncOpenAI(api_key=api_key, base_url=COMMAND_CODE_PROVIDER_URL, timeout=30.0, max_retries=0)
        t0 = time.perf_counter()
        resp = await client.chat.completions.create(
            model=model,
            messages=[{"role": "user", "content": BENCHMARK_PROMPT}],
            max_tokens=100,
        )
        latency = round(time.perf_counter() - t0, 3)
        sample = _message_text(resp.choices[0].message)
        results.append({
            "name": name,
            "source": "config/env",
            "model": model,
            "status": "✅ ACTIVE (PASS)",
            "latency": f"{latency}s",
            "sample": sample.replace("\n", " ")[:120] + "...",
        })
    except Exception as e:
        results.append({
            "name": name,
            "source": "config/env",
            "model": model,
            "status": "❌ FAIL",
            "latency": "-",
            "sample": str(e)[:100],
        })


def _vision_test_image() -> str:
    """Gambar uji 120x120: pita vertikal MERAH-HIJAU-BIRU + angka '7' di tengah (data URI)."""
    from PIL import Image, ImageDraw

    img = Image.new("RGB", (120, 120), "white")
    draw = ImageDraw.Draw(img)
    for i, color in enumerate([(220, 30, 30), (30, 180, 60), (40, 70, 220)]):
        draw.rectangle([i * 40, 0, i * 40 + 39, 119], fill=color)
    draw.rectangle([45, 45, 75, 75], fill="white")
    draw.text((54, 50), "7", fill="black")
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()


def _classify_vision(status: int, body_text: str) -> str:
    low = body_text.lower()
    if status == 200:
        return "✅ VISION-OK"
    if status == 429 or "rate-limited" in low or "rate_limit" in low:
        return "⏳ RATE-LIMIT"
    if "harness" in low:
        return "🚧 HARNESS-ONLY"
    if "unavailable for free" in low:
        return "💸 PAID-ONLY"
    if any(k in low for k in ("multimodal", "does not support image", "image or file")):
        return "⛔ TEXT-ONLY"
    if status in (401, 403):
        return "🔒 NO-ACCESS"
    return "❌ ERR"


def _vision_counts(rows) -> str:
    counts: dict = {}
    for *_, verdict, _ in rows:
        counts[verdict] = counts.get(verdict, 0) + 1
    return " · ".join(f"{n} {v}" for v, n in counts.items())


def _cheapest_vision(rows):
    for row in rows:
        if row[3] == "✅ VISION-OK":
            return row
    return None


async def _probe_vision_matrix(title: str, base_url: str, headers: dict, candidates) -> list:
    """Kirim gambar uji ke tiap kandidat, cetak matriks verdict, kembalikan rows."""
    data_url = _vision_test_image()
    payload = {
        "messages": [{
            "role": "user",
            "content": [
                {"type": "text", "text": "Jawab singkat: sebutkan warna pita dari kiri ke kanan dan angka di tengah gambar."},
                {"type": "image_url", "image_url": {"url": data_url}},
            ],
        }],
        "max_tokens": 300,
    }
    rows = []
    async with httpx.AsyncClient(timeout=90.0) as hc:
        for model, rate, note in candidates:
            try:
                r = await hc.post(f"{base_url}/chat/completions", headers=headers, json={**payload, "model": model})
                verdict = _classify_vision(r.status_code, r.text)
                if r.status_code == 200:
                    detail = _message_text(r.json()["choices"][0]["message"]).replace("\n", " ")[:40]
                else:
                    detail = r.text[:40]
            except Exception as e:
                verdict, detail = "❌ EXC", f"{type(e).__name__}: {str(e)[:40]}"
            rows.append((model, rate, note, verdict, detail))

    rule = "─" * 141
    print("\n" + rule)
    print(f"🖼️  {title} — gambar: pita MERAH-HIJAU-BIRU + angka '7'")
    print(rule)
    print(f"{'MODEL ID':<52} | {'RATE/1M':<16} | {'KETERANGAN':<20} | {'VERDICT':<13} | DETAIL")
    print("-" * 141)
    for model, rate, note, verdict, detail in rows:
        print(f"{model:<52} | {rate:<16} | {note:<20} | {verdict:<13} | {detail}")
    print("-" * 141)
    cheapest = _cheapest_vision(rows)
    print(f"Ringkasan: {_vision_counts(rows)} · "
          f"termurah = {cheapest[0] + ' (' + cheapest[1] + ')' if cheapest else 'tidak ada'}")
    print(rule)
    return rows


def _vision_results_row(name: str, rows) -> dict:
    cheapest = _cheapest_vision(rows)
    return {
        "name": name,
        "source": "config/env",
        "model": cheapest[0] if cheapest else "-",
        "status": "✅ ACTIVE (PASS)" if cheapest else "❌ FAIL",
        "latency": "-",
        "sample": _vision_counts(rows) + (f" · termurah {cheapest[0]}" if cheapest else ""),
    }


async def test_command_code_vision():
    """Uji capability vision Command Code: model termurah + deteksi model text-only."""
    api_key = os.environ.get("COMMAND_CODE_API_KEY")
    if not api_key:
        return _missing("Command Code (Vision)", "config/env", "COMMAND_CODE_API_KEY")
    try:
        rows = await _probe_vision_matrix(
            "UJI VISION COMMAND CODE", COMMAND_CODE_PROVIDER_URL,
            {"Authorization": f"Bearer {api_key}"}, COMMAND_CODE_VISION_CANDIDATES,
        )
    except ImportError as e:
        results.append({
            "name": "Command Code (Vision)", "source": "config/env", "model": "-",
            "status": "⏭️ SKIP", "latency": "-",
            "sample": f"Pillow tidak tersedia: {e}",
        })
        return
    results.append(_vision_results_row("Command Code (Vision)", rows))


def _or_price(model: dict, key: str) -> float:
    try:
        return float(model["pricing"][key])
    except Exception:
        return 0.0


async def test_openrouter():
    """Uji koneksi OpenRouter + statistik katalog (gratis & gratis+vision)."""
    api_key = os.environ.get("OPENROUTER_API_KEY")
    if not api_key:
        return _missing("OpenRouter (API Key)", "config/env", "OPENROUTER_API_KEY")
    name = "OpenRouter (API Key)"
    base_url = os.environ.get("OPENROUTER_BASE_URL", "https://openrouter.ai/api/v1")
    default_model = os.environ.get("OPENROUTER_DEFAULT_MODEL", "openrouter/free")
    headers = {"Authorization": f"Bearer {api_key}"}

    try:
        async with httpx.AsyncClient(timeout=30.0) as hc:
            r = await hc.get(f"{base_url}/models", headers=headers)
            catalog = r.json().get("data", []) if r.status_code == 200 else []
        if catalog:
            free = [m for m in catalog if _or_price(m, "prompt") == 0 and _or_price(m, "completion") == 0]
            free_vision = [m for m in free if "image" in ((m.get("architecture") or {}).get("input_modalities") or [])]
            print(f"\n📊 KATALOG OPENROUTER — {len(catalog)} model · {len(free)} gratis · "
                  f"{len(free_vision)} gratis+vision")
    except Exception:
        pass

    client = AsyncOpenAI(api_key=api_key, base_url=base_url, timeout=30.0, max_retries=0)
    last_err = None
    empty_model = None
    for model in (default_model, *OPENROUTER_BENCH_FALLBACKS):
        try:
            t0 = time.perf_counter()
            resp = await client.chat.completions.create(
                model=model,
                messages=[{"role": "user", "content": BENCHMARK_PROMPT}],
                max_tokens=256,
            )
            latency = round(time.perf_counter() - t0, 3)
            sample = _message_text(resp.choices[0].message)
            if not sample:
                empty_model = (model, latency)
                continue
            results.append({
                "name": name,
                "source": "config/env",
                "model": model,
                "status": "✅ ACTIVE (PASS)",
                "latency": f"{latency}s",
                "sample": sample.replace("\n", " ")[:120] + "...",
            })
            return
        except Exception as e:
            last_err = e
    if empty_model:
        model, latency = empty_model
        results.append({
            "name": name, "source": "config/env", "model": model,
            "status": "✅ ACTIVE (PASS)", "latency": f"{latency}s",
            "sample": "(respons kosong / reasoning-only)",
        })
        return
    results.append({
        "name": name,
        "source": "config/env",
        "model": default_model,
        "status": "❌ FAIL",
        "latency": "-",
        "sample": str(last_err)[:100],
    })


async def test_openrouter_vision():
    """Uji capability vision OpenRouter: model gratis + termurah, deteksi text-only."""
    api_key = os.environ.get("OPENROUTER_API_KEY")
    if not api_key:
        return _missing("OpenRouter (Vision)", "config/env", "OPENROUTER_API_KEY")
    base_url = os.environ.get("OPENROUTER_BASE_URL", "https://openrouter.ai/api/v1")
    try:
        rows = await _probe_vision_matrix(
            "UJI VISION OPENROUTER", base_url,
            {"Authorization": f"Bearer {api_key}"}, OPENROUTER_VISION_CANDIDATES,
        )
    except ImportError as e:
        results.append({
            "name": "OpenRouter (Vision)", "source": "config/env", "model": "-",
            "status": "⏭️ SKIP", "latency": "-",
            "sample": f"Pillow tidak tersedia: {e}",
        })
        return
    results.append(_vision_results_row("OpenRouter (Vision)", rows))


async def test_hf_token():
    """Uji HF_TOKEN: auth (whoami) + hub read + Inference Providers (deteksi kredit)."""
    token = os.environ.get("HF_TOKEN")
    if not token:
        return _missing("Hugging Face (HF_TOKEN)", "config/env", "HF_TOKEN")
    name = "Hugging Face (HF_TOKEN)"
    headers = {"Authorization": f"Bearer {token}"}

    async with httpx.AsyncClient(timeout=60.0) as hc:
        try:
            r = await hc.get(f"{HF_HUB_URL}/api/whoami-v2", headers=headers)
        except Exception as e:
            results.append({
                "name": name, "source": "config/env", "model": "-",
                "status": "❌ FAIL", "latency": "-",
                "sample": f"auth exception: {type(e).__name__}",
            })
            return
        if r.status_code != 200:
            results.append({
                "name": name, "source": "config/env", "model": "-",
                "status": "❌ FAIL", "latency": "-",
                "sample": f"auth {r.status_code}: {r.text[:80]}",
            })
            return
        user = r.json().get("name", "?")

        hub = await hc.get(f"{HF_HUB_URL}/api/models?limit=1", headers=headers)
        hub_ok = hub.status_code == 200

        t0 = time.perf_counter()
        inf = await hc.post(
            f"{HF_ROUTER_URL}/chat/completions",
            headers={**headers, "Content-Type": "application/json"},
            json={
                "model": HF_INFERENCE_MODEL,
                "messages": [{"role": "user", "content": BENCHMARK_PROMPT}],
                "max_tokens": 128,
            },
        )
        latency = round(time.perf_counter() - t0, 3)

    prefix = f"auth+hub OK ({user})" if hub_ok else f"auth OK, hub read {hub.status_code}"
    if inf.status_code == 200:
        answer = _message_text(inf.json()["choices"][0]["message"])
        status, sample = "✅ ACTIVE (PASS)", (answer[:100] + "..." if answer else "(respons kosong)")
    elif inf.status_code == 402:
        status = "⚠️ AUTH OK (402)"
        sample = f"{prefix} · inference: no remaining credits (perlu kredit/PRO)"
    else:
        status = f"⚠️ AUTH OK ({inf.status_code})"
        sample = f"{prefix} · inference {inf.status_code}: {inf.text[:70]}"

    results.append({
        "name": name,
        "source": "config/env",
        "model": HF_INFERENCE_MODEL,
        "status": status,
        "latency": f"{latency}s",
        "sample": sample,
    })


async def test_anthropic_mimo():
    """Uji endpoint Anthropic-compatible Xiaomi MiMo (ANTHROPIC_*): auth + katalog + saldo."""
    token = os.environ.get("ANTHROPIC_AUTH_TOKEN")
    base_url = os.environ.get("ANTHROPIC_BASE_URL", "https://api.xiaomimimo.com/anthropic")
    if not token:
        return _missing("Anthropic-compat (Xiaomi MiMo)", "config/env", "ANTHROPIC_AUTH_TOKEN")
    name = "Anthropic-compat (Xiaomi MiMo)"
    model = os.environ.get("ANTHROPIC_DEFAULT_OPUS_MODEL", "mimo-v2.6-pro")
    split = urlsplit(base_url)
    origin = f"{split.scheme}://{split.netloc}"
    headers = {"Authorization": f"Bearer {token}"}

    async with httpx.AsyncClient(timeout=60.0) as hc:
        try:
            r = await hc.get(f"{origin}/v1/models", headers=headers)
        except Exception as e:
            results.append({
                "name": name, "source": "config/env", "model": model,
                "status": "❌ FAIL", "latency": "-",
                "sample": f"auth exception: {type(e).__name__}",
            })
            return
        if r.status_code != 200:
            results.append({
                "name": name, "source": "config/env", "model": model,
                "status": "❌ FAIL", "latency": "-",
                "sample": f"auth/models {r.status_code}: {r.text[:80]}",
            })
            return
        ids = [m["id"] for m in r.json().get("data", [])]

        t0 = time.perf_counter()
        inf = await hc.post(
            f"{base_url}/v1/messages",
            headers={"x-api-key": token, "anthropic-version": "2023-06-01", "content-type": "application/json"},
            json={
                "model": model,
                "max_tokens": 64,
                "messages": [{"role": "user", "content": BENCHMARK_PROMPT}],
            },
        )
        latency = round(time.perf_counter() - t0, 3)

    if inf.status_code == 200:
        body = inf.json()
        text = "".join(b.get("text", "") for b in (body.get("content") or []) if isinstance(b, dict)).strip()
        status = "✅ ACTIVE (PASS)"
        sample = text.replace("\n", " ")[:100] + "..." if text else "(respons kosong)"
    elif inf.status_code == 402 or "insufficient_balance" in inf.text.lower():
        status = "⚠️ AUTH OK (402)"
        sample = f"auth OK · {len(ids)} model · inference: insufficient balance (perlu saldo)"
    elif inf.status_code == 400 and "unsupported model" in inf.text.lower():
        status = "⚠️ AUTH OK (MODEL?)"
        sample = f"auth OK · '{model}' ditolak; katalog: {', '.join(ids[:4])}..."
    else:
        status = f"⚠️ AUTH OK ({inf.status_code})"
        sample = f"auth OK · {len(ids)} model · inference {inf.status_code}: {inf.text[:70]}"

    results.append({
        "name": name,
        "source": "config/env",
        "model": model,
        "status": status,
        "latency": f"{latency}s",
        "sample": sample,
    })


def _gemini_text(body: dict) -> str:
    try:
        parts = body["candidates"][0]["content"]["parts"]
        return "".join(p.get("text", "") for p in parts).strip()
    except Exception:
        return ""


async def test_google_gemini():
    """Uji GOOGLE_API_KEY (Gemini): auth + katalog + teks + vision."""
    key = os.environ.get("GOOGLE_API_KEY")
    if not key:
        return _missing("Google Gemini (GOOGLE_API_KEY)", "config/env", "GOOGLE_API_KEY")
    name = "Google Gemini (GOOGLE_API_KEY)"
    headers = {"x-goog-api-key": key}

    async with httpx.AsyncClient(timeout=60.0) as hc:
        try:
            r = await hc.get(f"{GOOGLE_GENAI_BASE}/models", headers=headers)
        except Exception as e:
            results.append({
                "name": name, "source": "config/env", "model": "-",
                "status": "❌ FAIL", "latency": "-",
                "sample": f"auth exception: {type(e).__name__}",
            })
            return
        if r.status_code != 200:
            results.append({
                "name": name, "source": "config/env", "model": "-",
                "status": "❌ FAIL", "latency": "-",
                "sample": f"auth {r.status_code}: {r.text[:80]}",
            })
            return
        catalog = [m["name"].split("/")[-1] for m in r.json().get("models", [])]

        model, latency, text, last = None, None, "", None
        for m in GOOGLE_TEXT_MODELS:
            t0 = time.perf_counter()
            rr = await hc.post(
                f"{GOOGLE_GENAI_BASE}/models/{m}:generateContent",
                headers={**headers, "Content-Type": "application/json"},
                json={"contents": [{"parts": [{"text": BENCHMARK_PROMPT}]}]},
            )
            if rr.status_code == 200:
                model, latency, text = m, round(time.perf_counter() - t0, 3), _gemini_text(rr.json())
                break
            last = rr
        if not model:
            results.append({
                "name": name, "source": "config/env", "model": "-",
                "status": "❌ FAIL", "latency": "-",
                "sample": f"{len(catalog)} model · teks err {last.status_code}: {last.text[:70]}",
            })
            return

        vision_ok = None
        try:
            b64 = _vision_test_image().split(",", 1)[1]
            rv = await hc.post(
                f"{GOOGLE_GENAI_BASE}/models/{model}:generateContent",
                headers={**headers, "Content-Type": "application/json"},
                json={"contents": [{"parts": [
                    {"text": "Sebutkan warna pita kiri ke kanan dan angka tengah."},
                    {"inline_data": {"mime_type": "image/png", "data": b64}},
                ]}]},
            )
            vision_ok = rv.status_code == 200
        except ImportError:
            vision_ok = None

    vision_label = "vision OK" if vision_ok else ("vision ✖" if vision_ok is False else "vision skip")
    results.append({
        "name": name,
        "source": "config/env",
        "model": model,
        "status": "✅ ACTIVE (PASS)",
        "latency": f"{latency}s",
        "sample": (text.replace("\n", " ")[:90] + "..." if text else "(respons kosong)")
                  + f" · {len(catalog)} model · {vision_label}",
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
        test_command_code(),
        test_command_code_vision(),
        test_openrouter(),
        test_openrouter_vision(),
        test_hf_token(),
        test_anthropic_mimo(),
        test_google_gemini(),
        test_nvidia_puu(),
    )

    print(f"\n{'PROVIDER / KEY NAME':<24} | {'SOURCE FILE':<22} | {'MODEL':<42} | {'STATUS':<15} | {'LATENCY':<8} | {'SAMPLE OUTPUT'}")
    print("-" * 151)
    for r in results:
        print(f"{r['name']:<24} | {r['source']:<22} | {r['model']:<42} | {r['status']:<15} | {r['latency']:<8} | {r['sample']}")
    print("=" * 151)


if __name__ == "__main__":
    asyncio.run(main())
