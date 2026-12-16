#!/usr/bin/env python3
"""Sinkronisasi berkala Google Sheet ULA 2026 (`gid=1295560838`) ke Supabase.

Mengunduh CSV publik dari Google Sheets, memetakan ke skema
``ula_archive_correspondence``, dan melakukan batch upsert idempoten
berdasarkan ``doc_id`` tanpa menyentuh arsip tahun sebelumnya.
"""
from __future__ import annotations

import argparse
import csv
from datetime import datetime, timezone
import hashlib
import logging
from pathlib import Path
import re
import sys
from typing import Any, Dict, List, Optional
from urllib.parse import parse_qs, urlparse

import httpx

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from servers.ula.tools.supabase_client import _get_headers, get_supabase_config  # noqa: E402

DEFAULT_CSV_URL = (
    "https://docs.google.com/spreadsheets/d/"
    "1N6K0mXrGU1aWaUAOB0O97n7LdpooKBI27hu3KqqOAYA/export?format=csv&gid=1295560838"
)
_DRIVE_FILE_RE = re.compile(r"/d/([A-Za-z0-9_-]{10,})")

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("sync_ula_gsheet")


def _clean_str(val: Any) -> Optional[str]:
    if val is None:
        return None
    s = str(val).strip()
    if not s or s.lower() == "null":
        return None
    return s


def _extract_gdrive(url_a: Optional[str], url_b: Optional[str]) -> tuple[Optional[str], Optional[str]]:
    """Ekstrak gdrive_file_id dan normalkan gdrive_url dari kolom unggahan."""
    for raw in (url_a, url_b):
        cleaned = _clean_str(raw)
        if not cleaned:
            continue
        parsed = urlparse(cleaned)
        qs = parse_qs(parsed.query)
        if "id" in qs and qs["id"]:
            fid = qs["id"][0].strip()
            return fid, f"https://drive.google.com/file/d/{fid}/view"
        m = _DRIVE_FILE_RE.search(parsed.path)
        if m:
            fid = m.group(1)
            return fid, f"https://drive.google.com/file/d/{fid}/view"
        return None, cleaned
    return None, None


def _split_unique(*values: Optional[str]) -> List[str]:
    """Gabung nilai dipisah koma/titik-koma menjadi list unik yang rapi."""
    seen: set[str] = set()
    out: List[str] = []
    for v in values:
        cleaned = _clean_str(v)
        if not cleaned:
            continue
        for part in re.split(r"[,;\n]+", cleaned):
            item = part.strip()
            if item and item.lower() != "null" and item not in seen:
                seen.add(item)
                out.append(item)
    return out


def _extract_kode_klasifikasi(no_surat: Optional[str]) -> Optional[str]:
    """Ekstrak kode klasifikasi Permendagri 83/2022 dari awalan nomor surat."""
    if not no_surat:
        return None
    m = re.match(r"^\s*(\d{3}(?:\.\d+)*)\s*/", no_surat)
    if m:
        return m.group(1)
    return None


def _classify_pengirim(surat_dari: Optional[str]) -> Optional[str]:
    """Klasifikasikan pengirim ke enum kanonik seperti arsip 2024."""
    if not surat_dari:
        return None
    s = surat_dari.lower()
    if any(k in s for k in ("kemendagri", "inspektur jenderal", "sekretariat jenderal", "ditjen", "biro ", "bpsdm", "ipdn")):
        return "internal_kemendagri"
    if any(k in s for k in ("gubernur", "pemprov", "pemerintah provinsi", "dprd provinsi", "bappeda prov", "bapenda prov")):
        return "pemda_provinsi"
    if any(k in s for k in ("bupati", "walikota", "wali kota", "pemkab", "pemkot", "pemerintah kabupaten", "pemerintah kota", "dprd kab", "dprd kota")):
        return "pemda_kab_kota"
    if any(k in s for k in ("kementerian", "menteri", "kemenko", "mensesneg", "badan ", "lembaga", "komisi", "bpk", "kpk", "bph", "mahkamah", "kejaksaan", "polri", "tni")):
        return "kementerian_lembaga"
    return "lainnya"


