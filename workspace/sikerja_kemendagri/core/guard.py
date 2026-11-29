"""Guard waktu (WIB) dan normalisasi teks untuk modul laporan SIKERJA."""

from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone

WIB = timezone(timedelta(hours=7))

_DATETIME_FORMATS = (
    "%Y-%m-%d %H:%M:%S",
    "%Y-%m-%d %H:%M",
    "%Y-%m-%dT%H:%M:%S",
    "%Y-%m-%dT%H:%M",
    "%d-%m-%Y %H:%M:%S",
    "%d-%m-%Y %H:%M",
    "%d/%m/%Y %H:%M:%S",
    "%d/%m/%Y %H:%M",
)

_WHITESPACE_RE = re.compile(r"\s+")


class InvalidDateTimeError(ValueError):
    """Nilai tanggal/jam dari spreadsheet tidak dapat diurai."""


def now_wib() -> datetime:
    """Waktu sekarang pada zona WIB (UTC+7)."""

    return datetime.now(WIB)


def normalize_whitespace(value: object) -> str:
    """Rapatkan spasi ganda dan potong spasi tepi (aman untuk None)."""

    return _WHITESPACE_RE.sub(" ", str(value or "")).strip()


def parse_sheet_datetime(value: object) -> datetime:
    """Urai tanggal/jam spreadsheet; zona waktu dianggap WIB.

    Raises:
        InvalidDateTimeError: bila kosong atau formatnya tidak dikenali.
    """

    text = normalize_whitespace(value)
    if not text:
        raise InvalidDateTimeError("nilai tanggal/jam kosong")
    for pattern in _DATETIME_FORMATS:
        try:
            return datetime.strptime(text, pattern).replace(tzinfo=WIB)
        except ValueError:
            continue
    raise InvalidDateTimeError(f"format tanggal/jam tidak dikenali: {text!r}")


def format_ui_date(moment: datetime) -> str:
    return moment.strftime("%d-%m-%Y")


def format_ui_time(moment: datetime) -> str:
    return moment.strftime("%H:%M")


def format_iso_date(moment: datetime) -> str:
    return moment.strftime("%Y-%m-%d")


def normalize_time(value: object) -> str:
    """Normalisasi jam menjadi ``HH:MM`` (teks asli bila tidak dapat diurai)."""

    text = normalize_whitespace(value)
    if not text:
        return ""
    parts = text.split(":")
    if len(parts) < 2:
        return text
    try:
        return f"{int(parts[0]):02d}:{int(parts[1]):02d}"
    except ValueError:
        return text


def is_future(moment: datetime, now: datetime | None = None) -> bool:
    """True bila ``moment`` melewati waktu acuan (default: sekarang WIB)."""

    reference = now or now_wib()
    if reference.tzinfo is None:
        reference = reference.replace(tzinfo=WIB)
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=WIB)
    return moment > reference
