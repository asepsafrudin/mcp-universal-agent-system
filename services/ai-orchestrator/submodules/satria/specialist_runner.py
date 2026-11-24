"""
Runner & Hard-Lock RBAC untuk Specialist MAF Agents di Sub-Modul Satria Bot.
Hanya mengizinkan 1 akun superadmin tunggal (191022999048285@lid) dan
hanya 4 specialist agent ter-whitelist:
- legal_drafting
- legal_counsel
- nd_laporan
- memory
"""

from __future__ import annotations

import logging
import sys
from contextvars import ContextVar
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from mcp_tools import (
    extract_durable_memory,
    generate_docx_from_response,
    get_disposisi_status,
    get_meeting_agenda,
    list_durable_memory,
    list_knowledge_namespaces,
    re_embed_null_memories,
    save_ltm_memory,
    search_ltm_memory,
    search_mcp_knowledge,
    search_regulation_sql,
    search_web,
    search_whatsapp_memory,
    summarize_url,
)
from shared.llm_provider import get_llm
from shared.maf_harness import HumanMessage
from shared.tool_adapter import hybrid_tool as tool, run_maf_agent_with_failover, to_maf_tools

logger = logging.getLogger("satria.specialist_runner")

# Hard-lock 1 akun superadmin tunggal (Asep PUU WhatsApp LID)
ALLOWED_SUPERADMIN_ID = "191022999048285@lid"

# ContextVar per-request untuk double-gate otorisasi saat tool dipanggil oleh LLM
_CALLER_CTX: ContextVar[Tuple[str, str, str]] = ContextVar(
    "satria_specialist_caller_ctx",
    default=("", "", "wa-specialist"),
)


def set_specialist_caller_context(
    user_segment: str,
    effective_user_id: str,
    task_id: str = "wa-specialist",
) -> None:
    """Mengatur konteks pemanggil aktif sebelum eksekusi SatriaBotAgent."""
    _CALLER_CTX.set((user_segment or "", effective_user_id or "", task_id or "wa-specialist"))


def is_authorized_superadmin(user_segment: str, effective_user_id: str) -> bool:
    """Double-gate: wajib segmen superadmin DAN ID akun persis ALLOWED_SUPERADMIN_ID."""
    return user_segment == "superadmin" and effective_user_id == ALLOWED_SUPERADMIN_ID


def _load_legal_persona_prompt(persona_key: str, fallback: str) -> str:
    """Memuat instruksi persona hukum kanonik dari DynamicPromptBuilder jika tersedia."""
    mcp_root = str(Path(__file__).resolve().parents[4])
    if mcp_root not in sys.path:
        sys.path.insert(0, mcp_root)
    try:
        from core.agent_framework.prompt_builder import DynamicPromptBuilder

        return DynamicPromptBuilder.build_legal_persona_prompt(persona_key=persona_key)
    except Exception as exc:
        logger.debug("Fallback instruksi persona %s: %s", persona_key, exc)
        return fallback


def _get_optional_legal_tools() -> List[Any]:
    try:
        from .tools import legal_analyze_dependencies_tool, legal_evaluate_doctrine_tool

        return [t for t in (legal_evaluate_doctrine_tool, legal_analyze_dependencies_tool) if t is not None]
    except Exception:
        return []


