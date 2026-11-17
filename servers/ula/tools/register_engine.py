"""
Sub-modul Register Engine untuk MCP ULA Ditjen Bina Bangda.

Mengelola penomoran register loket secara atomik dan terstandar:
- Berkas Eksternal: {nomor:04d}/L/{tahun} (contoh: 0001/L/2026)
- Berkas Internal:  {nomor:04d}/{unit}/Bangda/{tahun} (contoh: 0001/SUPD II/Bangda/2026)
"""
from __future__ import annotations

from datetime import datetime, timezone
import logging
import re
from typing import Any, Dict, List, Optional, Tuple

from servers.ula.tools.db import get_ula_db, init_ula_db_schema

logger = logging.getLogger(__name__)

# Daftar direktorat resmi di lingkungan Ditjen Bina Pembangunan Daerah
OFFICIAL_DIRECTORATES = {
    "SUPD I": "SUPD I",
    "SUPD II": "SUPD II",
    "SUPD III": "SUPD III",
    "SUPD IV": "SUPD IV",
    "PEIPD": "PEIPD",
    "SEKRETARIAT": "Sekretariat",
}


def normalize_directorate_name(unit_input: Optional[str]) -> str:
    """Menstandarisasi nama direktorat/unit pengusul internal Ditjen Bina Bangda."""
    if not unit_input or not str(unit_input).strip():
        return "Sekretariat"

    raw = str(unit_input).strip()
    upper = raw.upper()

    # Cek kecocokan pola
    if re.search(r"SUPD[\s_\-]*I(?![IVX])", upper) or "SUPD 1" in upper or "SUPD_1" in upper:
        return "SUPD I"
    if re.search(r"SUPD[\s_\-]*II(?![IVX])", upper) or "SUPD 2" in upper or "SUPD_2" in upper:
        return "SUPD II"
    if re.search(r"SUPD[\s_\-]*III(?![IVX])", upper) or "SUPD 3" in upper or "SUPD_3" in upper:
        return "SUPD III"
    if re.search(r"SUPD[\s_\-]*IV(?![IVX])", upper) or "SUPD 4" in upper or "SUPD_4" in upper:
        return "SUPD IV"
    if "PEIPD" in upper or "PERENCANAAN, EVALUASI" in upper:
        return "PEIPD"
    if any(k in upper for k in ("SEKRETARIAT", "SETDITJEN", "SESDITJEN", "BAGIAN UMUM", "KEUANGAN", "KEPEGAWAIAN", "PERENCANAAN")):
        return "Sekretariat"
    if "PUU" in upper or "HUKUM" in upper:
        return "Subdit PUU"

    # Default fallback: bersihkan karakter khusus jika ada
    cleaned = re.sub(r"[^a-zA-Z0-9\s]", "", raw).strip()
    return cleaned if cleaned else "Sekretariat"


def allocate_register_number(
    kategori: str = "EKSTERNAL",
    unit_input: Optional[str] = None,
    tahun: Optional[int] = None,
) -> Tuple[int, str, str]:
    """
    Mengalokasikan nomor register berikutnya secara atomik dan thread-safe.

    Returns:
        Tuple[sequence_number, formatted_string, unit_kode]
        Contoh eksternal: (1, '0001/L/2026', 'L')
        Contoh internal:  (1, '0001/SUPD II/Bangda/2026', 'SUPD II')
    """
    if tahun is None:
        tahun = datetime.now(timezone.utc).year

    kategori_clean = "INTERNAL" if str(kategori).strip().upper() == "INTERNAL" else "EKSTERNAL"

    if kategori_clean == "EKSTERNAL":
        unit_kode = "L"
    else:
        unit_kode = normalize_directorate_name(unit_input)

    now_iso = datetime.now(timezone.utc).isoformat()
    init_ula_db_schema()

    with get_ula_db() as conn:
        cursor = conn.cursor()
        cursor.execute(
            """
            INSERT INTO ula_register_sequences (tahun, kategori, unit_kode, last_number, updated_at)
            VALUES (?, ?, ?, 1, ?)
            ON CONFLICT(tahun, kategori, unit_kode) DO UPDATE SET
                last_number = last_number + 1,
                updated_at = excluded.updated_at
            RETURNING last_number;
            """,
            (tahun, kategori_clean, unit_kode, now_iso),
        )
        row = cursor.fetchone()
        seq = row[0] if row else 1

    if kategori_clean == "EKSTERNAL":
        formatted = f"{seq:04d}/L/{tahun}"
    else:
        formatted = f"{seq:04d}/{unit_kode}/Bangda/{tahun}"

    return seq, formatted, unit_kode


def preview_next_register_number(
    kategori: str = "EKSTERNAL",
    unit_input: Optional[str] = None,
    tahun: Optional[int] = None,
) -> Tuple[int, str, str]:
    """
    Melihat nomor register berikutnya tanpa menaikkan counter.

    Returns:
        Tuple[next_sequence, formatted_string, unit_kode]
    """
    if tahun is None:
        tahun = datetime.now(timezone.utc).year

    kategori_clean = "INTERNAL" if str(kategori).strip().upper() == "INTERNAL" else "EKSTERNAL"

    if kategori_clean == "EKSTERNAL":
        unit_kode = "L"
    else:
        unit_kode = normalize_directorate_name(unit_input)

    init_ula_db_schema()

    with get_ula_db() as conn:
        cursor = conn.cursor()
        cursor.execute(
            """
            SELECT last_number FROM ula_register_sequences
            WHERE tahun = ? AND kategori = ? AND unit_kode = ?
            """,
            (tahun, kategori_clean, unit_kode),
        )
        row = cursor.fetchone()
        last = row[0] if row else 0

    next_seq = last + 1
    if kategori_clean == "EKSTERNAL":
        formatted = f"{next_seq:04d}/L/{tahun}"
    else:
        formatted = f"{next_seq:04d}/{unit_kode}/Bangda/{tahun}"

    return next_seq, formatted, unit_kode


def get_register_sequences_summary(tahun: Optional[int] = None) -> List[Dict[str, Any]]:
    """Mengambil rekapan seluruh buku register untuk tahun tertentu."""
    if tahun is None:
        tahun = datetime.now(timezone.utc).year

    init_ula_db_schema()

    with get_ula_db() as conn:
        cursor = conn.cursor()
        cursor.execute(
            """
            SELECT tahun, kategori, unit_kode, last_number, updated_at
            FROM ula_register_sequences
            WHERE tahun = ?
            ORDER BY kategori ASC, unit_kode ASC
            """,
            (tahun,),
        )
        rows = cursor.fetchall()

    result = []
    for r in rows:
        kat = r["kategori"]
        uk = r["unit_kode"]
        last = r["last_number"]
        if kat == "EKSTERNAL":
            fmt_last = f"{last:04d}/L/{tahun}" if last > 0 else "-"
        else:
            fmt_last = f"{last:04d}/{uk}/Bangda/{tahun}" if last > 0 else "-"

        result.append({
            "tahun": r["tahun"],
            "kategori": kat,
            "unit_kode": uk,
            "terakhir_nomor": last,
            "format_terakhir": fmt_last,
            "updated_at": r["updated_at"],
        })
    return result
