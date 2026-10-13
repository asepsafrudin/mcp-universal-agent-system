#!/usr/bin/env python3
"""
OpenRouter Client with Multi-Turn Reasoning Preservation
=========================================================
Menyediakan helper class dan fungsi untuk inferensi OpenRouter
dengan dukungan otomatis:
- Pemilihan model default (default: openrouter/free atau qwen/qwen-2.5-coder-32b-instruct:free)
- Pelestarian rantai penalaran (reasoning_details preservation)
- Integrasi otomatis dengan config/env/.env.ai

Penggunaan:
    python3 scripts/openrouter_client.py "How many r's are in strawberry?"
"""

import os
import sys
import json
import logging
from pathlib import Path
from typing import List, Dict, Any, Optional

# Pastikan path workspace ada di sys.path
_REPO_ROOT = Path(__file__).resolve().parent.parent
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from scripts.load_env import load_env

logger = logging.getLogger("openrouter_client")


class OpenRouterClient:
    """Klien inferensi OpenRouter dengan preservasi reasoning context."""

    def __init__(self, api_key: Optional[str] = None, base_url: Optional[str] = None, default_model: Optional[str] = None):
        load_env()
        self.api_key = api_key or os.getenv("OPENROUTER_API_KEY", "")
        self.base_url = base_url or os.getenv("OPENROUTER_BASE_URL", "https://openrouter.ai/api/v1")
        self.default_model = default_model or os.getenv("OPENROUTER_DEFAULT_MODEL", "openrouter/free")

        if not self.api_key:
            raise ValueError(
                "OPENROUTER_API_KEY tidak ditemukan. "
                "Pastikan sudah disetel di config/env/.env.ai"
            )

    @property
    def headers(self) -> Dict[str, str]:
        return {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
            "HTTP-Referer": "https://github.com/asepsafrudin/mcp-universal-agent-system",
            "X-Title": "Antigravity Agentic IDE",
        }

    def chat_completion(
        self,
        messages: List[Dict[str, Any]],
        model: Optional[str] = None,
        reasoning: bool = True,
        temperature: float = 0.2,
        max_tokens: Optional[int] = None,
        timeout: int = 60,
    ) -> Dict[str, Any]:
        """
        Kirim permintaan chat completion ke OpenRouter.

        Args:
            messages: List pesan percakapan (mendukung reasoning_details)
            model: Nama model (default: self.default_model)
            reasoning: Aktifkan reasoning tokens jika model mendukung
            temperature: Sampling temperature
            max_tokens: Batas maksimal tokens output
            timeout: Batas waktu request dalam detik
        """
        import requests

        endpoint = f"{self.base_url.rstrip('/')}/chat/completions"
        target_model = model or self.default_model

        payload: Dict[str, Any] = {
            "model": target_model,
            "messages": messages,
            "temperature": temperature,
        }

        if reasoning:
            payload["reasoning"] = {"enabled": True}

        if max_tokens:
            payload["max_tokens"] = max_tokens

        response = requests.post(endpoint, headers=self.headers, json=payload, timeout=timeout)
        response.raise_for_status()
        return response.json()


def run_interactive_demo():
    """Demo interaktif pelestarian reasoning 2 giliran."""
    client = OpenRouterClient()
    print("=" * 60)
    print(f"OpenRouter Reasoning Demo — Model: {client.default_model}")
    print("=" * 60)

    # Turn 1
    prompt_1 = "How many r's are in the word 'strawberry'?"
    print(f"\n[Turn 1 Prompt]: {prompt_1}")
    messages = [{"role": "user", "content": prompt_1}]

    res1 = client.chat_completion(messages, reasoning=True)
    msg1 = res1["choices"][0]["message"]
    print(f"[Turn 1 Response]: {msg1.get('content')}")

    # Turn 2: Preservasi reasoning_details
    prompt_2 = "Are you sure? Think carefully."
    print(f"\n[Turn 2 Prompt]: {prompt_2}")

    messages.append({
        "role": "assistant",
        "content": msg1.get("content"),
        "reasoning_details": msg1.get("reasoning_details")
    })
    messages.append({"role": "user", "content": prompt_2})

    res2 = client.chat_completion(messages, reasoning=True)
    msg2 = res2["choices"][0]["message"]
    print(f"[Turn 2 Response]: {msg2.get('content')}")


if __name__ == "__main__":
    if len(sys.argv) > 1:
        query = " ".join(sys.argv[1:])
        client = OpenRouterClient()
        res = client.chat_completion([{"role": "user", "content": query}])
        print(res["choices"][0]["message"].get("content"))
    else:
        run_interactive_demo()