_UNIT_MAP = {
    "dir supd i": "Dir. Sinkronisasi Urusan Pemda I",
    "kasubag tu supd i": "Dir. Sinkronisasi Urusan Pemda I",
    "dir supd ii": "Dir. Sinkronisasi Urusan Pemda II",
    "kasubag tu supd ii": "Dir. Sinkronisasi Urusan Pemda II",
    "dir supd iii": "Dir. Sinkronisasi Urusan Pemda III",
    "kasubag tu supd iii": "Dir. Sinkronisasi Urusan Pemda III",
    "dir supd iv": "Dir. Sinkronisasi Urusan Pemda IV",
    "kasubag tu supd iv": "Dir. Sinkronisasi Urusan Pemda IV",
    "dir peib": "Dir. Perenc, Evaluasi & Informasi Bangda",
    "dir peipd": "Dir. Perenc, Evaluasi & Informasi Bangda",
    "kasubag tu peipd": "Dir. Perenc, Evaluasi & Informasi Bangda",
    "dir perenc": "Dir. Perenc, Evaluasi & Informasi Bangda",
    "sekretaris dirjen": "Sekretaris Dirjen",
    "sekretaris": "Sekretaris Dirjen",
    "kabag umum": "Kabag Umum",
    "bagian umum": "Kabag Umum",
    "kabag perencanaan": "Kabag Perencanaan",
    "kabag perencanaaan": "Kabag Perencanaan",
    "kabag keuangan": "Kabag Keuangan",
    "kabag kepegawaian": "Kabag Kepegawaian",
    "kasubag sdm": "Kabag Kepegawaian",
    "kasubag tu pimpinan": "Kasubbag TU Pimpinan",
    "kasubag tu pimp": "Kasubbag TU Pimpinan",
    "substansi puu": "Bagian PUU",
    "koordinator pada bag. puu": "Bagian PUU",
}


def _normalize_units(units: List[str]) -> List[str]:
    """Normalkan singkatan unit Google Sheet ke nama unit kanonik arsip 2024."""
    seen: set[str] = set()
    out: List[str] = []
    for u in units:
        key = re.sub(r"\s+", " ", u.strip().lower())
        key = key.replace("kasubbag", "kasubag").replace("dit.", "").replace("dir.", "dir")
        key = re.sub(r"\s+", " ", key).strip()
        norm = _UNIT_MAP.get(key, u.strip())
        if norm and norm not in seen:
            seen.add(norm)
            out.append(norm)
    return out


def _infer_pekerjaan(perihal: Optional[str]) -> tuple[str, str]:
    """Turunkan sifat_pekerjaan dan sub_kategori_pekerjaan secara deterministik."""
    s = (perihal or "").lower()
    if any(k in s for k in ("undangan", "rapat", "rakor", "narasumber", "audiensi", "magang", "pkl")):
        return "administratif", "undangan_rapat_narasumber"
    if any(k in s for k in ("raperda", "ranperda", "perda", "perkada", "perbup", "perwal", "rtrw", "rpjpd", "rpjmd", "rkpd")):
        return "substantif", "fasilitasi_evaluasi_perencanaan"
    if any(k in s for k in ("paraf", "harmonisasi", "rancangan perpres", "ranperpres", "rpp", "ruu")):
        return "substantif", "paraf_harmonisasi_regulasi"
    return "substantif", "telaah_kebijakan_data"


