"""
Shared LLM Provider & Multi-Vendor Failover Chain (Groq -> DeepSeek -> OpenRouter -> OpenAI)
di atas Microsoft Agent Framework (MAF v1.19.0).
Bebas dari logika domain spesifik agar dapat dipakai bersama oleh Sub-Modul Satria & Hasanah.
"""

from __future__ import annotations

import asyncio
import concurrent.futures
import os
import threading
import time
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Sequence, Tuple

import httpx as _httpx
from openai import AsyncOpenAI

from shared.maf_harness import af, to_maf_messages

OpenAIChatClient = af.openai.OpenAIChatCompletionClient if hasattr(af, "openai") and hasattr(af.openai, "OpenAIChatCompletionClient") else None
if OpenAIChatClient is None:
    from agent_framework.openai import OpenAIChatCompletionClient as OpenAIChatClient  # type: ignore[no-redef]

FRONTEND_PERSONAS = {"frontend-designer", "frontend-critic"}

# TASK-355 Fase D: guard biaya loop tool MAF. Default selaras ORCHESTRATOR_TIMEOUT_SEC=38
# (`max_function_calls` & `max_duration_seconds` adalah knob utama pencegah runaway tool).
DEFAULT_MAX_FUNCTION_CALLS = 12
DEFAULT_MAX_DURATION_SECONDS = 25


def _function_invocation_config(max_iterations: int) -> Dict[str, Any]:
    """Konfigurasi loop tool MAF: iterasi, jumlah panggilan fungsi, dan durasi maksimum."""
    return {
        "enabled": True,
        "max_iterations": max_iterations,
        "max_function_calls": int(
            os.getenv("ORCHESTRATOR_MAX_FUNCTION_CALLS", str(DEFAULT_MAX_FUNCTION_CALLS))
        ),
        "max_duration_seconds": int(
            os.getenv("ORCHESTRATOR_MAX_DURATION_SECONDS", str(DEFAULT_MAX_DURATION_SECONDS))
        ),
    }

# Cache klien HTTP/AsyncOpenAI per event loop agar koneksi TCP/TLS dipakai ulang.
_SHARED_CLIENT_CACHE: Dict[Tuple[Any, ...], Tuple[Any, Any]] = {}
_SHARED_CLIENT_LOCK = threading.Lock()

_REAL_HTTPX_SYNC = None
_REAL_HTTPX_ASYNC = None


def _real_httpx_clients(timeout: int = 60) -> Dict[str, Any]:
    global _REAL_HTTPX_SYNC, _REAL_HTTPX_ASYNC
    if _REAL_HTTPX_SYNC is None:
        _REAL_HTTPX_SYNC = _httpx.Client(timeout=timeout)
    if _REAL_HTTPX_ASYNC is None:
        _REAL_HTTPX_ASYNC = _httpx.AsyncClient(timeout=timeout)
    return dict(http_client=_REAL_HTTPX_SYNC, http_async_client=_REAL_HTTPX_ASYNC)


@dataclass
class MAFChatResponse:
    """Objek respons kompatibel dengan kontrak `.content` di seluruh orchestrator."""

    content: str
    model: str = ""
    usage_details: Optional[Dict[str, Any]] = None
    raw: Any = None


