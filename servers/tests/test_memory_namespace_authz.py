"""Otorisasi namespace & principal pada server memori (TASK-333 S2-4/S2-5)."""
from __future__ import annotations

import sqlite3

import pytest

from servers.memory import namespace as ns
from servers.memory.tools import database

V2_SCHEMA = """
CREATE TABLE memories (
    id TEXT PRIMARY KEY,
    namespace TEXT NOT NULL,
    content TEXT NOT NULL,
    summary TEXT,
    category TEXT NOT NULL DEFAULT 'general',
    tags TEXT DEFAULT '[]',
    importance INTEGER NOT NULL DEFAULT 5,
    access_count INTEGER NOT NULL DEFAULT 0,
    quant_level TEXT NOT NULL DEFAULT 'raw',
    memory_type TEXT NOT NULL DEFAULT 'semantic',
    validation_status TEXT NOT NULL DEFAULT 'pending',
    source_task_id TEXT,
    is_archived INTEGER NOT NULL DEFAULT 0,
    source TEXT,
    project TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    expires_at TEXT
)
"""
FTS_SCHEMA = """
CREATE VIRTUAL TABLE memory_fts USING fts5(
    memory_id UNINDEXED, namespace UNINDEXED, content, summary, category, tags,
    tokenize='trigram'
)
"""


@pytest.fixture
def memory_db(tmp_path, monkeypatch):
    path = tmp_path / "memory_v2.db"
    with sqlite3.connect(path) as conn:
        conn.execute(V2_SCHEMA)
        conn.execute(FTS_SCHEMA)
    monkeypatch.setattr(database, "DB_PATH", str(path))
    return path


class TestNamespacePolicy:
    def test_default_dan_legacy_terlarang(self) -> None:
        with pytest.raises(ValueError):
            ns.validate_write("default")
        with pytest.raises(ValueError):
            ns.validate_read("default")

    def test_alias_legacy_dinormalkan(self) -> None:
        assert ns.validate_write("bot:satria:memory") == "puu:satria:memory"

    def test_penulisan_wajib_kanonik(self) -> None:
        with pytest.raises(ValueError, match="bukan konvensi resmi"):
            ns.validate_write("mcp_unified")
        assert ns.validate_write("puu:satria:memory") == "puu:satria:memory"
        assert ns.validate_write("shared_tech") == "shared_tech"

    def test_legacy_boleh_dibaca(self) -> None:
        assert ns.validate_read("mcp_unified") == "mcp_unified"


class TestPrincipalPolicy:
    def test_cross_namespace_ditolak(self) -> None:
        assert ns.allows("puu:a:b", "puu:c:d", write=True) is False
        assert ns.allows("puu:a:b", "puu:c:d", write=False) is False
        assert ns.allows("puu:a:b", "puu:a:b", write=True) is True

    def test_shared_baca_boleh_tulis_tidak(self) -> None:
        assert ns.allows("puu:a:b", "shared_tech", write=False) is True
        assert ns.allows("puu:a:b", "shared_tech", write=True) is False
        assert ns.allows("puu:orchestrator:main", "shared_tech", write=True) is True

    def test_tanpa_principal_shared_write_diizinkan_transisi(self, monkeypatch) -> None:
        monkeypatch.delenv("MEMORY_REQUIRE_PRINCIPAL", raising=False)
        assert ns.allows(None, "puu:a:b", write=True) is True
        assert ns.allows(None, "shared_tech", write=True) is True

    def test_mode_ketat_menolak_tulis_tanpa_principal(self, monkeypatch) -> None:
        monkeypatch.setenv("MEMORY_REQUIRE_PRINCIPAL", "1")
        assert ns.allows(None, "puu:a:b", write=True) is False
        assert ns.allows(None, "shared_tech", write=True) is False


class TestDatabaseAuthorization:
    def test_save_lintas_namespace_ditolak(self, memory_db) -> None:
        with pytest.raises(ValueError, match="NAMESPACE_FORBIDDEN"):
            database.save_memory(
                key="k1",
                content="rahasia",
                namespace="puu:a:b",
                principal="puu:c:d",
            )

    def test_save_ke_namespace_legacy_ditolak(self, memory_db) -> None:
        with pytest.raises(ValueError, match="bukan konvensi resmi"):
            database.save_memory(key="k2", content="x", namespace="mcp_unified")

    def test_save_dan_baca_namespace_sendiri(self, memory_db) -> None:
        database.save_memory(
            key="k3",
            content="catatan saya",
            namespace="puu:a:b",
            principal="puu:a:b",
        )
        hasil = database.search_memories(
            query="catatan", namespace="puu:a:b", principal="puu:a:b"
        )
        assert hasil["total"] == 1

    def test_baca_lintas_namespace_ditolak(self, memory_db) -> None:
        with pytest.raises(ValueError, match="NAMESPACE_FORBIDDEN"):
            database.search_memories(
                query="catatan", namespace="puu:a:b", principal="puu:c:d"
            )

    def test_shared_boleh_dibaca_semua(self, memory_db) -> None:
        database.save_memory(
            key="k4",
            content="pengetahuan bersama",
            namespace="shared_tech",
            principal="puu:orchestrator:main",
        )
        hasil = database.search_memories(
            query="pengetahuan", namespace="shared_tech", principal="puu:a:b"
        )
        assert hasil["total"] == 1
