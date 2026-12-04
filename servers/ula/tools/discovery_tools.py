"""
Perkakas Discovery Status Wawancara SOP ULA.

Membaca status sesi wawancara responden ULA dari database ula_discovery.db
dan memberikan ringkasan kemajuan pengumpulan SOP.
"""
from __future__ import annotations

import asyncio
import logging
from pathlib import Path
from typing import Any, Dict

from servers.base import BaseTool, ToolDefinition, ToolParameter, ToolResult, register_tool
from servers.paths import REPO_ROOT_STR

logger = logging.getLogger(__name__)

_DB_PATH = Path(f"{REPO_ROOT_STR}/storage/ula_discovery/ula_discovery.db")


@register_tool
class ULADiscoveryGetStatusTool(BaseTool):
    """Pemeriksaan status wawancara dan pengumpulan SOP ULA-SRIKANDI."""

    @property
    def tool_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="ula_discovery_get_status",
            description=(
                "Membaca status pengumpulan fakta SOP operasional ULA dari database "
                "discovery wawancara SATRIA Bot, mencakup daftar responden, progres topik, "
                "dan status blueprint kompilasi."
            ),
            parameters=[
                ToolParameter(
                    name="include_details",
                    type="boolean",
                    description="Apakah menyertakan rincian topik yang telah diselesaikan responden",
                    required=False,
                    default=True,
                ),
            ],
            returns="JSON berisikan total_sesi, responden_terdaftar, status_kompilasi, dan daftar_sesi",
            examples=['{"include_details": true}'],
        )

    async def execute(self, payload: Dict[str, Any]) -> ToolResult:
        include_details = bool(payload.get("include_details", True))

        if not _DB_PATH.is_file():
            return ToolResult.success({
                "database_tersedia": False,
                "pesan": "Database ula_discovery.db belum ditemukan.",
                "total_sesi": 0,
            })

        def _read_db():
            import sqlite3
            conn = sqlite3.connect(str(_DB_PATH))
            try:
                cur = conn.cursor()
                cur.execute(
                    "SELECT session_id, respondent_jid, respondent_name, status, "
                    "completed_topics_json, respondent_confirmed, current_topic "
                    "FROM interview_sessions ORDER BY created_at DESC"
                )
                rows = cur.fetchall()
                sessions = []
                for r in rows:
                    import json
                    completed = []
                    if r[4]:
                        try:
                            completed = json.loads(r[4])
                        except Exception:
                            completed = []
                    item = {
                        "session_id": r[0],
                        "respondent_name": r[2],
                        "status": r[3],
                        "confirmed": bool(r[5]),
                        "current_topic": r[6],
                    }
                    if include_details:
                        item["completed_topics"] = completed
                    sessions.append(item)
                return sessions
            finally:
                conn.close()

        try:
            sessions = await asyncio.to_thread(_read_db)
            return ToolResult.success({
                "database_tersedia": True,
                "total_sesi": len(sessions),
                "sesi_aktif": sessions,
            })
        except Exception as exc:
            logger.warning("Gagal membaca database discovery: %s", exc)
            return ToolResult.failure(f"Gagal membaca status discovery: {exc}", "DB_ERROR")
