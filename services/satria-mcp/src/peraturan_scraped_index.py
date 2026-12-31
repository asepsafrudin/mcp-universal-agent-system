"""Indeks baca-saja peraturan hasil scraping cronjob (peraturan.bpk.go.id & peraturan.go.id).

Memuat metadata peraturan dari ``storage/admin_data/peraturan_bpk_state.json`` dan
``storage/admin_data/peraturan_goid_state.json`` serta mengecek ketersediaan berkas PDF
pada ``storage/documents/peraturan_bpk/`` dan ``storage/documents/peraturan_goid/``.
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

_CACHE: dict[str, tuple[tuple[float, float], list["ScrapedRegulationEntry"]]] = {}


@dataclass(frozen=True)
class ScrapedRegulationEntry:
    """Satu entri peraturan hasil scraping cronjob BPK / peraturan.go.id."""

    id: str
    source: str
    jenis: str
    title: str
    slug: str
    year: int | None
    url: str
    pdf_available: bool
    processed_at: str

    def to_dict(self) -> dict[str, Any]:
        """Serialisasi entri ke dict JSON-safe."""
        return {
            "id": self.id,
            "source": self.source,
            "jenis": self.jenis,
            "title": self.title,
            "slug": self.slug,
            "year": self.year,
            "url": self.url,
            "pdf_available": self.pdf_available,
            "processed_at": self.processed_at,
        }


def _infer_jenis(slug: str, title: str) -> str:
    s = slug.lower()
    t = title.lower()
    if s.startswith("uu-") or "undang-undang" in t:
        return "uu"
    if s.startswith("perppu-") or "pengganti undang-undang" in t:
        return "perppu"
    if s.startswith("pp-") or "peraturan pemerintah" in t:
        return "pp"
    if s.startswith("perpres-") or "peraturan presiden" in t:
        return "perpres"
    if s.startswith("permendagri-") or "menteri dalam negeri" in t:
        return "permendagri"
    if s.startswith("permen") or "peraturan menteri" in t:
        return "permen"
    if s.startswith("peraturan-") or "peraturan badan" in t or "peraturan lembaga" in t:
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


def _load_source_entries(
    state_path: Path,
    pdf_dir: Path,
    source: str,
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
        title = str(item.get("title") or slug.replace("-", " ")).strip()
        year = _parse_year(item.get("year"), slug)
        jenis = _infer_jenis(slug, title)
        pdf_available = (pdf_dir / f"{reg_id}.pdf").is_file()
        entries.append(
            ScrapedRegulationEntry(
                id=reg_id,
                source=source,
                jenis=jenis,
                title=title,
                slug=slug,
                year=year,
                url=url,
                pdf_available=pdf_available,
                processed_at=str(item.get("processed_at") or ""),
            )
        )
    return entries


def load_peraturan_scraped_index(
    bpk_state_path: Path | None = None,
    goid_state_path: Path | None = None,
    bpk_pdf_dir: Path | None = None,
    goid_pdf_dir: Path | None = None,
) -> list[ScrapedRegulationEntry]:
    """Muat indeks gabungan BPK + peraturan.go.id dengan cache berbasis mtime."""
    bpk_path = bpk_state_path or Path(os.getenv("PERATURAN_BPK_STATE_PATH") or _DEFAULT_BPK_STATE)
    goid_path = goid_state_path or Path(os.getenv("PERATURAN_GOID_STATE_PATH") or _DEFAULT_GOID_STATE)
    bpk_pdfs = bpk_pdf_dir or Path(os.getenv("PERATURAN_BPK_PDF_DIR") or _DEFAULT_BPK_PDF_DIR)
    goid_pdfs = goid_pdf_dir or Path(os.getenv("PERATURAN_GOID_PDF_DIR") or _DEFAULT_GOID_PDF_DIR)

    m_bpk = bpk_path.stat().st_mtime if bpk_path.is_file() else -1.0
    m_goid = goid_path.stat().st_mtime if goid_path.is_file() else -1.0
    cache_key = f"{bpk_path}::{goid_path}"
    cached = _CACHE.get(cache_key)
    if cached and cached[0] == (m_bpk, m_goid):
        return cached[1]

    entries = _load_source_entries(bpk_path, bpk_pdfs, "peraturan_bpk") + _load_source_entries(
        goid_path, goid_pdfs, "peraturan_goid"
    )
    _CACHE[cache_key] = ((m_bpk, m_goid), entries)
    return entries


def _score_entry(entry: ScrapedRegulationEntry, tokens: list[str], raw_query: str) -> int:
    if not tokens:
        return 1
    haystack = f"{entry.title} {entry.slug} {entry.jenis} {entry.id}".lower()
    score = 0
    if raw_query and raw_query in haystack:
        score += 10
    for tok in tokens:
        if tok in entry.title.lower():
            score += 4
        elif tok in entry.slug.lower():
            score += 3
        elif tok in haystack:
            score += 1
    return score


def search_peraturan_scraped(
    query: str,
    *,
    limit: int = 8,
    offset: int = 0,
    tahun: int | None = None,
    jenis: str = "",
    bpk_state_path: Path | None = None,
    goid_state_path: Path | None = None,
) -> tuple[int, list[dict[str, Any]]]:
    """Cari peraturan hasil scraping berdasarkan kata kunci, tahun, dan jenis."""
    entries = load_peraturan_scraped_index(bpk_state_path=bpk_state_path, goid_state_path=goid_state_path)
    raw_q = query.strip().lower()
    tokens = [t for t in re.split(r"[\s/,_-]+", raw_q) if len(t) >= 2]
    jenis_norm = jenis.strip().lower()

    scored: list[tuple[int, int, ScrapedRegulationEntry]] = []
    for entry in entries:
        if tahun is not None and entry.year != tahun:
            continue
        if jenis_norm and entry.jenis != jenis_norm and jenis_norm not in entry.source:
            continue
        s = _score_entry(entry, tokens, raw_q)
        if tokens and s == 0:
            continue
        scored.append((s, entry.year or 0, entry))

    scored.sort(key=lambda item: (item[0], item[1], item[2].processed_at), reverse=True)
    total = len(scored)
    sliced = [item[2].to_dict() for item in scored[offset : offset + limit]]
    return total, sliced


def query_peraturan_scraped(
    req: "StructuredQueryInput",
    *,
    bpk_state_path: Path | None = None,
    goid_state_path: Path | None = None,
) -> dict[str, Any]:
    """Jalankan kueri terstruktur untuk domain ``peraturan_scraped``."""
    entries = load_peraturan_scraped_index(bpk_state_path=bpk_state_path, goid_state_path=goid_state_path)
    jenis_filter = (req.filter.project or "").strip().lower()
    tahun_dari = int(req.filter.tanggal_dari[:4]) if req.filter.tanggal_dari else None
    tahun_sampai = int(req.filter.tanggal_sampai[:4]) if req.filter.tanggal_sampai else None
    raw_q = req.kata_kunci.strip().lower()
    tokens = [t for t in re.split(r"[\s/,_-]+", raw_q) if len(t) >= 2]

    matched: list[tuple[int, ScrapedRegulationEntry]] = []
    for entry in entries:
        if tahun_dari is not None and (entry.year is None or entry.year < tahun_dari):
            continue
        if tahun_sampai is not None and (entry.year is None or entry.year > tahun_sampai):
            continue
        if jenis_filter and entry.jenis != jenis_filter and jenis_filter not in entry.source:
            continue
        s = _score_entry(entry, tokens, raw_q)
        if tokens and s == 0:
            continue
        matched.append((s, entry))

    if req.agregasi == "hitung_per_kategori":
        by_jenis = Counter(e.jenis for _, e in matched)
        by_source = Counter(e.source for _, e in matched)
        return {
            "domain": "peraturan_scraped",
            "agregasi": req.agregasi,
            "total": len(matched),
            "per_jenis": dict(by_jenis.most_common()),
            "per_sumber": dict(by_source.most_common()),
        }

    if req.agregasi == "ringkasan_periode":
        by_year = Counter(str(e.year or "tidak_diketahui") for _, e in matched)
        return {
            "domain": "peraturan_scraped",
            "agregasi": req.agregasi,
            "total": len(matched),
            "per_tahun": dict(sorted(by_year.items(), reverse=True)),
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
