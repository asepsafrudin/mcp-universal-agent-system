"""
Klien Integrasi Supabase Cloud (Database & Object Storage) untuk Server MCP ULA.

Menyediakan:
1. Sinkronisasi dua arah / dual-write antara SQLite lokal dan PostgreSQL Supabase Cloud.
2. Unggah berkas fisik hasil scan PDF ke Supabase Storage Bucket (`ula-attachments`).
"""
from __future__ import annotations

from datetime import datetime, timezone
import logging
import os
from pathlib import Path
import re
from typing import Any, Dict, List, Optional
import httpx

logger = logging.getLogger(__name__)

_REPO_ROOT = Path(__file__).resolve().parents[3]
_ENV_CLOUD_PATH = _REPO_ROOT / "config" / "env" / ".env.cloud"
DEFAULT_ULA_BUCKET = "ula-attachments"
_BUCKET_VERIFIED = False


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


async def _ensure_storage_bucket(
    client: httpx.AsyncClient,
    base_url: str,
    key: str,
    bucket_name: str = DEFAULT_ULA_BUCKET,
) -> bool:
    """Memastikan bucket Supabase Storage untuk lampiran ULA tersedia (idempotent)."""
    global _BUCKET_VERIFIED
    if _BUCKET_VERIFIED:
        return True

    headers = _get_headers(key)
    check_url = f"{base_url.rstrip('/')}/storage/v1/bucket/{bucket_name}"
    try:
        resp = await client.get(check_url, headers=headers)
        if resp.status_code == 200:
            _BUCKET_VERIFIED = True
            return True

        create_url = f"{base_url.rstrip('/')}/storage/v1/bucket"
        payload = {
            "id": bucket_name,
            "name": bucket_name,
            "public": False,
            "file_size_limit": 20971520,  # 20 MB
            "allowed_mime_types": ["application/pdf", "image/png", "image/jpeg"],
        }
        create_resp = await client.post(create_url, headers=headers, json=payload)
        if create_resp.status_code in (200, 201, 409):
            _BUCKET_VERIFIED = True
            logger.info("Bucket Supabase Storage '%s' siap digunakan.", bucket_name)
            return True

        logger.warning("Gagal membuat bucket '%s' [%d]: %s", bucket_name, create_resp.status_code, create_resp.text)
        return False
    except Exception as exc:
        logger.warning("Gagal memeriksa/membuat bucket Supabase Storage: %s", exc)
        return False


async def upload_pdf_to_supabase_storage(
    file_path: str | Path,
    intake_id: str,
    bucket_name: str = DEFAULT_ULA_BUCKET,
) -> Dict[str, Any]:
    """
    Mengunggah berkas fisik PDF hasil scan ke Supabase Storage Bucket (`ula-attachments`).
    """
    url, key = get_supabase_config()
    if not url or not key:
        return {"uploaded": False, "reason": "Supabase URL/Key belum dikonfigurasi"}

    p = Path(file_path)
    if not p.is_file():
        return {"uploaded": False, "reason": f"Berkas lokal tidak ditemukan: {file_path}"}

    now = datetime.now(timezone.utc)
    safe_id = re.sub(r"[^A-Za-z0-9_\-]", "_", intake_id)
    object_path = f"{now.year}/{now.month:02d}/{safe_id}.pdf"
    base_url = url.rstrip("/")
    upload_endpoint = f"{base_url}/storage/v1/object/{bucket_name}/{object_path}"

    try:
        file_bytes = p.read_bytes()
        async with httpx.AsyncClient(timeout=30.0) as client:
            await _ensure_storage_bucket(client, base_url, key, bucket_name)
            upload_headers = {
                "apikey": key,
                "Authorization": f"Bearer {key}",
                "Content-Type": "application/pdf",
                "x-upsert": "true",
            }
            resp = await client.post(upload_endpoint, headers=upload_headers, content=file_bytes)
            if resp.status_code in (200, 201):
                storage_uri = f"supabase://{bucket_name}/{object_path}"
                storage_url = f"{base_url}/storage/v1/object/authenticated/{bucket_name}/{object_path}"
                logger.info(
                    "Sukses unggah berkas fisik '%s' (%d bytes) ke Supabase Storage: %s",
                    p.name,
                    len(file_bytes),
                    storage_uri,
                )
                return {
                    "uploaded": True,
                    "bucket": bucket_name,
                    "object_path": object_path,
                    "storage_uri": storage_uri,
                    "storage_url": storage_url,
                    "size_bytes": len(file_bytes),
                }
            logger.warning("Gagal unggah PDF ke Supabase Storage [%d]: %s", resp.status_code, resp.text)
            return {
                "uploaded": False,
                "status_code": resp.status_code,
                "reason": resp.text[:200],
            }
    except Exception as exc:
        logger.warning("Koneksi unggah Supabase Storage gagal: %s", exc)
        return {"uploaded": False, "reason": str(exc)}


