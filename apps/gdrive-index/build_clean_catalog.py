#!/usr/bin/env python3
"""Builder katalog bersih & normalisasi struktur teks Produk Hukum Bangda.

Menggabungkan sumber ``ocr_text/*.json``, ``verified/*.json`` (prioritas tertinggi
bila ``source_sha256`` cocok), ``README.md``, dan ``cache.json`` menjadi katalog
terstruktur siap-tampil di ``storage/admin_data/gdrive_index/catalog_clean.json``.
"""
from __future__ import annotations

import argparse
from collections import defaultdict
import datetime as dt
import hashlib
import json
import os
from pathlib import Path
import re
import sys
from typing import Any
import unicodedata

APP_DIR = Path(__file__).resolve().parent
MCP_ROOT = next(
    (p for p in Path(__file__).resolve().parents if (p / "config" / "modular-servers.json").exists()),
    APP_DIR.parents[1],
)
if str(APP_DIR) not in sys.path:
    sys.path.insert(0, str(APP_DIR))

from search_index_text import CACHE_FILE, DEFAULT_README, load_readme_metadata  # noqa: E402

STORAGE_DIR = Path(os.getenv("MCP_STORAGE_DIR", MCP_ROOT / "storage"))
GDRIVE_CACHE_DIR = STORAGE_DIR / "admin_data" / "gdrive_index"
FILES_DIR = GDRIVE_CACHE_DIR / "files"
OCR_TEXT_DIR = GDRIVE_CACHE_DIR / "ocr_text"
VERIFIED_DIR = GDRIVE_CACHE_DIR / "verified"
CATALOG_CLEAN_PATH = GDRIVE_CACHE_DIR / "catalog_clean.json"

NOMOR_RE = re.compile(r"NOMOR\s+([A-Z0-9./-]+(?:\s+TAHUN\s+[0-9A-Za-z]{4})?)", re.I)
LAMPIRAN_RE = re.compile(r"(?m)^\s*LAMPIRAN(?:\s+[IVXLCDM\d]+|\s+KEPUTUSAN|\s+PERATURAN|\s+SURAT)?\b")
DATE_PHRASE_RE = re.compile(
    r"(?:pada\s+tanggal|Jakarta\s*,)\s*(\d{1,2})\s+([A-Za-z]+)\s+([0-9A-Za-z]{4})",
    re.I,
)
TENTANG_RE = re.compile(
    r"\bTENTANG\b\s*(.+?)(?=\n\s*(?:DENGAN\s+RAHMAT\b|Menimbang\b|Mengingat\b|LAMPIRAN\b|MENTERI\s+DALAM\s+NEGERI\s*,)|$)",
    re.I | re.S,
)
PERIHAL_RE = re.compile(r"\b(?:PERIHAL|Hal)\s*[:\-]\s*(.+)", re.I)

_STRUCTURAL_ANCHOR_RE = re.compile(
    r"^(?:TENTANG|Menimbang\b|Mengingat\b|MEMUTUSKAN\b|Menetapkan\s*:|"
    r"KESATU|KEDUA|KETIGA|KEEMPAT|KELIMA|KEENAM|KETUJUH|KEDELAPAN|KESEMBILAN|KESEPULUH|"
    r"Pasal\s+\d+|Ditetapkan\s+di\b|LAMPIRAN\b|Yth\.|TEMBUSAN\b)"
)
_STANDALONE_HEADER_RE = re.compile(r"^(?:TENTANG|MEMUTUSKAN|LAMPIRAN)\s*$", re.I)
_LIST_MARKER_RE = re.compile(r"^(?:\d+[.)]|[a-z][.)]|\(\d+\)|[-•])\s+")
_KOP_SKIP_RE = re.compile(
    r"^(?:SALINAN|MENTERI\s+DALAM\s+NEGERI|REPUBLIK\s+INDONESIA|KEPUTUSAN\s+MENTERI|"
    r"PERATURAN\s+MENTERI|SURAT\s+EDARAN|NOMOR\s+|DENGAN\s+RAHMAT|Menimbang|Mengingat)\b",
    re.I,
)

