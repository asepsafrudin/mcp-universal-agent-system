"""State idempotensi laporan SIKERJA.

Sifat yang dijamin:

- Penulisan atomik (``.tmp`` + ``os.replace``) di bawah ``flock`` eksklusif.
- Berkas state korup **tidak** direset diam-diam; ``StateCorruptError``
  dilempar agar operator memutuskan (mencegah injeksi ulang massal).
"""

from __future__ import annotations

import json
import os
import time
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

try:  # POSIX
    import fcntl
except ImportError:  # pragma: no cover - platform non-POSIX
    fcntl = None  # type: ignore[assignment]


class StateCorruptError(RuntimeError):
    """Berkas state tidak dapat dibaca sebagai JSON objek."""


CURRENT_HASH_LENGTH = 12


def is_managed_hash(hash_id: str) -> bool:
    """Kunci internal (mis. ``_legacy``) bukan entri idempotensi."""

    return not hash_id.startswith("_")


def is_legacy_hash(hash_id: str) -> bool:
    """Entri lama memakai hash 8 karakter (sebelum Fase 2)."""

    return is_managed_hash(hash_id) and len(hash_id) != CURRENT_HASH_LENGTH


class SyncState:
    """Berkas state ``hash_id -> {status, timestamp, keterangan}``."""

    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)

    # --- pembacaan -----------------------------------------------------
    def entries(self) -> dict:
        if not self.path.exists():
            return {}
        try:
            payload = json.loads(self.path.read_text(encoding="utf-8"))
        except OSError as exc:
            raise StateCorruptError(f"state tidak dapat dibaca: {self.path}: {exc}") from exc
        except json.JSONDecodeError as exc:
            raise StateCorruptError(
                f"state bukan JSON valid: {self.path}: {exc}. "
                "Perbaiki/arsipkan berkas ini secara manual sebelum menjalankan ulang; "
                "reset otomatis dilarang karena memicu injeksi ganda."
            ) from exc
        if not isinstance(payload, dict):
            raise StateCorruptError(f"state harus objek JSON: {self.path}")
        return payload

    def is_success(self, hash_id: str) -> bool:
        entry = self.entries().get(hash_id) or {}
        return entry.get("status") == "SUCCESS"

    def success_hashes(self) -> set[str]:
        return {
            key
            for key, value in self.entries().items()
            if is_managed_hash(key) and isinstance(value, dict) and value.get("status") == "SUCCESS"
        }

    def legacy_entries(self) -> dict:
        """Entri hash lama (8 karakter) yang tidak dapat diverifikasi ulang."""

        return {
            key: value for key, value in self.entries().items() if is_legacy_hash(key)
        }

    def current_entries(self) -> dict:
        return {
            key: value
            for key, value in self.entries().items()
            if is_managed_hash(key) and not is_legacy_hash(key)
        }

    def slot_index(self) -> dict[str, dict]:
        """Peta ``slot -> entri`` untuk entri SUCCESS yang menyimpan slot."""

        index: dict[str, dict] = {}
        for entry in self.current_entries().values():
            if not isinstance(entry, dict) or entry.get("status") != "SUCCESS":
                continue
            slot = entry.get("slot")
            if isinstance(slot, str) and slot:
                index[slot] = entry
        return index

    def stats(self) -> dict:
        data = self.entries()
        managed = {key: value for key, value in data.items() if is_managed_hash(key)}
        by_status: dict[str, int] = {}
        timestamps: list[str] = []
        for entry in managed.values():
            if not isinstance(entry, dict):
                continue
            status = str(entry.get("status") or "UNKNOWN")
            by_status[status] = by_status.get(status, 0) + 1
            stamp = entry.get("timestamp")
            if isinstance(stamp, str) and stamp:
                timestamps.append(stamp)
        archived = data.get("_legacy")
        return {
            "path": str(self.path),
            "total": len(managed),
            "current": sum(1 for key in managed if not is_legacy_hash(key)),
            "legacy": sum(1 for key in managed if is_legacy_hash(key)),
            "archived_legacy": len(archived) if isinstance(archived, dict) else 0,
            "status": by_status,
            "oldest": min(timestamps) if timestamps else None,
            "newest": max(timestamps) if timestamps else None,
        }

    def archive_legacy(self, apply: bool = False) -> tuple[int, dict]:
        """Pindahkan entri hash lama ke kunci ``_legacy`` (dry-run bawaan).

        Entri tidak dihapus, hanya dipisahkan agar tidak lagi dianggap bagian
        dari idempotensi. Mengembalikan ``(jumlah, isi state hasil)``.
        """

        with self._locked():
            data = self.entries()
            legacy = {key: value for key, value in data.items() if is_legacy_hash(key)}
            if not legacy:
                return 0, data
            remaining = {
                key: value
                for key, value in data.items()
                if not is_legacy_hash(key) and key != "_legacy"
            }
            archived = data.get("_legacy")
            merged = dict(archived) if isinstance(archived, dict) else {}
            merged.update(legacy)
            remaining["_legacy"] = merged
            if apply:
                self._write_atomic(remaining)
            return len(legacy), remaining

    # --- penulisan -----------------------------------------------------
    def mark_success(self, hash_id: str, keterangan: str, **extra: object) -> None:
        self._upsert(
            hash_id,
            {
                "status": "SUCCESS",
                "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
                "keterangan": keterangan,
                **extra,
            },
        )

    def mark_failure(self, hash_id: str, keterangan: str, reason: str) -> None:
        self._upsert(
            hash_id,
            {
                "status": "FAILED",
                "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
                "keterangan": keterangan,
                "reason": reason,
            },
        )

    def _upsert(self, hash_id: str, entry: dict) -> None:
        with self._locked():
            data = self.entries()
            data[hash_id] = entry
            self._write_atomic(data)

    @contextmanager
    def _locked(self) -> Iterator[None]:
        lock_path = self.path.with_name(self.path.name + ".lock")
        lock_path.parent.mkdir(parents=True, exist_ok=True)
        handle = open(lock_path, "a+", encoding="utf-8")
        try:
            if fcntl is not None:
                fcntl.flock(handle.fileno(), fcntl.LOCK_EX)
            yield
        finally:
            if fcntl is not None:
                fcntl.flock(handle.fileno(), fcntl.LOCK_UN)
            handle.close()

    def _write_atomic(self, data: dict) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp_path = self.path.with_name(self.path.name + ".tmp")
        tmp_path.write_text(
            json.dumps(data, indent=2, ensure_ascii=False, sort_keys=True),
            encoding="utf-8",
        )
        os.replace(tmp_path, self.path)
