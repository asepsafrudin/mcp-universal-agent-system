"""Loader kredensial SIKERJA Kemendagri (fail-closed).

Menggantikan fallback kredensial hardcoded yang sebelumnya ada di
``sikerja_injector.py`` dan ``validator.py`` (temuan P0-1 pada
``storage/reports/sikerja-backend-logic-observation-2026-11-29.md``).

Aturan yang ditegakkan:

1. Tidak ada nilai default / hardcode kredensial (``.clinerules`` bagian 2.6).
2. Urutan resolusi: environment proses -> ``config/env/.env.integrations``
   (kanonik) -> ``workspace/sikerja_kemendagri/.env`` (override lokal, gitignored).
3. Kunci hilang / kosong / placeholder -> :class:`SikerjaCredentialError`
   (gagal keras, tidak pernah memakai nilai cadangan).
4. Nilai rahasia tidak pernah dicetak; ``repr()`` objek disamarkan.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Sequence

from dotenv import dotenv_values

REPO_ROOT = Path(__file__).resolve().parents[2]
CANONICAL_ENV = REPO_ROOT / "config" / "env" / ".env.integrations"
LOCAL_ENV = REPO_ROOT / "workspace" / "sikerja_kemendagri" / ".env"

DEFAULT_ENV_FILES: tuple[Path, ...] = (CANONICAL_ENV, LOCAL_ENV)

# Nilai yang jelas bukan kredensial nyata.
PLACEHOLDER_VALUES = frozenset(
    {
        "",
        "changeme",
        "change_me",
        "xxx",
        "xxxx",
        "todo",
        "tbd",
        "password",
        "rahasia",
        "secret",
        "<password>",
        "<user>",
        "null",
        "none",
    }
)

MIN_PASSWORD_LENGTH = 4


class SikerjaCredentialError(RuntimeError):
    """Kredensial SIKERJA tidak tersedia atau tidak valid (fail-closed)."""


@dataclass(frozen=True)
class SikerjaCredentials:
    """Pasangan kredensial SIKERJA yang sudah tervalidasi."""

    account: str
    username: str
    password: str

    def __repr__(self) -> str:  # pragma: allowlist secret - hanya label, bukan nilai
        return f"SikerjaCredentials(account={self.account!r}, username='***', password='***')"

    __str__ = __repr__


def _read_env_file(path: Path) -> dict[str, str]:
    if not path.is_file():
        return {}
    try:
        values = dotenv_values(path)
    except OSError as exc:  # pragma: no cover - sangat jarang
        raise SikerjaCredentialError(f"Gagal membaca berkas env {path}: {exc}") from exc
    return {key: value for key, value in values.items() if isinstance(value, str)}


def _lookup(key: str, env_files: Sequence[Path]) -> str | None:
    from_process = os.environ.get(key, "")
    if from_process.strip():
        return from_process.strip()
    for path in env_files:
        value = _read_env_file(path).get(key, "")
        if value.strip():
            return value.strip()
    return None


def load_sikerja_credentials(
    account: str = "ASEP",
    env_files: Iterable[Path] | None = None,
) -> SikerjaCredentials:
    """Ambil kredensial ``SIKERJA_USER_<AKUN>``/``SIKERJA_PASSWORD_<AKUN>``.

    Raises:
        SikerjaCredentialError: bila kunci tidak ditemukan, kosong, berupa
            placeholder, atau password terlalu pendek.
    """

    account_key = account.strip().upper()
    if not account_key:
        raise SikerjaCredentialError("Nama akun SIKERJA tidak boleh kosong.")

    paths = tuple(Path(item) for item in (env_files if env_files is not None else DEFAULT_ENV_FILES))
    user_key = f"SIKERJA_USER_{account_key}"
    password_key = f"SIKERJA_PASSWORD_{account_key}"

    username = _lookup(user_key, paths)
    password = _lookup(password_key, paths)

    missing = [key for key, value in ((user_key, username), (password_key, password)) if not value]
    if missing:
        raise SikerjaCredentialError(
            "Kredensial SIKERJA tidak ditemukan: "
            + ", ".join(missing)
            + ". Isi pada "
            + " atau ".join(str(path) for path in paths)
            + " (lihat docs/04-operations/07-environment-configuration.md). "
            "Tidak ada nilai default yang dipakai."
        )

    assert username is not None and password is not None  # dipersempit oleh blok di atas

    if username.lower() in PLACEHOLDER_VALUES or password.lower() in PLACEHOLDER_VALUES:
        raise SikerjaCredentialError(
            f"Kredensial SIKERJA untuk akun {account_key} masih berisi placeholder. "
            "Isi nilai kredensial nyata pada berkas env."
        )

    if len(password) < MIN_PASSWORD_LENGTH:
        raise SikerjaCredentialError(
            f"Kredensial SIKERJA untuk akun {account_key} ditolak: panjang password "
            f"kurang dari {MIN_PASSWORD_LENGTH} karakter."
        )

    return SikerjaCredentials(account=account_key, username=username, password=password)
