# =============================================================================
# TASK-055 (Fase 2): Memory Extract — Durable Facts dari Chat History
# =============================================================================
# Lokasi: services/ai-orchestrator/memory_extract.py
# Deskripsi: Modul helper untuk endpoint /api/v1/memory/extract.
#            - extract_facts_from_history: panggil LLM (Groq) untuk extract
#              fakta durable dari chat history. Return list of {content, confidence, category, source_turns}.
#            - generate_embedding_for_text: panggil Ollama untuk embed text jadi 384-dim vector.
#
# Dipanggil dari: main.py memory_extract_endpoint
# Referensi: services/whatsapp-bot-ai/MEMORY_DESIGN.md § Fase 2
# =============================================================================

import os
import json
import re
import hashlib
import asyncio
from typing import List, Dict, Any

import httpx

# TASK-188 stack fix: bypass broken httpx2 fork transport (shared real httpx clients).
_MEM_HTTPX_SYNC = httpx.Client(timeout=30)
_MEM_HTTPX_ASYNC = httpx.AsyncClient(timeout=30)

from langchain_openai import ChatOpenAI
from langchain_core.messages import HumanMessage, SystemMessage

# Konfigurasi
OLLAMA_URL = os.getenv("OLLAMA_URL", "http://localhost:11434")
# Penting: durable memory butuh embedding 384-dim (cocok dengan kolom
# whatsapp_bot.memories.embedding vector(384)). Default Ollama model:
#   - nomic-embed-text  → 768-dim (dipakai untuk RAG di main.py, BUKAN ini)
#   - all-minilm        → 384-dim (cocok untuk LTM/durable memory)
# Lihat README § Architecture: "nomic-embed-text (RAG)" vs "all-minilm (LTM 384-dim)".
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "all-minilm")
EMBEDDING_DIM = 384
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")

# System prompt untuk extract fakta durable
EXTRACT_PROMPT = """You are a memory extraction specialist for a personal AI assistant.

Given a chat history between a user and the assistant, identify DURABLE FACTS that would be useful to remember long-term (months/years), NOT transient conversational details.

Examples of DURABLE facts (YES, extract):
- "User's birthday is March 15, 1985"
- "User works at Bagian PUU, Kantor Wilayah Kementerian Agama"
- "User has a daughter named Aisyah (5 years old)"
- "User prefers responses in Bahasa Indonesia with formal tone"
- "User is allergic to seafood"
- "User has a meeting every Monday at 09:00 with the head of office"
- "User's favorite programming language is Python"
- "User's spouse is named Rina, works as a doctor"

Examples of TRANSIENT details (NO, do NOT extract):
- "User said 'thank you' just now"
- "User asked about weather today"
- "User greeted the bot this morning"
- "User is currently reading a book about X" (unless they explicitly want it remembered)

Output format (JSON array, NO other text):
[
  {
    "content": "<concise fact, 1-2 sentences, written in 3rd person about the user>",
    "confidence": <float 0.0-1.0, how confident you are this is a real durable fact>,
    "category": "<one of: personal_identity, family, work, preference, health, schedule, hobby, contact, other>",
    "source_turns": [<list of turn indices from history that support this fact, 0-indexed>]
  },
  ...
]

Rules:
- Be conservative: only extract if you are >=60% confident.
- Prefer concrete facts over vague statements.
- Combine related info from multiple turns into one fact.
- Use Bahasa Indonesia if the chat is in Bahasa Indonesia, else English.
- Maximum 10 facts per call.
- Return EMPTY ARRAY [] if no durable facts found.

Chat history (most recent last):
{history_text}
"""


