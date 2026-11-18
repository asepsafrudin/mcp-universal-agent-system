"""
Gmail Provider - Bridge Server

Gmail API client (read + send).

Credential resolution:
  - OAuth user token: `GMAIL_TOKEN_PATH` (preferred) or `GOOGLE_WORKSPACE_TOKEN_FILE`
  - OAuth client secret: `GMAIL_CREDENTIALS_PATH` or `GOOGLE_WORKSPACE_OAUTH_CLIENT_FILE`

Expired tokens with a refresh token are refreshed and persisted back to the
token file. All error text is scrubbed of credential material.
"""
import base64
import logging
from email.mime.text import MIMEText
from pathlib import Path
from typing import Any, Dict, List, Optional

from servers.bridge.tools import credentials as creds
from servers.security_primitives import tag_untrusted

logger = logging.getLogger(__name__)

GMAIL_SCOPES = ["https://www.googleapis.com/auth/gmail.modify"]

# Scopes that actually permit Gmail access
GMAIL_SCOPE_MARKERS = ("gmail.modify", "gmail.readonly", "gmail.send", "gmail.compose", "mail.google.com")

TOKEN_CANDIDATES = ("GMAIL_TOKEN_PATH", "GOOGLE_WORKSPACE_TOKEN_FILE")
CREDS_CANDIDATES = ("GMAIL_CREDENTIALS_PATH", "GOOGLE_WORKSPACE_OAUTH_CLIENT_FILE")


class GmailError(RuntimeError):
    """Raised when the Gmail service cannot be constructed or used."""


def _resolve_token_path() -> Optional[str]:
    """
    Resolve the OAuth token path.

    Handles the legacy `GOOGLE_WORKSPACE_TOKEN_FILE` convention where the value
    is a bare filename that must be joined with GOOGLE_WORKSPACE_CREDENTIALS_PATH
    (e.g. "token.json" + "/home/aseps/MCP/config/credentials/google").
    """
    base_dir = creds.get("GOOGLE_WORKSPACE_CREDENTIALS_PATH")

    for name in TOKEN_CANDIDATES:
        value = creds.get(name)
        if not value:
            continue

        candidate = Path(value)
        if candidate.exists():
            return str(candidate)

        # Bare filename -> resolve against the configured credentials directory
        if base_dir:
            joined = Path(base_dir) / value
            if joined.exists():
                return str(joined)

    return None


def _has_gmail_scope(scopes: Optional[list]) -> bool:
    return any(
        any(marker in (s or "") for marker in GMAIL_SCOPE_MARKERS)
        for s in (scopes or [])
    )


def get_service() -> Any:
    """
    Build an authenticated Gmail API service.

    Blocking — call from a worker thread.

    The token's OWN stored scopes are used for refresh. Passing an explicit
    scope list that the consent grant does not include makes Google reject the
    refresh with `invalid_scope`.
    """
    try:
        from google.auth.transport.requests import Request
        from google.oauth2.credentials import Credentials
        from googleapiclient.discovery import build
    except ImportError as exc:
        raise GmailError(
            "Google API client libraries are not installed. "
            "Install: google-api-python-client google-auth-oauthlib"
        ) from exc

    token_path = _resolve_token_path()
    if not token_path:
        raise GmailError(
            "No Gmail OAuth token file found. Set GMAIL_TOKEN_PATH (absolute path) or "
            "GOOGLE_WORKSPACE_TOKEN_FILE + GOOGLE_WORKSPACE_CREDENTIALS_PATH."
        )

    try:
        creds_obj = Credentials.from_authorized_user_file(str(token_path))
    except Exception as exc:  # noqa: BLE001
        raise GmailError(creds.scrub(f"Failed to load Gmail token: {exc}")) from exc

    # Fail early with an actionable message when the grant lacks Gmail scopes.
    if not _has_gmail_scope(creds_obj.scopes):
        raise GmailError(
            f"OAuth token '{token_path}' has no Gmail scope and cannot access Gmail. "
            f"Granted scopes: {creds_obj.scopes}. "
            "Re-run the OAuth flow with the Gmail scope enabled "
            "(services/modular-mcp/scripts/gmail_oauth_setup.py)."
        )

    if not creds_obj.valid:
        if creds_obj.expired and creds_obj.refresh_token:
            try:
                creds_obj.refresh(Request())
                Path(token_path).write_text(creds_obj.to_json(), encoding="utf-8")
                logger.info("gmail_token_refreshed: path=%s", token_path)
            except Exception as exc:  # noqa: BLE001
                raise GmailError(
                    creds.scrub(
                        f"Gmail token expired and refresh failed: {exc}. "
                        "Re-run the OAuth flow (services/modular-mcp/scripts/gmail_oauth_setup.py)."
                    )
                ) from exc
        else:
            raise GmailError(
                "Gmail token is invalid and cannot be refreshed. "
                "Re-run the OAuth flow (services/modular-mcp/scripts/gmail_oauth_setup.py)."
            )

    return build("gmail", "v1", credentials=creds_obj, cache_discovery=False)