class MAFChatClientWrapper:
    """
    Wrapper MAF OpenAIChatClient dengan rantai failover multi-vendor dan kompatibilitas
    `.ainvoke()` / `.invoke()` / `.chat_client` / `.model_name`.
    """

    def __init__(
        self,
        candidates: List[Dict[str, Any]],
        max_iterations: int = 6,
    ) -> None:
        if not candidates:
            raise ValueError("MAFChatClientWrapper memerlukan minimal 1 kandidat provider.")
        self.candidates = candidates
        self.max_iterations = max_iterations
        self._primary = candidates[0]
        self._cached_client: Any = None
        self._cached_loop: Any = None

    @property
    def model_name(self) -> str:
        return str(self._primary.get("model", "unknown"))

    @property
    def temperature(self) -> float:
        return float(self._primary.get("temperature", 0.0))

    @property
    def provider_name(self) -> str:
        return str(self._primary.get("provider", "openai"))

    def build_chat_client(
        self,
        candidate: Optional[Dict[str, Any]] = None,
        max_iterations: Optional[int] = None,
        fresh_http: bool = False,
    ) -> Tuple[Any, Optional[_httpx.AsyncClient]]:
        cfg = candidate or self._primary
        timeout = int(cfg.get("timeout", 30))
        max_retries = int(cfg.get("max_retries", 2))
        http_client = _httpx.AsyncClient(timeout=timeout) if fresh_http else _httpx.AsyncClient(timeout=timeout)

        aoai_kwargs: Dict[str, Any] = {
            "api_key": cfg["api_key"],
            "timeout": timeout,
            "max_retries": max_retries,
            "http_client": http_client,
        }
        if cfg.get("base_url"):
            aoai_kwargs["base_url"] = cfg["base_url"]

        async_oai = AsyncOpenAI(**aoai_kwargs)
        eff_max_iter = max_iterations if max_iterations is not None else self.max_iterations
        client = OpenAIChatClient(
            model=cfg["model"],
            async_client=async_oai,
            function_invocation_configuration=_function_invocation_config(eff_max_iter),
        )
        return client, http_client

    def build_shared_chat_client(
        self,
        candidate: Optional[Dict[str, Any]] = None,
        max_iterations: Optional[int] = None,
    ) -> Tuple[Any, Any]:
        """Bangun/pakai ulang klien chat per (loop, provider, model) untuk connection pooling."""
        cfg = candidate or self._primary
        try:
            loop_id = id(asyncio.get_running_loop())
        except RuntimeError:
            loop_id = 0
        key = (
            loop_id,
            cfg.get("provider"),
            cfg.get("base_url"),
            cfg.get("model"),
            cfg.get("timeout"),
            cfg.get("api_key"),
            max_iterations,
        )
        with _SHARED_CLIENT_LOCK:
            # Buang klien milik event loop lama agar tidak menumpuk.
            stale = [k for k in _SHARED_CLIENT_CACHE if k[0] != loop_id]
            for stale_key in stale:
                _SHARED_CLIENT_CACHE.pop(stale_key, None)
            cached = _SHARED_CLIENT_CACHE.get(key)
        if cached is not None:
            return cached

        client, http_client = self.build_chat_client(cfg, max_iterations=max_iterations)
        with _SHARED_CLIENT_LOCK:
            _SHARED_CLIENT_CACHE[key] = (client, http_client)
        return client, http_client

    @property
    def chat_client(self) -> Any:
        client, _ = self.build_shared_chat_client(self._primary)
        return client

    def get_failover_clients(self, max_iterations: Optional[int] = None) -> List[Dict[str, Any]]:
        """Mengembalikan daftar (provider, model, client) sesuai urutan prioritas failover."""
        result = []
        for cand in self.candidates:
            client, _ = self.build_shared_chat_client(cand, max_iterations=max_iterations)
            result.append({
                "provider": cand["provider"],
                "model": cand["model"],
                "temperature": cand.get("temperature", 0.0),
                "client": client,
            })
        return result

    async def ainvoke(self, messages: Sequence[Any], config: Optional[Dict[str, Any]] = None) -> MAFChatResponse:
        maf_messages = to_maf_messages(messages)
        last_err: Optional[Exception] = None

        for idx, cand in enumerate(self.candidates):
            client, _ = self.build_shared_chat_client(cand)
            started = time.perf_counter()
            try:
                resp = await client.get_response(
                    maf_messages,
                    options={"temperature": cand.get("temperature", 0.0)},
                )
                latency_ms = (time.perf_counter() - started) * 1000.0
                usage = getattr(resp, "usage_details", None)
                usage_dict = dict(usage) if isinstance(usage, dict) else (
                    {
                        "prompt_tokens": getattr(usage, "input_token_count", 0) or 0,
                        "completion_tokens": getattr(usage, "output_token_count", 0) or 0,
                    }
                    if usage is not None
                    else None
                )
                if config and isinstance(config, dict):
                    for cb in config.get("callbacks", []) or []:
                        if hasattr(cb, "record_usage") and usage_dict:
                            cb.record_usage(
                                prompt_tokens=usage_dict.get("input_token_count") or usage_dict.get("prompt_tokens") or 0,
                                completion_tokens=usage_dict.get("output_token_count") or usage_dict.get("completion_tokens") or 0,
                                model_name=cand["model"],
                                source="maf_ainvoke",
                                latency_ms=latency_ms,
                            )
                        elif hasattr(cb, "on_llm_end") and usage_dict:
                            class _FakeRes:
                                def __init__(self, u):
                                    self.llm_output = {"token_usage": {
                                        "prompt_tokens": u.get("input_token_count") or u.get("prompt_tokens") or 0,
                                        "completion_tokens": u.get("output_token_count") or u.get("completion_tokens") or 0,
                                    }}
                            cb.on_llm_end(_FakeRes(usage_dict))

                return MAFChatResponse(
                    content=str(getattr(resp, "text", "") or ""),
                    model=cand["model"],
                    usage_details=usage_dict,
                    raw=resp,
                )
            except Exception as exc:
                last_err = exc
                print(
                    f"[MAF/LLM] Provider {cand['provider']} ({cand['model']}) gagal "
                    f"({idx + 1}/{len(self.candidates)}): {exc}"
                )

        raise RuntimeError(f"Semua provider LLM MAF gagal: {last_err}")

    def invoke(self, messages: Sequence[Any], config: Optional[Dict[str, Any]] = None) -> MAFChatResponse:
        try:
            asyncio.get_running_loop()
            with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
                return pool.submit(asyncio.run, self.ainvoke(messages, config=config)).result()
        except RuntimeError:
            return asyncio.run(self.ainvoke(messages, config=config))


