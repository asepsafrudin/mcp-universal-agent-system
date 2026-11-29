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

from core.matcher import RemoteRecord, find_duplicate_slots, remote_slot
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
