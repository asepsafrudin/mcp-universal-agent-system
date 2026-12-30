"""Pembaca Arsip SRIKANDI Lokal (``srikandi_korespondensi.db``) untuk MCP ULA.

Menyediakan pencarian terstruktur lintas tabel ``srikandi_surat``,
``srikandi_lampiran``, dan ``srikandi_vector_index`` secara *read-only*
dan *thread-safe* tanpa memblokir *event loop* FastAPI.
"""
from __future__ import annotations

import asyncio
from datetime import date, datetime, timedelta
import json
import os
from pathlib import Path
import re
import sqlite3
from typing import Any, Dict, List, Optional

_MONTH_MAP: Dict[str, int] = {
    "januari": 1, "january": 1, "jan": 1,
    "februari": 2, "february": 2, "feb": 2,
    "maret": 3, "march": 3, "mar": 3,
    "april": 4, "apr": 4,
    "mei": 5, "may": 5,
    "juni": 6, "june": 6, "jun": 6,
    "juli": 7, "july": 7, "jul": 7,
    "agustus": 8, "august": 8, "agu": 8, "ags": 8, "aug": 8,
    "september": 9, "sep": 9, "sept": 9,
    "oktober": 10, "october": 10, "okt": 10, "oct": 10,
    "november": 11, "nov": 11, "nopember": 11, "nop": 11,
    "desember": 12, "december": 12, "des": 12, "dec": 12,
}
_ISO_DATE_RE = re.compile(r"\b(\d{4})-(\d{1,2})-(\d{1,2})(?![0-9])")
_DMY_NUM_RE = re.compile(r"\b(\d{1,2})[/-](\d{1,2})[/-](\d{4})\b")
_DMY_TEXT_RE = re.compile(r"\b(\d{1,2})\s+([A-Za-z]+)\s+(\d{4})\b")


def parse_archive_date(raw: Any) -> Optional[date]:
    """Parse tanggal format ISO, DD/MM/YYYY, atau tanggal berbahasa Indonesia."""
    text = str(raw or "").strip()
    if not text or text == "-":
        return None
    if m := _ISO_DATE_RE.search(text):
        try:
            return date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
        except ValueError:
            return None
    if m := _DMY_TEXT_RE.search(text):
        month = _MONTH_MAP.get(m.group(2).lower())
        if month:
            try:
                return date(int(m.group(3)), month, int(m.group(1)))
            except ValueError:
                return None
    if m := _DMY_NUM_RE.search(text):
        try:
            return date(int(m.group(3)), int(m.group(2)), int(m.group(1)))
        except ValueError:
            return None
    return None


def resolve_date_from(
    date_from: Optional[str] = None,
    days_back: Optional[int] = None,
    *,
    today: Optional[date] = None,
) -> Optional[date]:
    """Tentukan batas tanggal awal dari `date_from` (YYYY-MM-DD) atau `days_back`."""
    if date_from and str(date_from).strip():
        parsed = parse_archive_date(str(date_from).strip())
        if parsed is not None:
            return parsed
    if days_back is not None:
        days = max(0, int(days_back))
        ref = today or datetime.now().date()
        return ref - timedelta(days=days)
    return None

_REPO_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_SRIKANDI_DB_PATH = _REPO_ROOT / "storage" / "admin_data" / "srikandi_korespondensi.db"


def get_srikandi_db_path() -> Path:
    """Mengembalikan path kanonik database arsip SRIKANDI."""
    override = os.environ.get("SRIKANDI_ARCHIVE_DB_PATH", "").strip()
    if override:
        return Path(override).expanduser().resolve()
    return DEFAULT_SRIKANDI_DB_PATH


def _parse_json_field(raw: Any) -> Any:
    """Parse kolom JSON secara aman dengan fallback ke nilai mentah/list kosong."""
    if raw is None:
        return None
    if isinstance(raw, (dict, list)):
        return raw
    text = str(raw).strip()
    if not text:
        return None
    try:
        return json.loads(text)
    except Exception:  # noqa: BLE001
        return text


