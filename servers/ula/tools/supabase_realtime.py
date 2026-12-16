"""
Worker Supabase Realtime (Phoenix WebSocket) untuk Server MCP ULA.

Menyediakan koneksi persisten ke `wss://<project>.supabase.co/realtime/v1/websocket`
untuk menerima perubahan `postgres_changes` secara realtime pada tabel:
- ``ula_intake_records`` (sinkronisasi balik INSERT/UPDATE/DELETE ke SQLite lokal)
- ``ula_archive_correspondence`` (pelacakan pembaruan arsip secara realtime)
"""
from __future__ import annotations

import asyncio
from contextlib import suppress
from datetime import datetime, timezone
import json
import logging
import os
from typing import Any, Dict, Optional

import websockets

from servers.ula.tools.db import get_ula_db, init_ula_db_schema
from servers.ula.tools.supabase_client import get_supabase_config

logger = logging.getLogger(__name__)

_TOPIC = "realtime:public:ula_sync"
_HEARTBEAT_INTERVAL_SEC = 25.0


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _upsert_local_intake(record: Dict[str, Any]) -> bool:
    """Upsert idempoten dari event Supabase Realtime ke SQLite lokal."""
    intake_id = str(record.get("intake_id") or "").strip()
    if not intake_id:
        return False

    init_ula_db_schema()
    meta_raw = record.get("metadata_terekstrak")
    if isinstance(meta_raw, (dict, list)):
        meta_json = json.dumps(meta_raw, ensure_ascii=False)
    elif isinstance(meta_raw, str) and meta_raw.strip():
        meta_json = meta_raw
    else:
        meta_json = "{}"

    waktu_reg = record.get("waktu_registrasi") or record.get("waktu_registrasi_utc") or _now_iso()
    updated_at = record.get("updated_at") or _now_iso()

    with get_ula_db() as conn:
        conn.execute(
            """
            INSERT INTO ula_intake_records (
                intake_id, nomor_resi_sementara, waktu_registrasi_utc, kanal_asal,
                pengirim, perihal, sifat_surat, lampiran_path, catatan_loket,
                metadata_terekstrak_json, status_sync_srikandi, unit_tujuan,
                nomor_agenda_srikandi, updated_at, kategori_berkas
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(intake_id) DO UPDATE SET
                nomor_resi_sementara = COALESCE(excluded.nomor_resi_sementara, ula_intake_records.nomor_resi_sementara),
                kanal_asal = COALESCE(excluded.kanal_asal, ula_intake_records.kanal_asal),
                pengirim = COALESCE(excluded.pengirim, ula_intake_records.pengirim),
                perihal = COALESCE(excluded.perihal, ula_intake_records.perihal),
                sifat_surat = COALESCE(excluded.sifat_surat, ula_intake_records.sifat_surat),
                lampiran_path = COALESCE(excluded.lampiran_path, ula_intake_records.lampiran_path),
                catatan_loket = COALESCE(excluded.catatan_loket, ula_intake_records.catatan_loket),
                metadata_terekstrak_json = CASE
                    WHEN excluded.metadata_terekstrak_json != '{}' THEN excluded.metadata_terekstrak_json
                    ELSE ula_intake_records.metadata_terekstrak_json
                END,
                status_sync_srikandi = COALESCE(excluded.status_sync_srikandi, ula_intake_records.status_sync_srikandi),
                unit_tujuan = COALESCE(excluded.unit_tujuan, ula_intake_records.unit_tujuan),
                nomor_agenda_srikandi = COALESCE(excluded.nomor_agenda_srikandi, ula_intake_records.nomor_agenda_srikandi),
                updated_at = excluded.updated_at
            """,
            (
                intake_id,
                record.get("nomor_resi_sementara") or "",
                waktu_reg,
                record.get("kanal_asal") or "FISIK_LOKET",
                record.get("pengirim") or "-",
                record.get("perihal") or "-",
                record.get("sifat_surat") or "BIASA",
                record.get("lampiran_path"),
                record.get("catatan_loket"),
                meta_json,
                record.get("status_sync_srikandi") or "PENDING_SRIKANDI_UPLOAD",
                record.get("unit_tujuan") or "SETDITJEN",
                record.get("nomor_agenda_srikandi"),
                updated_at,
                record.get("kategori_berkas") or "EKSTERNAL",
            ),
        )
        conn.commit()
    return True


def _delete_local_intake(old_record: Dict[str, Any]) -> bool:
    """Hapus rekaman lokal bila event DELETE diterima dari Supabase Realtime."""
    intake_id = str(old_record.get("intake_id") or "").strip()
    if not intake_id:
        return False
    init_ula_db_schema()
    with get_ula_db() as conn:
        cur = conn.execute("DELETE FROM ula_intake_records WHERE intake_id = ?", (intake_id,))
        conn.commit()
        return cur.rowcount > 0


def handle_postgres_change_payload(payload: Dict[str, Any]) -> Dict[str, Any]:
    """Proses payload event `postgres_changes` dari Supabase Realtime."""
    data = payload.get("data") or payload
    table = str(data.get("table") or "")
    event_type = str(data.get("type") or "").upper()
    record = data.get("record") or {}
    old_record = data.get("old_record") or {}

    if table == "ula_intake_records":
        if event_type in ("INSERT", "UPDATE"):
            ok = _upsert_local_intake(record)
            return {"table": table, "event": event_type, "applied": ok, "id": record.get("intake_id")}
        if event_type == "DELETE":
            ok = _delete_local_intake(old_record)
            return {"table": table, "event": event_type, "applied": ok, "id": old_record.get("intake_id")}

    if table == "ula_archive_correspondence":
        doc_id = record.get("doc_id") or old_record.get("doc_id")
        return {"table": table, "event": event_type, "applied": True, "id": doc_id}

    return {"table": table, "event": event_type, "applied": False}