def _build_frontend_candidates(ecc_persona: str) -> List[Dict[str, Any]]:
    candidates: List[Dict[str, Any]] = []
    or_key = os.getenv("OPENROUTER_API_KEY")
    if or_key:
        model = (
            os.getenv("FRONTEND_VISION_MODEL", "google/gemini-2.5-flash")
            if ecc_persona == "frontend-critic"
            else os.getenv("FRONTEND_TEXT_MODEL", "qwen/qwen3-32b")
        )
        candidates.append({
            "provider": "openrouter",
            "api_key": or_key,
            "base_url": "https://openrouter.ai/api/v1",
            "model": model,
            "temperature": 0.2,
            "timeout": 60,
            "max_retries": 2,
        })
    oai = os.getenv("OPENAI_API_KEY")
    if oai:
        candidates.append({
            "provider": "openai",
            "api_key": oai,
            "base_url": None,
            "model": "gpt-4o",
            "temperature": 0.2,
            "timeout": 30,
            "max_retries": 2,
        })
    return candidates


def _frontend_llm(ecc_persona: str) -> Optional[MAFChatClientWrapper]:
    """Strong-model MAF LLM untuk persona frontend (TASK-188)."""
    candidates = _build_frontend_candidates(ecc_persona)
    if not candidates:
        return None
    return MAFChatClientWrapper(candidates=candidates, max_iterations=12)


def _llm_timeout_for_role(role: str) -> int:
    """Batas waktu per panggilan LLM agar total tetap di bawah timeout orkestrator."""
    defaults = {"router": 10, "chat": 15, "complex": 20}
    return int(os.getenv(f"LLM_TIMEOUT_{role.upper()}_SEC", str(defaults.get(role, 20))))


def _ollama_candidate(role_timeout: int) -> Optional[Dict[str, Any]]:
    """Buat kandidat Ollama lokal (OpenAI-compat ``/v1``) untuk tugas ringan.

    Dipakai hanya bila ``LOCAL_ROUTER_ENABLED == "1"``. ``api_key`` diisi dummy
    (``"ollama"``) karena SDK ``openai`` mewajibkan field ini meskipun server
    Ollama lokal tidak memeriksa otentikasi. Kembalikan ``None`` bila model
    belum dikonfigurasi (``OLLAMA_CHAT_MODEL`` kosong).
    """
    model = os.getenv("OLLAMA_CHAT_MODEL", "").strip()
    base_url = os.getenv("OLLAMA_CHAT_BASE_URL", "http://localhost:11434/v1").strip()
    if not model:
        return None
    return {
        "provider": "ollama",
        "api_key": "ollama",
        "base_url": base_url,
        "model": model,
        "temperature": 0.0,
        "timeout": role_timeout,
        "max_retries": 1,
    }


