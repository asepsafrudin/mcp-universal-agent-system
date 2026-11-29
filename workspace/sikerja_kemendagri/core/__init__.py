"""Logika inti modul laporan SIKERJA (satu sumber kebenaran).

Seluruh aturan bisnis (Strict Ingestion, Future-Date Guard, pemetaan SKP
fail-closed, idempotensi, pencocokan) berada di paket ini. Runner di luar
paket hanya berperan sebagai lapisan tipis pemanggil CLI.

Modul ``core.portal`` adalah satu-satunya bagian yang menyentuh Playwright;
modul lain murni sehingga dapat diuji unit tanpa browser.
"""

from core.guard import WIB, InvalidDateTimeError, now_wib
from core.loader import LoadResult, Record, SkippedRow, compute_hash, compute_slot_key, load_records
from core.matcher import (
    DiffResult,
    RemoteRecord,
    diff,
    find_duplicate_slots,
    similarity,
)
from core.skp import Match, Option, UnmappedTaskError, choose_option, load_peta_uraian
from core.state import StateCorruptError, SyncState, is_legacy_hash
from core.verify import StateVerification, verify_state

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
    "StateVerification",
    "SyncState",
    "UnmappedTaskError",
    "choose_option",
    "compute_hash",
    "compute_slot_key",
    "diff",
    "find_duplicate_slots",
    "is_legacy_hash",
    "load_peta_uraian",
    "load_records",
    "now_wib",
    "similarity",
    "verify_state",
]
