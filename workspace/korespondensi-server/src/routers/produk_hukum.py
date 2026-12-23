"""Router API Produk Hukum Bangda: indeks OCR, pratinjau halaman PDF, verifikasi HITL, dan re-OCR."""
from __future__ import annotations

import asyncio
from collections import defaultdict
import datetime as dt
import hashlib
import json
import logging
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
from typing import Any, Dict, List, Optional, Tuple

import fitz
from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pydantic import BaseModel, Field

from src import config as app_config
from src.security import require_admin_access

logger = logging.getLogger("produk_hukum")

router = APIRouter(prefix="/api/produk-hukum", tags=["produk-hukum"])

FILE_ID_RE = re.compile(r"^[A-Za-z0-9_-]{5,128}$")
DRIVE_LINK_RE = re.compile(r"https://drive\.google\.com/file/d/([a-zA-Z0-9_-]+)")
NOMOR_RE = re.compile(r"NOMOR\s+([A-Z0-9./-]+(?:\s+TAHUN\s+\d{4})?)", re.I)
LAMPIRAN_RE = re.compile(r"\bLAMPIRAN\b", re.I)
DATE_PHRASE_RE = re.compile(
    r"(?:pada\s+tanggal|Jakarta\s*,)\s*(\d{1,2})\s+([A-Za-z]+)\s+(\d{4})",
    re.I,
)
TENTANG_RE = re.compile(r"\bTENTANG\b\s*(.+)", re.I | re.S)

_KOP_SKIP_RE = re.compile(
    r"^(?:SALINAN|MENTERI\s+DALAM\s+NEGERI|REPUBLIK\s+INDONESIA|KEPUTUSAN\s+MENTERI|"
    r"PERATURAN\s+MENTERI|SURAT\s+EDARAN|NOMOR\s+|DENGAN\s+RAHMAT|Menimbang|Mengingat)\b",
    re.I,
)

_BULAN_MAP: Dict[str, int] = {
    "januari": 1, "jan": 1,
    "februari": 2, "pebruari": 2, "feb": 2,
    "maret": 3, "mar": 3,
    "april": 4, "apr": 4,
    "mei": 5, "may": 5,
    "juni": 6, "jun": 6,
    "juli": 7, "jul": 7,
    "agustus": 8, "agustns": 8, "agu": 8, "agt": 8,
    "september": 9, "sep": 9,
    "oktober": 10, "okt": 10,
    "november": 11, "nopember": 11, "nov": 11,
    "desember": 12, "desernber": 12, "des": 12,
}

_BANGDA_ROLE_PATTERNS: Tuple[Tuple[str, re.Pattern[str]], ...] = (
    ("Dirjen Bina Pembangunan Daerah", re.compile(r"direktur\s+jenderal\s+bina\s+pembangunan\s+daerah", re.I)),
    ("Sesditjen Bina Pembangunan Daerah", re.compile(r"sekretaris\s+direktorat\s+jenderal\s+bina\s+pembangunan\s+daerah", re.I)),
    ("Direktur SUPD I", re.compile(r"direktur\s+sinkronisasi\s+urusan\s+pemerintahan\s+daerah\s+i\b", re.I)),
    ("Direktur SUPD II", re.compile(r"direktur\s+sinkronisasi\s+urusan\s+pemerintahan\s+daerah\s+ii\b", re.I)),
    ("Direktur SUPD III", re.compile(r"direktur\s+sinkronisasi\s+urusan\s+pemerintahan\s+daerah\s+iii\b", re.I)),
    ("Direktur SUPD IV", re.compile(r"direktur\s+sinkronisasi\s+urusan\s+pemerintahan\s+daerah\s+iv\b", re.I)),
    ("Direktur PEIPD", re.compile(r"direktur\s+perencanaan,\s+evaluasi\s+dan\s+informasi\s+pembangunan\s+daerah", re.I)),
    ("Ditjen Bina Bangda", re.compile(r"(?:ditjen|direktorat\s+jenderal)\s+bina\s+pembangunan\s+daerah", re.I)),
)

