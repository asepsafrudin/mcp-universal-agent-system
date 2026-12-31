"""Indeks baca-saja peraturan hasil scraping cronjob (peraturan.bpk.go.id & peraturan.go.id).

Mengadopsi struktur ``produk_hukum_index.py``:
- Deduplikasi kanonik lintas-sumber ``(jenis, nomor, tahun)``
- ``tanggal_penetapan`` (YYYY-MM-DD), ``tanggal_sumber``, ``triwulan`` (TW I..TW IV)
- ``intisari``, ``has_extracted_meta``, ``status_kelengkapan``
- Pengayaan otomatis dari cache ekstraksi PDF Tier-0 (``storage/datasets/peraturan_scraped/metadata.json``)
"""

from __future__ import annotations

import json
import os
import re
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from structured_query_cli import StructuredQueryInput

_REPO_ROOT = Path(__file__).resolve().parents[3]
_DEFAULT_BPK_STATE = _REPO_ROOT / "storage/admin_data/peraturan_bpk_state.json"
_DEFAULT_GOID_STATE = _REPO_ROOT / "storage/admin_data/peraturan_goid_state.json"
_DEFAULT_BPK_PDF_DIR = _REPO_ROOT / "storage/documents/peraturan_bpk"
_DEFAULT_GOID_PDF_DIR = _REPO_ROOT / "storage/documents/peraturan_goid"
_DEFAULT_EXTRACTED_META = _REPO_ROOT / "storage/datasets/peraturan_scraped/metadata.json"

_CACHE: dict[str, tuple[tuple[float, float, float], list["ScrapedRegulationEntry"]]] = {}

_GENERIC_BPK_TITLE_RE = re.compile(
    r"^(?:undang-undang|peraturan\s+\w+|instruksi\s+presiden|keputusan\s+presiden|"
    r"peraturan\s+menteri[^()]*)\s*(?:\([^)]+\))?\s*nomor\s+\S+\s+tahun\s+\d{4}\s*$",
    re.IGNORECASE,
)
_SLUG_NOMOR_RE = re.compile(r"-no(?:mor)?-([a-z0-9._-]+?)-tahun-(\d{4})\b", re.IGNORECASE)


def _compute_triwulan(tanggal_iso: str | None) -> str:
    if not tanggal_iso or len(tanggal_iso) < 7:
        return "BELUM_DIKETAHUI"
    try:
        month = int(tanggal_iso[5:7])
    except ValueError:
        return "BELUM_DIKETAHUI"
    if 1 <= month <= 3:
        return "TW I"
    if 4 <= month <= 6:
        return "TW II"
    if 7 <= month <= 9:
        return "TW III"
    if 10 <= month <= 12:
        return "TW IV"
    return "BELUM_DIKETAHUI"


@dataclass(frozen=True)
class ScrapedRegulationEntry:
    """Satu entri kanonik peraturan hasil scraping BPK / peraturan.go.id."""

    id: str
    canonical_key: str
    source: str
    sources: tuple[str, ...]
    jenis: str
    nomor: str | None
    title: str
    intisari: str
    slug: str
    year: int | None
    url: str
    alternate_urls: tuple[str, ...]
    pdf_available: bool
    processed_at: str
    tanggal_penetapan: str | None = None
    tanggal_sumber: str = "belum_tersedia"
    triwulan: str = "BELUM_DIKETAHUI"
    has_extracted_meta: bool = False
    status_kelengkapan: str = "perlu_ekstrak_judul"

    def to_dict(self) -> dict[str, Any]:
        """Serialisasi entri ke dict JSON-safe."""
        return {
            "id": self.id,
            "canonical_key": self.canonical_key,
            "source": self.source,
            "sources": list(self.sources),
            "jenis": self.jenis,
            "nomor": self.nomor,
            "title": self.title,
            "intisari": self.intisari,
            "slug": self.slug,
            "year": self.year,
            "url": self.url,
            "alternate_urls": list(self.alternate_urls),
            "pdf_available": self.pdf_available,
            "processed_at": self.processed_at,
            "tanggal_penetapan": self.tanggal_penetapan,
            "tanggal_sumber": self.tanggal_sumber,
            "triwulan": self.triwulan,
            "has_extracted_meta": self.has_extracted_meta,
            "status_kelengkapan": self.status_kelengkapan,
        }


