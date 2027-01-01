"""Grounding konteks, deteksi tumpang tindih, & dekomposisi gagasan multi-domain."""
from __future__ import annotations

import logging
import re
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

_CODING_HINTS = (
    "kode",
    "coding",
    "refactor",
    "bug",
    "fitur",
    "endpoint",
    "unit test",
    "pytest",
    "cargo",
    "patch",
    "git ",
    "rust",
    "python",
    "typescript",
)

_WEB_HINTS = (
    "http://",
    "https://",
    "website",
    "situs",
    "scrape",
    "crawl",
    "pantau web",
)

_URL_RE = re.compile(r"https?://[^\s<>\"']+", re.I)


def _extract_keywords(text: str) -> set[str]:
    return {
        tok
        for tok in re.findall(r"[a-z0-9]{4,}", (text or "").lower())
        if tok not in {"yang", "untuk", "dengan", "dari", "pada", "dalam", "atau", "akan"}
    }


def find_related_active_goals(
    raw_idea: str,
    title: str,
    existing_goals: List[Any],
    *,
    exclude_goal_id: Optional[str] = None,
) -> List[Dict[str, str]]:
    """Deteksi goal aktif lain yang berpotensi tumpang tindih topik."""
    target_kw = _extract_keywords(f"{title} {raw_idea}")
    if len(target_kw) < 2:
        return []
    related: List[Dict[str, str]] = []
    for g in existing_goals:
        gid = getattr(g, "id", None)
        if not gid or gid == exclude_goal_id:
            continue
        status = getattr(getattr(g, "status", None), "value", str(getattr(g, "status", "")))
        if status in {"completed", "cancelled", "parked"}:
            continue
        g_kw = _extract_keywords(f"{getattr(g, 'title', '')} {getattr(g, 'raw_idea', '')}")
        if len(target_kw & g_kw) >= 2:
            related.append({"id": str(gid), "title": str(getattr(g, "title", "")), "status": status})
    return related[:5]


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
    related_active_goals: Optional[List[Dict[str, str]]] = None,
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
        "related_active_goals": related_active_goals or [],
        "degraded_sources": degraded_sources,
        "fully_grounded": len(degraded_sources) == 0,
    }


def _is_legal_office_workflow(raw_idea: str) -> bool:
    lowered = raw_idea.lower()
    return any(hint in lowered for hint in _REGULATION_HINTS)


def _is_coding_workflow(raw_idea: str) -> bool:
    lowered = raw_idea.lower()
    return any(hint in lowered for hint in _CODING_HINTS)


def _is_web_research_workflow(raw_idea: str) -> bool:
    lowered = raw_idea.lower()
    return any(hint in lowered for hint in _WEB_HINTS)


def decompose_goal(
    title: str,
    raw_idea: str,
    grounding: Dict[str, Any],
) -> Dict[str, Any]:
    """Pecah gagasan menjadi sub-tugas terstruktur sesuai domain dengan dependensi & HITL gate."""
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
    elif _is_coding_workflow(raw_idea):
        steps = [
            {
                "step_order": 1,
                "title": "Pemetaan Berkas & Struktur Kode (Octofs)",
                "description": f"Pindai pohon direktori dan kode terkait untuk: {title}",
                "target_server": "fs",
                "suggested_tool": "octofs_tree",
                "category": "io",
                "risk_level": "low",
                "requires_human_review": False,
                "depends_on_steps": [],
                "payload": {"path": ".", "max_depth": 2},
            },
            {
                "step_order": 2,
                "title": "Implementasi & Verifikasi Lint/Test Awal",
                "description": raw_idea[:500],
                "target_server": "core",
                "suggested_tool": "run_lint",
                "category": "general",
                "risk_level": risk_level,
                "requires_human_review": False,
                "depends_on_steps": [1],
                "payload": {"goal_title": title},
            },
            {
                "step_order": 3,
                "title": "Eksekusi Pengujian Otomatis",
                "description": f"Jalankan test suite relevan untuk memverifikasi perubahan: {title}",
                "target_server": "core",
                "suggested_tool": "run_tests",
                "category": "io",
                "risk_level": "low",
                "requires_human_review": False,
                "depends_on_steps": [2],
                "payload": {"targets": ["tests"]},
            },
            {
                "step_order": 4,
                "title": "Tinjauan Manusia Sebelum Commit",
                "description": "Konfirmasi diff dan hasil pengujian sebelum commit/finalisasi.",
                "target_server": "orchestrator",
                "suggested_tool": None,
                "category": "hitl",
                "risk_level": risk_level,
                "requires_human_review": True,
                "depends_on_steps": [3],
                "resume_trigger": {"type": "human_approval"},
                "payload": {"gate": "code_review"},
            },
        ]
    elif _is_web_research_workflow(raw_idea):
        url_match = _URL_RE.search(raw_idea)
        target_url = url_match.group(0) if url_match else ""
        steps = [
            {
                "step_order": 1,
                "title": "Pengambilan Konten Web Terproteksi SSRF",
                "description": f"Ambil dan bersihkan konten halaman web untuk: {title}",
                "target_server": "core",
                "suggested_tool": "rust_scrape_url" if target_url else "http_request",
                "category": "io",
                "risk_level": "low",
                "requires_human_review": False,
                "depends_on_steps": [],
                "payload": {"url": target_url} if target_url else {"query": raw_idea[:300]},
            },
            {
                "step_order": 2,
                "title": "Validasi Silang Knowledge Base Internal",
                "description": "Bandingkan temuan web pasif dengan knowledge proyek.",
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
                "title": "Simpan Ringkasan Riset ke LTM",
                "description": f"Catat ringkasan terverifikasi ke Long Term Memory: {title}",
                "target_server": "memory",
                "suggested_tool": "ltm_save",
                "category": "general",
                "risk_level": "low",
                "requires_human_review": False,
                "depends_on_steps": [2],
                "payload": {"summary_target": title},
            },
        ]
    else:
        routing = triage.get("routing") or {}
        target_server = str(routing.get("target_server") or "core")
        suggested_list = triage.get("suggested_tools") or []
        chosen_tool = str(suggested_list[0]) if suggested_list else None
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
                "suggested_tool": chosen_tool,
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
