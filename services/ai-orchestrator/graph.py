"""
Compatibility Facade & Unified Entry Point untuk Microsoft Agent Framework (MAF) Orchestrator.
Mendelegasikan eksekusi secara bersih ke:
- submodules.hasanah : untuk warga & petugas Perumahan Griya Hasanah Sukaasih (GHS)
- submodules.satria  : untuk kedinasan Ditjen Bina Bangda Kemendagri, kantor, keluarga, & publik
"""

from typing import Optional
from shared.llm_provider import get_llm, FRONTEND_PERSONAS, _frontend_llm, _real_httpx_clients
from shared.text_utils import (
    _sanitize_message,
    _truncate_prompt,
    is_simple_greeting,
    is_greeting,
    token_manager,
)
from submodules.hasanah.prompts import (
    GHS_RULES_KEYWORDS,
    detect_ghs_rules_keywords,
    build_ghs_rules_injection,
    get_hasanah_persona,
)
from submodules.hasanah.graph import (
    run_hasanah_orchestrator,
    compiled_hasanah_app,
    hasanah_workflow,
)
from submodules.hasanah.router import is_hasanah_context
from submodules.satria.prompts import (
    REGULATION_KEYWORDS,
    detect_regulation_keywords,
    build_regulation_injection,
    detect_memory_keywords,
    detect_knowledge_keywords,
    detect_kantor_keywords,
    detect_keluarga_keywords,
    detect_contact_keywords,
    detect_document_keywords,
    detect_email_keywords,
    apply_ecc_persona,
)
from submodules.satria.graph import (
     SatriaAgentState as AgentState,
    run_satria_orchestrator,
    generate_briefing,
    compiled_satria_app as compiled_app,
    satria_workflow as workflow,
)


async def run_orchestrator(
    user_id: str,
    platform: str,
    message: str,
    sender_id: Optional[str] = None,
    sender_name: Optional[str] = None,
    group_name: Optional[str] = None,
    history: Optional[list] = None,
    conversation_id: Optional[str] = None,
    persona: Optional[str] = None,
) -> str:
    """
    Dispatcher tingkat Graph: merutekan ke run_hasanah_orchestrator bila konteks pengirim/grup
    adalah GHS, atau ke run_satria_orchestrator untuk konteks lainnya.
    """
    if is_hasanah_context(
        user_id=user_id,
        sender_id=sender_id,
        group_name=group_name,
        message=message,
        platform=platform,
    ):
        return await run_hasanah_orchestrator(
            user_id=user_id,
            platform=platform,
            message=message,
            sender_id=sender_id,
            sender_name=sender_name,
            group_name=group_name,
            history=history,
            conversation_id=conversation_id,
        )

    return await run_satria_orchestrator(
        user_id=user_id,
        platform=platform,
        message=message,
        sender_id=sender_id,
        sender_name=sender_name,
        group_name=group_name,
        history=history,
        conversation_id=conversation_id,
        persona=persona,
    )


__all__ = [
    "AgentState",
    "workflow",
    "compiled_app",
    "compiled_hasanah_app",
    "hasanah_workflow",
    "run_orchestrator",
    "run_satria_orchestrator",
    "run_hasanah_orchestrator",
    "generate_briefing",
    "get_llm",
    "FRONTEND_PERSONAS",
    "_frontend_llm",
    "_real_httpx_clients",
    "_sanitize_message",
    "_truncate_prompt",
    "is_simple_greeting",
    "is_greeting",
    "token_manager",
    "REGULATION_KEYWORDS",
    "detect_regulation_keywords",
    "build_regulation_injection",
    "GHS_RULES_KEYWORDS",
    "detect_ghs_rules_keywords",
    "build_ghs_rules_injection",
    "get_hasanah_persona",
    "detect_memory_keywords",
    "detect_knowledge_keywords",
    "detect_kantor_keywords",
    "detect_keluarga_keywords",
    "detect_contact_keywords",
    "detect_document_keywords",
    "detect_email_keywords",
    "apply_ecc_persona",
]