async def extract_facts_from_history(
    history: List[Dict[str, str]],
    min_confidence: float = 0.6,
    max_facts: int = 10,
) -> List[Dict[str, Any]]:
    """
    Panggil LLM (Groq llama-3.3-70b-versatile) untuk extract durable facts
    dari chat history.

    Args:
        history: list of {role, content} dicts (max 20 turns recommended)
        min_confidence: filter out facts dengan confidence < threshold
        max_facts: max jumlah facts yang di-return

    Returns:
        list of {content, confidence, category, source_turns} dicts
    """
    if not history or not isinstance(history, list):
        return []

    # Format history jadi teks
    history_lines = []
    for i, turn in enumerate(history):
        role = (turn or {}).get("role", "user")
        content = (turn or {}).get("content", "")
        if not content:
            continue
        role_label = "User" if role == "user" else "Assistant"
        # Truncate per turn untuk avoid token blow-up
        snippet = content[:500] + ("..." if len(content) > 500 else "")
        history_lines.append(f"[{i}] {role_label}: {snippet}")
    history_text = "\n".join(history_lines)

    groq_key = os.getenv("GROQ_API_KEY_BOT_WHATSAPP") or os.getenv("GROQ_API_KEY")
    deepseek_key = os.getenv("DEEPSEEK_API_KEY")
    openrouter_key = os.getenv("OPENROUTER_API_KEY")

    candidates = []
    if groq_key:
        candidates.append(("groq", groq_key, "https://api.groq.com/openai/v1", os.getenv("GROQ_MODEL", "openai/gpt-oss-120b")))
    if deepseek_key:
        candidates.append(("deepseek", deepseek_key, "https://api.deepseek.com", os.getenv("DEEPSEEK_MODEL", "deepseek-chat")))
    if openrouter_key:
        candidates.append(("openrouter", openrouter_key, "https://openrouter.ai/api/v1", "google/gemini-2.5-flash"))
    if OPENAI_API_KEY and os.getenv("SATRIA_ENABLE_OPENAI_DIRECT", "0") == "1":
        candidates.append(("openai", OPENAI_API_KEY, None, "gpt-4o-mini"))

    if not candidates:
        print("[memory_extract] ⚠️ Tidak ada API key LLM aktif (Groq/DeepSeek/OpenRouter), return empty.")
        return []

    # Panggil LLM dengan failover otomatis
    raw = ""
    prompt = EXTRACT_PROMPT.replace("{history_text}", history_text)
    for prov_name, key, base_url, model_name in candidates:
        try:
            kwargs = dict(
                api_key=key,
                model=model_name,
                temperature=0.0,
                http_client=_MEM_HTTPX_SYNC,
                http_async_client=_MEM_HTTPX_ASYNC,
            )
            if base_url:
                kwargs["base_url"] = base_url
            llm = ChatOpenAI(**kwargs)
            response = await llm.ainvoke([
                SystemMessage(content="You are a precise memory extraction AI. Output only valid JSON array."),
                HumanMessage(content=prompt),
            ])
            raw = (response.content or "").strip()
            if raw:
                break
        except Exception as e:
            print(f"[memory_extract] ⚠️ Provider {prov_name} ({model_name}) gagal: {e!r}")
            continue

    if not raw:
        print("[memory_extract] ❌ Semua provider LLM gagal mengekstrak memori.")
        return []

    # Parse JSON — handle kemungkinan model wrap dalam ```json ... ```
    facts = _parse_llm_json(raw)

    # Filter by confidence + limit
    filtered = [f for f in facts if f.get("confidence", 0) >= min_confidence]
    filtered = filtered[:max_facts]
    print(f"[memory_extract] ✅ Extracted {len(facts)} facts, kept {len(filtered)} after filter (min_conf={min_confidence})")
    return filtered