# Hierarki produk hukum (level lebih kecil = lebih tinggi dalam tata urutan perundang-undangan)
_JENIS_HIERARKI_RULES: Tuple[Tuple[int, str, re.Pattern[str]], ...] = (
    (1, "UU", re.compile(r"\bUNDANG[- ]UNDANG\b", re.I)),
    (2, "Perppu", re.compile(r"\bPERATURAN\s+PEMERINTAH\s+PENGGANTI\s+UNDANG[- ]UNDANG\b|\bPERPPU\b", re.I)),
    (3, "PP", re.compile(r"\bPERATURAN\s+PEMERINTAH\b", re.I)),
    (4, "Perpres", re.compile(r"\bPERATURAN\s+PRESIDEN\b", re.I)),
    (5, "Inpres", re.compile(r"\bINSTRUKSI\s+PRESIDEN\b", re.I)),
    (6, "Permendagri", re.compile(r"\bPERATURAN\s+MENTERI\s+DALAM\s+NEGERI\b|\bPERMENDAGRI\b", re.I)),
    (6, "Permen", re.compile(r"\bPERATURAN\s+MENTERI\b", re.I)),
    (7, "Peraturan Bersama", re.compile(r"\bPERATURAN\s+BERSAMA\b", re.I)),
    (8, "Kepmendagri", re.compile(r"\bKEPUTUSAN\s+MENTERI\s+DALAM\s+NEGERI\b|\bKEPMENDAGRI\b", re.I)),
    (8, "Kepmen", re.compile(r"\bKEPUTUSAN\s+MENTERI\b", re.I)),
    (9, "Inmendagri", re.compile(r"\bINSTRUKSI\s+MENTERI\s+DALAM\s+NEGERI\b|\bINMENDAGRI\b", re.I)),
    (10, "SEB", re.compile(r"\bSURAT\s+EDARAN\s+BERSAMA\b|\bSEB\b", re.I)),
    (11, "SE", re.compile(r"\bSURAT\s+EDARAN\b|\b(?:SE)\b", re.I)),
    (12, "SK KPA / Pejabat", re.compile(r"\bKEPUTUSAN\s+KUASA\s+PENGGUNA\s+ANGGARAN\b|\bKEP/BANGDA\b|\bSURAT\s+KEPUTUSAN\b|\bSK\b", re.I)),
    (13, "Perda / Perkada", re.compile(r"\bPERATURAN\s+DAERAH\b|\bPERATURAN\s+(?:GUBERNUR|BUPATI|WALI\s*KOTA)\b", re.I)),
    (14, "TOR / Surat / Naskah", re.compile(r"\bKERANGKA\s+ACUAN\s+KERJA\b|\bTOR\b|\bNOTA\s+DINAS\b|\bSURAT\s+TUGAS\b", re.I)),
)

# Cache indeks di memori berbasis mtime direktori/berkas sumber
_INDEX_CACHE: Dict[str, Any] = {"sig": None, "items": []}


class VerifyPageRequest(BaseModel):
    """Payload penyimpanan teks hasil verifikasi visual oleh pengguna."""

    verified_text: str = Field(..., min_length=0, max_length=200_000)
    verified_by: Optional[str] = Field(default="admin", max_length=120)
    mark_verified: bool = True
    tanggal_override: Optional[str] = Field(default=None, max_length=64)


class ReocrPageRequest(BaseModel):
    """Payload permintaan OCR ulang 1 halaman untuk pembanding diff."""

    engine: str = Field(default="tesseract", pattern="^(oar|tesseract|doctr)$")
    dpi: int = Field(default=150, ge=72, le=300)


class RunDocOcrRequest(BaseModel):
    """Payload permintaan proses OCR awal untuk dokumen berstatus not_ocr."""

    engine: str = Field(default="oar", pattern="^(oar|tesseract|doctr)$")


def _get_dirs() -> Tuple[Path, Path, Path, Path, Path, Path]:
    """Ambil path direktori aktif secara dinamis (mendukung monkeypatch saat pengujian)."""
    base = Path(app_config.GDRIVE_INDEX_DIR)
    files_dir = base / "files"
    ocr_dir = base / "ocr_text"
    verified_dir = base / "verified"
    cache_file = base / "cache.json"
    readme_path = Path(app_config.GDRIVE_README_PATH)
    return base, files_dir, ocr_dir, verified_dir, cache_file, readme_path


def _validate_file_id(file_id: str) -> str:
    """Validasi ketat file_id GDrive untuk mencegah path traversal."""
    clean = (file_id or "").strip()
    if not FILE_ID_RE.match(clean):
        raise HTTPException(status_code=400, detail="Format file_id tidak valid")
    return clean


def _safe_child_path(parent_dir: Path, filename: str) -> Path:
    """Pastikan target berkas tetap berada di dalam parent_dir setelah resolve."""
    base_resolved = parent_dir.resolve()
    target = (base_resolved / filename).resolve()
    if not target.is_relative_to(base_resolved):
        raise HTTPException(status_code=403, detail="Akses path di luar direktori diizinkan ditolak")
    return target


