"""
Token Tracker Callback mandiri (bebas dependensi langchain_core) untuk MAF & legacy callers.
"""

from __future__ import annotations

import os
import sys
from typing import Any, Optional

# Ensure we can import from core/mcp-unified
_mcp_unified_dir = os.path.join(os.path.dirname(__file__), "../../core/mcp-unified")
if _mcp_unified_dir not in sys.path:
    sys.path.append(_mcp_unified_dir)

try:
    from memory.token_tracker import track_tokens
except ImportError:
    def track_tokens(*args: Any, **kwargs: Any) -> None:
        return None


class TokenTrackerCallback:
    """Pelacak pemakaian token yang mendukung pencatatan MAF langsung maupun `on_llm_end`."""

    def __init__(self, task_id: str, agent_id: str, model_name: str):
        self.task_id = task_id
        self.agent_id = agent_id
        self.model_name = model_name

    def record_usage(
        self,
        prompt_tokens: int,
        completion_tokens: int,
        model_name: Optional[str] = None,
        source: str = "maf_callback",
        latency_ms: Optional[float] = None,
    ) -> None:
        try:
            track_tokens(
                task_id=self.task_id,
                agent_id=self.agent_id,
                model=model_name or self.model_name,
                prompt_tokens=int(prompt_tokens or 0),
                completion_tokens=int(completion_tokens or 0),
                metadata={"source": source},
                source=source,
                latency_ms=latency_ms,
            )
        except Exception as exc:
            print(f"Error tracking tokens: {exc}")

    def on_llm_end(self, response: Any, **kwargs: Any) -> None:
        try:
            llm_output = getattr(response, "llm_output", None)
            if isinstance(llm_output, dict) and "token_usage" in llm_output:
                usage = llm_output["token_usage"]
                self.record_usage(
                    prompt_tokens=usage.get("prompt_tokens", 0),
                    completion_tokens=usage.get("completion_tokens", 0),
                    source="maf_compat_callback",
                )
        except Exception as exc:
            print(f"Error tracking tokens: {exc}")