def _parse_llm_json(raw: str) -> List[Dict[str, Any]]:
    """Parse JSON array dari LLM output. Tolerant terhadap:
    - ```json markdown wrapper
    - Newline antara [ dan { (LLM sering beautify)
    - Missing comma antar object (LLM kadang lupa)
    - Trailing comma
    - Extra text setelah JSON ditutup
    """
    if not raw:
        return []
    s = raw.strip()
    # Strip markdown wrapper
    s = re.sub(r"^```(?:json)?\s*", "", s, flags=re.IGNORECASE)
    s = re.sub(r"\s*```\s*$", "", s)
    # Cari posisi [ pertama
    lb = s.find("[")
    if lb == -1:
        print(f"[memory_extract] ⚠️ Tidak ada JSON array di LLM output: {s[:200]}")
        return []
    # Pakai raw_decode untuk handle trailing text
    decoder = json.JSONDecoder()
    try:
        data, end = decoder.raw_decode(s, lb)
        return data if isinstance(data, list) else []
    except json.JSONDecodeError as e:
        # Strategi 1: tambah comma sebelum } atau ] jika perlu
        # Strategi 2: ambil substring sampai ] terakhir
        rb = s.rfind("]")
        if rb > lb:
            candidate = s[lb:rb+1]
            # Insert comma jika perlu (sebelum } atau ] jika pattern "abc"  { atau ])
            candidate = re.sub(r'("[^"]*")\s*\}\s*\}', r'\1}, \2', candidate)
            candidate = re.sub(r'("source_turns"\s*:\s*\[[^\]]*\])\s*\n\s*("confidence"|"content"|"category")', r'\1,\n    \2', candidate, flags=re.IGNORECASE)
            try:
                data = json.loads(candidate)
                print(f"[memory_extract] ⚠️ Repaired JSON (inserted missing comma)")
                return data if isinstance(data, list) else []
            except json.JSONDecodeError as e2:
                # Strategi 3: ambil hanya object pertama yang valid
                try:
                    first_close = candidate.find("}")
                    if first_close > 0:
                        repaired = "[" + candidate[:first_close+1] + "]"
                        data = json.loads(repaired)
                        print(f"[memory_extract] ⚠️ Partial recovery: only first fact")
                        return data if isinstance(data, list) else []
                except Exception:
                    pass
                print(f"[memory_extract] ❌ JSON parse error: {e2} | raw: {s[:400]}")
                return []
        print(f"[memory_extract] ❌ JSON parse error: {e} | raw: {s[:400]}")
        return []


async def generate_embedding_for_text(text: str) -> List[float]:
    """
    Panggil Ollama (default: all-minilm, 384-dim) untuk embed text.
    Falls back ke deterministic pseudo-embedding (hash-based) jika Ollama
    tidak tersedia atau dimensi embedding tidak sesuai (supaya pipeline
    tidak crash).

    Args:
        text: input text (akan di-truncate ke 1200 char untuk efficiency)

    Returns:
        list of 384 floats (atau fallback hash-based 384-dim jika Ollama error)
    """
    if not text:
        return _fallback_embedding("")

    text = text[:1200]  # truncate

    try:
        async with httpx.AsyncClient() as client:
            resp = await client.post(
                f"{OLLAMA_URL}/api/embeddings",
                json={"model": EMBEDDING_MODEL, "prompt": text},
                timeout=10.0,
            )
            resp.raise_for_status()
            data = resp.json()
            emb = data.get("embedding", [])
            if len(emb) == EMBEDDING_DIM:
                return emb
            # Jika dimensi tidak sesuai, fallback
            print(f"[memory_extract] ⚠️ Embedding dim {len(emb)} != {EMBEDDING_DIM}, fallback")
            return _fallback_embedding(text)
    except Exception as e:
        print(f"[memory_extract] ⚠️ Ollama error: {e}, fallback ke hash embedding")
        return _fallback_embedding(text)


def _fallback_embedding(text: str) -> List[float]:
    """
    Deterministic pseudo-embedding berbasis SHA-256 hash.
    Bukan semantically meaningful, tapi cukup untuk:
    1. Pipeline tidak crash jika Ollama down.
    2. Identical text -> identical embedding (sehingga findSimilarDurable
       bisa detect duplicates via exact match).
    3. Berbeda text -> different embedding.
    """
    if not text:
        return [0.0] * EMBEDDING_DIM
    # Hash text → bytes
    h = hashlib.sha512(text.encode("utf-8")).digest()
    # Expand hash jadi 384 floats (cycle through hash bytes)
    raw = (h * ((EMBEDDING_DIM // len(h)) + 1))[:EMBEDDING_DIM]
    # Normalize ke range [-1, 1]
    floats = [(b - 127.5) / 127.5 for b in raw]
    return floats


# Quick CLI test
if __name__ == "__main__":
    sample = [
        {"role": "user", "content": "Halo bot, nama saya Budi Santoso, saya kerja di Bagian PUU Kantor Wilayah Kemenag."},
        {"role": "assistant", "content": "Halo Budi! Senang berkenalan. Ada yang bisa saya bantu?"},
        {"role": "user", "content": "Saya punya anak bernama Aisyah, umur 5 tahun. Saya alergi seafood."},
        {"role": "assistant", "content": "Baik, saya catat ya. Hati-hati dengan makanan ya."},
        {"role": "user", "content": "Terima kasih, sampai jumpa!"},
    ]
    result = asyncio.run(extract_facts_from_history(sample, min_confidence=0.6))
    print(json.dumps(result, indent=2, ensure_ascii=False))
