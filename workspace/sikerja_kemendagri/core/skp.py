"""Pemetaan *Uraian Tugas* ke opsi dropdown SKP secara fail-closed.

Menggantikan fallback lama ``$('#urtug option').eq(1)`` (temuan P0-3) yang
diam-diam memilih tugas pertama ketika teks tidak cocok sehingga atribusi SKP
menjadi salah. Di sini ketidakcocokan **selalu** menghasilkan
:class:`UnmappedTaskError` (runner mencatatnya sebagai ``SKIP_UNMAPPED``).
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from difflib import SequenceMatcher
from pathlib import Path
from typing import Sequence

from core.guard import normalize_whitespace

SKIP_UNMAPPED = "SKIP_UNMAPPED"
DEFAULT_MIN_SCORE = 0.86
MIN_MARGIN = 0.02

#: Manifest otoritatif keputusan pemilik data (berisi blok ``pemetaan_uraian_tugas``).
DEFAULT_PETA_PATH = Path("/home/aseps/MCP/config/sikerja/taksonomi-skp.json")

_PETA_CACHE: dict[str, tuple[float, dict[str, str]]] = {}


@dataclass(frozen=True)
class Option:
    value: str
    text: str


@dataclass(frozen=True)
class Match:
    value: str
    text: str
    score: float


class UnmappedTaskError(RuntimeError):
    """Tidak ada opsi uraian tugas yang cukup meyakinkan untuk uraian tertentu."""

    def __init__(
        self,
        uraian: str,
        best_score: float,
        candidates: Sequence[tuple[str, float]] = (),
        catatan: str = "",
    ):
        self.uraian = uraian
        self.best_score = best_score
        self.candidates = tuple(candidates)
        self.catatan = catatan
        preview = "; ".join(f"{text[:60]} ({score:.2f})" for text, score in self.candidates)
        message = (
            f"tidak ada opsi uraian tugas yang cocok untuk uraian {uraian[:80]!r} "
            f"(skor terbaik {best_score:.2f}, ambang {DEFAULT_MIN_SCORE:.2f}). {preview}"
        )
        if catatan:
            message = f"{message} [{catatan}]"
        super().__init__(message)


def _norm(text: object) -> str:
    return normalize_whitespace(text).lower()


def score_option(uraian: str, option_text: str) -> float:
    """Skor kemiripan 0..1 antara uraian tugas sumber dan teks opsi SKP."""

    left, right = _norm(uraian), _norm(option_text)
    if not left or not right:
        return 0.0
    if left == right:
        return 1.0
    return SequenceMatcher(None, left, right).ratio()


def load_peta_uraian(path: str | Path | None = None) -> dict[str, str]:
    """Baca blok ``pemetaan_uraian_tugas`` dari manifest keputusan pemilik data.

    Bentuk hasil: ``{teks_uraian_ternormalisasi: value_option_dropdown}``.

    Fail-closed & aman: berkas hilang/bukan JSON/kunci kosong menghasilkan ``{}``
    sehingga pipeline kembali ke perilaku lama (pemetaan mirip teks + tolak bila ambigu).
    """

    target = Path(path) if path is not None else DEFAULT_PETA_PATH
    try:
        stamp = target.stat().st_mtime
    except OSError:
        return {}

    cached = _PETA_CACHE.get(str(target))
    if cached is not None and cached[0] == stamp:
        return cached[1]

    try:
        payload = json.loads(target.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    if not isinstance(payload, dict):
        return {}

    block = payload.get("pemetaan_uraian_tugas")
    entries = block.get("peta") if isinstance(block, dict) else None
    if not isinstance(entries, list):
        return {}

    peta: dict[str, str] = {}
    for item in entries:
        if not isinstance(item, dict):
            continue
        teks = _norm(item.get("teks_uraian") or "")
        value = str(item.get("value") or "").strip()
        if teks and value:
            peta[teks] = value

    _PETA_CACHE[str(target)] = (stamp, peta)
    return peta


def choose_option(
    uraian: str,
    options: Sequence[Option],
    min_score: float = DEFAULT_MIN_SCORE,
    peta: dict[str, str] | None = None,
) -> Match:
    """Pilih satu opsi uraian tugas; lempar :class:`UnmappedTaskError` bila ragu.

    ``peta`` adalah keputusan eksplisit pemilik data (``teks -> value``) untuk kasus
    dropdown yang memuat opsi kembar. Bila ``None``, peta dibaca dari manifest
    :data:`DEFAULT_PETA_PATH`. Bila teks cocok tetapi ``value``-nya tidak ada di
    dropdown, pemilihan **tetap** gagal (tidak menebak opsi lain).
    """

    overlay = load_peta_uraian() if peta is None else peta
    key = _norm(uraian)
    if overlay and key in overlay:
        wanted = overlay[key]
        for option in options:
            if option.value == wanted:
                return Match(value=option.value, text=option.text, score=1.0)
        raise UnmappedTaskError(
            uraian,
            0.0,
            tuple((option.text, 0.0) for option in options[:3]),
            catatan=f"peta uraian menunjuk value={wanted} yang tidak ada di dropdown",
        )

    scored = sorted(
        ((score_option(uraian, option.text), option) for option in options),
        key=lambda item: item[0],
        reverse=True,
    )
    if not scored:
        raise UnmappedTaskError(uraian, 0.0)

    best_score, best = scored[0]
    runner_up = scored[1][0] if len(scored) > 1 else 0.0
    top_candidates = tuple((option.text, score) for score, option in scored[:3])

    if best_score < min_score:
        raise UnmappedTaskError(uraian, best_score, top_candidates)
    if (best_score - runner_up) < MIN_MARGIN:
        raise UnmappedTaskError(uraian, best_score, top_candidates)

    return Match(value=best.value, text=best.text, score=best_score)