async def push_intake_to_supabase(intake_data: Dict[str, Any]) -> bool:
    """
    Sinkronisasi rekaman intake naskah ke tabel ula_intake_records di Supabase Cloud,
    termasuk meng-attach berkas fisik PDF ke Supabase Storage Bucket bila tersedia.
    """
    url, key = get_supabase_config()
    if not url or not key:
        logger.debug("Supabase URL/Key belum dikonfigurasi. Melewati push cloud.")
        return False

    intake_id = str(intake_data.get("intake_id", ""))
    local_lampiran = intake_data.get("lampiran_path")
    meta_dict = dict(intake_data.get("metadata_terekstrak") or {})

    # Jika ada berkas fisik lokal, unggah ke Supabase Storage terlebih dahulu
    cloud_lampiran_ref = local_lampiran
    if local_lampiran and Path(str(local_lampiran)).is_file():
        storage_res = await upload_pdf_to_supabase_storage(str(local_lampiran), intake_id)
        meta_dict["supabase_storage"] = storage_res
        meta_dict["local_archived_path"] = str(local_lampiran)
        if storage_res.get("uploaded"):
            cloud_lampiran_ref = storage_res.get("storage_uri") or str(local_lampiran)

    payload = {
        "intake_id": intake_id,
        "nomor_resi_sementara": intake_data.get("nomor_resi_sementara"),
        "waktu_registrasi": intake_data.get("waktu_registrasi_utc"),
        "kanal_asal": intake_data.get("kanal_asal"),
        "pengirim": intake_data.get("pengirim"),
        "perihal": intake_data.get("perihal"),
        "sifat_surat": intake_data.get("sifat_surat", "BIASA"),
        "unit_tujuan": intake_data.get("unit_tujuan", "DITJEN_BINA_BANGDA"),
        "catatan_loket": intake_data.get("catatan_loket"),
        "lampiran_path": cloud_lampiran_ref,
        "metadata_terekstrak": meta_dict,
        "status_sync_srikandi": intake_data.get("status_sync_srikandi", "PENDING_SRIKANDI_UPLOAD"),
    }

    endpoint = f"{url.rstrip('/')}/rest/v1/ula_intake_records"
    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.post(endpoint, headers=_get_headers(key), json=payload)
            if resp.status_code in (200, 201):
                logger.info("Sukses push intake '%s' ke Supabase Cloud", intake_id)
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
    unit_tujuan: Optional[str] = None,
    pengirim: Optional[str] = None,
    perihal: Optional[str] = None,
    sifat_surat: Optional[str] = None,
    metadata_terekstrak: Optional[Dict[str, Any]] = None,
) -> bool:
    """Memperbarui status atau koreksi metadata naskah di Supabase Cloud."""
    url, key = get_supabase_config()
    if not url or not key:
        return False

    payload: Dict[str, Any] = {}
    if status_sync_srikandi is not None:
        payload["status_sync_srikandi"] = status_sync_srikandi.strip().upper()
    if nomor_agenda_srikandi is not None:
        payload["nomor_agenda_srikandi"] = nomor_agenda_srikandi.strip()
    if catatan_loket is not None:
        payload["catatan_loket"] = catatan_loket.strip()
    if unit_tujuan is not None:
        payload["unit_tujuan"] = unit_tujuan.strip()
    if pengirim is not None:
        payload["pengirim"] = pengirim.strip()
    if perihal is not None:
        payload["perihal"] = perihal.strip()
    if sifat_surat is not None:
        payload["sifat_surat"] = sifat_surat.strip().upper()
    if metadata_terekstrak is not None:
        payload["metadata_terekstrak"] = metadata_terekstrak

    if not payload:
        return True

    payload["updated_at"] = datetime.now(timezone.utc).isoformat()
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
        logger.warning("Gagal mengambil data cloud intake: %s", exc)
        return []


_CANONICAL_UNITS: tuple[str, ...] = (
    "Dir. Sinkronisasi Urusan Pemda I",
    "Dir. Sinkronisasi Urusan Pemda II",
    "Dir. Sinkronisasi Urusan Pemda III",
    "Dir. Sinkronisasi Urusan Pemda IV",
    "Dir. Perenc, Evaluasi & Informasi Bangda",
    "Sekretaris Dirjen",
    "Kabag Umum",
    "Kabag Perencanaan",
    "Kabag Keuangan",
    "Kabag Kepegawaian",
    "Kasubbag TU Pimpinan",
    "Bagian PUU",
)