def _infer_jenis(slug: str, title: str) -> str:
    s = slug.lower()
    t = title.lower()
    # Prioritaskan prefix slug resmi agar frasa "tentang Pelaksanaan Perpres/UU..." di judul tidak salah klasifikasi.
    for prefix, jenis in (
        ("uu-", "uu"),
        ("perppu-", "perppu"),
        ("pp-", "pp"),
        ("perpres-", "perpres"),
        ("inpres-", "inpres"),
        ("keppres-", "keppres"),
        ("permendagri-", "permendagri"),
        ("permen", "permen"),
        ("peraturan-", "peraturan_lembaga"),
    ):
        if s.startswith(prefix):
            return jenis
    if "undang-undang" in t:
        return "perppu" if "pengganti undang-undang" in t else "uu"
    if "peraturan pemerintah" in t:
        return "pp"
    if "peraturan presiden" in t:
        return "perpres"
    if "instruksi presiden" in t:
        return "inpres"
    if "keputusan presiden" in t:
        return "keppres"
    if "menteri dalam negeri" in t:
        return "permendagri"
    if "peraturan menteri" in t:
        return "permen"
    if "peraturan badan" in t or "peraturan lembaga" in t:
        return "peraturan_lembaga"
    return "lainnya"


def _parse_year(raw_year: Any, slug: str) -> int | None:
    if isinstance(raw_year, int) and 1945 <= raw_year <= 2100:
        return raw_year
    if isinstance(raw_year, str) and raw_year.isdigit():
        y = int(raw_year)
        if 1945 <= y <= 2100:
            return y
    m = re.search(r"tahun-(\d{4})", slug.lower())
    return int(m.group(1)) if m else None


def _parse_nomor(slug: str, title: str) -> str | None:
    m = _SLUG_NOMOR_RE.search(slug)
    if m:
        raw_no = m.group(1).lstrip("0") or "0"
        return raw_no
    m_t = re.search(r"\bnomor\s+([a-z0-9./-]+)\s+tahun\s+\d{4}", title, re.IGNORECASE)
    if m_t:
        raw_no = m_t.group(1).lstrip("0") or "0"
        return raw_no
    return None


def _is_generic_title(title: str) -> bool:
    clean = title.strip()
    return not clean or bool(_GENERIC_BPK_TITLE_RE.match(clean))


def _load_extracted_meta(meta_path: Path) -> dict[str, dict[str, Any]]:
    if not meta_path.is_file():
        return {}
    try:
        raw = json.loads(meta_path.read_text(encoding="utf-8"))
        if isinstance(raw, dict):
            return raw.get("items") if isinstance(raw.get("items"), dict) else raw
    except (OSError, json.JSONDecodeError):
        pass
    return {}


def _build_entry(
    *,
    reg_id: str,
    source: str,
    slug: str,
    raw_title: str,
    year: int | None,
    url: str,
    pdf_available: bool,
    processed_at: str,
    ext: dict[str, Any] | None,
) -> ScrapedRegulationEntry:
    jenis = _infer_jenis(slug, raw_title)
    nomor = _parse_nomor(slug, raw_title)
    # Kunci kanonik lintas-sumber: hanya gabungkan bila jenis bukan 'lainnya' dan nomor+tahun jelas.
    if jenis != "lainnya" and nomor and year:
        canonical_key = f"{jenis}:{nomor}:{year}"
    else:
        canonical_key = f"{source}:{reg_id}"

    ext_title = str((ext or {}).get("title") or "").strip()
    title = ext_title if (ext_title and _is_generic_title(raw_title)) else raw_title
    if not title:
        title = ext_title or slug.replace("-", " ")

    intisari = str((ext or {}).get("intisari") or "").strip()
    tgl = (ext or {}).get("tanggal_penetapan")
    tgl_str = str(tgl).strip() if isinstance(tgl, str) and re.match(r"^\d{4}-\d{2}-\d{2}$", tgl.strip()) else None
    tgl_sumber = str((ext or {}).get("tanggal_sumber") or ("belum_tersedia" if not tgl_str else "pdf_penetapan"))
    triwulan = _compute_triwulan(tgl_str)
    has_ext = bool(ext)

    if not _is_generic_title(title) and tgl_str:
        status = "lengkap"
    elif not pdf_available and _is_generic_title(title):
        status = "belum_ada_pdf"
    elif _is_generic_title(title):
        status = "perlu_ekstrak_judul"
    else:
        status = "perlu_tanggal_penetapan"

    return ScrapedRegulationEntry(
        id=reg_id,
        canonical_key=canonical_key,
        source=source,
        sources=(source,),
        jenis=jenis,
        nomor=nomor,
        title=title,
        intisari=intisari,
        slug=slug,
        year=year,
        url=url,
        alternate_urls=(),
        pdf_available=pdf_available,
        processed_at=processed_at,
        tanggal_penetapan=tgl_str,
        tanggal_sumber=tgl_sumber,
        triwulan=triwulan,
        has_extracted_meta=has_ext,
        status_kelengkapan=status,
    )