_BULAN_MAP: dict[str, int] = {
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

_BANGDA_ROLE_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("Dirjen Bina Pembangunan Daerah", re.compile(r"direktur\s+jenderal\s+bina\s+pembangunan\s+daerah", re.I)),
    ("Sesditjen Bina Pembangunan Daerah", re.compile(r"sekretaris\s+direktorat\s+jenderal\s+bina\s+pembangunan\s+daerah", re.I)),
    ("Direktur SUPD I", re.compile(r"direktur\s+sinkronisasi\s+urusan\s+pemerintahan\s+daerah\s+i\b", re.I)),
    ("Direktur SUPD II", re.compile(r"direktur\s+sinkronisasi\s+urusan\s+pemerintahan\s+daerah\s+ii\b", re.I)),
    ("Direktur SUPD III", re.compile(r"direktur\s+sinkronisasi\s+urusan\s+pemerintahan\s+daerah\s+iii\b", re.I)),
    ("Direktur SUPD IV", re.compile(r"direktur\s+sinkronisasi\s+urusan\s+pemerintahan\s+daerah\s+iv\b", re.I)),
    ("Direktur PEIPD", re.compile(r"direktur\s+perencanaan,\s+evaluasi\s+dan\s+informasi\s+pembangunan\s+daerah", re.I)),
    ("Ditjen Bina Bangda", re.compile(r"(?:ditjen|direktorat\s+jenderal)\s+bina\s+pembangunan\s+daerah", re.I)),
)

_PEJABAT_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("a.n. Menteri Dalam Negeri / Sekretaris Jenderal", re.compile(r"a\.?n\.?\s*MENTERI\s+DALAM\s+NEGERI.*?SEKRETARIS\s+JENDERAL", re.I | re.S)),
    ("Menteri Dalam Negeri", re.compile(r"MENTERI\s+DALAM\s+NEGERI\s+(?:REPUBLIK\s+INDONESIA\s*)?(?:,|\n)", re.I)),
    ("Kuasa Pengguna Anggaran", re.compile(r"KUASA\s+PENGGUNA\s+ANGGARAN", re.I)),
    ("Dirjen Bina Pembangunan Daerah", re.compile(r"DIREKTUR\s+JENDERAL\s+BINA\s+PEMBANGUNAN\s+DAERAH", re.I)),
)

_SIGNER_NAME_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("M. Tito Karnavian", re.compile(r"(?:MUHAMMAD|M\.?)\s+TITO\s+KARNAVIAN", re.I)),
    ("Tomsi Tohir", re.compile(r"TOMSI\s+TOHIR", re.I)),
    ("Drs. Maddaremmeng, M.Si", re.compile(r"MAD+AREM+ENG", re.I)),
    ("Restuardy Daud", re.compile(r"RESTUARDY\s+DAUD", re.I)),
)


def normalize_ocr_text_structure(text: str) -> str:
    """Rapikan struktur teks OCR (NFKC, unwrap kalimat terputus, dan anchor paragraf)."""
    if not text:
        return ""
    cleaned = unicodedata.normalize("NFKC", text)
    cleaned = cleaned.replace("\r\n", "\n").replace("\r", "\n")

    raw_lines = [re.sub(r"[ \t]{2,}", " ", ln.strip()) for ln in cleaned.splitlines()]
    merged: list[str] = []

    for line in raw_lines:
        if not line:
            if merged and merged[-1] != "":
                merged.append("")
            continue

        if _STRUCTURAL_ANCHOR_RE.match(line) or _LIST_MARKER_RE.match(line):
            if merged and merged[-1] != "":
                merged.append("")
            merged.append(line)
            continue

        if not merged or merged[-1] == "":
            merged.append(line)
            continue

        prev = merged[-1]
        prev_ends_sentence = prev.endswith((".", ":", ";", "?", "!"))
        is_heading = line.isupper() and len(line) <= 60
        if not prev_ends_sentence and not is_heading and not _STANDALONE_HEADER_RE.match(prev):
            merged[-1] = f"{prev} {line}"
        else:
            merged.append(line)

    result = "\n".join(merged).strip()
    return re.sub(r"\n{3,}", "\n\n", result)


def _fix_ocr_year_token(token: str) -> str:
    """Perbaiki typo OCR umum pada tahun 4 digit (mis. 202s -> 2025)."""
    fixed = unicodedata.normalize("NFKC", token or "").strip()
    fixed = re.sub(r"^(20[12])[sS]$", r"\g<1>5", fixed)
    fixed = re.sub(r"^(20[12])[oO]$", r"\g<1>0", fixed)
    return fixed