ALLOWED_SPECIALIST_AGENTS: Dict[str, Dict[str, Any]] = {
    "legal_drafting": {
        "display_name": "LegislativeDrafterAgent (Perancang PUU Ahli Madya)",
        "description": "Perancang peraturan perundang-undangan: draf norma/pasal, evaluasi doktrin, dependensi regulasi, dan riset UU/Permendagri.",
        "persona_key": "PERANCANG_PUU_AHLI_MADYA",
        "fallback_instructions": (
            "Anda adalah Perancang Peraturan Perundang-undangan Ahli Madya (Ditjen Bina Bangda Kemendagri). "
            "Susun draf norma, matriks DIM, dan analisis harmonisasi berdasarkan UU 23/2014 serta UU 12/2011 jo. UU 13/2022. "
            "Gunakan tool regulasi yang tersedia sebelum menyimpulkan."
        ),
    },
    "legal_counsel": {
        "display_name": "LegalCounselAgent (Analis Hukum Ahli Madya)",
        "description": "Analis hukum: telaah hukum, pendapat hukum (legal opinion), analisis implikasi yuridis, dan riset regulasi.",
        "persona_key": "ANALIS_HUKUM_AHLI_MADYA",
        "fallback_instructions": (
            "Anda adalah Analis Hukum Ahli Madya (Ditjen Bina Bangda Kemendagri). "
            "Lakukan telaah yuridis objektif berbasis hierarki PUU, yurisprudensi, dan hasil pencarian tool regulasi."
        ),
    },
    "nd_laporan": {
        "display_name": "NaskahDinasLaporanAgent (Spesialis Naskah Dinas & Laporan)",
        "description": "Penyusunan Nota Dinas, Surat Dinas, laporan pimpinan, rekap agenda rapat, disposisi, dan ekspor dokumen DOCX.",
        "persona_key": None,
        "fallback_instructions": (
            "Anda adalah Spesialis Naskah Dinas & Laporan Ditjen Bina Bangda Kemendagri (Permendagri 1/2023). "
            "Bantu menyusun draf Nota Dinas, laporan eksekutif, ringkasan agenda/disposisi, dan dokumen DOCX bila diminta."
        ),
    },
    "memory": {
        "display_name": "MemoryKnowledgeAgent (Memory & Knowledge Manager)",
        "description": "Pengelolaan Long-Term Memory (LTM), durable memory, pencarian riwayat WhatsApp, dan inspeksi namespace knowledge.",
        "persona_key": None,
        "fallback_instructions": (
            "Anda adalah Memory & Knowledge Manager ekosistem MCP Unified. "
            "Kelola penyimpanan dan pencarian LTM, durable memory, serta knowledge namespaces sesuai isolasi namespace (dilarang namespace 'default')."
        ),
    },
}


def _build_specialist_tools(agent_name: str) -> List[Any]:
    if agent_name in ("legal_drafting", "legal_counsel"):
        tools: List[Any] = [
            search_regulation_sql,
            search_mcp_knowledge,
            search_web,
            summarize_url,
        ]
        tools.extend(_get_optional_legal_tools())
        try:
            from mcp_bridge import get_dynamic_mcp_tools
            existing_names = {getattr(t, "name", "") for t in tools}
            for dt in get_dynamic_mcp_tools(user_segment="kantor"):
                if dt.name.startswith(("vane_", "legal_")) and dt.name not in existing_names:
                    tools.append(dt)
                    existing_names.add(dt.name)
        except Exception as exc:
            logger.debug("Gagal memuat dynamic Vane/Legal tools untuk specialist: %s", exc)
        return tools

    if agent_name == "nd_laporan":
        return [
            generate_docx_from_response,
            get_meeting_agenda,
            get_disposisi_status,
            search_mcp_knowledge,
            search_regulation_sql,
        ]

    if agent_name == "memory":
        return [
            save_ltm_memory,
            search_ltm_memory,
            extract_durable_memory,
            list_durable_memory,
            search_whatsapp_memory,
            search_mcp_knowledge,
            list_knowledge_namespaces,
            re_embed_null_memories,
        ]

    return []


def _build_specialist_instructions(agent_name: str) -> str:
    spec = ALLOWED_SPECIALIST_AGENTS[agent_name]
    persona_key = spec.get("persona_key")
    fallback = spec["fallback_instructions"]
    if persona_key:
        return _load_legal_persona_prompt(persona_key, fallback)
    return fallback


