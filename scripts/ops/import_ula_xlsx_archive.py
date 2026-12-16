#!/usr/bin/env python3
"""Importer arsip korespondensi ULA dari berkas Excel (.xlsx) ke Supabase.

Membaca sheet ``Office_Address_List`` secara read-only, menerapkan aturan
pembersihan deterministik (tanpa memodifikasi berkas sumber), membentuk
``doc_id`` anti-tabrakan untuk nomor agenda duplikat/kosong, dan melakukan
batch upsert idempoten ke ``ula_archive_correspondence``.
"""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import datetime, timezone
import hashlib
import logging
from pathlib import Path
import re
import sys
from typing import Any, Dict, List, Optional, Sequence

import httpx
import openpyxl

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from scripts.cron.sync_ula_gsheet_archive import (  # noqa: E402
    _classify_pengirim,
    _clean_str,
    _extract_kode_klasifikasi,
    _infer_pekerjaan,
)
from servers.ula.tools.supabase_client import _get_headers, get_supabase_config  # noqa: E402

DEFAULT_XLSX_PATH = Path("/mnt/c/Users/aseps/Downloads/Office_Address_List.xlsx")
DEFAULT_SHEET_NAME = "Office_Address_List"

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("import_ula_xlsx")

# Pola regex untuk mengekstrak unit tujuan kanonik dari teks bebas disposisi 2023.
_DISPOSISI_UNIT_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"\b(?:dir\.?\s*|kasub+ag\s+tu\s+(?:dit\.?\s*)?)supd\s+iv\b", re.I), "Dir. Sinkronisasi Urusan Pemda IV"),
    (re.compile(r"\b(?:dir\.?\s*|kasub+ag\s+tu\s+(?:dit\.?\s*)?)supd\s+iii\b", re.I), "Dir. Sinkronisasi Urusan Pemda III"),
    (re.compile(r"\b(?:dir\.?\s*|kasub+ag\s+tu\s+(?:dit\.?\s*)?)supd\s+ii\b", re.I), "Dir. Sinkronisasi Urusan Pemda II"),
    (re.compile(r"\b(?:dir\.?\s*|kasub+ag\s+tu\s+(?:dit\.?\s*)?)supd\s+i\b", re.I), "Dir. Sinkronisasi Urusan Pemda I"),
    (re.compile(r"\b(?:dir\.?\s*|kasub+ag\s+tu\s+(?:dit\.?\s*)?)(?:peipd|peib)\b", re.I), "Dir. Perenc, Evaluasi & Informasi Bangda"),
    (re.compile(r"\bsesditjen\b|\bsekretaris\s+ditjen\b|\bsekretaris\s+dirjen\b", re.I), "Sekretaris Dirjen"),
    (re.compile(r"\bkabag\s*umum\b|\bbagian\s+umum\b", re.I), "Kabag Umum"),
    (re.compile(r"\bkabag\s*ren\b|\bkabag\s+perencanaa?n\b", re.I), "Kabag Perencanaan"),
    (re.compile(r"\bkabag\s*keu\b|\bkabag\s+keuangan\b", re.I), "Kabag Keuangan"),
    (re.compile(r"\bkabag\s+kepegawaian\b|\bkasub+ag\s+sdm\b", re.I), "Kabag Kepegawaian"),
    (re.compile(r"\bkasub+ag\s+tu\s+pimp(?:inan)?\b|\btupim\b", re.I), "Kasubbag TU Pimpinan"),
    (re.compile(r"\b(?:bagian|substansi|koord\.?\s+pada\s+bag(?:ian)?\.?)\s+puu\b", re.I), "Bagian PUU"),
)


def _fix_common_typos(text: Optional[str]) -> Optional[str]:
    """Terapkan perbaikan ejaan & tanggal yang teridentifikasi pada data mentah 2023."""
    if not text:
        return text
    fixed = text
    fixed = fixed.replace("1 Feb ruari 2023", "1 Februari 2023")
    fixed = fixed.replace("30 Januari 20239 fEBRUARI 2023", "30 Januari 2023")
    fixed = fixed.replace("2-023", "2023")
    fixed = fixed.replace("Produk Usha Mikro, UMK", "Produk Usaha Mikro, UMK")
    fixed = fixed.replace("Bangda Buatan Indonesia", "Bangga Buatan Indonesia")
    fixed = fixed.replace("Kementerian PP & Perlindungan Anak RI", "Kementerian PP dan Perlindungan Anak RI")
    fixed = fixed.replace("(9/12023)", "(9/1/2023)")
    fixed = fixed.replace("(19/1/20230", "(19/1/2023)")
    fixed = fixed.replace("angkutan uadara", "angkutan udara")
    fixed = re.sub(r"\bkabagkeu\b", "Kabagkeu", fixed)
    return fixed