def map_gsheet_row(
    row: Dict[str, Any],
    now_iso: Optional[str] = None,
    tahun: int = 2026,
) -> Dict[str, Any]:
    """Petakan satu baris CSV Google Sheet ke payload ``ula_archive_correspondence``."""
    agenda = _clean_str(row.get("Agenda ULA")) or _clean_str(row.get("No Agenda Dirjen (Dispo Ses)"))
    no_agenda_ses = _clean_str(row.get("No Agenda Ses"))
    surat_dari = _clean_str(row.get("Surat Dari"))
    no_surat = _clean_str(row.get("Nomor Surat"))
    tgl_surat = _clean_str(row.get("Tgl Surat Masuk"))
    diterima_tgl = _clean_str(row.get("Tgl Diterima ULA"))
    perihal = _clean_str(row.get("Perihal"))

    prefix = f"{int(tahun)}_gsheet"
    if agenda:
        doc_id = f"{prefix}:{agenda}"
    else:
        raw_key = f"{surat_dari or ''}|{no_surat or ''}|{perihal or ''}|{diterima_tgl or ''}"
        digest = hashlib.sha1(raw_key.encode("utf-8")).hexdigest()[:12]
        doc_id = f"{prefix}:row_{digest}"

    fid, gdrive_url = _extract_gdrive(row.get("Unggahan (DJ/TU Pim)"), row.get("Unggahan (Ses)"))
    raw_units = _split_unique(
        row.get("Diteruskan Kepada (DJ/TU Pim)"),
        row.get("Diteruskan kepada (Ses)"),
        row.get("Diteruskan kepada (Dispo Ses)"),
    )
    diteruskan = _normalize_units(raw_units)
    arahan = _split_unique(row.get("Arahan (DJ/TU Pim)"), row.get("Arahan Ses"))

    for label, col in (("Menteri", "Arahan Menteri"), ("Sekjen", "Arahan Sekjen")):
        val = _clean_str(row.get(col))
        if val:
            arahan.append(f"{label}: {val}")

    status_dispo = _clean_str(row.get("Status Disposisi")) or _clean_str(row.get("Status Mailmerge")) or ""
    notes_parts: List[str] = []
    for label, col in (
        ("Status", "Status Disposisi"),
        ("Status", "Status Mailmerge"),
        ("Dispo Dari", "Dispo Dari"),
        ("Catatan DJ", "Catatan (DJ/TU Pim)"),
        ("Catatan Ses", "Catatan (Ses)"),
        ("No Agenda Ses", "No Agenda Ses"),
    ):
        val = _clean_str(row.get(col))
        if val:
            entry = f"{label}: {val}"
            if entry not in notes_parts:
                notes_parts.append(entry)

    has_dj = bool(_clean_str(row.get("Diteruskan Kepada (DJ/TU Pim)")) or _clean_str(row.get("Tgl Disposisi DJ/TU Pim")))
    has_ses = bool(_clean_str(row.get("Diteruskan kepada (Ses)")) or _clean_str(row.get("Diteruskan kepada (Dispo Ses)")) or no_agenda_ses)
    stream = "setditjen" if (status_dispo == "Dispo Ses" or (has_ses and not has_dj)) else "dirjen"
    sifat_pek, sub_kat = _infer_pekerjaan(perihal)
    safe_agenda = re.sub(r"[/\\]+", "_", agenda or doc_id)

    return {
        "doc_id": doc_id,
        "tahun": int(tahun),
        "file_name": f"{safe_agenda} - Agenda ULABangda.pdf",
        "gdrive_file_id": fid,
        "gdrive_url": gdrive_url,
        "jenis_halaman_1": f"gsheet_agenda_{int(tahun)}",
        "surat_dari": surat_dari,
        "kategori_pengirim": _classify_pengirim(surat_dari),
        "tgl_surat": tgl_surat,
        "diterima_tgl": diterima_tgl,
        "no_agenda": agenda or no_agenda_ses,
        "no_surat": no_surat,
        "kode_klasifikasi": _extract_kode_klasifikasi(no_surat),
        "hal": perihal,
        "diteruskan_kepada": diteruskan or None,
        "arahan_lanjut": arahan or None,
        "catatan_tulisan_tangan": " | ".join(notes_parts) if notes_parts else None,
        "sifat_pekerjaan": sifat_pek,
        "sub_kategori_pekerjaan": sub_kat,
        "stream": stream,
        "updated_at": now_iso or datetime.now(timezone.utc).isoformat(),
    }


def parse_csv_rows(
    csv_text: str,
    now_iso: Optional[str] = None,
    tahun: int = 2026,
) -> List[Dict[str, Any]]:
    """Parse teks CSV menjadi daftar payload unik berdasarkan ``doc_id``."""
    deduped: Dict[str, Dict[str, Any]] = {}
    for row in csv.DictReader(csv_text.splitlines()):
        mapped = map_gsheet_row(row, now_iso=now_iso, tahun=tahun)
        # Lewati baris kosong total tanpa pengirim/perihal/agenda
        if not (mapped.get("no_agenda") or mapped.get("surat_dari") or mapped.get("hal")):
            continue
        deduped[mapped["doc_id"]] = mapped
    return list(deduped.values())


def sync_gsheet_to_supabase(
    csv_url: str = DEFAULT_CSV_URL,
    dry_run: bool = False,
    batch_size: int = 200,
    tahun: int = 2026,
) -> Dict[str, Any]:
    """Unduh CSV Google Sheet dan upsert ke tabel ``ula_archive_correspondence``."""
    resp = httpx.get(csv_url, follow_redirects=True, timeout=30.0)
    resp.raise_for_status()
    records = parse_csv_rows(resp.text, tahun=tahun)
    logger.info("Berhasil membaca %d baris unik (tahun=%d) dari Google Sheet.", len(records), tahun)

    if dry_run:
        return {"success": True, "dry_run": True, "total_parsed": len(records), "upserted": 0}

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

    logger.info("Sinkronisasi selesai: %d baris di-upsert ke ula_archive_correspondence.", upserted)
    return {"success": True, "dry_run": False, "total_parsed": len(records), "upserted": upserted}


def main() -> int:
    parser = argparse.ArgumentParser(description="Sync Google Sheet ULA ke Supabase")
    parser.add_argument("--csv-url", default=DEFAULT_CSV_URL, help="URL export CSV Google Sheet")
    parser.add_argument("--tahun", type=int, default=2026, help="Tahun arsip (default: 2026)")
    parser.add_argument("--dry-run", action="store_true", help="Parse CSV tanpa menulis ke Supabase")
    parser.add_argument("--batch-size", type=int, default=200, help="Ukuran batch upsert PostgREST")
    args = parser.parse_args()

    res = sync_gsheet_to_supabase(
        csv_url=args.csv_url,
        dry_run=args.dry_run,
        batch_size=args.batch_size,
        tahun=args.tahun,
    )
    print(res)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
