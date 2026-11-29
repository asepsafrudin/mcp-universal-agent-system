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
            if isinstance(value, dict) and value.get("status") == "SUCCESS"
        }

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