def _compute_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _load_cache_dates(cache_file: Path) -> dict[str, str]:
    dates: dict[str, str] = {}
    if not cache_file.is_file():
        return dates
    try:
        raw = json.loads(cache_file.read_text(encoding="utf-8"))
        for fid, item in (raw.get("entries") or {}).items():
            fp = str((item or {}).get("fingerprint") or "")
            date_part = fp.split("|", 1)[0][:10]
            if re.match(r"^\d{4}-\d{2}-\d{2}$", date_part):
                dates[fid] = date_part
    except Exception:
        pass
    return dates


def _load_verified_record(verified_dir: Path, fid: str, current_sha256: str) -> dict[str, Any]:
    vpath = verified_dir / f"{fid}.json"
    if not vpath.is_file():
        return {"status": "unverified", "pages": {}, "tanggal_override": None}
    try:
        vdata = json.loads(vpath.read_text(encoding="utf-8"))
    except Exception:
        return {"status": "unverified", "pages": {}, "tanggal_override": None}

    recorded_sha = str(vdata.get("source_sha256") or "")
    if current_sha256 and recorded_sha and recorded_sha != current_sha256:
        return {"status": "stale", "pages": {}, "tanggal_override": None}
    return {
        "status": str(vdata.get("status") or "in_progress"),
        "pages": vdata.get("pages") or {},
        "tanggal_override": vdata.get("tanggal_override"),
    }


def detect_jenis_produk(
    pages: list[dict[str, Any]],
    meta: dict[str, str],
    nomor: str,
) -> tuple[str, int]:
    """Klasifikasi hierarki produk hukum (memprioritaskan nomor surat & header resmi)."""
    header_text = ""
    if pages:
        first_text = normalize_ocr_text_structure(str(pages[0].get("text") or ""))
        cut = re.search(r"\b(?:Menimbang|Mengingat|Dalam\s+rangka)\b", first_text, re.I)
        header_text = first_text[: cut.start()] if cut else "\n".join(first_text.splitlines()[:15])

    meta_text = f"{meta.get('filename', '')} {meta.get('title', '')}"

    # Prioritas 1: Nomor surat eksplisit (/SJ, /ST, /KEP/BANGDA) agar surat pengantar tidak tertukar UU
    if re.search(r"/KEP/BANGDA\b", nomor, re.I) or re.search(r"\bKEPUTUSAN\s+KUASA\s+PENGGUNA\s+ANGGARAN\b", header_text, re.I):
        return "SK KPA / Pejabat", 12
    if re.search(r"/SJ\b", nomor, re.I) or re.search(r"\bSURAT\s+EDARAN\b", f"{header_text} {meta_text}", re.I):
        if re.search(r"\bSURAT\s+EDARAN\s+BERSAMA\b|\bSEB\b", f"{header_text} {meta_text}", re.I):
            return "SEB", 10
        return "SE", 11
    if re.search(r"/ST\b", nomor, re.I) or re.search(r"\b(?:KERANGKA\s+ACUAN\s+KERJA|TOR|NOTA\s+DINAS|SURAT\s+TUGAS)\b", f"{header_text} {meta_text}", re.I):
        return "TOR / Surat / Naskah", 14

    # Prioritas 2: Peraturan & Keputusan Menteri
    combined_header = f"{header_text}\n{meta_text}"
    ministerial_rules: tuple[tuple[int, str, re.Pattern[str]], ...] = (
        (6, "Permendagri", re.compile(r"\bPERATURAN\s+MENTERI\s+DALAM\s+NEGERI\b|\bPERMENDAGRI\b", re.I)),
        (6, "Permen", re.compile(r"\bPERATURAN\s+MENTERI\b", re.I)),
        (7, "Peraturan Bersama", re.compile(r"\bPERATURAN\s+BERSAMA\b", re.I)),
        (8, "Kepmendagri", re.compile(r"\bKEPUTUSAN\s+MENTERI\s+DALAM\s+NEGERI\b|\bKEPMENDAGRI\b", re.I)),
        (8, "Kepmen", re.compile(r"\bKEPUTUSAN\s+MENTERI\b", re.I)),
        (9, "Inmendagri", re.compile(r"\bINSTRUKSI\s+MENTERI\s+DALAM\s+NEGERI\b|\bINMENDAGRI\b", re.I)),
        (10, "SEB", re.compile(r"\bSEB\b", re.I)),
        (12, "SK KPA / Pejabat", re.compile(r"\bSURAT\s+KEPUTUSAN\b|\bSK\b", re.I)),
        (13, "Perda / Perkada", re.compile(r"\bPERATURAN\s+DAERAH\b|\bPERATURAN\s+(?:GUBERNUR|BUPATI|WALI\s*KOTA)\b", re.I)),
    )
    for level, label, pattern in ministerial_rules:
        if pattern.search(combined_header):
            return label, level

    # Prioritas 3: Produk hukum tingkat nasional (hanya pada header/judul, bukan isi)
    top_rules: tuple[tuple[int, str, re.Pattern[str]], ...] = (
        (1, "UU", re.compile(r"\bUNDANG[- ]UNDANG\b", re.I)),
        (2, "Perppu", re.compile(r"\bPERATURAN\s+PEMERINTAH\s+PENGGANTI\s+UNDANG[- ]UNDANG\b|\bPERPPU\b", re.I)),
        (3, "PP", re.compile(r"\bPERATURAN\s+PEMERINTAH\b", re.I)),
        (4, "Perpres", re.compile(r"\bPERATURAN\s+PRESIDEN\b", re.I)),
        (5, "Inpres", re.compile(r"\bINSTRUKSI\s+PRESIDEN\b", re.I)),
    )
    for level, label, pattern in top_rules:
        if pattern.search(combined_header):
            return label, level

    return "Lainnya", 99