def _merge_entries(existing: ScrapedRegulationEntry, incoming: ScrapedRegulationEntry) -> ScrapedRegulationEntry:
    """Gabungkan dua entri kanonik yang sama (mis. BPK + peraturan.go.id)."""
    sources = tuple(dict.fromkeys([*existing.sources, *incoming.sources]))
    # Pilih judul yang lebih deskriptif (bukan judul generik BPK)
    if _is_generic_title(existing.title) and not _is_generic_title(incoming.title):
        best_title = incoming.title
        best_slug = incoming.slug
    else:
        best_title = existing.title
        best_slug = existing.slug

    urls = [u for u in (existing.url, incoming.url, *existing.alternate_urls, *incoming.alternate_urls) if u]
    primary_url = urls[0] if urls else ""
    alt_urls = tuple(dict.fromkeys(urls[1:]))

    intisari = existing.intisari or incoming.intisari
    tgl = existing.tanggal_penetapan or incoming.tanggal_penetapan
    tgl_sumber = existing.tanggal_sumber if existing.tanggal_penetapan else incoming.tanggal_sumber
    triwulan = _compute_triwulan(tgl)
    pdf_avail = existing.pdf_available or incoming.pdf_available
    has_ext = existing.has_extracted_meta or incoming.has_extracted_meta

    if not _is_generic_title(best_title) and tgl:
        status = "lengkap"
    elif not pdf_avail and _is_generic_title(best_title):
        status = "belum_ada_pdf"
    elif _is_generic_title(best_title):
        status = "perlu_ekstrak_judul"
    else:
        status = "perlu_tanggal_penetapan"

    return ScrapedRegulationEntry(
        id=existing.id,
        canonical_key=existing.canonical_key,
        source=existing.source,
        sources=sources,
        jenis=existing.jenis if existing.jenis != "lainnya" else incoming.jenis,
        nomor=existing.nomor or incoming.nomor,
        title=best_title,
        intisari=intisari,
        slug=best_slug,
        year=existing.year or incoming.year,
        url=primary_url,
        alternate_urls=alt_urls,
        pdf_available=pdf_avail,
        processed_at=max(existing.processed_at, incoming.processed_at),
        tanggal_penetapan=tgl,
        tanggal_sumber=tgl_sumber,
        triwulan=triwulan,
        has_extracted_meta=has_ext,
        status_kelengkapan=status,
    )


