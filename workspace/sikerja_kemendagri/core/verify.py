"""Verifikasi state idempotensi terhadap kondisi portal (audit drift).

Modul murni: menerima isi state dan rekaman portal hasil sapuan, lalu
melaporkan empat kategori:

- **matched** — state SUCCESS dan rekaman masih ada di portal.
- **orphan_state** — state SUCCESS tetapi tidak ditemukan di portal
  (kemungkinan dihapus manual, atau uraian/jam berubah).
- **untracked_remote** — rekaman portal yang tidak tercatat di state
  (normal untuk data sebelum state dipakai, atau diisi manual di portal).
- **duplicates** — rekaman portal redundan (slot + keterangan sama).
"""

from __future__ import annotations

from dataclasses import dataclass, field

from core.matcher import (
    DEFAULT_THRESHOLD,
    RemoteRecord,
    find_duplicate_slots,
    match_score,
    remote_slot,
)
from core.loader import Record
from core.state import is_legacy_hash, is_managed_hash


@dataclass
class StateVerification:
    state_total: int = 0
    state_success: int = 0
    state_legacy: int = 0
    state_with_slot: int = 0
    remote_total: int = 0
    matched: list[tuple[str, RemoteRecord]] = field(default_factory=list)
    orphan_state: list[str] = field(default_factory=list)
    untracked_remote: list[RemoteRecord] = field(default_factory=list)
    duplicates: list[tuple[str, list[RemoteRecord]]] = field(default_factory=list)
    per_tab: dict[str, int] = field(default_factory=dict)

    def ringkas(self) -> dict:
        return {
            "state_total": self.state_total,
            "state_success": self.state_success,
            "state_legacy": self.state_legacy,
            "state_with_slot": self.state_with_slot,
            "remote_total": self.remote_total,
            "matched": len(self.matched),
            "orphan_state": len(self.orphan_state),
            "untracked_remote": len(self.untracked_remote),
            "duplicates": len(self.duplicates),
            "per_tab": dict(self.per_tab),
        }


def _slot_of(entry: dict) -> str:
    slot = entry.get("slot")
    return slot if isinstance(slot, str) else ""


def _count_tabs(remote: list[RemoteRecord]) -> dict[str, int]:
    counts: dict[str, int] = {}
    for item in remote:
        label = item.sumber or "(tanpa-label)"
        counts[label] = counts.get(label, 0) + 1
    return counts


def verify_state(entries: dict, remote: list[RemoteRecord]) -> StateVerification:
    """Bandingkan state dengan rekaman portal (tanpa menyentuh berkas)."""

    result = StateVerification()
    managed = {
        key: value
        for key, value in entries.items()
        if is_managed_hash(key) and isinstance(value, dict)
    }
    result.state_total = len(managed)
    result.state_legacy = sum(1 for key in managed if is_legacy_hash(key))

    success = {key: value for key, value in managed.items() if value.get("status") == "SUCCESS"}
    result.state_success = len(success)

    slot_to_hash: dict[str, str] = {}
    for key, entry in success.items():
        slot = _slot_of(entry)
        if slot:
            slot_to_hash[slot] = key
    result.state_with_slot = len(slot_to_hash)

    remote_by_slot: dict[str, list[RemoteRecord]] = {}
    for item in remote:
        remote_by_slot.setdefault(remote_slot(item), []).append(item)
    result.remote_total = len(remote)
    result.per_tab = _count_tabs(remote)

    for slot, key in slot_to_hash.items():
        found = remote_by_slot.get(slot)
        if found:
            result.matched.append((key, found[0]))
        else:
            result.orphan_state.append(key)

    for slot, items in remote_by_slot.items():
        if slot not in slot_to_hash:
            result.untracked_remote.extend(items)

    result.duplicates = find_duplicate_slots(remote)
    return result

@dataclass
class InjectionVerification:
    """Hasil pembuktian upaya injeksi terhadap sapuan portal."""

    verified: list[tuple[Record, str, RemoteRecord]] = field(default_factory=list)
    unverified: list[Record] = field(default_factory=list)
    remote_total: int = 0
    per_tab: dict[str, int] = field(default_factory=dict)

    def ringkas(self) -> dict:
        methods: dict[str, int] = {}
        for _record, method, _remote in self.verified:
            methods[method] = methods.get(method, 0) + 1
        return {
            "remote_total": self.remote_total,
            "verified": len(self.verified),
            "unverified": len(self.unverified),
            "metode": methods,
            "per_tab": dict(self.per_tab),
        }


def verify_injection(
    records: list[Record],
    remote: list[RemoteRecord],
    threshold: float = DEFAULT_THRESHOLD,
) -> InjectionVerification:
    """Buktikan record yang baru diinjeksi benar-benar ada pada sapuan portal.

    Dua tahap: (1) cocok **slot** persis — bukti terkuat; (2) kemiripan teks
    sebagai toleransi bila portal memotong/mengubah teks. Record yang lolos
    tahap pertama tidak dipertimbangkan lagi di tahap kedua.
    """

    result = InjectionVerification(remote_total=len(remote), per_tab=_count_tabs(remote))
    pool = list(remote)
    pending: list[Record] = []

    for record in records:
        found_index = next(
            (index for index, item in enumerate(pool) if record.slot and remote_slot(item) == record.slot),
            -1,
        )
        if found_index >= 0:
            result.verified.append((record, "slot", pool.pop(found_index)))
        else:
            pending.append(record)

    for record in pending:
        if not pool:
            result.unverified.append(record)
            continue
        best_index = max(range(len(pool)), key=lambda index: match_score(record, pool[index]))
        best_score = match_score(record, pool[best_index])
        if best_score >= threshold:
            result.verified.append((record, "similarity", pool.pop(best_index)))
        else:
            result.unverified.append(record)

    return result
