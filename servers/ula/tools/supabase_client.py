"""
Klien Integrasi Supabase Cloud untuk Server MCP ULA.

Menyediakan sinkronisasi dua arah / dual-write antara SQLite lokal dan
PostgreSQL Supabase Cloud (https://urodevqtqkefzbwggvgn.supabase.co).
"""
from __future__ import annotations

import logging
import os
from pathlib import Path
from typing import Any, Dict, List, Optional
import httpx

logger = logging.getLogger(__name__)

_REPO_ROOT = Path(__file__).resolve().parents[3]
_ENV_CLOUD_PATH = _REPO_ROOT / "config" / "env" / ".env.cloud"


def get_supabase_config() -> tuple[Optional[str], Optional[str]]:
    """Memuat URL dan Secret Key Supabase secara aman (mendukung override baris terakhir)."""
    env_vars: Dict[str, str] = {}

    if _ENV_CLOUD_PATH.is_file():
        for line in _ENV_CLOUD_PATH.read_text().splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                env_vars[k.strip()] = v.strip().strip('"').strip("'")

    # Override dari environment runtime jika ada
    for k in ("SUPABASE_ULA_URL", "SUPABASE_URL", "SUPABASE_SECRET_KEY", "SUPABASE_KEY"):
        if k in os.environ:
            env_vars[k] = os.environ[k]

    url = env_vars.get("SUPABASE_ULA_URL") or env_vars.get("SUPABASE_URL")
    key = env_vars.get("SUPABASE_ULA_KEY") or env_vars.get("SUPABASE_SECRET_KEY") or env_vars.get("SUPABASE_KEY")

    return url, key


def _get_headers(key: str) -> Dict[str, str]:
    return {
        "apikey": key,
        "Authorization": f"Bearer {key}",
        "Content-Type": "application/json",
        "Prefer": "return=representation",
    }


async def push_intake_to_supabase(intake_data: Dict[str, Any]) -> bool:
    """Sinkronisasi rekaman intake naskah ke tabel ula_intake_records di Supabase Cloud."""
    url, key = get_supabase_config()
    if not url or not key:
        logger.debug("Supabase URL/Key belum dikonfigurasi. Melewati push cloud.")
        return False

    payload = {
        "intake_id": intake_data.get("intake_id"),
        "nomor_resi_sementara": intake_data.get("nomor_resi_sementara"),
        "waktu_registrasi": intake_data.get("waktu_registrasi_utc"),
        "kanal_asal": intake_data.get("kanal_asal"),
        "pengirim": intake_data.get("pengirim"),
        "perihal": intake_data.get("perihal"),
        "sifat_surat": intake_data.get("sifat_surat", "BIASA"),
        "unit_tujuan": intake_data.get("unit_tujuan", "DITJEN_BINA_BANGDA"),
        "catatan_loket": intake_data.get("catatan_loket"),
        "lampiran_path": intake_data.get("lampiran_path"),
        "metadata_terekstrak": intake_data.get("metadata_terekstrak", {}),
        "status_sync_srikandi": intake_data.get("status_sync_srikandi", "PENDING_SRIKANDI_UPLOAD"),
    }

    endpoint = f"{url.rstrip('/')}/rest/v1/ula_intake_records"
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.post(endpoint, headers=_get_headers(key), json=payload)
            if resp.status_code in (200, 201):
                logger.info("Sukses push intake '%s' ke Supabase Cloud", intake_data.get("intake_id"))
                return True
            else:
                logger.warning("Gagal push ke Supabase [%d]: %s", resp.status_code, resp.text)
                return False
    except Exception as exc:
        logger.warning("Koneksi Supabase Cloud gagal (offline fallback): %s", exc)
        return False


async def push_audit_to_supabase(audit_data: Dict[str, Any]) -> bool:
    """Sinkronisasi jejak audit pengingat SLA ke tabel ula_sla_audit_logs di Supabase Cloud."""
    url, key = get_supabase_config()
    if not url or not key:
        return False

    payload = {
        "audit_id": audit_data.get("audit_id"),
        "doc_id": audit_data.get("doc_id"),
        "penerima_pic": audit_data.get("penerima_pic"),
        "alasan_eskalasi": audit_data.get("alasan_eskalasi"),
        "approved_by_operator": bool(audit_data.get("approved_by_operator")),
        "status": audit_data.get("status"),
        "pesan": audit_data.get("pesan"),
        "waktu_kirim": audit_data.get("waktu_utc"),
    }

    endpoint = f"{url.rstrip('/')}/rest/v1/ula_sla_audit_logs"
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.post(endpoint, headers=_get_headers(key), json=payload)
            return resp.status_code in (200, 201)
    except Exception as exc:
        logger.warning("Gagal push audit log ke Supabase: %s", exc)
        return False


async def update_supabase_intake_status(
    intake_id: str,
    status_sync_srikandi: Optional[str] = None,
    nomor_agenda_srikandi: Optional[str] = None,
    catatan_loket: Optional[str] = None,
) -> bool:
    """Memperbarui status naskah di Supabase Cloud saat nomor agenda SRIKANDI terbit."""
    url, key = get_supabase_config()
    if not url or not key:
        return False

    payload: Dict[str, Any] = {}
    if status_sync_srikandi:
        payload["status_sync_srikandi"] = status_sync_srikandi.strip().upper()
    if nomor_agenda_srikandi:
        payload["nomor_agenda_srikandi"] = nomor_agenda_srikandi.strip()
    if catatan_loket:
        payload["catatan_loket"] = catatan_loket.strip()

    if not payload:
        return True

    endpoint = f"{url.rstrip('/')}/rest/v1/ula_intake_records?intake_id=eq.{intake_id}"
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.patch(endpoint, headers=_get_headers(key), json=payload)
            return resp.status_code in (200, 204)
    except Exception as exc:
        logger.warning("Gagal update status di Supabase: %s", exc)
        return False


async def fetch_cloud_intakes(limit: int = 50) -> List[Dict[str, Any]]:
    """Membaca daftar intake langsung dari Supabase Cloud via PostgREST."""
    url, key = get_supabase_config()
    if not url or not key:
        return []

    endpoint = f"{url.rstrip('/')}/rest/v1/ula_intake_records?select=*&order=waktu_registrasi.desc&limit={limit}"
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.get(endpoint, headers=_get_headers(key))
            if resp.status_code == 200:
                return resp.json()
            return []
    except Exception as exc:
        logger.warning("Gagal membaca intake dari Supabase Cloud: %s", exc)
        return []
