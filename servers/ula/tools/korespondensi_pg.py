"""
Lapisan Query Read-Only Lintas-Unit ke PostgreSQL (:5433) untuk MCP ULA Server.

Membaca data korespondensi Ditjen Bina Pembangunan Daerah secara menyeluruh
(lintas unit, tidak terkunci pada PUU saja) dari ``korespondensi_raw_pool``
dengan pengayaan (enrichment) opsional ke ``surat_masuk_puu_internal``,
``surat_keluar_puu``, ``lembar_disposisi``, dan ``mcp_korespondensi_unified``.
"""
from __future__ import annotations

import datetime
import logging
import os
import re
from typing import Any, Dict, List, Optional

import psycopg2
from psycopg2.extras import RealDictCursor

logger = logging.getLogger(__name__)

_MAX_LIMIT = 50

_SORT_COLUMN_MAP: Dict[str, str] = {
    "default": "COALESCE(r.tanggal_diterima_ula, r.tanggal, r.ingested_at::date)",
    "tanggal": "r.tanggal",
    "tanggal_diterima_ula": "r.tanggal_diterima_ula",
    "tanggal_diterima_puu": "si.tanggal_diterima_puu",
    "tanggal_disposisi_ses": "r.tanggal_disposisi_ses",
    "nomor_nd": "r.nomor_nd",
    "dari": "r.dari",
    "no_agenda": "r.no_agenda",
    "agenda_puu": "COALESCE(ld.agenda_puu, si.agenda_puu)",
    "owner_unit": "r.owner_unit",
    "id": "r.id",
}


def _get_pg_connection():
    """Membuka koneksi read-only ke PostgreSQL ``mcp_knowledge`` (port 5433)."""
    conn = psycopg2.connect(
        dbname=os.getenv("PG_DB") or os.getenv("PG_DATABASE") or "mcp_knowledge",
        user=os.getenv("PG_USER", "mcp_user"),
        password=os.getenv("POSTGRES_PASSWORD") or os.getenv("PG_PASSWORD") or "",
        host=os.getenv("PG_HOST", "127.0.0.1"),
        port=int(os.getenv("PG_PORT", "5433")),
        connect_timeout=3,
    )
    conn.set_session(readonly=True, autocommit=True)
    return conn


def _serialize_row(row: Dict[str, Any]) -> Dict[str, Any]:
    """Konversi nilai date/datetime/UUID agar aman diserialisasi ke JSON."""
    serialized: Dict[str, Any] = {}
    for key, val in row.items():
        if hasattr(val, "isoformat"):
            serialized[key] = val.isoformat()
        elif val is not None and type(val).__name__ == "UUID":
            serialized[key] = str(val)
        else:
            serialized[key] = val
    return serialized


def _parse_iso_date(value: Optional[str], param_name: str) -> Optional[datetime.date]:
    """Validasi string tanggal ISO (YYYY-MM-DD)."""
    if value is None or not str(value).strip():
        return None
    try:
        return datetime.date.fromisoformat(str(value).strip())
    except ValueError as exc:
        raise ValueError(
            f"Format '{param_name}' harus YYYY-MM-DD (diterima: {value!r})."
        ) from exc