def _search_srikandi_sync(
    *,
    query: Optional[str] = None,
    nomor_naskah: Optional[str] = None,
    module_source: Optional[str] = None,
    status_disposisi: Optional[str] = None,
    surat_id: Optional[int] = None,
    include_details: bool = False,
    days_back: Optional[int] = None,
    date_from: Optional[str] = None,
    limit: int = 10,
    offset: int = 0,
    db_path: Optional[Path] = None,
) -> Dict[str, Any]:
    target_db = db_path or get_srikandi_db_path()
    if not target_db.is_file():
        return {
            "success": False,
            "error": f"Database arsip SRIKANDI tidak ditemukan: {target_db}",
            "source": "srikandi_korespondensi_sqlite",
            "total": 0,
            "limit": limit,
            "offset": offset,
            "items": [],
            "lampiran_matches": [],
        }

    safe_limit = max(1, min(int(limit or 10), 50))
    safe_offset = max(0, int(offset or 0))
    cutoff_date = resolve_date_from(date_from, days_back)
    q_clean = (query or "").strip()
    nomor_clean = (nomor_naskah or "").strip()
    mod_clean = (module_source or "").strip()
    status_clean = (status_disposisi or "").strip()

    where_clauses: List[str] = []
    params: List[Any] = []

    if surat_id is not None:
        where_clauses.append("id = ?")
        params.append(int(surat_id))
    if nomor_clean:
        where_clauses.append("nomor_naskah LIKE ?")
        params.append(f"%{nomor_clean}%")
    if mod_clean:
        where_clauses.append("module_source = ?")
        params.append(mod_clean)
    if status_clean:
        where_clauses.append("COALESCE(status_disposisi, '') LIKE ?")
        params.append(f"%{status_clean}%")
    if q_clean:
        like_q = f"%{q_clean}%"
        where_clauses.append(
            "("
            "COALESCE(nomor_naskah, '') LIKE ? OR "
            "COALESCE(perihal, '') LIKE ? OR "
            "COALESCE(pengirim, '') LIKE ? OR "
            "COALESCE(penerima, '') LIKE ? OR "
            "COALESCE(isi_ringkas, '') LIKE ? OR "
            "COALESCE(raw_text, '') LIKE ?"
            ")"
        )
        params.extend([like_q, like_q, like_q, like_q, like_q, like_q])

    where_sql = " AND ".join(where_clauses)
    where_fragment = " WHERE " + where_sql if where_sql else ""

    uri = f"file:{target_db}?mode=ro"
    with sqlite3.connect(uri, uri=True, timeout=5.0) as conn:
        conn.row_factory = sqlite3.Row
        cur = conn.cursor()

        if cutoff_date is not None:
            all_rows = cur.execute(
                """
                SELECT id, profile_id, module_source, nomor_naskah, tanggal_naskah,
                       tanggal_diterima, tanggal_surat, pengirim, penerima, perihal,
                       sifat_naskah, status_disposisi, isi_ringkas, local_file_path,
                       detail_url, detail_metadata, verifikator_json, penandatangan_json,
                       linimasa_json, lampiran_urls, raw_text, scraped_at
                FROM srikandi_surat
                """ + where_fragment + " ORDER BY id DESC",  # noqa: S608 -- WHERE clauses use only fixed SQL literals and bound values.
                params,
            ).fetchall()
            filtered_rows = []
            for r in all_rows:
                row_date = (
                    parse_archive_date(r["tanggal_naskah"])
                    or parse_archive_date(r["tanggal_surat"])
                    or parse_archive_date(r["tanggal_diterima"])
                    or parse_archive_date(r["scraped_at"])
                )
                if row_date is not None and row_date >= cutoff_date:
                    filtered_rows.append(r)
            total = len(filtered_rows)
            rows = filtered_rows[safe_offset : safe_offset + safe_limit]
        else:
            total = int(
                cur.execute(
                    "SELECT COUNT(*) FROM srikandi_surat" + where_fragment,  # noqa: S608 -- WHERE clauses use only fixed SQL literals and bound values.
                    params,
                ).fetchone()[0]
            )

            rows = cur.execute(
                """
                SELECT id, profile_id, module_source, nomor_naskah, tanggal_naskah,
                       tanggal_diterima, tanggal_surat, pengirim, penerima, perihal,
                       sifat_naskah, status_disposisi, isi_ringkas, local_file_path,
                       detail_url, detail_metadata, verifikator_json, penandatangan_json,
                       linimasa_json, lampiran_urls, raw_text, scraped_at
                FROM srikandi_surat
                """ + where_fragment + " ORDER BY id DESC LIMIT ? OFFSET ?",  # noqa: S608 -- WHERE clauses use only fixed SQL literals and bound values.
                [*params, safe_limit, safe_offset],
            ).fetchall()

        # Ambil daftar lampiran per nomor_naskah secara batch agar efisien
        nomors = sorted(
            {(r["nomor_naskah"] or "").strip() for r in rows if (r["nomor_naskah"] or "").strip()}
        )
        lampiran_by_nomor: Dict[str, List[Dict[str, Any]]] = {}
        if nomors:
            placeholders = ",".join("?" for _ in nomors)
            lamp_sql = (
                "SELECT id, nomor_naskah, filename, file_type, file_size, local_path, download_url, downloaded_at "
                "FROM srikandi_lampiran WHERE nomor_naskah IN (" + placeholders + ") ORDER BY id ASC"
            )
            lamp_rows = cur.execute(lamp_sql, nomors).fetchall()
            for lr in lamp_rows:
                num = (lr["nomor_naskah"] or "").strip()
                lampiran_by_nomor.setdefault(num, []).append(
                    {
                        "id": lr["id"],
                        "filename": lr["filename"],
                        "file_type": lr["file_type"],
                        "file_size": lr["file_size"],
                        "local_path": lr["local_path"],
                        "download_url": lr["download_url"],
                        "downloaded_at": lr["downloaded_at"],
                    }
                )

        items: List[Dict[str, Any]] = []
        want_full = bool(include_details or surat_id is not None)
        for r in rows:
            num = (r["nomor_naskah"] or "").strip()
            item: Dict[str, Any] = {
                "id": r["id"],
                "module_source": r["module_source"] or "",
                "nomor_naskah": num or "-",
                "tanggal_naskah": r["tanggal_naskah"] or r["tanggal_surat"] or "-",
                "tanggal_diterima": r["tanggal_diterima"] or "-",
                "pengirim": r["pengirim"] or "-",
                "penerima": r["penerima"] or "-",
                "perihal": r["perihal"] or "-",
                "sifat_naskah": r["sifat_naskah"] or "-",
                "status_disposisi": r["status_disposisi"] or "-",
                "isi_ringkas": (r["isi_ringkas"] or "")[:1200 if want_full else 350],
                "local_file_path": r["local_file_path"] or "",
                "detail_url": r["detail_url"] or "",
                "lampiran": lampiran_by_nomor.get(num, []),
                "scraped_at": r["scraped_at"] or "",
            }
            if want_full:
                item["verifikator"] = _parse_json_field(r["verifikator_json"])
                item["penandatangan"] = _parse_json_field(r["penandatangan_json"])
                item["linimasa"] = _parse_json_field(r["linimasa_json"])
                item["detail_metadata"] = _parse_json_field(r["detail_metadata"])
                item["lampiran_urls"] = _parse_json_field(r["lampiran_urls"])
                raw_txt = (r["raw_text"] or "").strip()
                if raw_txt:
                    item["raw_text_excerpt"] = raw_txt[:3000]
            items.append(item)

        lampiran_matches: List[Dict[str, Any]] = []
        if q_clean and surat_id is None:
            like_q = f"%{q_clean}%"
            vec_rows = cur.execute(
                """
                SELECT id, nomor_naskah, perihal, tanggal_naskah, pengirim, filename, local_path, chunk_index, chunk_text
                FROM srikandi_vector_index
                WHERE chunk_text LIKE ? OR perihal LIKE ? OR nomor_naskah LIKE ? OR filename LIKE ?
                ORDER BY id DESC
                LIMIT ?
                """,
                (like_q, like_q, like_q, like_q, min(safe_limit, 15)),
            ).fetchall()
            for vr in vec_rows:
                lampiran_matches.append(
                    {
                        "vector_id": vr["id"],
                        "nomor_naskah": vr["nomor_naskah"] or "-",
                        "perihal": vr["perihal"] or "-",
                        "tanggal_naskah": vr["tanggal_naskah"] or "-",
                        "pengirim": vr["pengirim"] or "-",
                        "filename": vr["filename"] or "",
                        "local_path": vr["local_path"] or "",
                        "chunk_index": vr["chunk_index"],
                        "cuplikan_teks": " ".join((vr["chunk_text"] or "").split())[:500],
                    }
                )

    return {
        "success": True,
        "source": "srikandi_korespondensi_sqlite",
        "total": total,
        "limit": safe_limit,
        "offset": safe_offset,
        "date_from_applied": cutoff_date.isoformat() if cutoff_date else None,
        "items": items,
        "lampiran_matches": lampiran_matches,
    }


async def search_srikandi_archive(
    *,
    query: Optional[str] = None,
    nomor_naskah: Optional[str] = None,
    module_source: Optional[str] = None,
    status_disposisi: Optional[str] = None,
    surat_id: Optional[int] = None,
    include_details: bool = False,
    days_back: Optional[int] = None,
    date_from: Optional[str] = None,
    limit: int = 10,
    offset: int = 0,
    db_path: Optional[Path] = None,
) -> Dict[str, Any]:
    """Mencari arsip naskah & lampiran SRIKANDI secara async (non-blocking)."""
    try:
        return await asyncio.to_thread(
            _search_srikandi_sync,
            query=query,
            nomor_naskah=nomor_naskah,
            module_source=module_source,
            status_disposisi=status_disposisi,
            surat_id=surat_id,
            include_details=include_details,
            days_back=days_back,
            date_from=date_from,
            limit=limit,
            offset=offset,
            db_path=db_path,
        )
    except Exception as exc:  # noqa: BLE001
        return {
            "success": False,
            "error": str(exc),
            "source": "srikandi_korespondensi_sqlite",
            "total": 0,
            "limit": limit,
            "offset": offset,
            "items": [],
            "lampiran_matches": [],
        }
