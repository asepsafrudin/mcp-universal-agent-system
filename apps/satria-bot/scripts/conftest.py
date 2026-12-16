"""Gerbang koleksi pytest untuk skrip Satria Bot (TASK-349 Fase G).

Dua hambatan dipisah agar alasannya jujur dan dapat diaudit:

1. ``collect_ignore`` — berkas tes yang **mustahil** dikoleksi karena kode yang
   diuji memang tidak ada di checkout repo. ``workspace/ula-sop-discovery``
   tidak di-commit (``git ls-files`` kosong), sehingga ``from ula_discovery...``
   di tingkat modul pasti gagal dan pytest berhenti di fase collection —
   satu kegagalan impor membatalkan SELURUH berkas tes di direktori ini.
2. ``pytest_collection_modifyitems`` — tes yang impornya sah tetapi butuh
   **sumber daya host** (layanan hidup ``:8105``, DB MemForge). Bila sumber
   daya terbukti absen, tes dilewati dengan alasan tertulis; di mesin yang
   menyediakan sumber daya itu tes tetap berjalan penuh.

Probe sengaja berbasis **path/berkas**, bukan ``importlib.util.find_spec``:
``serve`` dan ``ula_discovery`` baru ditambahkan ke ``sys.path`` *di dalam*
berkas tes, sehingga ``find_spec`` di conftest tidak dapat melihatnya dan
hasilnya tidak deterministik.
"""

from __future__ import annotations

import socket
from pathlib import Path

import pytest

SCRIPTS_DIR = Path(__file__).resolve().parent
SATRIA_BOT_DIR = SCRIPTS_DIR.parent
MCP_ROOT = SATRIA_BOT_DIR.parents[1]

# --- 1. Modul tingkat-atas yang tidak tersedia di checkout ------------------

ULA_DISCOVERY_SRC = MCP_ROOT / "workspace" / "ula-sop-discovery" / "src" / "ula_discovery"

collect_ignore: list[str] = []
if not ULA_DISCOVERY_SRC.is_dir():
    collect_ignore.append("test_ula_discovery_hook.py")

# --- 2. Tes yang butuh sumber daya host ------------------------------------

STAGING_HOST = "127.0.0.1"
STAGING_PORT = 8105
_MEMORY_DB_FALLBACK = MCP_ROOT / "storage" / "admin_data" / "memory_v2.db"


def _staging_service_up(timeout: float = 0.4) -> bool:
    """True bila layanan staging Satria (``:8105``) menerima koneksi TCP."""
    try:
        with socket.create_connection((STAGING_HOST, STAGING_PORT), timeout=timeout):
            return True
    except OSError:
        return False


def _memory_db_path() -> Path:
    """Path DB MemForge yang dipakai ``servers.memory.tools.database``."""
    try:
        from servers.memory.tools.database import DB_PATH
    except Exception:  # pragma: no cover - modul memori tidak tersedia
        return _MEMORY_DB_FALLBACK
    return Path(DB_PATH).expanduser()


def _ltm_ready() -> bool:
    """True bila artefak DB LTM ada dan tidak kosong (jalur data, bukan kode)."""
    try:
        db_path = _memory_db_path()
        return db_path.is_file() and db_path.stat().st_size > 0
    except OSError:  # pragma: no cover - FS tidak terbaca
        return False


_RULES = (
    (
        "test_staging_endpoints.py",
        _staging_service_up,
        "layanan staging 127.0.0.1:8105 tidak aktif (tes live HTTP)",
    ),
    (
        "test_memory_manager.py",
        _ltm_ready,
        "DB MemForge (storage/admin_data/memory_v2.db) tidak tersedia",
    ),
)


def pytest_collection_modifyitems(config: pytest.Config, items: list[pytest.Item]) -> None:
    """Lewati tes yang sumber daya host-nya terbukti absen, dengan alasan eksplisit."""
    cache: dict[str, bool] = {}
    for item in items:
        filename = Path(str(item.path)).name
        for target, probe, reason in _RULES:
            if filename != target:
                continue
            if target not in cache:
                cache[target] = probe()
            if not cache[target]:
                item.add_marker(pytest.mark.skip(reason=reason))
            break