def _compute_sha256(path: Path) -> str:
    """Hitung SHA-256 berkas secara streaming."""
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _write_json_atomic(path: Path, payload: Dict[str, Any]) -> None:
    """Tulis JSON secara atomik melalui berkas sementara + os.replace."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = path.with_suffix(".json.tmp")
    tmp_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp_path, path)


def _load_readme_metadata(readme_path: Path) -> Dict[str, Dict[str, str]]:
    """Ekstrak pemetaan file_id -> {filename, title, drive_url} dari README GDrive."""
    metadata: Dict[str, Dict[str, str]] = {}
    if not readme_path.is_file():
        return metadata
    for line in readme_path.read_text(encoding="utf-8", errors="ignore").splitlines():
        if not line.startswith("|"):
            continue
        match = DRIVE_LINK_RE.search(line)
        if not match:
            continue
        fid = match.group(1)
        cols = [c.strip().strip("`") for c in line.strip("|").split("|")]
        metadata[fid] = {
            "filename": cols[1] if len(cols) > 1 else "",
            "title": cols[2] if len(cols) > 2 else "",
            "drive_url": f"https://drive.google.com/file/d/{fid}/view",
        }
    return metadata


def _load_cache_dates(cache_file: Path) -> Dict[str, str]:
    """Ekstrak tanggal Drive (YYYY-MM-DD) dari fingerprint di cache.json."""
    dates: Dict[str, str] = {}
    if not cache_file.is_file():
        return dates
    try:
        raw = json.loads(cache_file.read_text(encoding="utf-8"))
        entries = raw.get("entries") or {}
        if isinstance(entries, dict):
            for fid, item in entries.items():
                fp = str((item or {}).get("fingerprint") or "")
                date_part = fp.split("|", 1)[0][:10]
                if re.match(r"^\d{4}-\d{2}-\d{2}$", date_part):
                    dates[fid] = date_part
    except Exception:
        pass
    return dates


def _extract_nomor(pages: List[Dict[str, Any]]) -> str:
    if not pages:
        return "-"
    first_text = pages[0].get("text", "")
    match = NOMOR_RE.search(first_text)
    return match.group(1).strip() if match else "-"


def _extract_judul(pages: List[Dict[str, Any]], meta: Dict[str, str], fid: str) -> str:
    if meta.get("title"):
        return meta["title"]
    if pages:
        first_text = pages[0].get("text", "")
        tentang_match = TENTANG_RE.search(first_text)
        if tentang_match:
            snippet_lines = [
                ln.strip()
                for ln in tentang_match.group(1).splitlines()
                if ln.strip() and not ln.strip().upper().startswith("DENGAN RAHMAT")
            ]
            if snippet_lines:
                return " ".join(snippet_lines[:3])[:160]
        meaningful = [
            ln.strip()
            for ln in first_text.splitlines()
            if ln.strip() and not _KOP_SKIP_RE.match(ln.strip())
        ]
        if meaningful:
            return " ".join(meaningful[:3])[:160]
    return meta.get("filename") or fid


def _normalize_date_iso(day_str: str, month_str: str, year_str: str) -> str:
    month_num = _BULAN_MAP.get(month_str.lower().strip())
    if not month_num:
        return ""
    try:
        day = int(day_str)
        year = int(year_str)
        if 1 <= day <= 31 and 1945 <= year <= 2100:
            return f"{year:04d}-{month_num:02d}-{day:02d}"
    except ValueError:
        pass
    return ""


def _extract_tanggal_penetapan(
    pages: List[Dict[str, Any]],
    drive_date: str,
    tanggal_override: Optional[str] = None,
) -> Tuple[str, str, str]:
    """Ekstrak tanggal penetapan peraturan (sebelum LAMPIRAN), fallback ke tanggal Drive."""
    if tanggal_override:
        return tanggal_override, tanggal_override, "verified"

    if pages:
        joined = "\n".join(str(p.get("text") or "") for p in pages)
        lampiran_match = LAMPIRAN_RE.search(joined)
        body_text = joined[: lampiran_match.start()] if lampiran_match else joined
        matches = list(DATE_PHRASE_RE.finditer(body_text))
        if matches:
            last = matches[-1]
            day_s, month_s, year_s = last.group(1), last.group(2), last.group(3)
            display = f"{day_s} {month_s} {year_s}"
            iso = _normalize_date_iso(day_s, month_s, year_s)
            return display, iso, "penetapan"

    if drive_date:
        return f"{drive_date} (Drive)", drive_date, "drive"
    return "-", "", "-"


def _detect_bangda_roles(pages: List[Dict[str, Any]]) -> List[str]:
    found: List[str] = []
    for label, pattern in _BANGDA_ROLE_PATTERNS:
        if any(pattern.search(str(p.get("text") or "")) for p in pages):
            found.append(label)
    return found


def _detect_jenis_peraturan(
    pages: List[Dict[str, Any]],
    meta: Dict[str, str],
    nomor: str,
) -> Tuple[str, int]:
    """Deteksi jenis peraturan berdasarkan hierarki produk hukum dari header dokumen/filename."""
    # Ambil hanya bagian header sebelum Menimbang/Mengingat agar tidak tertukar sitasi UU
    header_text = ""
    if pages:
        first_text = str(pages[0].get("text") or "")
        cut_match = re.search(r"\b(?:Menimbang|Mengingat)\b", first_text, re.I)
        header_text = first_text[: cut_match.start()] if cut_match else "\n".join(first_text.splitlines()[:25])

    candidates = [
        header_text,
        f"{meta.get('filename', '')} {meta.get('title', '')}",
        nomor,
    ]
    for source_text in candidates:
        if not source_text or source_text == "-":
            continue
        for level, label, pattern in _JENIS_HIERARKI_RULES:
            if pattern.search(source_text):
                return label, level

    # Deteksi SE/Surat dari pola nomor surat (mis. 500.7/2702/SJ atau .../ST)
    if re.search(r"/SJ\b", nomor, re.I):
        return "SE", 11
    if re.search(r"/ST\b", nomor, re.I):
        return "TOR / Surat / Naskah", 14
    return "Lainnya", 99


def _load_verified_record(verified_dir: Path, fid: str, current_sha256: str) -> Dict[str, Any]:
    """Muat layer kurasi verified/<file_id>.json dengan deteksi stale berbasis SHA-256."""
    vpath = _safe_child_path(verified_dir, f"{fid}.json")
    if not vpath.is_file():
        return {"exists": False, "status": "unverified", "pages": {}, "tanggal_override": None}
    try:
        data = json.loads(vpath.read_text(encoding="utf-8"))
    except Exception:
        return {"exists": False, "status": "unverified", "pages": {}, "tanggal_override": None}

    recorded_sha = str(data.get("source_sha256") or "")
    is_stale = bool(current_sha256 and recorded_sha and recorded_sha != current_sha256)
    status = "stale" if is_stale else str(data.get("status") or "in_progress")
    return {
        "exists": True,
        "status": status,
        "pages": data.get("pages") or {},
        "tanggal_override": data.get("tanggal_override"),
        "source_sha256": recorded_sha,
    }


def _cache_signature(files_dir: Path, ocr_dir: Path, verified_dir: Path, readme_path: Path) -> Tuple[Any, ...]:
    def _dir_sig(d: Path) -> Tuple[int, float]:
        if not d.is_dir():
            return (0, 0.0)
        entries = list(d.iterdir())
        latest = max((e.stat().st_mtime for e in entries), default=0.0)
        return (len(entries), latest)

    readme_mtime = readme_path.stat().st_mtime if readme_path.is_file() else 0.0
    return (_dir_sig(files_dir), _dir_sig(ocr_dir), _dir_sig(verified_dir), readme_mtime)


def _load_clean_catalog_module():
    """Muat modul apps/gdrive-index/build_clean_catalog.py secara dinamis."""
    app_dir = str(Path(app_config.MCP_ROOT) / "apps" / "gdrive-index")
    if app_dir not in sys.path:
        sys.path.insert(0, app_dir)
    import build_clean_catalog as bcc  # noqa: PLC0415

    return bcc


def _build_index_items() -> Tuple[List[Dict[str, Any]], Dict[str, int]]:
    """Muat atau bangun catalog_clean.json dengan cache berbasis mtime."""
    base_dir, files_dir, ocr_dir, verified_dir, cache_file, readme_path = _get_dirs()
    catalog_path = base_dir / "catalog_clean.json"
    sig = _cache_signature(files_dir, ocr_dir, verified_dir, readme_path)

    if _INDEX_CACHE["sig"] == sig and _INDEX_CACHE["items"]:
        return _INDEX_CACHE["items"], _INDEX_CACHE.get("quality_summary", {})

    # Pakai catalog_clean.json di disk bila lebih baru dari seluruh sumber
    latest_source_mtime = max(sig[0][1], sig[1][1], sig[2][1], sig[3])
    if catalog_path.is_file() and catalog_path.stat().st_mtime >= latest_source_mtime:
        try:
            payload = json.loads(catalog_path.read_text(encoding="utf-8"))
            items = payload.get("items") or []
            q_summary = payload.get("quality_summary") or {}
            if items:
                _INDEX_CACHE["sig"] = sig
                _INDEX_CACHE["items"] = items
                _INDEX_CACHE["quality_summary"] = q_summary
                return items, q_summary
        except Exception:
            pass

    bcc = _load_clean_catalog_module()
    payload = bcc.build_clean_catalog(
        files_dir=files_dir,
        ocr_dir=ocr_dir,
        verified_dir=verified_dir,
        cache_file=cache_file,
        readme_path=readme_path,
        output_path=catalog_path,
    )
    items = payload.get("items") or []
    q_summary = payload.get("quality_summary") or {}
    _INDEX_CACHE["sig"] = sig
    _INDEX_CACHE["items"] = items
    _INDEX_CACHE["quality_summary"] = q_summary
    return items, q_summary


def _normalize_catalog_item(it: Dict[str, Any]) -> Dict[str, Any]:
    """Pastikan kompatibilitas field kanonik catalog_clean.json dan field UI."""
    jenis = it.get("jenis_produk") or it.get("jenis_peraturan") or "Lainnya"
    judul = it.get("tentang") or it.get("judul") or it.get("filename") or it["file_id"]
    tanggal = it.get("tanggal_pengesahan") or it.get("tanggal") or "-"
    return {
        **it,
        "jenis_produk": jenis,
        "jenis_peraturan": jenis,
        "tentang": judul,
        "judul": judul,
        "tanggal_pengesahan": tanggal,
        "tanggal": tanggal,
        "pejabat_penandatangan": it.get("pejabat_penandatangan") or "-",
        "quality_flags": it.get("quality_flags") or [],
    }


@router.get("")
async def list_produk_hukum(
    q: Optional[str] = Query(default=None, description="Cari judul, nomor, pejabat, file_id, atau unit Bangda"),
    status: str = Query(default="all", pattern="^(all|unverified|in_progress|verified|stale|not_ocr)$"),
    jenis: str = Query(default="all", description="Filter jenis peraturan"),
    flag: str = Query(default="all", description="Filter quality_flags"),
    only_ocr: bool = Query(default=False, description="Hanya dokumen dengan halaman OCR"),
    only_duplicates: bool = Query(default=False, description="Hanya berkas dengan SHA-256 duplikat"),
    sort_by: str = Query(default="tanggal", pattern="^(no|hierarki|tanggal|judul|status)$"),
    sort_dir: str = Query(default="desc", pattern="^(asc|desc)$"),
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=25, ge=1, le=200),
):
    """Daftar ringkas indeks Produk Hukum Bangda berbasis catalog_clean.json."""
    raw_items, quality_summary = await asyncio.to_thread(_build_index_items)
    items = [_normalize_catalog_item(it) for it in raw_items]

    filtered = items
    if q and q.strip():
        needle = q.strip().lower()
        filtered = [
            it for it in filtered
            if needle in it["judul"].lower()
            or needle in it["nomor"].lower()
            or needle in it["jenis_peraturan"].lower()
            or needle in it["pejabat_penandatangan"].lower()
            or needle in it["filename"].lower()
            or needle in it["file_id"].lower()
            or any(needle in r.lower() for r in it["unit_bangda"])
        ]
    if status != "all":
        filtered = [it for it in filtered if it["status_verifikasi"] == status]
    if jenis and jenis != "all":
        filtered = [it for it in filtered if it["jenis_peraturan"] == jenis]
    if flag and flag != "all":
        filtered = [it for it in filtered if flag in it["quality_flags"]]
    if only_ocr:
        filtered = [it for it in filtered if it["ocr_page_count"] > 0]
    if only_duplicates:
        filtered = [it for it in filtered if bool(it["duplicate_of"])]

    reverse = sort_dir == "desc"
    if sort_by == "hierarki":
        filtered = sorted(filtered, key=lambda x: (x["hierarki_level"], x["tanggal_iso"] or "", x["no"]), reverse=reverse)
    elif sort_by == "tanggal":
        if reverse:
            filtered = sorted(
                filtered,
                key=lambda x: (bool(x["tanggal_iso"]), x["tanggal_iso"] or "", x["no"]),
                reverse=True,
            )
        else:
            filtered = sorted(
                filtered,
                key=lambda x: (not bool(x["tanggal_iso"]), x["tanggal_iso"] or "", x["no"]),
            )
    elif sort_by == "judul":
        filtered = sorted(filtered, key=lambda x: x["judul"].lower(), reverse=reverse)
    elif sort_by == "status":
        filtered = sorted(filtered, key=lambda x: x["status_verifikasi"], reverse=reverse)
    elif reverse:
        filtered = list(reversed(filtered))

    total = len(filtered)
    total_pages = max(1, (total + limit - 1) // limit)
    offset = (page - 1) * limit
    page_items = filtered[offset : offset + limit]

    dup_hashes = {it["sha256"] for it in items if it["duplicate_of"]}
    jenis_ordered = sorted(
        {(it["hierarki_level"], it["jenis_peraturan"]) for it in items},
        key=lambda pair: (pair[0], pair[1]),
    )
    return {
        "status": "success",
        "items": page_items,
        "total": total,
        "page": page,
        "limit": limit,
        "total_pages": total_pages,
        "jenis_options": [label for _, label in jenis_ordered],
        "quality_summary": quality_summary,
        "summary": {
            "total_docs": len(items),
            "verified_docs": sum(1 for it in items if it["status_verifikasi"] == "verified"),
            "not_ocr_docs": sum(1 for it in items if it["status_verifikasi"] == "not_ocr"),
            "duplicate_groups": len(dup_hashes),
        },
    }


@router.get("/{file_id}")
async def get_produk_hukum_detail(file_id: str):
    """Detail dokumen dan teks per halaman (raw_ocr + verified_text) untuk workbench."""
    fid = _validate_file_id(file_id)
    _, files_dir, ocr_dir, verified_dir, cache_file, readme_path = _get_dirs()

    ocr_path = _safe_child_path(ocr_dir, f"{fid}.json")
    pdf_path = _safe_child_path(files_dir, f"{fid}.pdf")
    if not ocr_path.is_file() and not pdf_path.is_file():
        raise HTTPException(status_code=404, detail="Dokumen tidak ditemukan")

    readme_meta = await asyncio.to_thread(_load_readme_metadata, readme_path)
    cache_dates = await asyncio.to_thread(_load_cache_dates, cache_file)
    meta = readme_meta.get(fid, {})

    if ocr_path.is_file():
        ocr_data = json.loads(ocr_path.read_text(encoding="utf-8"))
        pages = ocr_data.get("pages") or []
        sha256 = str(ocr_data.get("sha256") or "")
    else:
        pages = []
        sha256 = await asyncio.to_thread(_compute_sha256, pdf_path)

    verified_rec = _load_verified_record(verified_dir, fid, sha256)
    verified_pages = verified_rec["pages"]

    detail_pages: List[Dict[str, Any]] = []
    for pg in pages:
        pg_num = int(pg.get("page") or 0)
        raw_text = str(pg.get("text") or "")
        ver_entry = verified_pages.get(str(pg_num))
        has_ver = isinstance(ver_entry, dict)
        verified_text = str(ver_entry.get("verified_text") or "") if has_ver else None
        detail_pages.append({
            "page": pg_num,
            "source": str(pg.get("source") or "unknown"),
            "raw_text": raw_text,
            "verified_text": verified_text,
            "effective_text": verified_text if has_ver else raw_text,
            "is_verified": has_ver,
            "verified_by": ver_entry.get("verified_by") if has_ver else None,
            "verified_at": ver_entry.get("verified_at") if has_ver else None,
        })

    tanggal, tanggal_iso, tanggal_sumber = _extract_tanggal_penetapan(
        pages, cache_dates.get(fid, ""), verified_rec.get("tanggal_override")
    )
    nomor_doc = _extract_nomor(pages) if pages else "-"
    jenis_peraturan, hierarki_level = _detect_jenis_peraturan(pages, meta, nomor_doc)

    return {
        "status": "success",
        "file_id": fid,
        "nomor": nomor_doc,
        "jenis_peraturan": jenis_peraturan,
        "hierarki_level": hierarki_level,
        "judul": _extract_judul(pages, meta, fid) if pages else (meta.get("title") or meta.get("filename") or fid),
        "filename": meta.get("filename") or f"{fid}.pdf",
        "tanggal": tanggal,
        "tanggal_iso": tanggal_iso,
        "tanggal_sumber": tanggal_sumber,
        "unit_bangda": _detect_bangda_roles(pages) if pages else [],
        "drive_url": meta.get("drive_url") or f"https://drive.google.com/file/d/{fid}/view",
        "sha256": sha256,
        "status_verifikasi": verified_rec["status"] if pages else "not_ocr",
        "page_count": len(detail_pages),
        "ocr_page_count": sum(1 for p in detail_pages if p["source"] == "ocr"),
        "pages": detail_pages,
    }


def _render_pdf_page_png(pdf_path: Path, page_num: int, dpi: int = 150) -> bytes:
    with fitz.open(pdf_path) as doc:
        if page_num < 1 or page_num > len(doc):
            raise HTTPException(status_code=404, detail=f"Halaman {page_num} di luar rentang (1..{len(doc)})")
        pix = doc[page_num - 1].get_pixmap(dpi=dpi)
        return pix.tobytes("png")


@router.get("/{file_id}/page/{page}/image")
async def get_produk_hukum_page_image(
    file_id: str,
    page: int,
    dpi: int = Query(default=150, ge=72, le=250),
):
    """Render satu halaman PDF asli menjadi PNG on-demand untuk panel verifikasi visual."""
    fid = _validate_file_id(file_id)
    if page < 1:
        raise HTTPException(status_code=400, detail="Nomor halaman minimal 1")

    _, files_dir, _, _, _, _ = _get_dirs()
    pdf_path = _safe_child_path(files_dir, f"{fid}.pdf")
    if not pdf_path.is_file():
        raise HTTPException(status_code=404, detail="Berkas PDF sumber tidak ditemukan")

    png_bytes = await asyncio.to_thread(_render_pdf_page_png, pdf_path, page, dpi)
    return Response(
        content=png_bytes,
        media_type="image/png",
        headers={"Cache-Control": "private, max-age=300"},
    )


@router.post("/{file_id}/page/{page}/verify")
async def verify_produk_hukum_page(
    file_id: str,
    page: int,
    payload: VerifyPageRequest,
    _admin: bool = Depends(require_admin_access),
):
    """Simpan teks hasil verifikasi visual ke layer kurasi terpisah verified/<file_id>.json."""
    fid = _validate_file_id(file_id)
    if page < 1:
        raise HTTPException(status_code=400, detail="Nomor halaman minimal 1")

    _, files_dir, ocr_dir, verified_dir, _, _ = _get_dirs()
    ocr_path = _safe_child_path(ocr_dir, f"{fid}.json")
    pdf_path = _safe_child_path(files_dir, f"{fid}.pdf")
    if not ocr_path.is_file():
        raise HTTPException(status_code=404, detail="Hasil OCR dokumen belum tersedia")

    ocr_data = json.loads(ocr_path.read_text(encoding="utf-8"))
    pages = ocr_data.get("pages") or []
    target_page = next((p for p in pages if int(p.get("page") or 0) == page), None)
    if target_page is None:
        raise HTTPException(status_code=404, detail=f"Halaman {page} tidak ditemukan")

    sha256 = str(ocr_data.get("sha256") or "")
    if not sha256 and pdf_path.is_file():
        sha256 = await asyncio.to_thread(_compute_sha256, pdf_path)

    vpath = _safe_child_path(verified_dir, f"{fid}.json")
    if vpath.is_file():
        record = json.loads(vpath.read_text(encoding="utf-8"))
    else:
        record = {"schema_version": 1, "file_id": fid, "pages": {}}

    record["source_sha256"] = sha256
    pages_map = record.setdefault("pages", {})
    raw_text = str(target_page.get("text") or "")
    raw_hash = hashlib.sha256(raw_text.encode("utf-8")).hexdigest()

    if payload.mark_verified:
        pages_map[str(page)] = {
            "verified_text": payload.verified_text,
            "raw_hash": raw_hash,
            "verified_by": payload.verified_by or "admin",
            "verified_at": dt.datetime.now(dt.timezone.utc).isoformat(),
        }
    else:
        pages_map.pop(str(page), None)

    if payload.tanggal_override is not None:
        clean_tgl = payload.tanggal_override.strip()
        record["tanggal_override"] = clean_tgl or None

    ocr_page_nums = {str(p.get("page")) for p in pages if p.get("source") == "ocr"}
    if ocr_page_nums and ocr_page_nums.issubset(set(pages_map.keys())):
        record["status"] = "verified"
    elif pages_map:
        record["status"] = "in_progress"
    else:
        record["status"] = "unverified"

    await asyncio.to_thread(_write_json_atomic, vpath, record)
    _INDEX_CACHE["sig"] = None
    _INDEX_CACHE["items"] = []
    # Regenerasi catalog_clean.json agar perubahan verifikasi langsung sinkron
    await asyncio.to_thread(_build_index_items)

    return {
        "status": "success",
        "file_id": fid,
        "page": page,
        "doc_status": record["status"],
        "verified_pages_count": len(pages_map),
    }


def _run_reocr_single_page(pdf_path: Path, page_num: int, engine: str, dpi: int) -> str:
    """Jalankan OCR ulang untuk satu halaman PDF tanpa mengubah ocr_text utama."""
    png_bytes = _render_pdf_page_png(pdf_path, page_num, dpi=dpi)
    with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as tmp:
        tmp.write(png_bytes)
        tmp_path = Path(tmp.name)

    try:
        if engine == "oar":
            mcp_root = str(app_config.MCP_ROOT)
            if mcp_root not in sys.path:
                sys.path.insert(0, mcp_root)
            from shared import ocr_worker  # noqa: PLC0415

            if ocr_worker.is_oar_worker_available():
                res = ocr_worker.run_oar_worker_image(str(tmp_path), mode="text")
                return str(res.get("text") or "").strip()
            engine = "tesseract"

        if engine == "doctr":
            from doctr.io import DocumentFile  # noqa: PLC0415
            from doctr.models import ocr_predictor  # noqa: PLC0415

            predictor = ocr_predictor(pretrained=True)
            doc_img = DocumentFile.from_images(str(tmp_path))
            return predictor(doc_img).render().strip()

        proc = subprocess.run(
            ["tesseract", str(tmp_path), "stdout", "-l", "ind+eng", "--psm", "6"],
            capture_output=True,
            text=True,
            timeout=120,
            check=False,
        )
        if proc.returncode != 0:
            raise RuntimeError(proc.stderr.strip() or f"tesseract exit {proc.returncode}")
        return proc.stdout.strip()
    finally:
        tmp_path.unlink(missing_ok=True)


@router.post("/{file_id}/page/{page}/reocr")
async def reocr_produk_hukum_page(
    file_id: str,
    page: int,
    payload: ReocrPageRequest,
    _admin: bool = Depends(require_admin_access),
):
    """Jalankan OCR ulang 1 halaman untuk kandidat pembanding diff (tidak menimpa ocr_text)."""
    fid = _validate_file_id(file_id)
    if page < 1:
        raise HTTPException(status_code=400, detail="Nomor halaman minimal 1")

    _, files_dir, _, _, _, _ = _get_dirs()
    pdf_path = _safe_child_path(files_dir, f"{fid}.pdf")
    if not pdf_path.is_file():
        raise HTTPException(status_code=404, detail="Berkas PDF sumber tidak ditemukan")

    try:
        text = await asyncio.to_thread(_run_reocr_single_page, pdf_path, page, payload.engine, payload.dpi)
    except HTTPException:
        raise
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=f"Gagal menjalankan re-OCR: {exc}") from exc

    return {
        "status": "success",
        "file_id": fid,
        "page": page,
        "engine": payload.engine,
        "text": text,
    }


@router.post("/{file_id}/ocr")
async def run_produk_hukum_doc_ocr(
    file_id: str,
    payload: RunDocOcrRequest,
    _admin: bool = Depends(require_admin_access),
):
    """Jalankan ekstraksi OCR penuh untuk dokumen yang berstatus not_ocr."""
    fid = _validate_file_id(file_id)
    _, files_dir, ocr_dir, _, _, _ = _get_dirs()
    pdf_path = _safe_child_path(files_dir, f"{fid}.pdf")
    if not pdf_path.is_file():
        raise HTTPException(status_code=404, detail="Berkas PDF sumber tidak ditemukan")

    app_dir = str(Path(app_config.MCP_ROOT) / "apps" / "gdrive-index")
    if app_dir not in sys.path:
        sys.path.insert(0, app_dir)
    import ocr_scan_pdfs as osp  # noqa: PLC0415

    summary = await asyncio.to_thread(
        osp.process_directory,
        files_dir=files_dir,
        output_dir=ocr_dir,
        file_id=fid,
        force=True,
        engine=payload.engine,
    )
    if not summary.get("success"):
        errs = summary.get("errors") or []
        detail_err = errs[0].get("error") if errs else "Gagal menjalankan OCR dokumen"
        raise HTTPException(status_code=500, detail=detail_err)

    _INDEX_CACHE["sig"] = None
    _INDEX_CACHE["items"] = []
    await asyncio.to_thread(_build_index_items)

    return {
        "status": "success",
        "file_id": fid,
        "engine": payload.engine,
        "processed": summary.get("processed", 0),
        "ocr_pages_total": summary.get("ocr_pages_total", 0),
    }