def extract_nomor(pages: list[dict[str, Any]]) -> str:
    if not pages:
        return "-"
    first_text = normalize_ocr_text_structure(str(pages[0].get("text") or ""))
    match = NOMOR_RE.search(first_text)
    if not match:
        return "-"
    raw_num = re.sub(r"\s+", " ", match.group(1)).strip()
    return re.sub(r"\b(20[12][sSoO])\b", lambda m: _fix_ocr_year_token(m.group(1)), raw_num)


def extract_tentang(pages: list[dict[str, Any]], meta: dict[str, str], fid: str) -> tuple[str, bool]:
    """Ekstrak perihal/tentang bersih. Mengembalikan (tentang, is_generic)."""
    if meta.get("title"):
        return unicodedata.normalize("NFKC", meta["title"]).strip(), False

    if pages:
        first_text = normalize_ocr_text_structure(str(pages[0].get("text") or ""))
        tentang_m = TENTANG_RE.search(first_text)
        if tentang_m:
            clean_t = re.sub(r"\s+", " ", tentang_m.group(1)).strip()
            if clean_t:
                return clean_t[:180], False

        perihal_m = PERIHAL_RE.search(first_text)
        if perihal_m:
            clean_p = re.sub(r"\s+", " ", perihal_m.group(1)).strip()
            if clean_p:
                return clean_p[:180], False

        meaningful = [
            ln.strip()
            for ln in first_text.splitlines()
            if ln.strip() and not _KOP_SKIP_RE.match(ln.strip())
        ]
        if meaningful:
            return " ".join(meaningful[:2])[:180], True

    return meta.get("filename") or fid, True


def _parse_display_date_to_iso(text: str) -> str:
    """Konversi string tanggal ('24 Januari 2025' atau '2025-01-24') ke YYYY-MM-DD."""
    clean = (text or "").strip()
    if re.match(r"^\d{4}-\d{2}-\d{2}$", clean):
        return clean
    m = re.match(r"^(\d{1,2})\s+([A-Za-z]+)\s+([0-9A-Za-z]{4})$", clean)
    if not m:
        return ""
    day_s, month_s, year_s = m.group(1), m.group(2), _fix_ocr_year_token(m.group(3))
    month_num = _BULAN_MAP.get(month_s.lower().strip())
    if not month_num:
        return ""
    try:
        d_int, y_int = int(day_s), int(year_s)
        if 1 <= d_int <= 31 and 1945 <= y_int <= 2100:
            return f"{y_int:04d}-{month_num:02d}-{d_int:02d}"
    except ValueError:
        pass
    return ""


