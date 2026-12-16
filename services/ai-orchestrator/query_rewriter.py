"""Deterministic Query Rewriter untuk pencarian regulasi lokal (`ai-orchestrator`).

Mengekstrak entitas terstruktur (`jenis`, `nomor`, `tahun`, kata kunci inti)
dari kalimat percakapan WhatsApp agar kueri SQL / pgvector lebih presisi.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

_FILLER_WORDS: frozenset[str] = frozenset(
    {
        "tolong",
        "carikan",
        "cari",
        "cek",
        "apa",
        "apakah",
        "bagaimana",
        "jelaskan",
        "aturan",
        "regulasi",
        "peraturan",
        "terbaru",
        "tentang",
        "mengenai",
        "soal",
        "yang",
        "di",
        "ke",
        "dari",
        "dan",
        "atau",
        "untuk",
        "pada",
        "dalam",
        "dong",
        "ya",
        "nih",
        "saya",
        "mau",
        "tahu",
        "nomor",
        "no",
        "tahun",
        "thn",
    }
)

_JENIS_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"\b(?:permendagri|peraturan\s+menteri\s+dalam\s+negeri)\b", re.I), "PERMENDAGRI"),
    (re.compile(r"\b(?:kepmendagri|keputusan\s+menteri\s+dalam\s+negeri)\b", re.I), "KEPMENDAGRI"),
    (re.compile(r"\b(?:inmendagri|instruksi\s+menteri\s+dalam\s+negeri)\b", re.I), "INMENDAGRI"),
    (re.compile(r"\b(?:perpres|peraturan\s+presiden)\b", re.I), "PERPRES"),
    (re.compile(r"\b(?:pp|peraturan\s+pemerintah)\b", re.I), "PP"),
    (re.compile(r"\b(?:uu|undang-undang)\b", re.I), "UU"),
    (re.compile(r"\b(?:perda|peraturan\s+daerah)\b", re.I), "PERDA"),
)

_SLASH_REF_RE = re.compile(r"\b(?:no\.?|nomor)?\s*(\d{1,4})\s*/\s*((?:19|20)\d{2})\b", re.I)
_NOMOR_RE = re.compile(r"\b(?:no\.?|nomor)\s*(\d{1,4})\b", re.I)
_TAHUN_RE = re.compile(r"\b((?:19|20)\d{2})\b")
_PASAL_RE = re.compile(r"\bpasal\s+(\d+[a-z]?)\b", re.I)


@dataclass(frozen=True)
class RewrittenQuery:
    """Hasil ekstraksi terstruktur dari kueri bahasa alami."""

    raw_query: str
    jenis: str | None
    nomor: str | None
    tahun: int | None
    pasal: str | None
    keywords: tuple[str, ...]
    rewritten_text: str

    @property
    def has_structured_ref(self) -> bool:
        return bool(self.jenis or self.nomor or self.tahun or self.pasal)


def rewrite_regulation_query(raw_query: str) -> RewrittenQuery:
    """Mengubah kalimat percakapan menjadi kueri regulasi terstruktur yang ringkas."""
    cleaned = (raw_query or "").strip()
    if not cleaned:
        return RewrittenQuery(
            raw_query="",
            jenis=None,
            nomor=None,
            tahun=None,
            pasal=None,
            keywords=(),
            rewritten_text="",
        )

    jenis: str | None = None
    for pat, canonical in _JENIS_PATTERNS:
        if pat.search(cleaned):
            jenis = canonical
            break

    nomor: str | None = None
    tahun: int | None = None

    slash_m = _SLASH_REF_RE.search(cleaned)
    if slash_m:
        nomor = slash_m.group(1)
        tahun = int(slash_m.group(2))
    else:
        nom_m = _NOMOR_RE.search(cleaned)
        if nom_m:
            nomor = nom_m.group(1)
        th_m = _TAHUN_RE.search(cleaned)
        if th_m:
            tahun = int(th_m.group(1))

    pasal_m = _PASAL_RE.search(cleaned)
    pasal = pasal_m.group(1).lower() if pasal_m else None

    tokens = re.findall(r"[a-z0-9]+", cleaned.lower())
    keywords_list: list[str] = []
    skip_tokens = set(_FILLER_WORDS)
    if nomor:
        skip_tokens.add(nomor.lower())
    if tahun:
        skip_tokens.add(str(tahun))
    if pasal:
        skip_tokens.update({"pasal", pasal})

    for tok in tokens:
        if len(tok) < 2 or tok in skip_tokens:
            continue
        if jenis and tok in {"permendagri", "kepmendagri", "inmendagri", "perpres", "pp", "uu", "perda", "undang", "menteri", "negeri", "pemerintah", "presiden", "daerah"}:
            continue
        if tok not in keywords_list:
            keywords_list.append(tok)

    parts: list[str] = []
    if jenis:
        parts.append(jenis)
    if pasal:
        parts.append(f"Pasal {pasal}")
    if nomor:
        parts.append(f"Nomor {nomor}")
    if tahun:
        parts.append(f"Tahun {tahun}")
    parts.extend(keywords_list[:6])

    rewritten = " ".join(parts).strip() or cleaned
    return RewrittenQuery(
        raw_query=cleaned,
        jenis=jenis,
        nomor=nomor,
        tahun=tahun,
        pasal=pasal,
        keywords=tuple(keywords_list[:6]),
        rewritten_text=rewritten,
    )
