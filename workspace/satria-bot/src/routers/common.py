"""Komponen Bersama & Helper Router — Satria Bot.

Menyediakan dependency otentikasi admin, manajemen tiket HITL,
pemformatan SSE streaming, serta pengumpulan hasil eksekusi (DRY).
"""

from __future__ import annotations

import hmac
import json
import os
import time
import uuid
from typing import Any

from fastapi import Header, HTTPException

# ---------------------------------------------------------------------------
# Otentikasi Admin
# ---------------------------------------------------------------------------


def accepted_secrets() -> list[str]:
    """Konvensi TASK-051: MCP_WEBHOOK_SECRET (baru) atau WEBHOOK_SECRET (legacy)."""
    return [s for s in (os.getenv("MCP_WEBHOOK_SECRET"), os.getenv("WEBHOOK_SECRET")) if s]


def secret_valid(provided: str | None) -> bool:
    """Verifikasi token terhadap secret di environment menggunakan perbandingan konstan."""
    if not provided:
        return False
    return any(hmac.compare_digest(provided, s) for s in accepted_secrets())


def verify_admin_auth(
    authorization: str | None = Header(None),
    x_admin_token: str | None = Header(None),
    x_webhook_secret: str | None = Header(None),
) -> bool:
    """FastAPI Dependency untuk verifikasi otentikasi admin.

    Menerima Bearer token, X-Admin-Token, atau X-Webhook-Secret.
    Menolak token literal hardcoded (Audit P0-3) dan melempar HTTPException(401)
    jika tidak valid.
    """
    token = None
    if authorization and authorization.lower().startswith("bearer "):
        token = authorization[7:].strip()
    elif x_admin_token:
        token = x_admin_token.strip()
    elif x_webhook_secret:
        token = x_webhook_secret.strip()

    if not token or not secret_valid(token):
        raise HTTPException(status_code=401, detail="Akses Ditolak: Kredensial Admin Tidak Valid")
    return True


# ---------------------------------------------------------------------------
# Penyimpanan & Helper Tiket Human-in-the-Loop (HITL)
# ---------------------------------------------------------------------------

PENDING_HITL_TICKETS: dict[str, dict[str, Any]] = {}
HITL_TICKET_TTL_SEC: int = 600  # tiket kedaluwarsa 10 menit (Audit Fase 1, P1-6)
HITL_TICKET_MAX_ENTRIES: int = 100  # batas jumlah tiket agar memori tidak bocor


def prune_expired_tickets() -> None:
    """Buang tiket HITL yang kedaluwarsa dan jaga agar penyimpanan terbatas (P1-6)."""
    now = time.time()
    expired = [
        tid
        for tid, t in PENDING_HITL_TICKETS.items()
        if now - t.get("created_at", 0) > HITL_TICKET_TTL_SEC
    ]
    for tid in expired:
        PENDING_HITL_TICKETS.pop(tid, None)

    # Jaring pengaman: bila masih melebihi batas, buang yang paling lama.
    overflow = len(PENDING_HITL_TICKETS) - HITL_TICKET_MAX_ENTRIES
    if overflow > 0:
        oldest_first = sorted(
            PENDING_HITL_TICKETS.items(), key=lambda kv: kv[1].get("created_at", 0)
        )
        for tid, _ in oldest_first[:overflow]:
            PENDING_HITL_TICKETS.pop(tid, None)


def issue_hitl_ticket(
    command: str,
    cwd: str | None = None,
    desc: str = "",
    user_id: str | None = None,
) -> str:
    """Buat dan daftarkan tiket tindakan HITL baru (Audit Fase 2 DRY)."""
    prune_expired_tickets()
    ticket_id = f"ACT-{int(time.time())}-{uuid.uuid4().hex[:6].upper()}"
    PENDING_HITL_TICKETS[ticket_id] = {
        "ticket_id": ticket_id,
        "command": command,
        "cwd": cwd,
        "created_at": time.time(),
        "created_by": (user_id or "unknown").lower(),
        "desc": desc,
    }
    return ticket_id


# ---------------------------------------------------------------------------
# Helper Eksekusi & Streaming SSE (DRY)
# ---------------------------------------------------------------------------


def collect_result(events: list[dict[str, Any]]) -> dict[str, Any]:
    """Gabungkan daftar event stream sandbox menjadi satu hasil tunggal (Audit Fase 1, P1-1/P1-2).

    Urutan resolusi exit_code:
      1. Event `done` (eksekusi normal) — sumber utama.
      2. Event `error` (termasuk timeout, exit_code=124) — cadangan.
      3. Tanpa keduanya -> exit_code=1 & success=False.
    """
    stdout = "".join(e.get("text", "") for e in events if e.get("type") == "stdout")
    stderr = "".join(
        e.get("text", "") for e in events if e.get("type") in ("stderr", "error")
    )
    done_event = next((e for e in events if e.get("type") == "done"), None)
    err_event = next((e for e in events if e.get("type") == "error"), None)

    if done_event is not None:
        exit_code = done_event.get("exit_code", 0)
        duration_ms = float(done_event.get("duration_ms", 0.0))
    elif err_event is not None:
        exit_code = err_event.get("exit_code", 1)
        duration_ms = float(err_event.get("duration_ms", 0.0))
    else:
        exit_code, duration_ms = 1, 0.0

    return {
        "stdout": stdout,
        "stderr": stderr,
        "exit_code": exit_code,
        "duration_ms": round(duration_ms, 2),
        "success": exit_code == 0,
    }


def sse_chunk(chat_id: str, content: str) -> str:
    """Format satu potongan event SSE kompatibel OpenAI (Audit Fase 2 DRY)."""
    chunk = {
        "id": chat_id,
        "object": "chat.completion.chunk",
        "choices": [{"delta": {"content": content}}],
    }
    return f"data: {json.dumps(chunk)}\n\n"