_UNIT_ALIAS_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"\bsupd\s+iv\b|\bsupd\s*4\b", re.I), "Dir. Sinkronisasi Urusan Pemda IV"),
    (re.compile(r"\bsupd\s+iii\b|\bsupd\s*3\b", re.I), "Dir. Sinkronisasi Urusan Pemda III"),
    (re.compile(r"\bsupd\s+ii\b|\bsupd\s*2\b", re.I), "Dir. Sinkronisasi Urusan Pemda II"),
    (re.compile(r"\bsupd\s+i\b|\bsupd\s*1\b", re.I), "Dir. Sinkronisasi Urusan Pemda I"),
    (re.compile(r"\b(?:peipd|peib)\b", re.I), "Dir. Perenc, Evaluasi & Informasi Bangda"),
    (re.compile(r"\bsesditjen\b|\bsekretaris\s+(?:dirjen|ditjen)\b", re.I), "Sekretaris Dirjen"),
    (re.compile(r"\bkabag\s*umum\b|\bbagian\s+umum\b", re.I), "Kabag Umum"),
    (re.compile(r"\bkabag\s*ren\b|\bkabag\s+perencanaa?n\b", re.I), "Kabag Perencanaan"),
    (re.compile(r"\bkabag\s*keu\b|\bkabag\s+keuangan\b", re.I), "Kabag Keuangan"),
    (re.compile(r"\bkabag\s+kepegawaian\b|\bkasub+ag\s+sdm\b", re.I), "Kabag Kepegawaian"),
    (re.compile(r"\bkasub+ag\s+tu\s+pimp(?:inan)?\b|\btupim\b", re.I), "Kasubbag TU Pimpinan"),
    (re.compile(r"\b(?:bagian|substansi)?\s*puu\b", re.I), "Bagian PUU"),
)


def _resolve_unit_tujuan_candidates(raw_unit: str) -> List[str]:
    """Petakan input `unit_tujuan` bebas/singkatan ke nama unit kanonik untuk filter `text[]`."""
    cleaned = re.sub(r"\s+", " ", raw_unit.strip())
    if not cleaned:
        return []

    matched: List[str] = []
    for pattern, canonical in _UNIT_ALIAS_PATTERNS:
        if pattern.search(cleaned) and canonical not in matched:
            matched.append(canonical)
    if matched:
        return matched

    lowered = cleaned.lower()
    if lowered == "supd":
        return list(_CANONICAL_UNITS[:4])
    substr_matches = [u for u in _CANONICAL_UNITS if lowered in u.lower()]
    if substr_matches:
        return substr_matches

    return [cleaned]


def _format_postgrest_cs_array(value: str) -> str:
    """Format nilai tunggal menjadi literal array PostgREST `cs.{\"...\"}`."""
    escaped = value.replace("\\", "\\\\").replace('"', '\\"')
    return f'cs.{{"{escaped}"}}'


def _sanitize_postgrest_term(raw: str) -> str:
    """Bersihkan karakter operator PostgREST agar filter `or=(...)` tetap aman.

    Tanda kutip/apostrof (mis. ``DARUSSA'ADAH``) diubah menjadi wildcard ``*``
    agar pencocokan ``ilike`` tetap menemukan kata berapostrof.
    """
    cleaned = re.sub(r"[*,()\"'\\]+", "*", raw).strip("* ")
    return re.sub(r"\*+", "*", cleaned)


def _parse_content_range_total(content_range: str | None, fallback: int) -> int:
    """Ekstrak total baris dari header Content-Range PostgREST (mis. `0-9/1501`)."""
    if not content_range or "/" not in content_range:
        return fallback
    total_part = content_range.rsplit("/", 1)[-1].strip()
    if total_part.isdigit():
        return int(total_part)
    return fallback


