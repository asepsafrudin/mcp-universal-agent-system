"""
Gemini Provider - Bridge Server

Google Gemini text generation via the Generative Language REST API.

Security properties:
- API key is sent in the `x-goog-api-key` HEADER, never as a `?key=` query
  parameter, so keys cannot leak through URLs, logs or error payloads.
- All returned error text is passed through `credentials.scrub()`.

Robustness:
- `GEMINI_API_KEY` is preferred, but the account may hold an OAuth/Cloud key
  there instead of a Generative Language key. When auth fails, the adapter
  transparently retries with the remaining candidate keys and reports which
  credential NAME worked (never the value).
"""
import logging
import os
from typing import Any, Dict, List, Optional, Tuple

import httpx

from servers.bridge.tools import credentials as creds

logger = logging.getLogger(__name__)

GEMINI_API_BASE = "https://generativelanguage.googleapis.com/v1beta/models"
DEFAULT_MODEL = "gemini-2.5-flash"
REQUEST_TIMEOUT = 60.0


def _api_base() -> str:
    """Resolve Gemini REST base URL (supports BRIDGE_GEMINI_API_BASE override for tests)."""
    return os.environ.get("BRIDGE_GEMINI_API_BASE") or GEMINI_API_BASE

# Preference order for credential names
KEY_CANDIDATES = ("GEMINI_API_KEY", "GOOGLE_API_KEY", "GOOGLE_VISION_API_KEY")


def _candidate_keys() -> List[Tuple[str, str]]:
    """Return (credential_name, value) pairs for configured candidates."""
    out: List[Tuple[str, str]] = []
    for name in KEY_CANDIDATES:
        entry = creds.resolve(name)
        if entry:
            out.append((name, entry[0]))
    return out


def default_model() -> str:
    """Resolve the model name from GEMINI_MODEL, else the built-in default."""
    return creds.get("GEMINI_MODEL") or DEFAULT_MODEL


async def _generate_once(
    prompt: str,
    model: str,
    api_key: str,
    max_tokens: int,
    temperature: float,
) -> Tuple[bool, Dict[str, Any]]:
    """Single generation attempt. Returns (ok, payload)."""
    url = f"{_api_base()}/{model}:generateContent"
    payload = {
        "contents": [{"role": "user", "parts": [{"text": prompt}]}],
        "generationConfig": {
            "maxOutputTokens": max_tokens,
            "temperature": temperature,
        },
    }

    try:
        async with httpx.AsyncClient(timeout=REQUEST_TIMEOUT) as client:
            response = await client.post(
                url,
                json=payload,
                headers={
                    "x-goog-api-key": api_key,      # key stays out of the URL
                    "Content-Type": "application/json",
                },
            )
    except httpx.HTTPError as exc:
        return False, {"error": creds.scrub(f"Gemini request failed: {exc}"), "kind": "network"}

    if response.status_code in (401, 403):
        return False, {"error": creds.scrub(response.text[:300]), "kind": "auth"}

    if response.status_code == 404:
        return False, {
            "error": creds.scrub(response.text[:300]),
            "kind": "model_not_found",
        }

    if response.status_code != 200:
        return False, {
            "error": creds.scrub(response.text[:300]),
            "kind": "http_error",
            "status": response.status_code,
        }

    try:
        data = response.json()
    except ValueError:
        return False, {"error": "Gemini returned a non-JSON response", "kind": "bad_response"}

    candidates = data.get("candidates", [])
    if not candidates:
        return False, {
            "error": "No candidates returned",
            "kind": "empty",
            "finish_reason": data.get("promptFeedback", {}).get("blockReason"),
        }

    text = ""
    for part in candidates[0].get("content", {}).get("parts", []):
        text += part.get("text", "")

    return True, {
        "text": text,
        "model": model,
        "finish_reason": candidates[0].get("finishReason"),
    }


async def generate(
    prompt: str,
    model: Optional[str] = None,
    max_tokens: int = 1024,
    temperature: float = 0.7,
) -> Dict[str, Any]:
    """
    Generate text with Gemini, trying each configured credential in turn.

    Returns a dict describing the outcome. Credential values are never included.
    """
    candidates = _candidate_keys()
    if not candidates:
        return {
            "status": "error",
            "error": (
                "No Gemini credential configured. Set GEMINI_API_KEY or GOOGLE_API_KEY "
                "in config/env/.env.ai."
            ),
            "error_code": "credential_missing",
            "candidates_tried": [n for n, _ in KEY_CANDIDATES],
        }

    model_name = model or default_model()
    attempts: List[Dict[str, str]] = []

    for name, value in candidates:
        ok, payload = await _generate_once(prompt, model_name, value, max_tokens, temperature)
        if ok:
            return {
                "status": "ok",
                "text": payload["text"],
                "model": payload["model"],
                "finish_reason": payload.get("finish_reason"),
                "credential_used": name,
                "attempts": attempts,
            }
        attempts.append({"credential": name, "kind": payload.get("kind", "error")})
        logger.warning("gemini_attempt_failed: credential=%s kind=%s", name, payload.get("kind"))

    return {
        "status": "error",
        "error": (
            "All configured Gemini credentials failed. "
            f"Model '{model_name}' tried with {[n for n, _ in candidates]}. "
            f"Failure kinds: {attempts}. Verify the key is a Google AI Studio "
            "(Generative Language) key and that the model name is available."
        ),
        "error_code": "all_credentials_failed",
        "model": model_name,
        "attempts": attempts,
    }
