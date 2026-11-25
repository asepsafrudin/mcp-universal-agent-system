"""Penjaga storage isolation: default path kode wajib berada di `storage/`.

Tes ini menegakkan aturan Fase 4 secara langsung pada kode pemilik skema, sehingga
regresi (mis. mengembalikan default ke `data/`) tertangkap sebelum audit dijalankan.
Setiap modul diimpor pada proses terpisah dengan env override dibuang, agar yang
diuji benar-benar nilai default kode, bukan nilai dari `config/env/`.
"""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
STORAGE_PREFIX = str(ROOT / "storage")
ENV_KEYS = {"SKILLS_DB_PATH", "KNOWLEDGE_DB_PATH", "MEMORY_DB_PATH"}


def _default_db_path(module: str) -> str:
    env = {name: value for name, value in os.environ.items() if name not in ENV_KEYS}
    hasil = subprocess.run(
        [sys.executable, "-c", f"from {module} import database; print(database.DB_PATH)"],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        env=env,
        timeout=120,
    )
    assert hasil.returncode == 0, hasil.stderr[-500:]
    return hasil.stdout.strip()


@pytest.mark.parametrize(
    "module",
    [
        "servers.skills.tools",
        "servers.knowledge.tools",
        "servers.memory.tools",
    ],
)
def test_default_path_berada_di_storage(module):
    path = _default_db_path(module)

    assert path.startswith(STORAGE_PREFIX + os.sep), f"{module} default masih di luar storage: {path}"
    assert "/data/" not in path.replace(STORAGE_PREFIX, ""), path


def test_skill_database_default_menunjuk_berkas_yang_ada():
    path = Path(_default_db_path("servers.skills.tools"))

    assert path.is_file(), f"default skills menunjuk berkas yang tidak ada: {path}"