def extract_tanggal_pengesahan(
    pages: list[dict[str, Any]],
    drive_date: str,
    tanggal_override: str | None = None,
) -> tuple[str, str, str]:
    if tanggal_override:
        return tanggal_override, _parse_display_date_to_iso(tanggal_override), "verified"

    if pages:
        joined = "\n".join(normalize_ocr_text_structure(str(p.get("text") or "")) for p in pages)
        lamp_m = LAMPIRAN_RE.search(joined)
        body = joined[: lamp_m.start()] if lamp_m else joined
        matches = list(DATE_PHRASE_RE.finditer(body))
        if matches:
            last = matches[-1]
            day_s, month_s, year_s = last.group(1), last.group(2), _fix_ocr_year_token(last.group(3))
            month_num = _BULAN_MAP.get(month_s.lower().strip())
            iso = ""
            if month_num:
                try:
                    d_int, y_int = int(day_s), int(year_s)
                    if 1 <= d_int <= 31 and 1945 <= y_int <= 2100:
                        iso = f"{y_int:04d}-{month_num:02d}-{d_int:02d}"
                except ValueError:
                    pass
            return f"{day_s} {month_s} {year_s}", iso, "penetapan"

    if drive_date:
        return f"{drive_date} (Drive)", drive_date, "drive"
    return "-", "", "-"


def extract_pejabat_penandatangan(pages: list[dict[str, Any]]) -> str:
    """Ekstrak jabatan & nama pejabat penandatangan dari blok akhir batang tubuh."""
    if not pages:
        return "-"
    joined = "\n".join(normalize_ocr_text_structure(str(p.get("text") or "")) for p in pages)
    lamp_m = LAMPIRAN_RE.search(joined)
    body = joined[: lamp_m.start()] if lamp_m else joined
    tail = body[-2200:]

    jabatan = ""
    for label, pat in _PEJABAT_PATTERNS:
        if pat.search(tail):
            jabatan = label
            break

    nama = ""
    for name_label, pat in _SIGNER_NAME_PATTERNS:
        if pat.search(tail):
            nama = name_label
            break

    if jabatan and nama:
        return f"{jabatan} ({nama})"
    return jabatan or nama or "-"


