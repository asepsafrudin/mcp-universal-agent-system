"""Router Sandbox CLI — Layer 5 (Orchestration).

Menangani eksekusi perintah terminal deterministik terisolasi (Superadmin Only)
dan alur persetujuan tindakan berisiko tinggi Human-in-the-Loop (HITL).
RFC-004.
"""

from __future__ import annotations

import time
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from _bootstrap_path import MCP_ROOT
from sandbox_executor import SatriaSandboxExecutor
from routers.common import (
    HITL_TICKET_TTL_SEC,
    PENDING_HITL_TICKETS,
    collect_result,
    issue_hitl_ticket,
    verify_admin_auth,
)

router = APIRouter(prefix="/api/v1/sandbox", tags=["sandbox"])


class SandboxExecPayload(BaseModel):
    command: str = Field(..., min_length=1, max_length=2000)
    cwd: str | None = str(MCP_ROOT)
    timeout_seconds: int | None = 30
    # S1-7: identitas wajib eksplisit (tanpa default superadmin).
    user_id: str | None = None


class HitlConfirmPayload(BaseModel):
    action_ticket_id: str
    command: str
    decision: str = Field(..., pattern="^(approve|reject)$")
    user_id: str | None = None


@router.post("/exec")
async def sandbox_exec(
    payload: SandboxExecPayload,
    _auth: Annotated[bool, Depends(verify_admin_auth)],
) -> dict[str, Any]:
    """Eksekusi perintah terminal deterministik terisolasi (Superadmin Only)."""
    if not payload.user_id or not payload.user_id.strip():
        raise HTTPException(status_code=403, detail="Akses Ditolak: user_id wajib diisi")
    if not SatriaSandboxExecutor.verify_rbac(payload.user_id):
        raise HTTPException(status_code=403, detail="Akses Ditolak: Identitas bukan Superadmin Asep")

    validation = SatriaSandboxExecutor.validate_command(payload.command)
    if not validation.is_valid:
        raise HTTPException(status_code=400, detail=validation.reason)

    if validation.needs_hitl:
        ticket_id = issue_hitl_ticket(
            command=payload.command,
            cwd=payload.cwd,
            desc=validation.hitl_action_desc,
            user_id=payload.user_id,
        )
        return JSONResponse(
            status_code=202,
            content={
                "status": "pending_approval",
                "action_ticket_id": ticket_id,
                "command": payload.command,
                "risk_level": validation.risk_level,
                "hitl_action_desc": validation.hitl_action_desc,
                "message": "Perintah berisiko tinggi memerlukan konfirmasi Human-in-the-Loop.",
            },
        )

    # Jalankan perintah
    events: list[dict[str, Any]] = []
    async for event in SatriaSandboxExecutor.execute_command_stream(
        payload.command, cwd=payload.cwd, timeout_seconds=payload.timeout_seconds or 30
    ):
        events.append(event)

    result = collect_result(events)
    return {
        "success": result["success"],
        "exit_code": result["exit_code"],
        "stdout": result["stdout"],
        "stderr": result["stderr"],
        "duration_ms": result["duration_ms"],
    }


@router.post("/confirm")
async def sandbox_confirm(
    payload: HitlConfirmPayload,
    _auth: Annotated[bool, Depends(verify_admin_auth)],
) -> dict[str, Any]:
    """Konfirmasi tindakan Human-in-the-Loop (Approve / Reject)."""
    # Baca dulu tanpa memutus kepemilikan; tiket hanya dikonsumsi setelah
    # seluruh pemeriksaan lolos (Audit Fase 1, P1-6 — cegah tiket terbakar
    # oleh upaya konfirmasi pihak lain yang ditolak 403).
    ticket = PENDING_HITL_TICKETS.get(payload.action_ticket_id)
    if not ticket:
        raise HTTPException(status_code=404, detail="Tiket tindakan tidak ditemukan atau telah kedaluwarsa.")

    # Tiket berumur > TTL ditolak dan dibuang (Audit Fase 1, P1-6)
    if time.time() - ticket.get("created_at", 0) > HITL_TICKET_TTL_SEC:
        PENDING_HITL_TICKETS.pop(payload.action_ticket_id, None)
        raise HTTPException(status_code=410, detail="Tiket persetujuan kedaluwarsa (lewat 10 menit).")

    # Tiket terikat ke identitas pengaju — sesi lain tidak boleh mengonfirmasi (P1-6).
    # S1-7: identitas kosong tidak lagi dianggap "bebas"; wajib sama dengan pengaju.
    if not payload.user_id or not payload.user_id.strip():
        raise HTTPException(status_code=403, detail="Akses Ditolak: user_id wajib diisi")
    creator = str(ticket.get("created_by", "")).lower()
    requester = payload.user_id.strip().lower()
    if creator not in ("", "unknown") and creator != requester:
        raise HTTPException(status_code=403, detail="Tiket persetujuan milik identitas admin lain.")

    # Lolos semua pemeriksaan -> konsumsi tiket (sekali pakai)
    PENDING_HITL_TICKETS.pop(payload.action_ticket_id, None)

    if payload.decision == "reject":
        return {
            "status": "cancelled",
            "action_ticket_id": payload.action_ticket_id,
            "message": "Tindakan dibatalkan oleh pengguna.",
        }

    # Eksekusi setelah di-approve
    events: list[dict[str, Any]] = []
    async for event in SatriaSandboxExecutor.execute_command_stream(
        ticket["command"], cwd=ticket.get("cwd"), timeout_seconds=45
    ):
        events.append(event)

    result = collect_result(events)
    return {
        "status": "executed",
        "action_ticket_id": payload.action_ticket_id,
        "exit_code": result["exit_code"],
        "stdout": result["stdout"],
        "stderr": result["stderr"],
        "duration_ms": result["duration_ms"],
    }
