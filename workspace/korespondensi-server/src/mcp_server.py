#!/usr/bin/env python3
import os
import sys
import json
import asyncio
import logging
import re
import subprocess
import httpx
from typing import Dict, List, Any, Optional
from pathlib import Path
from dotenv import load_dotenv

from mcp.server import Server
from mcp.server.stdio import stdio_server
from mcp.types import (
    Tool,
    TextContent,
    ImageContent,
    EmbeddedResource,
)

# Internal imports
from .database import execute_query, check_db_health
from .logging_config import setup_logging
from .security import load_workspace_env

# Load env from canonical config/env/ first
load_workspace_env()

# Preserve local overrides as the last fallback.
load_dotenv(override=False)

logger = setup_logging("korespondensi-server-mcp")

class KorespondensiMCP:
    def __init__(self):
        self.server = Server("korespondensi-server")
        self._setup_tools()
        self._setup_routes()

    def _setup_tools(self):
        @self.server.list_tools()
        async def handle_list_tools() -> list[Tool]:
            return [
                Tool(
                    name="cari_surat",
                    description="Mencari data surat masuk/keluar berdasarkan nomor atau perihal secara global di seluruh unit/pool.",
                    inputSchema={
                        "type": "object",
                        "properties": {
                            "query": {"type": "string", "description": "Nomor surat, judul, atau perihal yang dicari."},
                            "limit": {"type": "integer", "description": "Jumlah maksimal hasil.", "default": 5}
                        },
                        "required": ["query"]
                    }
                ),
                Tool(
                    name="status_disposisi",
                    description="Mengecek status dan posisi terakhir surat (timeline) dari database pusat korespondensi.",
                    inputSchema={
                        "type": "object",
                        "properties": {
                            "no_surat": {"type": "string", "description": "Nomor surat atau nomor agenda surat."},
                        },
                        "required": ["no_surat"]
                    }
                ),
                Tool(
                    name="kirim_reminder",
                    description="Kirim pengingat tindak lanjut via Telegram Admin PUU untuk surat yang belum selesai diproses.",
                    inputSchema={
                        "type": "object",
                        "properties": {
                            "no_surat": {"type": "string", "description": "Nomor surat yang ingin diproses."},
                            "pesan": {"type": "string", "description": "Pesan khusus pengingat (misal: 'Mohon dicek kembali di SUPD II')."}
                        },
                        "required": ["no_surat"]
                    }
                ),
                Tool(
                    name="statistik_korespondensi",
                    description="Mendapatkan ringkasan rekapitulasi volume surat masuk dan eksternal di database.",
                    inputSchema={
                        "type": "object",
                        "properties": {}
                    }
                ),
                Tool(
                    name="audit_kesehatan_database",
                    description="Mengecek status koneksi dan latensi PostgreSQL connection pool (port 5433).",
                    inputSchema={
                        "type": "object",
                        "properties": {}
                    }
                ),
                Tool(
                    name="ekstraksi_pdf_gdrive",
                    description="Mengunduh file PDF dari Google Drive, mengekstrak teks, dan membuat ringkasan poin-poin serta metadata menggunakan AI Colab GPU.",
                    inputSchema={
                        "type": "object",
                        "properties": {
                            "letter_id": {"type": "integer", "description": "ID surat pada tabel surat_masuk_puu_eksternal."}
                        },
                        "required": ["letter_id"]
                    }
                ),
                Tool(
                    name="status_sinkronisasi_etl",
                    description="Mendapatkan metrik komprehensif sinkronisasi database ETL dan antrean pemrosesan PDF AI.",
                    inputSchema={
                        "type": "object",
                        "properties": {}
                    }
                ),
                Tool(
                    name="jalankan_sinkronisasi_etl",
                    description="Memicu sinkronisasi data internal dari pool dan auto-ekstraksi antrean PDF Google Drive.",
                    inputSchema={
                        "type": "object",
                        "properties": {
                            "pdf_batch_limit": {"type": "integer", "description": "Jumlah maksimal PDF antrean yang diproses (default: 5).", "default": 5}
                        }
                    }
                )
            ]

        @self.server.call_tool()
        async def handle_call_tool(name: str, arguments: dict) -> list[TextContent]:
            try:
                if name == "cari_surat":
                    return await self.tool_cari_surat(arguments["query"], arguments.get("limit", 5))
                elif name == "status_disposisi":
                    return await self.tool_status_disposisi(arguments["no_surat"])
                elif name == "kirim_reminder":
                    return await self.tool_kirim_reminder(arguments["no_surat"], arguments.get("pesan", ""))
                elif name == "statistik_korespondensi":
                    return await self.tool_statistik_korespondensi()
                elif name == "audit_kesehatan_database":
                    return await self.tool_audit_kesehatan_database()
                elif name == "ekstraksi_pdf_gdrive":
                    return await self.tool_ekstraksi_pdf_gdrive(arguments["letter_id"])
                elif name == "status_sinkronisasi_etl":
                    return await self.tool_status_sinkronisasi_etl()
                elif name == "jalankan_sinkronisasi_etl":
                    return await self.tool_jalankan_sinkronisasi_etl(arguments.get("pdf_batch_limit", 5))
                else:
                    raise ValueError(f"Tool {name} tidak ditemukan.")
            except Exception as e:
                logger.error(f"Tool execution failed: {e}")
                return [TextContent(type="text", text=f"❌ Error: {str(e)}")]

    def _setup_routes(self):
        # http_route registration (note: some MCP server versions may require specific extensions)
        try:
            @self.server.http_route(method="POST", path="/api/admin/auto-registry-audit")
            async def handle_auto_registry_audit(request):
                try:
                    proc = await asyncio.create_subprocess_exec(
                        "/home/aseps/MCP/.venv/bin/python",
                        "/home/aseps/MCP/scripts/auto_registry_audit.py",
                        stdout=asyncio.subprocess.PIPE,
                        stderr=asyncio.subprocess.PIPE,
                        start_new_session=True,
                    )
                    stdout_b, _ = await asyncio.wait_for(proc.communicate(), timeout=120.0)
                    stdout_str = stdout_b.decode("utf-8", errors="replace")
                    report = json.loads(stdout_str) if stdout_str else {"error": "No output"}
                    return {"message": "Audit selesai", "report": report}
                except Exception as exc:
                    return {"message": f"Error: {str(exc)}"}
        except AttributeError:
            logger.warning("MCP Server version does not support direct http_route registration via this syntax.")



    async def tool_cari_surat(self, query: str, limit: int) -> list[TextContent]:
        sql = """
            SELECT source_sheet_name as tipe, nomor_nd, hal, dari, posisi, updated_at 
            FROM korespondensi_raw_pool 
            WHERE (nomor_nd ILIKE %s OR hal ILIKE %s OR disposisi ILIKE %s)
            ORDER BY updated_at DESC LIMIT %s
        """
        pattern = f"%{query}%"
        rows = execute_query(sql, (pattern, pattern, pattern, limit))
        
        if not rows:
            return [TextContent(type="text", text=f"🔍 Tidak ditemukan surat dengan query: '{query}'")]
        
        results = []
        for i, r in enumerate(rows, 1):
            hal_trunc = r['hal'][:120] + "..." if len(r['hal']) > 120 else r['hal']
            results.append(f"{i}. [{r['tipe']}] No: {r['nomor_nd']}\n   📝 Hal: {hal_trunc}\n   📍 Posisi: {r['posisi'] or '-'}")
        
        return [TextContent(type="text", text="\n\n".join(results))]

    async def tool_status_disposisi(self, no_surat: str) -> list[TextContent]:
        sql = """
            SELECT nomor_nd, posisi, disposisi, dari, hal 
            FROM korespondensi_raw_pool 
            WHERE nomor_nd ILIKE %s LIMIT 1
        """
        rows = execute_query(sql, (f"%{no_surat}%",))
        if not rows:
            return [TextContent(type="text", text=f"❌ Surat '{no_surat}' tidak ditemukan di database pusat.")]
        
        row = rows[0]
        raw_posisi = row['posisi'] or ""
        
        # Regex for timeline parsing (SES 9/3 PUU 11/3)
        events = re.findall(r'([A-Z\d\.\s]+)\s+(\d{1,2}/\d{1,2})', raw_posisi)
        timeline = "\n".join([f"   🗓️ {ev[1]} : Di {ev[0].strip()}" for ev in events]) or "   (Riwayat posisi belum terinci)"
        
        status_msg = f"📌 **Status Surat: {row['nomor_nd']}**\n\n"
        status_msg += f"📝 **Hal:** _{row['hal']}_\n"
        status_msg += f"🏢 **Asal:** {row['dari']}\n"
        status_msg += f"📜 **Disposisi Intruksi:** {row['disposisi'] or '-'}\n"
        status_msg += f"⏳ **Timeline Posisi:**\n{timeline}\n\n"
        
        if events:
            last_unit = events[-1][0].strip().upper()
            status_msg += f"🚀 **Posisi Saat Ini:** {last_unit}\n"
            if "PUU" in last_unit:
                status_msg += "✅ **Sedang dalam proses di Kelompok Substansi PUU.**"
            else:
                status_msg += f"⚠️ **Surat masih berada di unit {last_unit}, belum masuk ke PUU.**"
        else:
            status_msg += f"📍 **Posisi:** {raw_posisi or 'Belum terupdate'}"
        
        return [TextContent(type="text", text=status_msg)]

    async def tool_kirim_reminder(self, no_surat: str, pesan: str) -> list[TextContent]:
        token = os.getenv("TELEGRAM_BOT_TOKEN")
        admin_id = os.getenv("TELEGRAM_ADMIN_USERS", "").split(",")[0]
        
        if not token or not admin_id:
            return [TextContent(type="text", text="❌ Konfigurasi Telegram belum lengkap di .env server.")]

        sql = "SELECT nomor_nd, hal, posisi FROM korespondensi_raw_pool WHERE nomor_nd ILIKE %s LIMIT 1"
        rows = execute_query(sql, (f"%{no_surat}%",))
        if not rows: 
            return [TextContent(type="text", text=f"❌ Surat '{no_surat}' tidak ditemukan.")]
        
        row = rows[0]
        msg = f"🔔 *REMINDER KOORDINASI SURAT*\n"
        msg += f"━━━━━━━━━━━━━━━━━━━━\n"
        msg += f"📂 *No:* `{row['nomor_nd']}`\n"
        msg += f"📝 *Hal:* {row['hal']}\n"
        msg += f"📍 *Posisi:* {row['posisi'] or 'Unknown'}\n"
        msg += f"━━━━━━━━━━━━━━━━━━━━\n"
        msg += f"💬 *Pesan Agent:* {pesan or 'Mohon segera ditindaklanjuti untuk masuk ke koordinasi PUU.'}\n\n"
        msg += f"🌐 _Sent via Universal MCP Server_"
        
        url = f"https://api.telegram.org/bot{token}/sendMessage"
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                res = await client.post(url, json={"chat_id": admin_id, "text": msg, "parse_mode": "Markdown"})
            if res.status_code == 200:
                return [TextContent(type="text", text=f"✅ Reminder berhasil dikirim ke Admin/Operator PUU untuk surat: {row['nomor_nd']}")]
            else:
                return [TextContent(type="text", text=f"❌ Gagal mengirim via Telegram API: {res.text}")]
        except Exception as e:
            return [TextContent(type="text", text=f"❌ Network Error: {str(e)}")]

    async def tool_statistik_korespondensi(self) -> list[TextContent]:
        """Menghitung total volume surat masuk & eksternal."""
        try:
            sql_pool = "SELECT count(*) as total FROM korespondensi_raw_pool;"
            sql_luar = "SELECT count(*) as total FROM surat_dari_luar_bangda;"
            sql_unified = "SELECT count(*) as total FROM mcp_korespondensi_unified;"
            
            res_pool = execute_query(sql_pool)
            res_luar = execute_query(sql_luar)
            res_unified = execute_query(sql_unified)
            
            total_pool = res_pool[0]['total'] if res_pool else 0
            total_luar = res_luar[0]['total'] if res_luar else 0
            total_unified = res_unified[0]['total'] if res_unified else 0
            
            msg = (
                "📊 **Statistik Database Korespondensi**\n"
                "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
                f"📥 **Total Arsip Raw Pool:** `{total_pool:,}` surat\n"
                f"🏢 **Surat Masuk Eksternal (Luar Bangda):** `{total_luar:,}` surat\n"
                f"🧠 **Dokumen Terproses AI (Unified):** `{total_unified:,}` dokumen\n"
                "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
                "✅ _Data tersinkronisasi dengan PostgreSQL port 5433_"
            )
            return [TextContent(type="text", text=msg)]
        except Exception as e:
            return [TextContent(type="text", text=f"❌ Gagal mengambil statistik: {str(e)}")]

    async def tool_audit_kesehatan_database(self) -> list[TextContent]:
        """Mengecek status koneksi pool database."""
        health = check_db_health()
        if health.get("ok"):
            msg = (
                "🟢 **Database PostgreSQL: SEHAT**\n"
                f"• Host: `{health['host']}`\n"
                f"• Database: `{health['database']}`\n"
                f"• Latency: `{health['latency_ms']} ms`\n"
                "• Connection Pool: `Aktif (1-10 connections)`"
            )
        else:
            msg = (
                "🔴 **Database PostgreSQL: TERPUTUS**\n"
                f"• Host: `{health['host']}`\n"
                f"• Error: `{health.get('error')}`"
            )
        return [TextContent(type="text", text=msg)]

    async def tool_ekstraksi_pdf_gdrive(self, letter_id: int) -> list[TextContent]:
        """Mengunduh, mengekstrak, dan meringkas PDF Google Drive."""
        from .services.gdrive_pdf_service import GDrivePDFService
        res = GDrivePDFService.process_letter(letter_id)
        if res.get("ok"):
            msg = (
                f"✅ **Berhasil Memproses PDF Surat ID #{letter_id}**\n"
                f"📂 **Nomor Surat:** `{res.get('nomor_surat') or '-'}`\n"
                f"🔗 **Google Drive File ID:** `{res.get('file_id')}`\n\n"
                f"📝 **Poin-Poin Ringkasan AI:**\n"
                f"{res.get('ai_summary_points')}\n\n"
                f"💾 _Tersimpan ke database backend pada kolom `ai_summary_points` & `extracted_metadata`._"
            )
            return [TextContent(type="text", text=msg)]
        else:
            return [TextContent(type="text", text=f"❌ Gagal memproses PDF ID #{letter_id}: {res.get('error')}")]

    async def tool_status_sinkronisasi_etl(self) -> list[TextContent]:
        """Mengecek status dan metrik sinkronisasi ETL."""
        from .services.sync_service import get_etl_sync_metrics
        m = get_etl_sync_metrics()
        if m.get("database_status") == "connected":
            c = m["counts"]
            p = m["pdf_ai_metrics"]
            msg = (
                "🔄 **Status Metrik Sinkronisasi ETL & Pipeline Data**\n"
                "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
                f"📥 **Total Arsip Raw Pool:** `{c['raw_pool_total']:,}` surat\n"
                f"🏢 **Surat Masuk Eksternal (Luar Bangda):** `{c['surat_luar_total']:,}` surat\n"
                f"🏛️ **Surat Masuk PUU (Eksternal):** `{c['puu_eksternal_total']:,}` surat\n"
                f"📜 **Surat Masuk PUU (Internal):** `{c['puu_internal_total']:,}` surat\n"
                "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
                f"📑 **Total Link PDF Google Drive:** `{p['total_gdrive_links']}` file\n"
                f"🤖 **PDF Telah Diproses AI:** `{p['ai_processed_total']}` file ({p['completion_rate_pct']}%)\n"
                f"⏳ **Antrean PDF Belum Diproses:** `{p['pending_queue']}` file\n"
                f"✅ **Dokumen Terverifikasi Match:** `{p['verified_matches']}` dokumen\n"
                f"⏰ **Timestamp Sinkronisasi Terakhir:** `{m['last_sync_timestamp']}`\n"
                "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
            )
            return [TextContent(type="text", text=msg)]
        else:
            return [TextContent(type="text", text=f"❌ Gagal mengambil status sinkronisasi: {m.get('error')}")]

    async def tool_jalankan_sinkronisasi_etl(self, pdf_batch_limit: int = 5) -> list[TextContent]:
        """Menjalankan sinkronisasi data internal & eksternal dari pool dan memproses antrean PDF."""
        from .services.sync_service import sync_internal_from_pool, sync_eksternal_from_pool, auto_process_pending_gdrive_pdfs
        
        # 1. Sync internal from pool
        inserted_internal = sync_internal_from_pool()
        
        # 2. Sync eksternal from pool (including substantive legal matters)
        inserted_eksternal = sync_eksternal_from_pool()
        
        # 3. Process pending GDrive PDFs
        pdf_res = auto_process_pending_gdrive_pdfs(limit=pdf_batch_limit)
        
        msg = (
            "🚀 **Hasil Eksekusi Sinkronisasi ETL & Pipeline PDF**\n"
            "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
            f"📥 **Surat Internal Baru Tersinkron:** `{max(0, inserted_internal)}` baris\n"
            f"🏛️ **Surat Eksternal/PUU Tersinkron:** `{max(0, inserted_eksternal)}` baris\n"
            f"📑 **Antrean PDF Diproses AI:** `{pdf_res.get('processed', 0)}` dari `{pdf_res.get('total_pending', 0)}` file\n"
            f"✨ **Status Pipeline:** `SELESAI (Database & Frontend Updated)`\n"
            "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
        )
        return [TextContent(type="text", text=msg)]

    async def run(self):
        async with stdio_server() as (read_stream, write_stream):
            await self.server.run(
                read_stream, 
                write_stream, 
                self.server.create_initialization_options()
            )

if __name__ == "__main__":
    mcp_app = KorespondensiMCP()
    asyncio.run(mcp_app.run())
