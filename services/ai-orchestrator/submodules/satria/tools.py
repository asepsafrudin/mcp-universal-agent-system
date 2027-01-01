"""
Toolset & Role-Based Gating untuk Sub-Modul Satria Bot.
Mengelola akses perkakas regulasi, doktrin hukum, naskah dinas, perkantoran, dan superadmin.
"""

import asyncio
import datetime
import re
from shared.tool_adapter import hybrid_tool as tool, to_maf_tools
from mcp_bridge import MCP_DOMAIN_PREFIXES, get_dynamic_mcp_tools, get_mcp_transport_tools
from mcp_tools import (
    search_mcp_knowledge,
    list_synced_contacts,
    save_ltm_memory,
    search_ltm_memory,
    search_whatsapp_memory,
    get_group_members,
    find_contact_by_name,
    search_web,
    summarize_url,
    search_social_media,
    get_recent_messages,
    sync_contacts,
    get_backend_status,
    extract_durable_memory,
    list_durable_memory,
    ingest_knowledge,
    list_knowledge_namespaces,
    re_embed_null_memories,
    get_ghs_dues,
    get_ghs_dues_detail,
    get_ronda_schedule,
    get_ghs_announcements,
    add_ghs_announcement,
    get_meeting_agenda,
    get_disposisi_status,
    get_daftar_surat_masuk_puu,
    get_daftar_surat_masuk_ula,
    check_cron_jobs,
    manage_family_reminders,
    get_family_location,
    sync_supabase_to_ghs,
    search_ghs_rules,
    search_regulation_sql,
    read_web_url,
    generate_docx_from_response,
    send_email_via_mcp,
)
from submodules.hasanah.prompts import detect_ghs_rules_keywords
from .prompts import (
    detect_regulation_keywords,
    detect_memory_keywords,
    detect_knowledge_keywords,
    detect_kantor_keywords,
    detect_keluarga_keywords,
    detect_contact_keywords,
    detect_document_keywords,
    detect_email_keywords,
)
from .specialist_runner import get_specialist_tools
from .task_manager_bridge import get_task_manager_tools

try:
    from mcp_tools import legal_evaluate_doctrine_tool, legal_analyze_dependencies_tool
except ImportError:
    try:
        from shared.tool_adapter import hybrid_tool as _lc_tool
        from servers.legal.tools.bphn_tools import LegalEvaluateBphn6DTool
        from servers.legal.tools.verification_tools import LegalVerifyHierarchyTool

        _bphn_tool_instance = LegalEvaluateBphn6DTool()
        _hier_tool_instance = LegalVerifyHierarchyTool()

        @_lc_tool
        def legal_evaluate_doctrine_tool(
            regulation_title: str, regulation_text: str, regulation_type: str = "perda"
        ) -> str:
            """Evaluasi produk hukum (Perda/Permen/Inpres/SK) berdasarkan Standar 6 Dimensi BPHN Kemenkumham."""
            loop = asyncio.new_event_loop()
            try:
                res = loop.run_until_complete(
                    _bphn_tool_instance.execute({
                        "title": regulation_title,
                        "text": regulation_text,
                        "naskah_text": regulation_text,
                    })
                )
                return str(res.data if res.success else res.error)
            finally:
                loop.close()

        @_lc_tool
        def legal_analyze_dependencies_tool(
            regulation_id: str = "", regulation_title: str = "", text: str = ""
        ) -> str:
            """Peta hierarki dependensi regulasi dan audit kesesuaian tata urutan PUU UU 12/2011."""
            loop = asyncio.new_event_loop()
            try:
                res = loop.run_until_complete(
                    _hier_tool_instance.execute({
                        "title": regulation_title,
                        "text": text or regulation_title or regulation_id,
                    })
                )
                return str(res.data if res.success else res.error)
            finally:
                loop.close()

    except Exception as _le:
        print(f"[Satria/LegalTools] ⚠️ Gagal import modular legal tools (non-fatal): {_le}")
        legal_evaluate_doctrine_tool = None
        legal_analyze_dependencies_tool = None


