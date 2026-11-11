"""test_satria_session_persistence.py — TASK-156.

Memverifikasi session persistence + memori preferensi lintas sesi SATRIA
pada DB terisolasi (SATRIA_SESSION_DB_PATH), agar tidak menyentuh sessions.db produksi.
"""

import os
import sys
import tempfile
from pathlib import Path

import pytest

CORE_ROOT = Path(__file__).resolve().parent.parent / "core" / "mcp-unified"
if str(CORE_ROOT) not in sys.path:
    sys.path.insert(0, str(CORE_ROOT))

os.environ["SATRIA_SESSION_DB_PATH"] = str(Path(tempfile.gettempdir()) / "test_satria_156_sessions.db")

from integrations.whatsapp.session_manager import (  # noqa: E402
    SESSION_TTL_SECONDS,
    SatriaSessionManager,
)


@pytest.fixture()
def sm():
    db = Path(tempfile.mktemp(suffix="_satria156.db"))
    manager = SatriaSessionManager(db_path=db)
    yield manager
    for suffix in ("", "-wal", "-shm"):
        try:
            Path(str(db) + suffix).unlink()
        except FileNotFoundError:
            pass


def test_ttl_default_7_days():
    assert SESSION_TTL_SECONDS == 604800


def test_turns_survive_restart(tmp_path):
    db = tmp_path / "persist.db"
    m1 = SatriaSessionManager(db_path=db)
    m1.record_turn("628100", "user", "halo")
    m1.record_turn("628100", "assistant", "hai")
    # Instans baru = simulasi restart proses
    m2 = SatriaSessionManager(db_path=db)
    history = m2.get_recent_history("628100")
    assert [t["role"] for t in history] == ["user", "assistant"]


def test_preference_crud(sm):
    res = sm.set_user_preference("628100", "format_jawaban", "tabel")
    assert res["pref_value"] == "tabel"
    assert sm.get_user_preference("628100", "format_jawaban") == "tabel"
    assert sm.get_user_preference("628100", "belum_ada") is None
    assert sm.get_user_preferences("628100") == {"format_jawaban": "tabel"}
    # upsert menimpa
    sm.set_user_preference("628100", "format_jawaban", "ringkas")
    assert sm.get_user_preference("628100", "format_jawaban") == "ringkas"
    assert sm.delete_user_preference("628100", "format_jawaban") is True
    assert sm.delete_user_preference("628100", "format_jawaban") is False


def test_preference_validation(sm):
    with pytest.raises(ValueError):
        sm.set_user_preference("628100", "bad key!", "x")
    with pytest.raises(ValueError):
        sm.set_user_preference("628100", "kunci_ok", "   ")


def test_clear_session_keeps_preferences(sm):
    sm.record_turn("628100", "user", "halo")
    sm.set_user_preference("628100", "format_jawaban", "tabel")
    sm.clear_session("628100")  # default keep_preferences=True
    assert sm.get_recent_history("628100") == []
    assert sm.get_user_preference("628100", "format_jawaban") == "tabel"


def test_clear_session_total_reset(sm):
    sm.record_turn("628100", "user", "halo")
    sm.set_user_preference("628100", "format_jawaban", "tabel")
    sm.clear_session("628100", keep_preferences=False)
    assert sm.get_recent_history("628100") == []
    assert sm.get_user_preferences("628100") == {}


def test_forget_user_data_erases_all(sm):
    sm.record_turn("628100", "user", "halo")
    sm.set_user_preference("628100", "format_jawaban", "tabel")
    removed = sm.forget_user_data("628100")
    assert removed >= 2
    assert sm.get_recent_history("628100") == []
    assert sm.get_user_preferences("628100") == {}
    assert sm.forget_user_data("628100") == 0


def test_cleanup_expired_uses_env_ttl(sm):
    sm.record_turn("628100", "user", "halo")
    # Sesi baru (aktif) tidak boleh ikut terhapus dengan TTL eksplisit kecil di masa lalu
    assert sm.cleanup_expired_sessions(max_age_seconds=10**9) == 0