def _header(headers: List[Dict[str, str]], name: str) -> str:
    for h in headers:
        if (h.get("name") or "").lower() == name.lower():
            return h.get("value", "")
    return ""


def _decode_body(payload: Dict[str, Any]) -> str:
    """Recursively extract the first text/plain body from a message payload."""
    mime = payload.get("mimeType", "")
    body = payload.get("body", {}) or {}
    data = body.get("data")

    if data and mime.startswith("text/"):
        try:
            return base64.urlsafe_b64decode(data).decode("utf-8", errors="replace")
        except Exception:  # noqa: BLE001
            return ""

    for part in payload.get("parts", []) or []:
        text = _decode_body(part)
        if text:
            return text
    return ""


def list_messages(max_results: int = 10, query: str = "") -> Dict[str, Any]:
    """List recent messages with useful headers (blocking)."""
    try:
        service = get_service()
        listing = (
            service.users()
            .messages()
            .list(userId="me", q=query, maxResults=max(1, min(max_results, 100)))
            .execute()
        )
    except GmailError as exc:
        return {"status": "error", "error": str(exc), "error_code": "gmail_unavailable"}
    except Exception as exc:  # noqa: BLE001
        return {"status": "error", "error": creds.scrub(str(exc)), "error_code": "gmail_error"}

    messages: List[Dict[str, Any]] = []
    for stub in listing.get("messages", []) or []:
        try:
            meta = (
                service.users()
                .messages()
                .get(
                    userId="me",
                    id=stub["id"],
                    format="metadata",
                    metadataHeaders=["Subject", "From", "Date"],
                )
                .execute()
            )
            headers = meta.get("payload", {}).get("headers", [])
            messages.append({
                "id": stub["id"],
                "thread_id": stub.get("threadId"),
                "subject": _header(headers, "Subject"),
                "from": _header(headers, "From"),
                "date": _header(headers, "Date"),
                "snippet": meta.get("snippet", ""),
                "label_ids": meta.get("labelIds", []),
            })
        except Exception as exc:  # noqa: BLE001
            messages.append({"id": stub.get("id"), "error": creds.scrub(str(exc))})

    return tag_untrusted({"status": "ok", "count": len(messages), "messages": messages})


def get_message(message_id: str) -> Dict[str, Any]:
    """Fetch and parse a single message (blocking)."""
    try:
        service = get_service()
        msg = (
            service.users()
            .messages()
            .get(userId="me", id=message_id, format="full")
            .execute()
        )
    except GmailError as exc:
        return {"status": "error", "error": str(exc), "error_code": "gmail_unavailable"}
    except Exception as exc:  # noqa: BLE001
        return {"status": "error", "error": creds.scrub(str(exc)), "error_code": "gmail_error"}

    payload = msg.get("payload", {})
    headers = payload.get("headers", [])
    return tag_untrusted({
        "status": "ok",
        "id": msg.get("id"),
        "thread_id": msg.get("threadId"),
        "label_ids": msg.get("labelIds", []),
        "subject": _header(headers, "Subject"),
        "from": _header(headers, "From"),
        "to": _header(headers, "To"),
        "date": _header(headers, "Date"),
        "snippet": msg.get("snippet", ""),
        "body_text": _decode_body(payload),
    })


def send_message(to: str, subject: str, body: str) -> Dict[str, Any]:
    """Send a plain-text email (blocking)."""
    try:
        service = get_service()
        message = MIMEText(body)
        message["to"] = to
        message["subject"] = subject
        raw = base64.urlsafe_b64encode(message.as_bytes()).decode()
        sent = (
            service.users()
            .messages()
            .send(userId="me", body={"raw": raw})
            .execute()
        )
    except GmailError as exc:
        return {"status": "error", "error": str(exc), "error_code": "gmail_unavailable"}
    except Exception as exc:  # noqa: BLE001
        return {"status": "error", "error": creds.scrub(str(exc)), "error_code": "gmail_send_error"}

    return {
        "status": "sent",
        "id": sent.get("id"),
        "thread_id": sent.get("threadId"),
        "to": to,
        "subject": subject,
    }


def has_token() -> bool:
    """True when an existing token file path can be resolved."""
    return _resolve_token_path() is not None