@tool
def get_current_time() -> str:
    """Mendapatkan informasi jam, tanggal, dan waktu saat ini secara real-time."""
    return datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def get_satria_tools(
    user_segment: str,
    last_user_msg: str,
    effective_user_id: str = "",
) -> tuple[list, dict]:
    """
    Menyusun daftar perkakas untuk sesi Satria Bot sesuai user_segment dan kata kunci.
    Mengembalikan (tools_list, flags_dict).
    """
    keyword_detected = detect_regulation_keywords(last_user_msg)
    ghs_rules_detected = False
    memory_detected = False
    knowledge_detected = False
    kantor_detected = False
    keluarga_detected = False
    contact_detected = False

    if user_segment == "superadmin":
        ghs_rules_detected = detect_ghs_rules_keywords(last_user_msg)
        knowledge_detected = detect_knowledge_keywords(last_user_msg)
        keluarga_detected = detect_keluarga_keywords(last_user_msg)
        contact_detected = detect_contact_keywords(last_user_msg)
    if user_segment in ["superadmin", "kantor"]:
        memory_detected = detect_memory_keywords(last_user_msg)
        kantor_detected = detect_kantor_keywords(last_user_msg)

    document_detected = detect_document_keywords(last_user_msg)
    email_detected = detect_email_keywords(last_user_msg)
    url_detected = bool(re.search(r"https?://[^\s<>\"']+", last_user_msg or "", re.IGNORECASE))

    tools = [get_current_time, search_web, summarize_url, search_social_media]
    if user_segment == "superadmin":
        tools.append(get_backend_status)

    try:
        mcp_transport_tools = get_mcp_transport_tools(user_segment=user_segment)
        dynamic_tools = get_dynamic_mcp_tools(
            user_segment=user_segment,
            exclude_prefixes=MCP_DOMAIN_PREFIXES if mcp_transport_tools else (),
        )
        tools.extend(mcp_transport_tools)
        tools.extend(dynamic_tools)
        print(
            f"[Satria/Agent] Loaded {len(dynamic_tools)} dynamic MCP tools (in-process) "
            f"+ {len(mcp_transport_tools)} via MCP stdio for segment='{user_segment}'."
        )
    except Exception as e:
        print(f"[Satria/Agent] Error loading dynamic tools: {e}")

    if user_segment == "superadmin":
        if contact_detected:
            tools.extend([sync_contacts, list_synced_contacts, get_group_members, find_contact_by_name, get_recent_messages])
        if memory_detected:
            tools.extend([save_ltm_memory, search_ltm_memory, extract_durable_memory, list_durable_memory, search_whatsapp_memory])
        if knowledge_detected:
            tools.extend([ingest_knowledge, list_knowledge_namespaces, re_embed_null_memories])
        if kantor_detected:
            tools.extend([get_meeting_agenda, get_disposisi_status, get_daftar_surat_masuk_puu, get_daftar_surat_masuk_ula, check_cron_jobs])
        if keluarga_detected:
            tools.extend([manage_family_reminders, get_family_location])
        if keyword_detected:
            tools.extend([search_regulation_sql, search_mcp_knowledge])
            if legal_evaluate_doctrine_tool:
                tools.append(legal_evaluate_doctrine_tool)
            if legal_analyze_dependencies_tool:
                tools.append(legal_analyze_dependencies_tool)
        if ghs_rules_detected:
            tools.extend([
                get_ghs_dues, get_ghs_dues_detail, get_ronda_schedule,
                get_ghs_announcements, add_ghs_announcement, sync_supabase_to_ghs, search_ghs_rules,
            ])
        if document_detected:
            tools.append(generate_docx_from_response)
        if email_detected:
            tools.append(send_email_via_mcp)
        if url_detected:
            tools.append(read_web_url)
        tools.extend(get_specialist_tools(user_segment=user_segment, effective_user_id=effective_user_id))
        tools.extend(
            get_task_manager_tools(
                user_segment=user_segment,
                last_user_msg=last_user_msg,
                effective_user_id=effective_user_id,
            )
        )
    elif user_segment == "kantor":
        user_unit = ""
        functional_role = ""
        try:
            from rbac import get_unified_profile
            profile = get_unified_profile(effective_user_id) if effective_user_id else None
            if profile:
                user_unit = (getattr(profile, "unit_code", "") or "").upper()
                functional_role = (getattr(profile, "functional_role", "") or "").upper()
        except Exception:
            pass

        kantor_tools = [find_contact_by_name, get_recent_messages, get_meeting_agenda, get_disposisi_status]
        if kantor_detected:
            kantor_tools.append(check_cron_jobs)
        if user_unit == "ULA" or functional_role == "LOKET_ULA":
            kantor_tools.append(get_daftar_surat_masuk_ula)
        elif user_unit == "PUU" or "HUKUM" in functional_role:
            kantor_tools.append(get_daftar_surat_masuk_puu)
        else:
            # Staf umum Ditjen Bina Bangda
            kantor_tools.extend([get_daftar_surat_masuk_puu, get_daftar_surat_masuk_ula])
        tools.extend(kantor_tools)
        if memory_detected:
            tools.extend([search_ltm_memory, list_durable_memory, search_whatsapp_memory])
        if keyword_detected:
            tools.extend([search_regulation_sql, search_mcp_knowledge])
            if legal_evaluate_doctrine_tool:
                tools.append(legal_evaluate_doctrine_tool)
            if legal_analyze_dependencies_tool:
                tools.append(legal_analyze_dependencies_tool)
        if document_detected:
            tools.append(generate_docx_from_response)
        if email_detected:
            tools.append(send_email_via_mcp)
        if url_detected:
            tools.append(read_web_url)
        tools.extend(
            get_task_manager_tools(
                user_segment=user_segment,
                last_user_msg=last_user_msg,
                effective_user_id=effective_user_id,
            )
        )
    elif user_segment == "keluarga":
        tools.extend([
            search_whatsapp_memory, get_group_members, find_contact_by_name, get_recent_messages,
            manage_family_reminders, get_family_location,
        ])

    if keyword_detected and search_mcp_knowledge not in tools:
        tools.append(search_mcp_knowledge)

    flags = {
        "keyword_detected": keyword_detected,
        "ghs_rules_detected": ghs_rules_detected,
        "memory_detected": memory_detected,
        "knowledge_detected": knowledge_detected,
        "kantor_detected": kantor_detected,
        "keluarga_detected": keluarga_detected,
        "contact_detected": contact_detected,
        "document_detected": document_detected,
        "email_detected": email_detected,
        "url_detected": url_detected,
    }
    return to_maf_tools(tools), flags


get_satria_maf_tools = get_satria_tools