class SupabaseRealtimeWorker:
    """Pengelola loop WebSocket Supabase Realtime dengan heartbeat & auto-reconnect."""

    def __init__(self) -> None:
        self._task: Optional[asyncio.Task[Any]] = None
        self._stop_event = asyncio.Event()
        self._ref_counter = 0
        self.status: Dict[str, Any] = {
            "enabled": False,
            "connected": False,
            "subscribed": False,
            "tables": ["ula_archive_correspondence", "ula_intake_records"],
            "events_received": 0,
            "last_event_at": None,
            "last_event_summary": None,
            "last_heartbeat_at": None,
            "reconnect_count": 0,
            "last_error": None,
        }

    def _next_ref(self) -> str:
        self._ref_counter += 1
        return str(self._ref_counter)

    def start(self) -> None:
        if os.environ.get("ULA_DISABLE_REALTIME", "").strip() == "1":
            self.status["enabled"] = False
            self.status["last_error"] = "Disabled via ULA_DISABLE_REALTIME=1"
            return
        url, key = get_supabase_config()
        if not url or not key:
            self.status["enabled"] = False
            self.status["last_error"] = "Supabase URL/Key belum dikonfigurasi"
            return
        if self._task and not self._task.done():
            return
        self._stop_event.clear()
        self.status["enabled"] = True
        self.status["last_error"] = None
        self._task = asyncio.create_task(self._run_loop(), name="ula-supabase-realtime")

    async def stop(self) -> None:
        self._stop_event.set()
        if self._task and not self._task.done():
            self._task.cancel()
            with suppress(asyncio.CancelledError):
                await self._task
        self.status["connected"] = False
        self.status["subscribed"] = False

    async def _heartbeat_loop(self, ws: Any) -> None:
        while not self._stop_event.is_set():
            await asyncio.sleep(_HEARTBEAT_INTERVAL_SEC)
            hb = {"topic": "phoenix", "event": "heartbeat", "payload": {}, "ref": self._next_ref()}
            await ws.send(json.dumps(hb))
            self.status["last_heartbeat_at"] = _now_iso()

    async def _run_loop(self) -> None:
        backoff = 2.0
        while not self._stop_event.is_set():
            url, key = get_supabase_config()
            if not url or not key:
                await asyncio.sleep(10.0)
                continue

            ws_url = (
                url.rstrip("/").replace("https://", "wss://").replace("http://", "ws://")
                + f"/realtime/v1/websocket?apikey={key}&vsn=1.0.0"
            )
            hb_task: Optional[asyncio.Task[Any]] = None
            try:
                async with websockets.connect(ws_url, open_timeout=10.0, close_timeout=5.0) as ws:
                    self.status["connected"] = True
                    self.status["last_error"] = None
                    backoff = 2.0

                    join_msg = {
                        "topic": _TOPIC,
                        "event": "phx_join",
                        "payload": {
                            "config": {
                                "postgres_changes": [
                                    {"event": "*", "schema": "public", "table": "ula_archive_correspondence"},
                                    {"event": "*", "schema": "public", "table": "ula_intake_records"},
                                ]
                            }
                        },
                        "ref": self._next_ref(),
                    }
                    await ws.send(json.dumps(join_msg))
                    hb_task = asyncio.create_task(self._heartbeat_loop(ws))

                    while not self._stop_event.is_set():
                        raw_msg = await ws.recv()
                        msg = json.loads(raw_msg)
                        event = msg.get("event")
                        if event == "phx_reply" and msg.get("topic") == _TOPIC:
                            ok = (msg.get("payload") or {}).get("status") == "ok"
                            self.status["subscribed"] = ok
                            if ok:
                                logger.info("Supabase Realtime subscribed: %s", _TOPIC)
                        elif event == "postgres_changes":
                            summary = handle_postgres_change_payload(msg.get("payload") or {})
                            self.status["events_received"] = int(self.status["events_received"]) + 1
                            self.status["last_event_at"] = _now_iso()
                            self.status["last_event_summary"] = summary
            except asyncio.CancelledError:
                raise
            except Exception as exc:
                self.status["connected"] = False
                self.status["subscribed"] = False
                self.status["last_error"] = str(exc)
                self.status["reconnect_count"] = int(self.status["reconnect_count"]) + 1
                logger.warning("Koneksi Supabase Realtime terputus (%s), reconnect %.0fs...", exc, backoff)
            finally:
                if hb_task and not hb_task.done():
                    hb_task.cancel()
                    with suppress(asyncio.CancelledError):
                        await hb_task

            if not self._stop_event.is_set():
                try:
                    await asyncio.wait_for(self._stop_event.wait(), timeout=backoff)
                except asyncio.TimeoutError:
                    pass
                backoff = min(backoff * 2.0, 60.0)


_REALTIME_WORKER = SupabaseRealtimeWorker()


def start_realtime_worker() -> None:
    _REALTIME_WORKER.start()


async def stop_realtime_worker() -> None:
    await _REALTIME_WORKER.stop()


def get_realtime_status() -> Dict[str, Any]:
    return dict(_REALTIME_WORKER.status)