def _build_standard_candidates(role: str, temperature: float) -> List[Dict[str, Any]]:
    candidates: List[Dict[str, Any]] = []
    role_timeout = _llm_timeout_for_role(role)
    deepseek_key = os.getenv("DEEPSEEK_API_KEY")
    groq_key = os.getenv("GROQ_API_KEY_BOT_WHATSAPP") or os.getenv("GROQ_API_KEY")
    or_key = os.getenv("OPENROUTER_API_KEY")
    openai_key = os.getenv("OPENAI_API_KEY")

    # 0. Router ringan via Ollama lokal (opsional, gated LOCAL_ROUTER_ENABLED=1).
    if role == "router" and os.getenv("LOCAL_ROUTER_ENABLED", "0") == "1":
        ollama = _ollama_candidate(role_timeout)
        if ollama:
            candidates.append(ollama)

    # 1. Untuk tugas complex reasoning, utamakan DeepSeek V3 jika tersedia
    if role == "complex" and deepseek_key:
        candidates.append({
            "provider": "deepseek",
            "api_key": deepseek_key,
            "base_url": "https://api.deepseek.com",
            "model": os.getenv("DEEPSEEK_MODEL", "deepseek-chat"),
            "temperature": 0,
            "timeout": role_timeout,
            "max_retries": 1,
        })

    # 2. Groq (Ultra-cepat untuk router & chat)
    if groq_key:
        candidates.append({
            "provider": "groq",
            "api_key": groq_key,
            "base_url": "https://api.groq.com/openai/v1",
            "model": os.getenv("GROQ_MODEL", "openai/gpt-oss-120b"),
            "temperature": temperature,
            "timeout": role_timeout,
            "max_retries": 1,
        })

    # 3. OpenRouter (google/gemini-2.5-flash)
    if or_key:
        candidates.append({
            "provider": "openrouter",
            "api_key": or_key,
            "base_url": "https://openrouter.ai/api/v1",
            "model": os.getenv("OPENROUTER_CHAT_MODEL", "google/gemini-2.5-flash"),
            "temperature": temperature,
            "timeout": role_timeout,
            "max_retries": 1,
        })

    # 4. DeepSeek fallback (jika role != complex)
    if role != "complex" and deepseek_key:
        candidates.append({
            "provider": "deepseek",
            "api_key": deepseek_key,
            "base_url": "https://api.deepseek.com",
            "model": os.getenv("DEEPSEEK_MODEL", "deepseek-chat"),
            "temperature": temperature,
            "timeout": role_timeout,
            "max_retries": 1,
        })

    # 5. OpenAI Direct (hanya jika diaktifkan eksplisit)
    if openai_key and os.getenv("SATRIA_ENABLE_OPENAI_DIRECT", "0") == "1":
        candidates.append({
            "provider": "openai",
            "api_key": openai_key,
            "base_url": None,
            "model": "gpt-4o",
            "temperature": temperature,
            "timeout": role_timeout,
            "max_retries": 1,
        })

    return candidates


def get_maf_client(
    role: str,
    platform: str,
    ecc_persona: Optional[str] = None,
    max_iterations: int = 6,
) -> Optional[MAFChatClientWrapper]:
    """Mendapatkan MAFChatClientWrapper dengan rantai failover multi-vendor."""
    if ecc_persona and ecc_persona in FRONTEND_PERSONAS:
        fl = _frontend_llm(ecc_persona)
        if fl is not None:
            return fl

    temperature = 0.0 if role in ("router", "complex") else 0.7
    candidates = _build_standard_candidates(role=role, temperature=temperature)
    if not candidates:
        return None
    return MAFChatClientWrapper(candidates=candidates, max_iterations=max_iterations)


def get_llm(role: str, platform: str, ecc_persona: Optional[str] = None) -> Optional[MAFChatClientWrapper]:
    """Facade kompatibel bagi seluruh orchestrator untuk mendapatkan klien MAF."""
    return get_maf_client(role=role, platform=platform, ecc_persona=ecc_persona)