async def search_cloud_archive(
    query: Optional[str] = None,
    tahun: Optional[int] = None,
    unit_tujuan: Optional[str] = None,
    kode_klasifikasi: Optional[str] = None,
    stream: Optional[str] = None,
    doc_id: Optional[str] = None,
    include_ocr_text: bool = False,
    days_back: Optional[int] = None,
    date_from: Optional[str] = None,
    limit: int = 10,
    offset: int = 0,
) -> Dict[str, Any]:
    """Mencari arsip korespondensi ULA secara realtime di Supabase (`ula_archive_correspondence`)."""
    url, key = get_supabase_config()
    if not url or not key:
        return {
            "success": False,
            "error": "Konfigurasi Supabase (SUPABASE_URL / SUPABASE_SECRET_KEY) belum tersedia.",
            "total": 0,
            "items": [],
        }

    from servers.ula.tools.srikandi_archive import parse_archive_date, resolve_date_from

    safe_limit = max(1, min(int(limit or 10), 50))
    safe_offset = max(0, int(offset or 0))
    cutoff_date = resolve_date_from(date_from, days_back)

    base_cols = [
        "doc_id",
        "tahun",
        "file_name",
        "gdrive_file_id",
        "gdrive_url",
        "total_pages",
        "jenis_halaman_1",
        "surat_dari",
        "kategori_pengirim",
        "tgl_surat",
        "diterima_tgl",
        "no_agenda",
        "no_surat",
        "kode_klasifikasi",
        "hal",
        "diteruskan_kepada",
        "arahan_lanjut",
        "catatan_tulisan_tangan",
        "sifat_pekerjaan",
        "sub_kategori_pekerjaan",
        "urusan_terkait",
        "stream",
        "updated_at",
    ]
    if include_ocr_text:
        base_cols.append("teks_ocr_lokal")

    params: Dict[str, str] = {
        "select": ",".join(base_cols),
        "order": "tahun.desc.nullslast,updated_at.desc.nullslast",
        "limit": str(safe_limit),
        "offset": str(safe_offset),
    }
    if doc_id and str(doc_id).strip():
        params["doc_id"] = f"eq.{str(doc_id).strip()}"
    if tahun is not None:
        params["tahun"] = f"eq.{int(tahun)}"
    unit_or_expr: Optional[str] = None
    if unit_tujuan and str(unit_tujuan).strip():
        unit_candidates = _resolve_unit_tujuan_candidates(str(unit_tujuan))
        if len(unit_candidates) == 1:
            params["diteruskan_kepada"] = _format_postgrest_cs_array(unit_candidates[0])
        elif len(unit_candidates) > 1:
            unit_or_expr = "(" + ",".join(
                f"diteruskan_kepada.{_format_postgrest_cs_array(c)}" for c in unit_candidates
            ) + ")"
    if kode_klasifikasi and str(kode_klasifikasi).strip():
        term_k = _sanitize_postgrest_term(str(kode_klasifikasi))
        if term_k:
            params["kode_klasifikasi"] = f"ilike.{term_k}*"
    if stream and str(stream).strip():
        params["stream"] = f"eq.{str(stream).strip()}"
    if cutoff_date is not None:
        params["updated_at"] = f"gte.{cutoff_date.isoformat()}T00:00:00"
    query_or_expr: Optional[str] = None
    if query and str(query).strip():
        q = _sanitize_postgrest_term(str(query))
        if q:
            query_or_expr = (
                f"(hal.ilike.*{q}*,"
                f"surat_dari.ilike.*{q}*,"
                f"no_surat.ilike.*{q}*,"
                f"no_agenda.ilike.*{q}*,"
                f"doc_id.ilike.*{q}*,"
                f"teks_ocr_lokal.ilike.*{q}*)"
            )

    if query_or_expr and unit_or_expr:
        params["and"] = f"(or{query_or_expr},or{unit_or_expr})"
    elif query_or_expr:
        params["or"] = query_or_expr
    elif unit_or_expr:
        params["or"] = unit_or_expr

    headers = _get_headers(key)
    headers["Prefer"] = "count=exact"
    endpoint = f"{url.rstrip('/')}/rest/v1/ula_archive_correspondence"

    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.get(endpoint, headers=headers, params=params)
            if resp.status_code in (200, 206):
                items = resp.json()
                total = _parse_content_range_total(resp.headers.get("content-range"), len(items))
                if cutoff_date is not None:
                    filtered = []
                    for it in items:
                        it_date = (
                            parse_archive_date(it.get("diterima_tgl"))
                            or parse_archive_date(it.get("tgl_surat"))
                            or parse_archive_date(it.get("updated_at"))
                        )
                        if it_date is None or it_date >= cutoff_date:
                            filtered.append(it)
                    items = filtered
                    total = len(items)
                return {
                    "success": True,
                    "source": "supabase_cloud",
                    "table": "ula_archive_correspondence",
                    "total": total,
                    "limit": safe_limit,
                    "offset": safe_offset,
                    "date_from_applied": cutoff_date.isoformat() if cutoff_date else None,
                    "items": items,
                }
            logger.warning("Gagal cari arsip Supabase [%d]: %s", resp.status_code, resp.text[:200])
            return {
                "success": False,
                "error": f"Supabase HTTP {resp.status_code}: {resp.text[:200]}",
                "total": 0,
                "items": [],
            }
    except Exception as exc:
        logger.warning("Koneksi pencarian arsip Supabase gagal: %s", exc)
        return {
            "success": False,
            "error": str(exc),
            "total": 0,
            "items": [],
        }
