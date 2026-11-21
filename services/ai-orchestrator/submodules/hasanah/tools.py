"""
Toolset Terisolasi untuk Sub-Modul Hasanah Bot (GHS).
Hanya memuat perkakas komunitas warga RT, ronda, iuran, pengumuman, dan AD/ART GHS.
DILARANG memuat perkakas regulasi/doktrin kedinasan Kemendagri (Zero-Leakage).
"""

import datetime
from shared.tool_adapter import hybrid_tool as tool, to_maf_tools
from rbac import USER_SEGMENTS
from mcp_tools import (
    search_web,
    summarize_url,
    get_group_members,
    get_recent_messages,
    sync_ghs_document,
    get_ghs_dues,
    update_ghs_dues,
    get_ronda_schedule,
    update_ghs_ronda,
    get_ghs_announcements,
    add_ghs_announcement,
    sync_supabase_to_ghs,
    search_ghs_rules,
    check_cron_jobs,
)
from .prompts import detect_ghs_rules_keywords


@tool
def get_current_time() -> str:
    """Mendapatkan informasi jam, tanggal, dan waktu saat ini secara real-time."""
    return datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def get_hasanah_tools(effective_user_id: str, sender_name: str = None, last_user_msg: str = "") -> list:
    """Mengembalikan daftar perkakas MAF HybridFunctionTool yang diizinkan untuk sesi Hasanah Bot."""
    raw_seg = USER_SEGMENTS.get(effective_user_id, "ghs")
    user_segment = raw_seg.get("segment", "ghs") if isinstance(raw_seg, dict) else raw_seg

    is_ghs_admin = (
        user_segment == "superadmin"
        or "rt" in (sender_name or "").lower()
        or "628999999999" in (effective_user_id or "")
    )

    tools = [
        get_current_time,
        search_web,
        summarize_url,
        get_group_members,
        get_recent_messages,
        get_ghs_dues,
        get_ronda_schedule,
        get_ghs_announcements,
    ]

    if is_ghs_admin:
        tools.extend([
            check_cron_jobs,
            update_ghs_dues,
            update_ghs_ronda,
            add_ghs_announcement,
            sync_supabase_to_ghs,
            sync_ghs_document,
        ])

    if detect_ghs_rules_keywords(last_user_msg) or is_ghs_admin:
        if search_ghs_rules not in tools:
            tools.append(search_ghs_rules)

    return to_maf_tools(tools)


get_hasanah_maf_tools = get_hasanah_tools