def search_korespondensi_bangda(
    query: Optional[str] = None,
    unit: Optional[str] = None,
    jenis: Optional[str] = None,
    tahun: Optional[int] = None,
    status: Optional[str] = None,
    tanggal_dari: Optional[str] = None,
    tanggal_sampai: Optional[str] = None,
    sort_by: Optional[str] = None,
    sort_order: Optional[str] = None,
    limit: int = 20,
    offset: int = 0,
) -> Dict[str, Any]:
    """Mencari dan mengurutkan data korespondensi lintas unit Ditjen Bangda secara read-only.

    Tidak mengunci filter pada PUU/HUKUM: secara default mengembalikan surat
    dari seluruh unit kerja di ``korespondensi_raw_pool`` kecuali parameter
    ``unit`` diisi secara eksplisit.
    """
    safe_limit = max(1, min(int(limit or 20), _MAX_LIMIT))
    safe_offset = max(0, int(offset or 0))

    sort_key = (sort_by or "default").strip().lower()
    if sort_key not in _SORT_COLUMN_MAP:
        allowed = ", ".join(sorted(k for k in _SORT_COLUMN_MAP if k != "default"))
        raise ValueError(
            f"Parameter 'sort_by' tidak valid: {sort_by!r}. Pilihan: {allowed}."
        )
    sort_expr = _SORT_COLUMN_MAP[sort_key]

    order_norm = (sort_order or "desc").strip().lower()
    if order_norm not in {"asc", "desc"}:
        raise ValueError(
            f"Parameter 'sort_order' harus 'asc' atau 'desc' (diterima: {sort_order!r})."
        )
    order_sql = "ASC" if order_norm == "asc" else "DESC"

    date_from = _parse_iso_date(tanggal_dari, "tanggal_dari")
    date_to = _parse_iso_date(tanggal_sampai, "tanggal_sampai")

    sql = """
        SELECT
            COUNT(*) OVER() AS total_count,
            r.id AS raw_pool_id,
            r.unique_id,
            r.no_agenda,
            r.no_agenda_ses,
            r.tanggal,
            r.nomor_nd,
            r.dari,
            r.hal,
            r.posisi,
            r.disposisi,
            r.diteruskan_kepada,
            r.owner_unit,
            r.data_group,
            r.source_sheet_name,
            r.tanggal_diterima,
            r.tanggal_diterima_ula,
            r.tanggal_disposisi_ses,
            COALESCE(si.drive_file_url, r.link_file, u.source_url) AS link_berkas,
            si.id AS internal_id,
            si.dari_full,
            si.pic_name,
            si.agenda_puu,
            si.tanggal_diterima_puu,
            COALESCE(si.status_pengiriman, sk.status_pengiriman) AS status_pengiriman,
            sk.id AS keluar_id,
            sk.tujuan AS tujuan_keluar,
            ld.status AS status_disposisi_puu,
            ld.ketua_tim,
            ld.anggota_tim,
            u.ocr_method,
            u.confidence_score
        FROM public.korespondensi_raw_pool r
        LEFT JOIN public.surat_masuk_puu_internal si
            ON (si.raw_pool_id = r.id OR si.unique_id = r.unique_id)
        LEFT JOIN public.surat_keluar_puu sk
            ON (sk.raw_pool_id = r.id OR sk.unique_id = r.unique_id)
        LEFT JOIN public.lembar_disposisi ld
            ON (ld.unique_id = r.unique_id OR (si.id IS NOT NULL AND ld.surat_id = si.id))
        LEFT JOIN LATERAL (
            SELECT source_url, ocr_method, confidence_score
            FROM public.mcp_korespondensi_unified u0
            WHERE r.nomor_nd IS NOT NULL
              AND REPLACE(LOWER(r.nomor_nd), ' ', '') = REPLACE(LOWER(u0.nomor_surat), ' ', '')
            ORDER BY u0.processed_at DESC NULLS LAST
            LIMIT 1
        ) u ON TRUE
        WHERE 1=1
    """
    params: List[Any] = []

    if query and query.strip():
        q_clean = query.strip()
        pat = f"%{q_clean}%"
        robust_pat = f"%{re.sub(r'[.\s]+', '%', q_clean)}%"
        sql += """
            AND (
                r.nomor_nd ILIKE %s OR
                r.hal ILIKE %s OR
                r.dari ILIKE %s OR
                r.diteruskan_kepada ILIKE %s OR
                r.posisi ILIKE %s OR
                r.disposisi ILIKE %s OR
                r.no_agenda ILIKE %s OR
                r.no_agenda_ses ILIKE %s OR
                r.owner_unit ILIKE %s OR
                COALESCE(ld.agenda_puu, si.agenda_puu, '') ILIKE %s OR
                COALESCE(si.dari_full, '') ILIKE %s OR
                COALESCE(si.pic_name, '') ILIKE %s OR
                COALESCE(si.catatan, '') ILIKE %s OR
                COALESCE(ld.ketua_tim::text, '') ILIKE %s OR
                COALESCE(ld.anggota_tim::text, '') ILIKE %s
            )
        """
        params.extend([
            robust_pat,
            robust_pat,
            robust_pat,
            pat,
            pat,
            pat,
            robust_pat,
            robust_pat,
            pat,
            robust_pat,
            robust_pat,
            pat,
            pat,
            pat,
            pat,
        ])

    if unit and unit.strip():
        unit_clean = unit.strip()
        unit_regex = rf"\m{re.escape(unit_clean)}\M"
        sql += """
            AND (
                r.owner_unit ~* %s OR
                r.diteruskan_kepada ~* %s OR
                r.dari ~* %s OR
                r.posisi ~* %s OR
                r.disposisi ~* %s
            )
        """
        params.extend([unit_regex] * 5)

    if jenis and jenis.strip():
        jenis_norm = jenis.strip().lower()
        if jenis_norm in {"internal", "nota_dinas", "nd"}:
            sql += """
                AND (
                    UPPER(COALESCE(r.data_group, '')) = 'INTERNAL'
                    OR si.id IS NOT NULL
                    OR r.source_sheet_name ILIKE '%%internal%%'
                    OR r.source_sheet_name ILIKE '%%nota%%'
                )
            """
        elif jenis_norm in {"eksternal", "masuk"}:
            sql += """
                AND (
                    UPPER(COALESCE(r.data_group, '')) = 'EXTERNAL'
                    OR r.source_sheet_name ILIKE '%%surat masuk%%'
                )
            """
        elif jenis_norm in {"keluar", "surat_keluar"}:
            sql += """
                AND (
                    sk.id IS NOT NULL
                    OR UPPER(COALESCE(r.data_group, '')) = 'KELUAR'
                    OR r.source_sheet_name ILIKE '%%keluar%%'
                )
            """

    if tahun is not None:
        sql += " AND EXTRACT(YEAR FROM COALESCE(r.tanggal, r.tanggal_diterima_ula, r.ingested_at::date)) = %s"
        params.append(int(tahun))

    if date_from is not None:
        sql += " AND COALESCE(r.tanggal, r.tanggal_diterima_ula, r.ingested_at::date) >= %s"
        params.append(date_from)

    if date_to is not None:
        sql += " AND COALESCE(r.tanggal, r.tanggal_diterima_ula, r.ingested_at::date) <= %s"
        params.append(date_to)

    if status and status.strip():
        st_pat = f"%{status.strip()}%"
        sql += """
            AND (
                r.posisi ILIKE %s OR
                r.disposisi ILIKE %s OR
                COALESCE(si.status_pengiriman, sk.status_pengiriman, '') ILIKE %s OR
                COALESCE(ld.status, '') ILIKE %s
            )
        """
        params.extend([st_pat] * 4)

    sql += f"""
        ORDER BY {sort_expr} {order_sql} NULLS LAST, r.id {order_sql}
        LIMIT %s OFFSET %s
    """
    params.extend([safe_limit, safe_offset])

    conn = _get_pg_connection()
    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(sql, tuple(params))
            raw_rows = cur.fetchall()
            total_count = int(raw_rows[0]["total_count"]) if raw_rows and "total_count" in raw_rows[0] else len(raw_rows)
            rows = []
            for r in raw_rows:
                row_dict = dict(r)
                row_dict.pop("total_count", None)
                rows.append(_serialize_row(row_dict))
    finally:
        conn.close()

    return {
        "count": len(rows),
        "total_count": total_count,
        "limit": safe_limit,
        "offset": safe_offset,
        "sort": {
            "sort_by": sort_key,
            "sort_order": order_norm,
        },
        "filters": {
            "query": query,
            "unit": unit,
            "jenis": jenis,
            "tahun": tahun,
            "status": status,
            "tanggal_dari": tanggal_dari,
            "tanggal_sampai": tanggal_sampai,
        },
        "items": rows,
    }


