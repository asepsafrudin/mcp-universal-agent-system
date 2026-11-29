"""Pemetaan *Uraian Tugas* ke opsi dropdown SKP secara fail-closed.

Menggantikan fallback lama ``$('#urtug option').eq(1)`` (temuan P0-3) yang
diam-diam memilih tugas pertama ketika teks tidak cocok sehingga atribusi SKP
menjadi salah. Di sini ketidakcocokan **selalu** menghasilkan
:class:`UnmappedTaskError` (runner mencatatnya sebagai ``SKIP_UNMAPPED``).
"""

from __future__ import annotations

from dataclasses import dataclass
from difflib import SequenceMatcher
from typing import Sequence

from core.guard import normalize_whitespace

SKIP_UNMAPPED = "SKIP_UNMAPPED"
DEFAULT_MIN_SCORE = 0.86
MIN_MARGIN = 0.02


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
    """Tidak ada opsi SKP yang cukup meyakinkan untuk uraian tugas tertentu."""

    def __init__(self, uraian: str, best_score: float, candidates: Sequence[tuple[str, float]] = ()):
        self.uraian = uraian
        self.best_score = best_score
        self.candidates = tuple(candidates)
        preview = "; ".join(f"{text[:60]} ({score:.2f})" for text, score in self.candidates)
        super().__init__(
            f"tidak ada opsi SKP yang cocok untuk uraian {uraian[:80]!r} "
            f"(skor terbaik {best_score:.2f}, ambang {DEFAULT_MIN_SCORE:.2f}). {preview}"
        )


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


def choose_option(
    uraian: str,
    options: Sequence[Option],
    min_score: float = DEFAULT_MIN_SCORE,
) -> Match:
    """Pilih satu opsi SKP; lempar :class:`UnmappedTaskError` bila ragu."""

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