def build_clean_catalog(
    *,
    files_dir: Path = FILES_DIR,
    ocr_dir: Path = OCR_TEXT_DIR,
    verified_dir: Path = VERIFIED_DIR,
    cache_file: Path = CACHE_FILE,
    readme_path: Path = DEFAULT_README,
    output_path: Path = CATALOG_CLEAN_PATH,
) -> dict[str, Any]:
    """Bangun catalog_clean.json dari seluruh sumber dengan audit kualitas."""
    readme_meta = load_readme_metadata(readme_path)
    cache_dates = _load_cache_dates(cache_file)

    pdf_ids = {p.stem for p in files_dir.glob("*.pdf")} if files_dir.is_dir() else set()
    ocr_ids = {p.stem for p in ocr_dir.glob("*.json")} if ocr_dir.is_dir() else set()
    all_ids = sorted(pdf_ids | ocr_ids)

    items: list[dict[str, Any]] = []
    sha_groups: dict[str, list[str]] = defaultdict(list)
    flag_counts: dict[str, int] = defaultdict(int)

    for fid in all_ids:
        meta = readme_meta.get(fid, {})
        ocr_path = ocr_dir / f"{fid}.json"
        pdf_path = files_dir / f"{fid}.pdf"

        if ocr_path.is_file():
            ocr_data = json.loads(ocr_path.read_text(encoding="utf-8"))
            raw_pages = ocr_data.get("pages") or []
            sha256 = str(ocr_data.get("sha256") or "")
            page_count = int(ocr_data.get("page_count") or len(raw_pages))
            ocr_page_count = int(ocr_data.get("ocr_page_count") or sum(1 for p in raw_pages if p.get("source") == "ocr"))
            has_ocr = True
        else:
            raw_pages = []
            sha256 = _compute_sha256(pdf_path) if pdf_path.is_file() else ""
            page_count = 0
            ocr_page_count = 0
            has_ocr = False

        if sha256:
            sha_groups[sha256].append(fid)

        verified_rec = _load_verified_record(verified_dir, fid, sha256)
        verified_pages_map = verified_rec["pages"]

        effective_pages: list[dict[str, Any]] = []
        for pg in raw_pages:
            pg_key = str(pg.get("page"))
            if pg_key in verified_pages_map and isinstance(verified_pages_map[pg_key], dict):
                effective_pages.append({
                    "page": pg.get("page"),
                    "source": pg.get("source"),
                    "text": verified_pages_map[pg_key].get("verified_text", ""),
                })
            else:
                effective_pages.append(pg)

        nomor = extract_nomor(effective_pages) if has_ocr else "-"
        jenis_produk, hierarki_level = detect_jenis_produk(effective_pages, meta, nomor)
        tentang, is_generic_title = extract_tentang(effective_pages, meta, fid)
        tanggal_pengesahan, tanggal_iso, tanggal_sumber = extract_tanggal_pengesahan(
            effective_pages, cache_dates.get(fid, ""), verified_rec.get("tanggal_override")
        )
        pejabat = extract_pejabat_penandatangan(effective_pages) if has_ocr else "-"

        unit_bangda = [
            label
            for label, pat in _BANGDA_ROLE_PATTERNS
            if any(pat.search(str(p.get("text") or "")) for p in effective_pages)
        ]

        verified_ocr_pages = sum(
            1 for p in raw_pages if p.get("source") == "ocr" and str(p.get("page")) in verified_pages_map
        )
        status_verifikasi = "not_ocr" if not has_ocr else verified_rec["status"]

        flags: list[str] = []
        if not has_ocr:
            flags.append("not_ocr")
        if fid not in readme_meta:
            flags.append("not_in_readme")
        if nomor == "-":
            flags.append("missing_nomor")
        if tanggal_sumber != "penetapan" and tanggal_sumber != "verified":
            flags.append("missing_date")
        if pejabat == "-":
            flags.append("missing_pejabat")
        if is_generic_title:
            flags.append("generic_title")

        items.append({
            "file_id": fid,
            "filename": meta.get("filename") or f"{fid}.pdf",
            "drive_url": meta.get("drive_url") or f"https://drive.google.com/file/d/{fid}/view",
            "sha256": sha256,
            "jenis_produk": jenis_produk,
            "hierarki_level": hierarki_level,
            "nomor": nomor,
            "tentang": tentang,
            "tanggal_pengesahan": tanggal_pengesahan,
            "tanggal_iso": tanggal_iso,
            "tanggal_sumber": tanggal_sumber,
            "pejabat_penandatangan": pejabat,
            "unit_bangda": unit_bangda,
            "page_count": page_count,
            "ocr_page_count": ocr_page_count,
            "verified_ocr_pages": verified_ocr_pages,
            "status_verifikasi": status_verifikasi,
            "quality_flags": flags,
        })

    for idx, item in enumerate(items, start=1):
        item["no"] = idx
        peers = [x for x in sha_groups.get(item["sha256"], []) if x != item["file_id"]]
        item["duplicate_of"] = peers
        if peers:
            item["quality_flags"].append("duplicate_hash")
        for fl in item["quality_flags"]:
            flag_counts[fl] += 1

    payload = {
        "schema_version": 1,
        "generated_at": dt.datetime.now(dt.timezone.utc).isoformat(),
        "summary": {
            "total_docs": len(items),
            "verified_docs": sum(1 for it in items if it["status_verifikasi"] == "verified"),
            "not_ocr_docs": sum(1 for it in items if it["status_verifikasi"] == "not_ocr"),
            "duplicate_groups": len({it["sha256"] for it in items if it["duplicate_of"]}),
        },
        "quality_summary": dict(sorted(flag_counts.items())),
        "items": items,
    }

    output_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = output_path.with_suffix(".json.tmp")
    tmp_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp_path, output_path)
    return payload


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Bangun catalog_clean.json dengan pembersihan data.")
    parser.add_argument("--json", action="store_true", help="Cetak ringkasan JSON.")
    args = parser.parse_args(argv)

    result = build_clean_catalog()
    summary = {
        "success": True,
        "output_path": str(CATALOG_CLEAN_PATH),
        "summary": result["summary"],
        "quality_summary": result["quality_summary"],
    }
    if args.json:
        print(json.dumps(summary, ensure_ascii=False, indent=2))
    else:
        print(f"[clean_catalog] docs={result['summary']['total_docs']} flags={result['quality_summary']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