async def execute_specialist_agent(
    agent_name: str,
    task_prompt: str,
    user_segment: str,
    effective_user_id: str,
    task_id: str = "wa-specialist",
) -> str:
    """
    Menjalankan specialist agent ter-whitelist dengan verifikasi hard-lock 1 akun superadmin.
    """
    normalized_agent = (agent_name or "").strip().lower()

    if not is_authorized_superadmin(user_segment, effective_user_id):
        logger.warning(
            "[AUDIT] Tolak akses specialist agent='%s' untuk segment='%s' user='%s'",
            normalized_agent,
            user_segment,
            effective_user_id,
        )
        return (
            "[DITOLAK] Akses specialist agent dikunci khusus untuk 1 akun superadmin terdaftar."
        )

    if normalized_agent not in ALLOWED_SPECIALIST_AGENTS:
        logger.warning(
            "[AUDIT] Tolak specialist agent non-whitelist='%s' dari user='%s'",
            normalized_agent,
            effective_user_id,
        )
        allowed_list = ", ".join(sorted(ALLOWED_SPECIALIST_AGENTS.keys()))
        return f"[DITOLAK] Agent '{agent_name}' tidak ada dalam whitelist. Pilihan tersedia: {allowed_list}."

    cleaned_prompt = (task_prompt or "").strip()
    if not cleaned_prompt:
        return "[ERROR] task_prompt tidak boleh kosong."

    llm = get_llm(role="complex", platform="whatsapp")
    if not llm:
        return "[ERROR] Provider LLM sedang tidak tersedia (Mode Offline)."

    spec = ALLOWED_SPECIALIST_AGENTS[normalized_agent]
    instructions = _build_specialist_instructions(normalized_agent)
    specialist_tools = to_maf_tools(_build_specialist_tools(normalized_agent))

    logger.info(
        "[AUDIT] Eksekusi specialist agent='%s' (%s) oleh user='%s' task_id='%s'",
        normalized_agent,
        spec["display_name"],
        effective_user_id,
        task_id,
    )

    response_text, executed_tools = await run_maf_agent_with_failover(
        llm=llm,
        agent_name=spec["display_name"],
        instructions=instructions,
        messages_history=[HumanMessage(content=cleaned_prompt)],
        tools=specialist_tools,
        max_iterations=8,
        task_id=task_id,
        agent_id=effective_user_id,
    )
    tools_info = f"\n_(Tools dipakai: {', '.join(executed_tools)})_" if executed_tools else ""
    return f"[{spec['display_name']}]\n{response_text}{tools_info}"


@tool
def list_specialist_agents() -> str:
    """Menampilkan daftar specialist agent server yang ter-whitelist (khusus akun superadmin tunggal)."""
    user_segment, effective_user_id, _ = _CALLER_CTX.get()
    if not is_authorized_superadmin(user_segment, effective_user_id):
        return "[DITOLAK] Akses specialist agent dikunci khusus untuk 1 akun superadmin terdaftar."

    lines = ["Daftar Specialist Agent Ter-Whitelist:"]
    for key, spec in ALLOWED_SPECIALIST_AGENTS.items():
        lines.append(f"- `{key}`: {spec['display_name']} — {spec['description']}")
    return "\n".join(lines)


@tool
async def run_specialist_agent(agent_name: str, task_prompt: str) -> str:
    """
    Menjalankan specialist agent ter-whitelist di server (khusus akun superadmin tunggal).
    agent_name wajib salah satu dari: 'legal_drafting', 'legal_counsel', 'nd_laporan', 'memory'.
    """
    user_segment, effective_user_id, task_id = _CALLER_CTX.get()
    return await execute_specialist_agent(
        agent_name=agent_name,
        task_prompt=task_prompt,
        user_segment=user_segment,
        effective_user_id=effective_user_id,
        task_id=task_id,
    )


def get_specialist_tools(user_segment: str, effective_user_id: str) -> List[Any]:
    """Mengembalikan tool specialist agent hanya jika pemanggil lolos hard-lock superadmin tunggal."""
    if not is_authorized_superadmin(user_segment, effective_user_id):
        return []
    return [list_specialist_agents, run_specialist_agent]