def _load_source_entries(
    state_path: Path,
    pdf_dir: Path,
    source: str,
    extracted_meta: dict[str, dict[str, Any]],
) -> list[ScrapedRegulationEntry]:
    if not state_path.is_file():
        return []
    try:
        data = json.loads(state_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return []

    url_by_id: dict[str, tuple[str, str]] = {}
    for url in data.get("processed_urls") or []:
        if not isinstance(url, str):
            continue
        if source == "peraturan_bpk":
            m = re.search(r"/Details/([^/]+)/([^/?#]+)", url)
            if m:
                url_by_id[m.group(1)] = (url, m.group(2))
        else:
            m = re.search(r"/id/([^/?#]+)", url)
            if m:
                url_by_id[m.group(1)] = (url, m.group(1))

    entries: list[ScrapedRegulationEntry] = []
    seen_ids: set[str] = set()
    for item in data.get("history") or []:
        if not isinstance(item, dict):
            continue
        reg_id = str(item.get("id") or "").strip()
        if not reg_id or reg_id in seen_ids:
            continue
        seen_ids.add(reg_id)
        url, slug = url_by_id.get(reg_id, ("", reg_id))
        raw_title = str(item.get("title") or "").strip()
        year = _parse_year(item.get("year"), slug)
        pdf_available = (pdf_dir / f"{reg_id}.pdf").is_file()
        ext = extracted_meta.get(f"{source}:{reg_id}") or extracted_meta.get(reg_id)
        entries.append(
            _build_entry(
                reg_id=reg_id,
                source=source,
                slug=slug,
                raw_title=raw_title,
                year=year,
                url=url,
                pdf_available=pdf_available,
                processed_at=str(item.get("processed_at") or ""),
                ext=ext,
            )
        )
    return entries


def load_peraturan_scraped_index(
    bpk_state_path: Path | None = None,
    goid_state_path: Path | None = None,
    bpk_pdf_dir: Path | None = None,
    goid_pdf_dir: Path | None = None,
    extracted_meta_path: Path | None = None,
) -> list[ScrapedRegulationEntry]:
    """Muat indeks gabungan BPK + peraturan.go.id dengan deduplikasi kanonik & cache mtime."""
    bpk_path = bpk_state_path or Path(os.getenv("PERATURAN_BPK_STATE_PATH") or _DEFAULT_BPK_STATE)
    goid_path = goid_state_path or Path(os.getenv("PERATURAN_GOID_STATE_PATH") or _DEFAULT_GOID_STATE)
    bpk_pdfs = bpk_pdf_dir or Path(os.getenv("PERATURAN_BPK_PDF_DIR") or _DEFAULT_BPK_PDF_DIR)
    goid_pdfs = goid_pdf_dir or Path(os.getenv("PERATURAN_GOID_PDF_DIR") or _DEFAULT_GOID_PDF_DIR)
    meta_path = extracted_meta_path or Path(os.getenv("PERATURAN_SCRAPED_META_PATH") or _DEFAULT_EXTRACTED_META)

    m_bpk = bpk_path.stat().st_mtime if bpk_path.is_file() else -1.0
    m_goid = goid_path.stat().st_mtime if goid_path.is_file() else -1.0
    m_meta = meta_path.stat().st_mtime if meta_path.is_file() else -1.0
    cache_key = f"{bpk_path}::{goid_path}::{meta_path}"
    cached = _CACHE.get(cache_key)
    if cached and cached[0] == (m_bpk, m_goid, m_meta):
        return cached[1]

    extracted_meta = _load_extracted_meta(meta_path)
    raw_entries = _load_source_entries(bpk_path, bpk_pdfs, "peraturan_bpk", extracted_meta) + _load_source_entries(
        goid_path, goid_pdfs, "peraturan_goid", extracted_meta
    )

    by_key: dict[str, ScrapedRegulationEntry] = {}
    for entry in raw_entries:
        prev = by_key.get(entry.canonical_key)
        by_key[entry.canonical_key] = entry if prev is None else _merge_entries(prev, entry)

    entries = list(by_key.values())
    _CACHE[cache_key] = ((m_bpk, m_goid, m_meta), entries)
    return entries


_STOPWORDS = frozenset(
    {
        "peraturan",
        "nomor",
        "no",
        "tahun",
        "tentang",
        "dan",
        "atas",
        "perubahan",
        "yang",
        "di",
        "ke",
        "dari",
    }
)


def _tokenize_query(raw_q: str) -> list[str]:
    tokens = [t for t in re.split(r"[\s/,_()\-]+", raw_q) if len(t) >= 2]
    filtered = [t for t in tokens if t not in _STOPWORDS]
    return filtered or tokens


def _match_entry(
    entry: ScrapedRegulationEntry,
    tokens: list[str],
    raw_query: str,
) -> tuple[bool, int]:
    """Kembalikan ``(all_tokens_matched, score)`` untuk satu entri peraturan."""
    if not tokens:
        return True, 1
    year_str = str(entry.year) if entry.year else ""
    haystack = f"{entry.title} {entry.intisari} {entry.slug} {entry.jenis} {entry.id} {year_str}".lower()
    score = 0
    matched_count = 0
    if raw_query and raw_query in haystack:
        score += 10
    for tok in tokens:
        if tok in entry.title.lower():
            score += 4
            matched_count += 1
        elif tok in entry.slug.lower():
            score += 3
            matched_count += 1
        elif tok in haystack:
            score += 2
            matched_count += 1
    return matched_count == len(tokens), score


def _filter_and_rank(
    entries: list[ScrapedRegulationEntry],
    *,
    raw_q: str,
    tahun_dari: int | None = None,
    tahun_sampai: int | None = None,
    jenis_filter: str = "",
) -> list[tuple[int, ScrapedRegulationEntry]]:
    """Filter entri dengan prioritas AND-matching token signifikan, fallback OR bila nihil."""
    tokens = _tokenize_query(raw_q)
    and_matches: list[tuple[int, ScrapedRegulationEntry]] = []
    or_matches: list[tuple[int, ScrapedRegulationEntry]] = []

    for entry in entries:
        if tahun_dari is not None and (entry.year is None or entry.year < tahun_dari):
            continue
        if tahun_sampai is not None and (entry.year is None or entry.year > tahun_sampai):
            continue
        if jenis_filter and entry.jenis != jenis_filter and not any(jenis_filter in s for s in entry.sources):
            continue
        all_matched, score = _match_entry(entry, tokens, raw_q)
        if tokens and score == 0:
            continue
        if all_matched:
            and_matches.append((score, entry))
        else:
            or_matches.append((score, entry))

    return and_matches if and_matches else or_matches


def search_peraturan_scraped(
    query: str,
    *,
    limit: int = 8,
    offset: int = 0,
    tahun: int | None = None,
    jenis: str = "",
    bpk_state_path: Path | None = None,
    goid_state_path: Path | None = None,
    extracted_meta_path: Path | None = None,
) -> tuple[int, list[dict[str, Any]]]:
    """Cari peraturan hasil scraping berdasarkan kata kunci, tahun, dan jenis."""
    entries = load_peraturan_scraped_index(
        bpk_state_path=bpk_state_path,
        goid_state_path=goid_state_path,
        extracted_meta_path=extracted_meta_path,
    )
    matched = _filter_and_rank(
        entries,
        raw_q=query.strip().lower(),
        tahun_dari=tahun,
        tahun_sampai=tahun,
        jenis_filter=jenis.strip().lower(),
    )
    matched.sort(key=lambda item: (item[0], item[1].year or 0, item[1].processed_at), reverse=True)
    total = len(matched)
    sliced = [item[1].to_dict() for item in matched[offset : offset + limit]]
    return total, sliced


def query_peraturan_scraped(
    req: "StructuredQueryInput",
    *,
    bpk_state_path: Path | None = None,
    goid_state_path: Path | None = None,
    extracted_meta_path: Path | None = None,
) -> dict[str, Any]:
    """Jalankan kueri terstruktur untuk domain ``peraturan_scraped``."""
    entries = load_peraturan_scraped_index(
        bpk_state_path=bpk_state_path,
        goid_state_path=goid_state_path,
        extracted_meta_path=extracted_meta_path,
    )
    jenis_filter = (req.filter.project or "").strip().lower()
    tahun_dari = int(req.filter.tanggal_dari[:4]) if req.filter.tanggal_dari else None
    tahun_sampai = int(req.filter.tanggal_sampai[:4]) if req.filter.tanggal_sampai else None
    matched = _filter_and_rank(
        entries,
        raw_q=req.kata_kunci.strip().lower(),
        tahun_dari=tahun_dari,
        tahun_sampai=tahun_sampai,
        jenis_filter=jenis_filter,
    )

    if req.agregasi == "hitung_per_kategori":
        by_jenis = Counter(e.jenis for _, e in matched)
        by_source = Counter(s for _, e in matched for s in e.sources)
        by_status = Counter(e.status_kelengkapan for _, e in matched)
        return {
            "domain": "peraturan_scraped",
            "agregasi": req.agregasi,
            "total": len(matched),
            "per_jenis": dict(by_jenis.most_common()),
            "per_sumber": dict(by_source.most_common()),
            "per_status_kelengkapan": dict(by_status.most_common()),
        }

    if req.agregasi == "ringkasan_periode":
        by_year = Counter(str(e.year or "tidak_diketahui") for _, e in matched)
        by_triwulan = Counter(e.triwulan for _, e in matched)
        return {
            "domain": "peraturan_scraped",
            "agregasi": req.agregasi,
            "total": len(matched),
            "per_tahun": dict(sorted(by_year.items(), reverse=True)),
            "per_triwulan": dict(by_triwulan.most_common()),
        }

    matched.sort(key=lambda item: (item[0], item[1].year or 0, item[1].processed_at), reverse=True)
    rows = [item[1].to_dict() for item in matched[req.offset : req.offset + req.limit]]
    return {
        "domain": "peraturan_scraped",
        "agregasi": "daftar",
        "total": len(matched),
        "returned": len(rows),
        "items": rows,
    }
