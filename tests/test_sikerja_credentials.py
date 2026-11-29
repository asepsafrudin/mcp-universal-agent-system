"""Tes loader kredensial SIKERJA fail-closed (Fase 1, temuan P0-1).

Memastikan modul tidak pernah memakai nilai default/hardcode dan menolak
kredensial yang hilang, placeholder, atau terlalu pendek.
"""

import re
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
WORKSPACE = REPO_ROOT / "workspace" / "sikerja_kemendagri"
sys.path.insert(0, str(WORKSPACE))

from sikerja_credentials import (  # noqa: E402
    SikerjaCredentialError,
    load_sikerja_credentials,
)

PROBE_USER = "probe-user"
PROBE_PASSWORD = "probe-password"  # pragma: allowlist secret


def _write_env(tmp_path: Path, user: str, password: str) -> Path:
    env_file = tmp_path / ".env.test"
    env_file.write_text(
        f"SIKERJA_USER_ASEP={user}\nSIKERJA_PASSWORD_ASEP={password}\n",
        encoding="utf-8",
    )
    return env_file


@pytest.fixture(autouse=True)
def _clear_process_env(monkeypatch):
    monkeypatch.delenv("SIKERJA_USER_ASEP", raising=False)
    monkeypatch.delenv("SIKERJA_PASSWORD_ASEP", raising=False)


def test_loads_credentials_from_env_file(tmp_path):
    env_file = _write_env(tmp_path, PROBE_USER, PROBE_PASSWORD)
    creds = load_sikerja_credentials("asep", env_files=[env_file])
    assert creds.username == PROBE_USER
    assert creds.password == PROBE_PASSWORD
    assert creds.account == "ASEP"


def test_repr_never_leaks_secret(tmp_path):
    env_file = _write_env(tmp_path, PROBE_USER, PROBE_PASSWORD)
    text = repr(load_sikerja_credentials(env_files=[env_file]))
    assert PROBE_PASSWORD not in text
    assert PROBE_USER not in text


def test_missing_keys_raise(tmp_path):
    env_file = tmp_path / ".env.kosong"
    env_file.write_text("OTHER=value\n", encoding="utf-8")
    with pytest.raises(SikerjaCredentialError) as excinfo:
        load_sikerja_credentials("ASEP", env_files=[env_file])
    assert "SIKERJA_USER_ASEP" in str(excinfo.value)
    assert "SIKERJA_PASSWORD_ASEP" in str(excinfo.value)


def test_placeholder_rejected(tmp_path):
    env_file = _write_env(tmp_path, PROBE_USER, "changeme")
    with pytest.raises(SikerjaCredentialError):
        load_sikerja_credentials(env_files=[env_file])


def test_short_password_rejected(tmp_path):
    env_file = _write_env(tmp_path, PROBE_USER, "abc")
    with pytest.raises(SikerjaCredentialError):
        load_sikerja_credentials(env_files=[env_file])


def test_process_env_wins_over_file(tmp_path, monkeypatch):
    env_file = _write_env(tmp_path, PROBE_USER, PROBE_PASSWORD)
    monkeypatch.setenv("SIKERJA_USER_ASEP", "env-user")
    monkeypatch.setenv("SIKERJA_PASSWORD_ASEP", "env-password")  # pragma: allowlist secret
    creds = load_sikerja_credentials(env_files=[env_file])
    assert creds.username == "env-user"
    assert creds.password == "env-password"


def test_runners_no_longer_hardcode_sikerja_credentials():
    """Regresi P0-1: tidak boleh ada ``os.environ.get("SIKERJA_...", "<literal>")``."""

    pattern = re.compile(
        r"os\.(?:environ\.get|getenv)\(\s*['\"]SIKERJA_[A-Z_]*(?:USER|PASSWORD)[A-Z_]*['\"]\s*,"
    )
    candidates = list(WORKSPACE.glob("*.py")) + list((REPO_ROOT / "scripts").glob("*sikerja*.py"))
    assert candidates, "berkas runner SIKERJA tidak ditemukan"

    offenders = []
    for path in candidates:
        for number, line in enumerate(
            path.read_text(encoding="utf-8", errors="ignore").splitlines(), start=1
        ):
            if line.lstrip().startswith("#"):
                continue
            if pattern.search(line):
                offenders.append(f"{path.relative_to(REPO_ROOT)}:{number}")
    assert offenders == []
