"""
Shared LLM Provider & Multi-Vendor Failover Chain (Groq -> DeepSeek -> OpenRouter -> OpenAI).
Bebas dari logika domain spesifik agar dapat dipakai bersama oleh Sub-Modul Satria & Hasanah.
"""

import os
import httpx as _httpx
from langchain_openai import ChatOpenAI

FRONTEND_PERSONAS = {"frontend-designer", "frontend-critic"}

_REAL_HTTPX_SYNC = None
_REAL_HTTPX_ASYNC = None


def _real_httpx_clients(timeout: int = 60):
    global _REAL_HTTPX_SYNC, _REAL_HTTPX_ASYNC
    if _REAL_HTTPX_SYNC is None:
        _REAL_HTTPX_SYNC = _httpx.Client(timeout=timeout)
    if _REAL_HTTPX_ASYNC is None:
        _REAL_HTTPX_ASYNC = _httpx.AsyncClient(timeout=timeout)
    return dict(http_client=_REAL_HTTPX_SYNC, http_async_client=_REAL_HTTPX_ASYNC)


def _frontend_llm(ecc_persona: str):
    """Strong-model LLM untuk persona frontend (TASK-188)."""
    or_key = os.getenv("OPENROUTER_API_KEY")
    if or_key:
        if ecc_persona == "frontend-critic":
            model = os.getenv("FRONTEND_VISION_MODEL", "google/gemini-2.5-flash")
        else:
            model = os.getenv("FRONTEND_TEXT_MODEL", "qwen/qwen3-32b")
        try:
            return ChatOpenAI(
                api_key=or_key,
                base_url="https://openrouter.ai/api/v1",
                model=model,
                temperature=0.2,
                timeout=60,
                max_retries=2,
                **_real_httpx_clients(60),
            )
        except Exception as e:
            print(f"[LLM] OpenRouter frontend init failed: {e}")
    oai = os.getenv("OPENAI_API_KEY")
    if oai:
        try:
            return ChatOpenAI(
                api_key=oai,
                model="gpt-4o",
                temperature=0.2,
                timeout=30,
                max_retries=2,
                **_real_httpx_clients(),
            )
        except Exception as e:
            print(f"[LLM] OpenAI frontend init failed: {e}")
    return None


def get_llm(role: str, platform: str, ecc_persona: str = None):
    """Mendapatkan LLM berdasarkan peran node dan platform dengan rantai provider sehat."""
    if ecc_persona and ecc_persona in FRONTEND_PERSONAS:
        fl = _frontend_llm(ecc_persona)
        if fl is not None:
            return fl

    temperature = 0 if role in ("router", "complex") else 0.7

    # 1. Untuk tugas complex reasoning, utamakan DeepSeek V3 jika tersedia
    if role == "complex":
        deepseek_key = os.getenv("DEEPSEEK_API_KEY")
        if deepseek_key:
            try:
                common = dict(
                    api_key=deepseek_key,
                    timeout=30,
                    max_retries=2,
                    base_url="https://api.deepseek.com",
                    **_real_httpx_clients(),
                )
                model = os.getenv("DEEPSEEK_MODEL", "deepseek-chat")
                return ChatOpenAI(**common, model=model, temperature=0)
            except Exception as e:
                print(f"[LLM] DeepSeek complex init failed: {e}, falling back to Groq/OpenRouter")

    # 2. Try Groq (Ultra-cepat untuk router & chat)
    groq_key = os.getenv("GROQ_API_KEY_BOT_WHATSAPP") or os.getenv("GROQ_API_KEY")
    if groq_key:
        try:
            common = dict(
                api_key=groq_key,
                timeout=30,
                max_retries=2,
                base_url="https://api.groq.com/openai/v1",
                **_real_httpx_clients(),
            )
            model = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b")
            return ChatOpenAI(**common, model=model, temperature=temperature)
        except Exception as e:
            print(f"[LLM] Groq init failed: {e}, falling back to OpenRouter/DeepSeek")

    # 3. Try OpenRouter (google/gemini-2.5-flash)
    or_key = os.getenv("OPENROUTER_API_KEY")
    if or_key:
        try:
            common = dict(
                api_key=or_key,
                timeout=30,
                max_retries=2,
                base_url="https://openrouter.ai/api/v1",
                **_real_httpx_clients(),
            )
            model = os.getenv("OPENROUTER_CHAT_MODEL", "google/gemini-2.5-flash")
            return ChatOpenAI(**common, model=model, temperature=temperature)
        except Exception as e:
            print(f"[LLM] OpenRouter init failed: {e}, falling back to DeepSeek")

    # 4. Try DeepSeek (jika belum terpilih di atas)
    deepseek_key = os.getenv("DEEPSEEK_API_KEY")
    if deepseek_key:
        try:
            common = dict(
                api_key=deepseek_key,
                timeout=30,
                max_retries=2,
                base_url="https://api.deepseek.com",
                **_real_httpx_clients(),
            )
            model = os.getenv("DEEPSEEK_MODEL", "deepseek-chat")
            return ChatOpenAI(**common, model=model, temperature=temperature)
        except Exception as e:
            print(f"[LLM] DeepSeek init failed: {e}, falling back to OpenAI")

    # 5. Try OpenAI Direct (hanya jika diaktifkan eksplisit)
    openai_key = os.getenv("OPENAI_API_KEY")
    if openai_key and os.getenv("SATRIA_ENABLE_OPENAI_DIRECT", "0") == "1":
        try:
            common = dict(api_key=openai_key, timeout=30, max_retries=2, **_real_httpx_clients())
            return ChatOpenAI(**common, model="gpt-4o", temperature=temperature)
        except Exception as e:
            print(f"[LLM] OpenAI init failed: {e}")

    return None
