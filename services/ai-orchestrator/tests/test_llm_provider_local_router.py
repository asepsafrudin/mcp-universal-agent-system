"""Tes Fase 2: routing lokal (Ollama) untuk role ``router`` di llm_provider."""
from __future__ import annotations

import os
import sys
from unittest.mock import patch

_ORCHESTRATOR_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if _ORCHESTRATOR_DIR in sys.path:
    sys.path.remove(_ORCHESTRATOR_DIR)
sys.path.insert(0, _ORCHESTRATOR_DIR)

from shared import llm_provider as lp  # noqa: E402


def test_ollama_candidate_none_when_model_missing():
    with patch.dict(os.environ, {"OLLAMA_CHAT_MODEL": ""}):
        assert lp._ollama_candidate(10) is None


def test_ollama_candidate_shape():
    with patch.dict(
        os.environ,
        {
            "OLLAMA_CHAT_MODEL": "qwen2.5:0.5b",
            "OLLAMA_CHAT_BASE_URL": "http://localhost:11434/v1",
        },
    ):
        cand = lp._ollama_candidate(12)
    assert cand is not None
    assert cand["provider"] == "ollama"
    assert cand["api_key"] == "ollama"
    assert cand["model"] == "qwen2.5:0.5b"
    assert cand["base_url"] == "http://localhost:11434/v1"
    assert cand["temperature"] == 0.0
    assert cand["timeout"] == 12
    assert cand["max_retries"] == 1


def test_router_prepends_ollama_when_enabled():
    with patch.dict(
        os.environ,
        {
            "LOCAL_ROUTER_ENABLED": "1",
            "OLLAMA_CHAT_MODEL": "qwen2.5:0.5b",
            "OLLAMA_CHAT_BASE_URL": "http://localhost:11434/v1",
            "DEEPSEEK_API_KEY": "",
            "GROQ_API_KEY": "",
            "GROQ_API_KEY_BOT_WHATSAPP": "",
            "OPENROUTER_API_KEY": "",
            "OPENAI_API_KEY": "",
        },
    ):
        cands = lp._build_standard_candidates("router", 0.0)
    assert cands and cands[0]["provider"] == "ollama"
    assert cands[0]["model"] == "qwen2.5:0.5b"


def test_router_falls_back_to_cloud_when_disabled():
    with patch.dict(
        os.environ,
        {
            "LOCAL_ROUTER_ENABLED": "0",
            "OLLAMA_CHAT_MODEL": "qwen2.5:0.5b",
            "GROQ_API_KEY": "sk-test",
            "DEEPSEEK_API_KEY": "",
            "OPENROUTER_API_KEY": "",
            "OPENAI_API_KEY": "",
        },
    ):
        cands = lp._build_standard_candidates("router", 0.0)
    assert cands and cands[0]["provider"] == "groq"


def test_chat_role_never_uses_ollama():
    with patch.dict(
        os.environ,
        {
            "LOCAL_ROUTER_ENABLED": "1",
            "OLLAMA_CHAT_MODEL": "qwen2.5:0.5b",
            "GROQ_API_KEY": "sk-test",
            "DEEPSEEK_API_KEY": "",
            "OPENROUTER_API_KEY": "",
            "OPENAI_API_KEY": "",
        },
    ):
        cands = lp._build_standard_candidates("chat", 0.7)
    assert all(cand["provider"] != "ollama" for cand in cands)