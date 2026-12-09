"""Tes TASK-355 Fase D: guard biaya harness (max_iterations/calls/duration) terkirim."""
from __future__ import annotations

import os
import sys
from unittest.mock import patch

_ORCHESTRATOR_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if _ORCHESTRATOR_DIR in sys.path:
    sys.path.remove(_ORCHESTRATOR_DIR)
sys.path.insert(0, _ORCHESTRATOR_DIR)

from shared import llm_provider as lp  # noqa: E402


def test_function_invocation_config_defaults():
    cfg = lp._function_invocation_config(max_iterations=6)
    assert cfg["enabled"] is True
    assert cfg["max_iterations"] == 6
    assert cfg["max_function_calls"] == 12
    assert cfg["max_duration_seconds"] == 25


def test_function_invocation_config_env_override():
    with patch.dict(
        os.environ,
        {
            "ORCHESTRATOR_MAX_FUNCTION_CALLS": "20",
            "ORCHESTRATOR_MAX_DURATION_SECONDS": "30",
        },
    ):
        cfg = lp._function_invocation_config(max_iterations=4)
    assert cfg["max_function_calls"] == 20
    assert cfg["max_duration_seconds"] == 30
    assert cfg["max_iterations"] == 4


def test_build_chat_client_sends_guardrails_kwargs():
    with patch.object(lp, "AsyncOpenAI"), patch.object(lp, "OpenAIChatClient") as mock_client:
        wrapper = lp.MAFChatClientWrapper(
            candidates=[{"provider": "openai", "model": "gpt-oss-120b", "api_key": "sk-test"}],
            max_iterations=6,
        )
        wrapper.build_chat_client(max_iterations=2)

        fic = mock_client.call_args.kwargs["function_invocation_configuration"]
        assert fic["enabled"] is True
        assert fic["max_iterations"] == 2
        assert fic["max_function_calls"] == 12
        assert fic["max_duration_seconds"] == 25