def _apply_row_fixes(
    surat_dari: Optional[str],
    no_surat: Optional[str],
    tgl_surat: Optional[str],
    diterima_tgl: Optional[str],
    no_agenda: Optional[str],
    hal: Optional[str],
    dispo_dirjen: Optional[str],
    dispo_sekjen: Optional[str],
    tujuan_surat: Optional[str],
) -> tuple[Optional[str], ...]:
    """Terapkan pembersihan umum + perbaikan kontekstual per baris 2023."""
    surat_dari = _fix_common_typos(surat_dari)
    no_surat = None if no_surat == "-" else no_surat
    tgl_surat = None if tgl_surat == "-" else _fix_common_typos(tgl_surat)
    diterima_tgl = None if diterima_tgl == "-" else _fix_common_typos(diterima_tgl)
    no_agenda = None if no_agenda == "-" else no_agenda
    hal = _fix_common_typos(hal)
    dispo_dirjen = _fix_common_typos(dispo_dirjen)
    dispo_sekjen = _fix_common_typos(dispo_sekjen)
    tujuan_surat = _fix_common_typos(tujuan_surat)

    # Aturan kontekstual spesifik baris:
    if no_agenda == "0166" and surat_dari == "Gubernur Jawa Tengah" and tgl_surat == "22 Januari 2023":
        tgl_surat = "22 Desember 2022"
    if surat_dari == "Bupati Tuban" and tgl_surat == "3 Januari 2022":
        tgl_surat = "3 Januari 2023"
    if surat_dari and "Sahmen Bid. Kemasyarakatan" in surat_dari and diterima_tgl == "4 Januari 2022":
        diterima_tgl = "4 Januari 2023"

    return (
        surat_dari,
        no_surat,
        tgl_surat,
        diterima_tgl,
        no_agenda,
        hal,
        dispo_dirjen,
        dispo_sekjen,
        tujuan_surat,
    )


def extract_units_from_disposisi(*texts: Optional[str]) -> List[str]:
    """Ekstrak daftar unit kanonik dari teks bebas kolom disposisi dan tujuan surat."""
    seen: set[str] = set()
    units: List[str] = []
    combined = " | ".join(t for t in texts if t)
    if not combined:
        return units
    for pattern, canonical in _DISPOSISI_UNIT_PATTERNS:
        if pattern.search(combined) and canonical not in seen:
            seen.add(canonical)
            units.append(canonical)
    return units


def map_xlsx_row(
    row: Sequence[Any],
    *,
    is_duplicate_agenda: bool = False,
    now_iso: Optional[str] = None,
    tahun: int = 2023,
) -> Optional[Dict[str, Any]]:
    """Petakan satu baris sheet ``Office_Address_List`` ke skema ``ula_archive_correspondence``."""
    padded = list(row) + [None] * max(0, 9 - len(row))
    raw_vals = [_clean_str(padded[i]) for i in range(9)]
    if not any(raw_vals):
        return None

    (
        surat_dari,
        no_surat,
        tgl_surat,
        diterima_tgl,
        no_agenda,
        hal,
        dispo_dirjen,
        dispo_sekjen,
        tujuan_surat,
    ) = _apply_row_fixes(*raw_vals)

    if not (no_agenda or surat_dari or hal):
        return None

    prefix = f"{int(tahun)}_xlsx"
    raw_key = "|".join(
        [
            surat_dari or "",
            no_surat or "",
            tgl_surat or "",
            diterima_tgl or "",
            no_agenda or "",
            hal or "",
        ]
    )
    digest = hashlib.sha1(raw_key.encode("utf-8")).hexdigest()

    if no_agenda and not is_duplicate_agenda:
        doc_id = f"{prefix}:{no_agenda}"
    elif no_agenda:
        doc_id = f"{prefix}:{no_agenda}_{digest[:8]}"
    else:
        doc_id = f"{prefix}:row_{digest[:12]}"

    diteruskan = extract_units_from_disposisi(dispo_dirjen, dispo_sekjen, tujuan_surat)

    arahan: List[str] = []
    notes_parts: List[str] = []
    if dispo_dirjen:
        arahan.append(f"Dirjen: {dispo_dirjen}")
        notes_parts.append(f"Disposisi Dirjen: {dispo_dirjen}")
    if dispo_sekjen:
        arahan.append(f"Sekjen/MDN: {dispo_sekjen}")
        notes_parts.append(f"Disposisi Sekjen/MDN: {dispo_sekjen}")
    if tujuan_surat:
        notes_parts.append(f"Tujuan: {tujuan_surat}")

    stream = "setditjen" if (dispo_sekjen and not dispo_dirjen) else "dirjen"
    sifat_pek, sub_kat = _infer_pekerjaan(hal)
    safe_agenda = re.sub(r"[/\\]+", "_", no_agenda or doc_id)

    return {
        "doc_id": doc_id,
        "tahun": int(tahun),
        "file_name": f"{safe_agenda} - Agenda ULABangda.pdf",
        "gdrive_file_id": None,
        "gdrive_url": None,
        "jenis_halaman_1": f"xlsx_agenda_{int(tahun)}",
        "surat_dari": surat_dari,
        "kategori_pengirim": _classify_pengirim(surat_dari),
        "tgl_surat": tgl_surat,
        "diterima_tgl": diterima_tgl,
        "no_agenda": no_agenda,
        "no_surat": no_surat,
        "kode_klasifikasi": _extract_kode_klasifikasi(no_surat),
        "hal": hal,
        "diteruskan_kepada": diteruskan or None,
        "arahan_lanjut": arahan or None,
        "catatan_tulisan_tangan": " | ".join(notes_parts) if notes_parts else None,
        "sifat_pekerjaan": sifat_pek,
        "sub_kategori_pekerjaan": sub_kat,
        "stream": stream,
        "updated_at": now_iso or datetime.now(timezone.utc).isoformat(),
    }