def track_surat_detail(identifier: str) -> Dict[str, Any]:
    """Melacak rincian posisi, linimasa, dan disposisi surat lintas unit Bangda.

    ``identifier`` dapat berupa ``unique_id``, ``nomor_nd``, ``no_agenda``,
    ``agenda_puu``, atau angka ``raw_pool_id``.
    """
    ident = (identifier or "").strip()
    if not ident:
        raise ValueError("Parameter 'identifier' wajib diisi.")

    is_numeric = ident.isdigit()
    sql = """
        SELECT
            r.id AS raw_pool_id,
            r.unique_id,
            r.no_agenda,
            r.no_agenda_ses,
            r.tanggal,
            r.nomor_nd,
            r.dari,
            r.hal,
            r.posisi,
            r.disposisi,
            r.diteruskan_kepada,
            r.owner_unit,
            r.data_group,
            r.sheet_identity,
            r.source_sheet_name,
            r.tanggal_diterima,
            r.tanggal_diterima_ula,
            r.tanggal_disposisi_ses,
            r.link_file,
            r.ingested_at,
            r.updated_at,
            si.id AS internal_id,
            si.dari_full,
            si.no_agenda_dispo,
            COALESCE(ld.agenda_puu, si.agenda_puu) AS agenda_puu,
            si.tanggal_diterima_puu,
            si.pic_name,
            si.pic_kontak,
            COALESCE(si.status_pengiriman, sk.status_pengiriman) AS status_pengiriman,
            COALESCE(si.catatan, sk.catatan) AS catatan,
            si.catatan_pic,
            si.drive_file_url,
            sk.id AS keluar_id,
            sk.tujuan AS tujuan_keluar,
            ld.id AS disposisi_id,
            ld.status AS status_disposisi_puu,
            ld.tanggal_disposisi_puu,
            ld.ketua_tim,
            ld.anggota_tim,
            ld.tindakan AS tindakan_disposisi,
            ld.catatan_disposisi,
            ld.penanggung_jawab,
            ld.file_scan_url,
            u.doc_id AS unified_doc_id,
            u.source_url AS unified_source_url,
            u.context_summary,
            u.ocr_method,
            u.confidence_score
        FROM public.korespondensi_raw_pool r
        LEFT JOIN public.surat_masuk_puu_internal si
            ON (si.raw_pool_id = r.id OR si.unique_id = r.unique_id)
        LEFT JOIN public.surat_keluar_puu sk
            ON (sk.raw_pool_id = r.id OR sk.unique_id = r.unique_id)
        LEFT JOIN public.lembar_disposisi ld
            ON (ld.unique_id = r.unique_id OR (si.id IS NOT NULL AND ld.surat_id = si.id))
        LEFT JOIN LATERAL (
            SELECT doc_id, source_url, context_summary, ocr_method, confidence_score
            FROM public.mcp_korespondensi_unified u0
            WHERE r.nomor_nd IS NOT NULL
              AND REPLACE(LOWER(r.nomor_nd), ' ', '') = REPLACE(LOWER(u0.nomor_surat), ' ', '')
            ORDER BY u0.processed_at DESC NULLS LAST
            LIMIT 1
        ) u ON TRUE
        WHERE (
            r.unique_id = %s
            OR REPLACE(LOWER(COALESCE(r.nomor_nd, '')), ' ', '') = REPLACE(LOWER(%s), ' ', '')
            OR r.no_agenda = %s
            OR r.no_agenda_ses = %s
            OR COALESCE(ld.agenda_puu, si.agenda_puu, '') = %s
            {numeric_id_clause}
        )
        ORDER BY r.id DESC
        LIMIT 5
    """
    if is_numeric:
        sql = sql.format(numeric_id_clause="OR r.id = %s")
        params: List[Any] = [ident, ident, ident, ident, ident, int(ident)]
    else:
        sql = sql.format(numeric_id_clause="")
        params = [ident, ident, ident, ident, ident]

    conn = _get_pg_connection()
    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(sql, tuple(params))
            rows = [_serialize_row(dict(r)) for r in cur.fetchall()]
    finally:
        conn.close()

    return {
        "identifier": ident,
        "found": len(rows) > 0,
        "count": len(rows),
        "matches": rows,
    }
