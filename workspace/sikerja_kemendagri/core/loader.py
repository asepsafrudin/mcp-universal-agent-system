"""Loader dataset laporan SIKERJA dengan Strict Ingestion Policy.

Aturan yang ditegakkan (tanpa pengecualian, tanpa narasi dummy):

- Baris tanpa *Uraian Tugas* -> ``SKIP_EMPTY_URAIAN``.
- Baris tanpa *Keterangan Pekerjaan* (kolom D/E kosong) -> ``SKIP_EMPTY_KETERANGAN``.
- Baris tanpa jam mulai/selesai -> ``SKIP_EMPTY_TIME``.
- Tanggal/jam tidak terurai -> ``SKIP_INVALID_DATETIME``.
- Jam selesai mendahului jam mulai -> ``SKIP_END_BEFORE_START``.
- Jam selesai di masa depan (WIB) -> ``SKIP_FUTURE``.
- Baris duplikat (hash sama) -> ``SKIP_DUPLICATE``.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from pathlib import Path

from core.guard import (
    InvalidDateTimeError,
    format_iso_date,
    format_ui_date,
    format_ui_time,
    is_future,
    normalize_time,
    normalize_whitespace,
    parse_sheet_datetime,
)

SKIP_EMPTY_URAIAN = "SKIP_EMPTY_URAIAN"
SKIP_EMPTY_KETERANGAN = "SKIP_EMPTY_KETERANGAN"
SKIP_EMPTY_TIME = "SKIP_EMPTY_TIME"
SKIP_INVALID_DATETIME = "SKIP_INVALID_DATETIME"
SKIP_END_BEFORE_START = "SKIP_END_BEFORE_START"
SKIP_FUTURE = "SKIP_FUTURE"
SKIP_DUPLICATE = "SKIP_DUPLICATE"


class SourceFormatError(ValueError):
    """Berkas sumber tidak dapat dibaca atau bukan format JSON ``values``."""


@dataclass(frozen=True)
class Record:
    """Satu baris sumber yang lolos seluruh guard."""

    hash_id: str
    row: int
    uraian_tugas: str
    tanggal: str
    tanggal_iso: str
    jam_mulai: str
    jam_selesai: str
    keterangan: str
    slot: str = ""


@dataclass(frozen=True)
class SkippedRow:
    row: int
    reason: str
    detail: str


@dataclass
class LoadResult:
    records: list[Record] = field(default_factory=list)
    skipped: list[SkippedRow] = field(default_factory=list)
    total_rows: int = 0
    source_path: str = ""

    def skipped_count(self, reason: str) -> int:
        return sum(1 for item in self.skipped if item.reason == reason)

    def reasons(self) -> dict[str, int]:
        counts: dict[str, int] = {}
        for item in self.skipped:
            counts[item.reason] = counts.get(item.reason, 0) + 1
        return counts


def compute_hash(tanggal: str, jam_mulai: str, jam_selesai: str, uraian: str) -> str:
    """Hash identitas baris (termasuk jam selesai) untuk idempotensi."""

    raw = "|".join(
        [
            normalize_whitespace(tanggal),
            normalize_time(jam_mulai),
            normalize_time(jam_selesai),
            normalize_whitespace(uraian).lower(),
        ]
    )
    return hashlib.md5(raw.encode("utf-8")).hexdigest()[:12]


def compute_slot_key(tanggal: str, jam_mulai: str, uraian: str) -> str:
    """Slot ringkas ``tanggal|jam mulai|uraian`` — dapat dihitung dari dua sisi.

    Dipakai untuk deteksi duplikat di portal dan verifikasi state, karena
    kolom jam selesai tidak selalu tersedia pada tabel portal.
    """

    raw = "|".join(
        [
            normalize_whitespace(tanggal),
            normalize_time(jam_mulai),
            normalize_whitespace(uraian).lower(),
        ]
    )
    return hashlib.md5(raw.encode("utf-8")).hexdigest()[:12]


def _cell(row: list, index: int) -> str:
    if index >= len(row):
        return ""
    return normalize_whitespace(row[index])


def _read_values(path: Path) -> list:
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except OSError as exc:
        raise SourceFormatError(f"berkas sumber tidak dapat dibaca: {path}: {exc}") from exc
    except json.JSONDecodeError as exc:
        raise SourceFormatError(f"berkas sumber bukan JSON valid: {path}: {exc}") from exc
    if not isinstance(payload, dict):
        raise SourceFormatError(f"berkas sumber harus objek JSON: {path}")
    values = payload.get("values")
    if values is None:
        raise SourceFormatError(f"kunci 'values' tidak ditemukan: {path}")
    if not isinstance(values, list):
        raise SourceFormatError(f"kunci 'values' harus berupa list: {path}")
    return values

def load_records(path: str | Path, now=None, header_rows: int = 1) -> LoadResult:
    """Muat baris laporan dari JSON spreadsheet menjadi :class:`Record`.

    ``now`` dapat diisi untuk pengujian Future-Date Guard; default memakai
    waktu WIB saat pemanggilan.
    """

    source = Path(path)
    values = _read_values(source)
    result = LoadResult(
        total_rows=max(len(values) - header_rows, 0),
        source_path=str(source),
    )
    if not values:
        return result

    seen: dict[str, int] = {}
    for sheet_row, row in enumerate(values[header_rows:], start=header_rows + 1):
        if not isinstance(row, list):
            result.skipped.append(SkippedRow(sheet_row, SKIP_EMPTY_URAIAN, "baris bukan list"))
            continue
        if not any(normalize_whitespace(cell) for cell in row):
            result.skipped.append(SkippedRow(sheet_row, SKIP_EMPTY_URAIAN, "baris kosong"))
            continue

        uraian = _cell(row, 0)
        mulai_raw = _cell(row, 1)
        selesai_raw = _cell(row, 2)
        keterangan = _cell(row, 4) or _cell(row, 3)

        if not uraian:
            result.skipped.append(SkippedRow(sheet_row, SKIP_EMPTY_URAIAN, "kolom A kosong"))
            continue
        if not keterangan:
            result.skipped.append(
                SkippedRow(sheet_row, SKIP_EMPTY_KETERANGAN, "kolom D dan E kosong")
            )
            continue
        if not mulai_raw or not selesai_raw:
            result.skipped.append(SkippedRow(sheet_row, SKIP_EMPTY_TIME, "kolom B atau C kosong"))
            continue

        try:
            mulai = parse_sheet_datetime(mulai_raw)
            selesai = parse_sheet_datetime(selesai_raw)
        except InvalidDateTimeError as exc:
            result.skipped.append(SkippedRow(sheet_row, SKIP_INVALID_DATETIME, str(exc)))
            continue

        if selesai < mulai:
            result.skipped.append(
                SkippedRow(sheet_row, SKIP_END_BEFORE_START, f"{mulai_raw} > {selesai_raw}")
            )
            continue
        if is_future(selesai, now=now):
            result.skipped.append(
                SkippedRow(
                    sheet_row,
                    SKIP_FUTURE,
                    f"{format_ui_date(selesai)} {format_ui_time(selesai)}",
                )
            )
            continue

        tanggal = format_ui_date(mulai)
        jam_mulai = format_ui_time(mulai)
        jam_selesai = format_ui_time(selesai)
        hash_id = compute_hash(tanggal, jam_mulai, jam_selesai, uraian)
        duplicate_of = seen.get(hash_id)
        if duplicate_of is not None:
            result.skipped.append(
                SkippedRow(sheet_row, SKIP_DUPLICATE, f"sama dengan baris {duplicate_of}")
            )
            continue
        seen[hash_id] = sheet_row

        result.records.append(
            Record(
                hash_id=hash_id,
                row=sheet_row,
                uraian_tugas=uraian,
                tanggal=tanggal,
                tanggal_iso=format_iso_date(mulai),
                jam_mulai=jam_mulai,
                jam_selesai=jam_selesai,
                keterangan=keterangan,
                slot=compute_slot_key(tanggal, jam_mulai, uraian),
            )
        )
    return result
