"""Grounding konteks & dekomposisi gagasan menjadi sub-tugas terstruktur."""
from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional

import httpx

from apps.task_manager.config import settings

logger = logging.getLogger(__name__)

_REGULATION_HINTS = (
    "regulasi",
    "peraturan",
    "uu ",
    "undang-undang",
    "pp ",
    "permendagri",
    "naskah dinas",
    "nota dinas",
    "surat dinas",
    "telaahan",
    "dim ",
    "hukum",
)


async def _call_modular_tool(
    client: httpx.AsyncClient,
    base_url: str,
    server_name: str,
    tool: str,
    payload: Dict[str, Any],
) -> Dict[str, Any]:
    """Panggil endpoint POST /tools/call pada modular MCP server secara aman."""
    try:
        resp = await client.post(
            f"{base_url.rstrip('/')}/tools/call",
            json={"tool": tool, "payload": payload},
        )
        if resp.status_code >= 400:
            return {
                "ok": False,
                "server": server_name,
                "error": f"HTTP {resp.status_code}",
            }
        body = resp.json()
        if not body.get("success", False):
            return {
                "ok": False,
                "server": server_name,
                "error": body.get("error") or "tool call unsuccessful",
            }
        return {"ok": True, "server": server_name, "data": body.get("data")}
    except Exception as exc:  # noqa: BLE001
        logger.debug("Grounding call ke %s gagal: %s", server_name, exc)
        return {"ok": False, "server": server_name, "error": str(exc)}


async def gather_grounding_context(
    raw_idea: str,
    namespace: str,
    *,
    http_client: Optional[httpx.AsyncClient] = None,
) -> Dict[str, Any]:
    """Kumpulkan konteks awal dari knowledge, memory, skills, dan decision server."""
    owns_client = http_client is None
    client = http_client or httpx.AsyncClient(timeout=settings.http_timeout_seconds)
    degraded_sources: List[Dict[str, str]] = []

    try:
        knowledge_res = await _call_modular_tool(
            client,
            settings.knowledge_url,
            "knowledge",
            "knowledge_search",
            {"query": raw_idea[:300], "limit": 5},
        )
        memory_res = await _call_modular_tool(
            client,
            settings.memory_url,
            "memory",
            "ltm_search",
            {"query": raw_idea[:300], "namespace": namespace, "limit": 5},
        )
        skills_res = await _call_modular_tool(
            client,
            settings.skills_url,
            "skills",
            "skill_recall",
            {"query": raw_idea[:300], "limit": 3},
        )
        decision_res = await _call_modular_tool(
            client,
            settings.decision_url,
            "decision",
            "decision_classify",
            {"task": raw_idea[:500]},
        )
    finally:
        if owns_client:
            await client.aclose()

    for res in (knowledge_res, memory_res, skills_res, decision_res):
        if not res.get("ok"):
            degraded_sources.append(
                {"server": res["server"], "reason": res.get("error", "unreachable")}
            )

    decision_data = decision_res.get("data") if decision_res.get("ok") else {}
    if not isinstance(decision_data, dict):
        decision_data = {}

    return {
        "knowledge_hits": knowledge_res.get("data") if knowledge_res.get("ok") else None,
        "memory_hits": memory_res.get("data") if memory_res.get("ok") else None,
        "skill_hits": skills_res.get("data") if skills_res.get("ok") else None,
        "decision_triage": decision_data,
        "degraded_sources": degraded_sources,
        "fully_grounded": len(degraded_sources) == 0,
    }


def _is_legal_office_workflow(raw_idea: str) -> bool:
    lowered = raw_idea.lower()
    return any(hint in lowered for hint in _REGULATION_HINTS)


def decompose_goal(
    title: str,
    raw_idea: str,
    grounding: Dict[str, Any],
) -> Dict[str, Any]:
    """Pecah gagasan menjadi sub-tugas terstruktur dengan dependensi & HITL gate."""
    triage = grounding.get("decision_triage") or {}
    risk_level = str(triage.get("risk_level") or "medium")
    priority_band = str(triage.get("priority_band") or "medium")

    if _is_legal_office_workflow(raw_idea):
        steps: List[Dict[str, Any]] = [
            {
                "step_order": 1,
                "title": "Riset & Inventarisasi Regulasi Terkait",
                "description": f"Telusuri regulasi, preseden, dan basis pengetahuan untuk: {title}",
                "target_server": "legal",
                "suggested_tool": "vane_legal_search",
                "category": "io",
                "risk_level": "low",
                "requires_human_review": False,
                "depends_on_steps": [],
                "payload": {"query": raw_idea[:400]},
            },
            {
                "step_order": 2,
                "title": "Sintesis Konteks Internal & LTM",
                "description": "Padukan hasil riset regulasi dengan catatan historis dan SOP internal.",
                "target_server": "knowledge",
                "suggested_tool": "knowledge_search",
                "category": "io",
                "risk_level": "low",
                "requires_human_review": False,
                "depends_on_steps": [1],
                "payload": {"query": title},
            },
            {
                "step_order": 3,
                "title": "Validasi Kerangka & Persetujuan Pimpinan/Pengguna",
                "description": "Tinjau poin substansi sebelum menyusun naskah dinas final.",
                "target_server": "orchestrator",
                "suggested_tool": None,
                "category": "hitl",
                "risk_level": risk_level,
                "requires_human_review": True,
                "depends_on_steps": [2],
                "resume_trigger": {"type": "human_approval"},
                "payload": {"gate": "outline_review"},
            },
            {
                "step_order": 4,
                "title": "Penyusunan Draf Naskah Dinas / Telaahan",
                "description": f"Susun draf dokumen resmi sesuai tata naskah dinas untuk: {title}",
                "target_server": "office",
                "suggested_tool": "generate_nota_dinas",
                "category": "llm",
                "risk_level": "medium",
                "requires_human_review": True,
                "depends_on_steps": [3],
                "payload": {"topic": title},
            },
        ]
    else:
        routing = triage.get("routing") or {}
        target_server = str(routing.get("target_server") or "core")
        steps = [
            {
                "step_order": 1,
                "title": "Klarifikasi & Pengumpulan Konteks",
                "description": f"Kumpulkan data pendukung dan prasyarat untuk gagasan: {title}",
                "target_server": "knowledge",
                "suggested_tool": "knowledge_search",
                "category": "io",
                "risk_level": "low",
                "requires_human_review": False,
                "depends_on_steps": [],
                "payload": {"query": raw_idea[:400]},
            },
            {
                "step_order": 2,
                "title": "Eksekusi Rencana Utama",
                "description": raw_idea[:500],
                "target_server": target_server,
                "suggested_tool": None,
                "category": "general",
                "risk_level": risk_level,
                "requires_human_review": bool(triage.get("requires_human_review", True)),
                "depends_on_steps": [1],
                "payload": {"goal_title": title},
            },
            {
                "step_order": 3,
                "title": "Verifikasi Hasil & Ringkasan",
                "description": f"Verifikasi keluaran dan laporkan ringkasan penyelesaian untuk: {title}",
                "target_server": "memory",
                "suggested_tool": "ltm_save",
                "category": "general",
                "risk_level": "low",
                "requires_human_review": False,
                "depends_on_steps": [2],
                "payload": {"summary_target": title},
            },
        ]

    return {
        "priority_band": priority_band,
        "risk_level": risk_level,
        "steps": steps,
    }
