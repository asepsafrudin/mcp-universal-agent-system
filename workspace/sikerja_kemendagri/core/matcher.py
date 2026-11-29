"""Pencocokan record sumber dengan rekaman portal SIKERJA.

Menggantikan heuristik lama "30 karakter pertama" (temuan P1-5): dua kegiatan
berbeda dengan awalan sama tidak lagi dianggap identik, dan setiap rekaman
portal hanya boleh dipakai sekali (konsumsi 1:1).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from difflib import SequenceMatcher

from core.guard import normalize_time, normalize_whitespace
from core.loader import Record, compute_slot_key

DEFAULT_THRESHOLD = 0.72
CONTAINMENT_SCORE = 0.95
MIN_CONTAINMENT_LENGTH = 24


@dataclass(frozen=True)
class RemoteRecord:
    """Satu baris pada tabel "Tahap Belum diperiksa"."""

    tanggal: str
    jam_mulai: str
    uraian_tugas: str
    keterangan: str
    sumber: str = ""


@dataclass
class DiffResult:
    missing: list[Record] = field(default_factory=list)
    matched: list[tuple[Record, RemoteRecord, float]] = field(default_factory=list)
    threshold: float = DEFAULT_THRESHOLD

    @property
    def matched_count(self) -> int:
        return len(self.matched)


def normalize_for_match(text: object) -> str:
    """Normalisasi untuk perbandingan: rapatkan spasi + huruf kecil."""

    return normalize_whitespace(text).lower()


def similarity(left: object, right: object) -> float:
    """Rasio kemiripan 0..1 berbasis urutan karakter (stdlib)."""

    first, second = normalize_for_match(left), normalize_for_match(right)
    if not first or not second:
        return 0.0
    if first == second:
        return 1.0
    return SequenceMatcher(None, first, second).ratio()


def _is_contained(left: object, right: object) -> bool:
    first, second = normalize_for_match(left), normalize_for_match(right)
    shorter, longer = (first, second) if len(first) <= len(second) else (second, first)
    if len(shorter) < MIN_CONTAINMENT_LENGTH:
        return False
    return shorter in longer


def match_score(record: Record, remote: RemoteRecord) -> float:
    """Skor 0 bila tanggal/jam berbeda; selain itu kemiripan keterangan."""

    if normalize_whitespace(record.tanggal) != normalize_whitespace(remote.tanggal):
        return 0.0
    record_time = normalize_time(record.jam_mulai)
    remote_time = normalize_time(remote.jam_mulai)
    if record_time and remote_time and record_time != remote_time:
        return 0.0
    score = similarity(record.keterangan, remote.keterangan)
    if _is_contained(record.keterangan, remote.keterangan):
        return max(score, CONTAINMENT_SCORE)
    return score


def remote_slot(remote: RemoteRecord) -> str:
    """Slot key dari rekaman portal (tanggal + jam mulai + uraian tugas)."""

    return compute_slot_key(remote.tanggal, remote.jam_mulai, remote.uraian_tugas)


def find_duplicate_slots(remote: list[RemoteRecord]) -> list[tuple[str, list[RemoteRecord]]]:
    """Kelompokkan rekaman portal yang benar-benar redundan.

    Pengelompokan memakai slot **dan** keterangan: dua kegiatan sah pada slot
    sama (mis. durasi berbeda) tidak dianggap duplikat, sedangkan hasil injeksi
    ganda dengan teks identik akan terdeteksi.
    """

    grouped: dict[tuple[str, str], list[RemoteRecord]] = {}
    for item in remote:
        key = (remote_slot(item), normalize_for_match(item.keterangan))
        grouped.setdefault(key, []).append(item)
    return [(slot, items) for (slot, _keterangan), items in grouped.items() if len(items) > 1]


def diff(
    records: list[Record],
    remote: list[RemoteRecord],
    threshold: float = DEFAULT_THRESHOLD,
) -> DiffResult:
    """Bagi record menjadi yang sudah ada (matched) dan belum ada (missing)."""

    pool = list(remote)
    result = DiffResult(missing=[], matched=[], threshold=threshold)

    for record in records:
        best_index = -1
        best_score = 0.0
        for index, candidate in enumerate(pool):
            score = match_score(record, candidate)
            if score > best_score:
                best_score = score
                best_index = index
        if best_index >= 0 and best_score >= threshold:
            result.matched.append((record, pool.pop(best_index), best_score))
        else:
            result.missing.append(record)
    return result
