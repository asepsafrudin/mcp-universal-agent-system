"""
Vision Provider - Bridge Server

Google Cloud Vision OCR.

Authentication strategy (first that works):
  1. `GOOGLE_VISION_API_KEY` sent via the `X-Goog-Api-Key` header
     (never as a `?key=` query parameter, so the key cannot leak via URLs)
  2. Service-account bearer token from `GOOGLE_WORKSPACE_CREDENTIALS_PATH` +
     `GOOGLE_WORKSPACE_SERVICE_ACCOUNT_FILE`

All error text is scrubbed before being returned.
"""
import base64
import logging
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

import httpx

from servers.bridge.tools import credentials as creds

logger = logging.getLogger(__name__)

VISION_ENDPOINT = "https://vision.googleapis.com/v1/images:annotate"
VISION_SCOPE = "https://www.googleapis.com/auth/cloud-vision"
REQUEST_TIMEOUT = 60.0

SUPPORTED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".bmp", ".tiff", ".tif", ".webp", ".gif"}


class VisionError(RuntimeError):
    """Raised when Vision auth or the request fails."""


def _service_account_path() -> Optional[str]:
    """Resolve the service-account JSON path from the two configured keys."""
    creds_dir = creds.get("GOOGLE_WORKSPACE_CREDENTIALS_PATH")
    filename = creds.get("GOOGLE_WORKSPACE_SERVICE_ACCOUNT_FILE")

    if creds_dir and filename:
        candidate = Path(creds_dir) / filename
        if candidate.exists():
            return str(candidate)

    direct = creds.get("GOOGLE_VISION_CREDENTIALS_PATH")
    if direct and Path(direct).exists():
        return direct

    return None


def _service_account_token() -> str:
    """Mint an access token from the service account (blocking)."""
    path = _service_account_path()
    if not path:
        raise VisionError(
            "No Vision credential available. Set GOOGLE_VISION_API_KEY, or "
            "GOOGLE_WORKSPACE_CREDENTIALS_PATH + GOOGLE_WORKSPACE_SERVICE_ACCOUNT_FILE."
        )

    try:
        from google.auth.transport.requests import Request
        from google.oauth2 import service_account
    except ImportError as exc:
        raise VisionError("google-auth is not installed; cannot use service account auth.") from exc

    try:
        credentials = service_account.Credentials.from_service_account_file(
            path, scopes=[VISION_SCOPE]
        )
        credentials.refresh(Request())
        return credentials.token
    except Exception as exc:  # noqa: BLE001
        raise VisionError(creds.scrub(f"Failed to obtain Vision access token: {exc}")) from exc


def _resolve_auth() -> Tuple[Dict[str, str], str]:
    """
    Return (headers, auth_mode).

    The Cloud Vision API **rejects API keys** outright:
        HTTP 401 "API keys are not supported by this API. Expected OAuth2 access
        token or other authentication credentials that assert a principal."
    So a service-account OAuth bearer token is the primary path; an API key is
    only tried as a last resort (e.g. a proxied/gateway setup that does accept one).
    """
    try:
        token = _service_account_token()
        return {"Authorization": f"Bearer {token}"}, "service_account"
    except VisionError as sa_exc:
        api_key = creds.get("GOOGLE_VISION_API_KEY")
        if api_key:
            logger.warning(
                "vision_service_account_unavailable_falling_back_to_api_key: %s",
                str(sa_exc)
            )
            return {"X-Goog-Api-Key": api_key}, "api_key_header"
        raise


def ocr(image_path: str, feature: str = "TEXT_DETECTION") -> Dict[str, Any]:
    """
    Run OCR on a local image (blocking).

    Returns recognised text plus per-annotation detail when available.
    """
    path = Path(image_path)
    if not path.exists():
        return {"status": "error", "error": f"File not found: {image_path}", "error_code": "file_not_found"}

    if path.suffix.lower() not in SUPPORTED_EXTENSIONS:
        return {
            "status": "error",
            "error": f"Unsupported extension '{path.suffix}'. Allowed: {sorted(SUPPORTED_EXTENSIONS)}",
            "error_code": "unsupported_file_type",
        }

    try:
        headers, auth_mode = _resolve_auth()
    except VisionError as exc:
        return {"status": "error", "error": str(exc), "error_code": "credential_missing"}

    encoded = base64.b64encode(path.read_bytes()).decode("utf-8")
    payload = {
        "requests": [
            {
                "image": {"content": encoded},
                "features": [{"type": feature, "maxResults": 50}],
            }
        ]
    }

    try:
        response = httpx.post(
            VISION_ENDPOINT,
            json=payload,
            headers={**headers, "Content-Type": "application/json"},
            timeout=REQUEST_TIMEOUT,
        )
    except httpx.HTTPError as exc:
        return {
            "status": "error",
            "error": creds.scrub(f"Vision request failed: {exc}"),
            "error_code": "network_error",
        }

    if response.status_code != 200:
        return {
            "status": "error",
            "error": creds.scrub(response.text[:300]),
            "error_code": "vision_api_error",
            "http_status": response.status_code,
            "auth_mode": auth_mode,
        }

    try:
        data = response.json()
    except ValueError:
        return {"status": "error", "error": "Vision returned non-JSON response", "error_code": "bad_response"}

    responses = data.get("responses", [])
    if not responses:
        return {"status": "error", "error": "Empty Vision response", "error_code": "empty_response"}

    first = responses[0]
    if first.get("error"):
        return {
            "status": "error",
            "error": creds.scrub(str(first["error"].get("message", "Vision error"))),
            "error_code": "vision_api_error",
            "auth_mode": auth_mode,
        }

    annotations = first.get("textAnnotations", []) or []
    full_text = annotations[0].get("description", "") if annotations else ""

    blocks = []
    for ann in annotations[1:]:
        poly = (ann.get("boundingPoly") or {}).get("vertices") or []
        blocks.append({
            "text": ann.get("description", ""),
            "polygon": [{"x": v.get("x"), "y": v.get("y")} for v in poly],
        })

    return {
        "status": "ok",
        "text": full_text,
        "annotation_count": len(annotations),
        "blocks": blocks[:50],
        "auth_mode": auth_mode,
    }


def auth_configured() -> bool:
    """True when some Vision credential is present."""
    if creds.get("GOOGLE_VISION_API_KEY"):
        return True
    return _service_account_path() is not None
