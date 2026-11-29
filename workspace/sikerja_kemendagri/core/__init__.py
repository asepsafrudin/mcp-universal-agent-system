"""Logika inti modul laporan SIKERJA (satu sumber kebenaran).

Seluruh aturan bisnis (Strict Ingestion, Future-Date Guard, pemetaan SKP
fail-closed, idempotensi, pencocokan) berada di paket ini. Runner di luar
paket hanya berperan sebagai lapisan tipis pemanggil CLI.

Modul ``core.portal`` adalah satu-satunya bagian yang menyentuh Playwright;
modul lain murni sehingga dapat diuji unit tanpa browser.
"""

from core.guard import WIB, InvalidDateTimeError, now_wib
from core.loader import LoadResult, Record, SkippedRow, load_records
from core.matcher import DiffResult, RemoteRecord, diff, similarity
from core.skp import Match, Option, UnmappedTaskError, choose_option
from core.state import StateCorruptError, SyncState

__all__ = [
    "WIB",
    "DiffResult",
    "InvalidDateTimeError",
    "LoadResult",
    "Match",
    "Option",
    "Record",
    "RemoteRecord",
    "SkippedRow",
    "StateCorruptError",
    "SyncState",
    "UnmappedTaskError",
    "choose_option",
    "diff",
    "load_records",
    "now_wib",
    "similarity",
]
