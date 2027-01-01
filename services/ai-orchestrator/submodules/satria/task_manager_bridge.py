"""Bridge tool Agentic Task Manager untuk sub-modul Satria Bot (`services/ai-orchestrator`).

Menghubungkan kanal chat (WhatsApp/Telegram) ke `mcp-orchestrator-server` (`:8010`)
dengan penegakan RBAC:
- `superadmin` saja: `tm_capture_goal`, `tm_list_goals`, `tm_resume_task`, `tm_approve_goal`
- Segmen lain (termasuk `kantor`) tidak mendapat tool Task Manager.
- Fail-closed: tanpa `effective_user_id` tool tidak diberikan (tidak ada owner
  bersama/fallback) agar jejak audit HITL selalu terikat ke identitas nyata.
"""
from __future__ import annotations

import json
import logging
import os
from typing import Any, Dict, List

import httpx

from shared.tool_adapter import hybrid_tool as tool

logger = logging.getLogger("satria.task_manager_bridge")

_TASK_KEYWORDS = (
    "task manager",
    "goal",
    "proyek",
    "rencana kerja",
    "jadikan tugas",
    "tangkap gagasan",
    "daftar tugas",
    "status tugas",
    "approve goal",
    "setujui rencana",
    "lanjutkan tugas",
)


def detect_task_manager_keywords(text: str) -> bool:
    lowered = (text or "").lower()
    return any(kw in lowered for kw in _TASK_KEYWORDS)


def _orchestrator_url() -> str:
    return os.getenv("MCP_ORCHESTRATOR_URL", "http://127.0.0.1:8010").rstrip("/")


def _call_orchestrator(tool_name: str, payload: Dict[str, Any]) -> Dict[str, Any]:
    try:
        resp = httpx.post(
            f"{_orchestrator_url()}/tools/call",
            json={"tool": tool_name, "payload": payload},
            timeout=15.0,
        )
        return resp.json()
    except Exception as exc:  # noqa: BLE001
        return {"success": False, "error": str(exc)}


def get_task_manager_tools(
    *,
    user_segment: str,
    last_user_msg: str,
    effective_user_id: str = "",
) -> List[Any]:
    """Kembalikan daftar tool Task Manager sesuai RBAC `user_segment`."""
    if user_segment != "superadmin":
        return []
    if not detect_task_manager_keywords(last_user_msg):
        return []

    owner_default = (effective_user_id or "").strip()
    if not owner_default:
        logger.warning(
            "Tool Task Manager ditahan: segmen superadmin tanpa effective_user_id (fail-closed)"
        )
        return []

    @tool
    def tm_capture_goal(
        title: str,
        raw_idea: str,
        namespace: str = "shared_tech",
        auto_plan: bool = True,
    ) -> str:
        """Tangkap gagasan/tugas baru ke Agentic Task Manager lalu susun rencana & antrean HITL."""
        cap = _call_orchestrator(
            "goal_capture",
            {
                "title": title,
                "raw_idea": raw_idea,
                "owner_id": owner_default,
                "namespace": namespace if namespace != "default" else "shared_tech",
                "source_channel": "whatsapp",
            },
        )
        if not cap.get("success"):
            return f"Gagal menangkap gagasan: {cap.get('error')}"
        goal = cap.get("data") or {}
        goal_id = goal.get("id")
        if auto_plan and goal_id:
            planned = _call_orchestrator(
                "goal_plan",
                {"goal_id": goal_id, "actor": owner_default},
            )
            if planned.get("success"):
                pdata = planned.get("data") or {}
                tasks = pdata.get("tasks") or []
                return (
                    f"Gagasan tersimpan ({goal_id}) dan direncanakan ({len(tasks)} langkah). "
                    "Status: awaiting_approval (menunggu persetujuan HITL)."
                )
        return f"Gagasan tersimpan ke inbox Task Manager: {goal_id}"

    @tool
    def tm_list_goals(status: str = "", limit: int = 10) -> str:
        """Lihat daftar goal aktif/tertunda di Agentic Task Manager."""
        payload: Dict[str, Any] = {"kind": "goals", "limit": max(1, min(limit, 50))}
        if status.strip():
            payload["status"] = status.strip()
        res = _call_orchestrator("task_list", payload)
        if not res.get("success"):
            return f"Gagal memuat daftar goal: {res.get('error')}"
        items = (res.get("data") or {}).get("items") or []
        if not items:
            return "Belum ada goal yang cocok di Task Manager."
        lines = [
            f"- {g.get('id')}: {g.get('title')} [{g.get('status')}, prio={g.get('priority_band')}]"
            for g in items[:15]
        ]
        return "\n".join(lines)

    @tool
    def tm_resume_task(
        event_type: str = "whatsapp_reply",
        goal_id: str = "",
        task_id: str = "",
        reply_text: str = "",
    ) -> str:
        """Bangunkan task berstatus suspended/waiting_human dari balasan atau event eksternal."""
        payload: Dict[str, Any] = {
            "event_type": event_type,
            "actor": owner_default,
            "event_payload": {"message": reply_text[:500]} if reply_text else {},
        }
        if goal_id.strip():
            payload["goal_id"] = goal_id.strip()
        if task_id.strip():
            payload["task_id"] = task_id.strip()
        res = _call_orchestrator("task_resume", payload)
        if not res.get("success"):
            return f"Gagal resume task: {res.get('error')}"
        return json.dumps(res.get("data") or {}, ensure_ascii=False)

    tools: List[Any] = [tm_capture_goal, tm_list_goals, tm_resume_task]

    if user_segment == "superadmin":

        @tool
        def tm_approve_goal(goal_id: str, decision: str = "approve", notes: str = "") -> str:
            """Proses keputusan HITL (approve/revise/park/reject) untuk Goal — khusus superadmin."""
            res = _call_orchestrator(
                "task_approve",
                {
                    "goal_id": goal_id,
                    "decision": decision,
                    "decided_by": owner_default,
                    "notes": notes,
                },
            )
            if not res.get("success"):
                return f"Gagal memproses persetujuan: {res.get('error')}"
            g = (res.get("data") or {}).get("goal") or {}
            return f"Goal {g.get('id')} diperbarui menjadi status '{g.get('status')}'."

        tools.append(tm_approve_goal)

    return tools