def parse_xlsx_rows(
    xlsx_path: Path,
    *,
    sheet_name: str = DEFAULT_SHEET_NAME,
    now_iso: Optional[str] = None,
    tahun: int = 2023,
) -> List[Dict[str, Any]]:
    """Baca file XLSX secara read-only dan kembalikan payload unik berdasarkan ``doc_id``."""
    wb = openpyxl.load_workbook(xlsx_path, read_only=True, data_only=True)
    try:
        ws = wb[sheet_name]
        raw_rows = list(ws.iter_rows(values_only=True))[1:]
    finally:
        wb.close()

    agenda_counts = Counter(
        _clean_str(r[4])
        for r in raw_rows
        if len(r) > 4 and _clean_str(r[4]) not in (None, "-")
    )

    deduped: Dict[str, Dict[str, Any]] = {}
    for row in raw_rows:
        ag = _clean_str(row[4]) if len(row) > 4 else None
        is_dup = bool(ag and agenda_counts[ag] > 1)
        mapped = map_xlsx_row(
            row,
            is_duplicate_agenda=is_dup,
            now_iso=now_iso,
            tahun=tahun,
        )
        if mapped is not None:
            deduped[mapped["doc_id"]] = mapped

    return list(deduped.values())


def import_xlsx_to_supabase(
    xlsx_path: Path = DEFAULT_XLSX_PATH,
    *,
    sheet_name: str = DEFAULT_SHEET_NAME,
    tahun: int = 2023,
    dry_run: bool = False,
    batch_size: int = 200,
) -> Dict[str, Any]:
    """Parse file XLSX dan upsert payload ke tabel ``ula_archive_correspondence``."""
    if not xlsx_path.is_file():
        raise FileNotFoundError(f"Berkas XLSX tidak ditemukan: {xlsx_path}")

    records = parse_xlsx_rows(xlsx_path, sheet_name=sheet_name, tahun=tahun)
    logger.info("Berhasil membaca %d baris unik (tahun=%d) dari %s.", len(records), tahun, xlsx_path)

    if dry_run:
        return {
            "success": True,
            "dry_run": True,
            "total_parsed": len(records),
            "upserted": 0,
            "sample_doc_ids": [r["doc_id"] for r in records[:5]],
        }

    url, key = get_supabase_config()
    if not url or not key:
        raise RuntimeError("Konfigurasi Supabase (SUPABASE_URL / SUPABASE_SECRET_KEY) belum tersedia.")

    headers = _get_headers(key)
    headers["Prefer"] = "resolution=merge-duplicates,return=minimal"
    endpoint = f"{url.rstrip('/')}/rest/v1/ula_archive_correspondence?on_conflict=doc_id"

    upserted = 0
    with httpx.Client(timeout=30.0) as client:
        for i in range(0, len(records), batch_size):
            batch = records[i : i + batch_size]
            r = client.post(endpoint, headers=headers, json=batch)
            if r.status_code not in (200, 201, 204):
                raise RuntimeError(f"Batch {i // batch_size + 1} gagal [{r.status_code}]: {r.text[:300]}")
            upserted += len(batch)

    logger.info("Import XLSX selesai: %d baris di-upsert ke ula_archive_correspondence.", upserted)
    return {"success": True, "dry_run": False, "total_parsed": len(records), "upserted": upserted}


def main() -> int:
    parser = argparse.ArgumentParser(description="Import arsip korespondensi ULA (.xlsx) ke Supabase")
    parser.add_argument("--xlsx-path", type=Path, default=DEFAULT_XLSX_PATH, help="Lokasi file .xlsx")
    parser.add_argument("--sheet-name", default=DEFAULT_SHEET_NAME, help="Nama sheet Excel")
    parser.add_argument("--tahun", type=int, default=2023, help="Tahun arsip (default: 2023)")
    parser.add_argument("--dry-run", action="store_true", help="Parse XLSX tanpa menulis ke Supabase")
    parser.add_argument("--batch-size", type=int, default=200, help="Ukuran batch upsert PostgREST")
    args = parser.parse_args()

    res = import_xlsx_to_supabase(
        xlsx_path=args.xlsx_path,
        sheet_name=args.sheet_name,
        tahun=args.tahun,
        dry_run=args.dry_run,
        batch_size=args.batch_size,
    )
    print(res)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
