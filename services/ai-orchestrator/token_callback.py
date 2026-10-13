import sys
import os

# Ensure we can import from core/mcp-unified
sys.path.append(os.path.join(os.path.dirname(__file__), '../../core/mcp-unified'))

try:
    from memory.token_tracker import track_tokens
except ImportError:
    def track_tokens(*args, **kwargs): pass
from langchain_core.callbacks.base import BaseCallbackHandler
from langchain_core.outputs import LLMResult
from typing import Any, Dict, List

class TokenTrackerCallback(BaseCallbackHandler):
    def __init__(self, task_id: str, agent_id: str, model_name: str):
        self.task_id = task_id
        self.agent_id = agent_id
        self.model_name = model_name

    def on_llm_end(self, response: LLMResult, **kwargs: Any) -> None:
        try:
            if response.llm_output and "token_usage" in response.llm_output:
                usage = response.llm_output["token_usage"]
                prompt_tokens = usage.get("prompt_tokens", 0)
                completion_tokens = usage.get("completion_tokens", 0)
                track_tokens(
                    task_id=self.task_id,
                    agent_id=self.agent_id,
                    model=self.model_name,
                    prompt_tokens=prompt_tokens,
                    completion_tokens=completion_tokens,
                    metadata={"source": "langchain_callback"}
                )
        except Exception as e:
            print(f"Error tracking tokens: {e}")
