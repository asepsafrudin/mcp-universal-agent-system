"""Tests for the MCP memory adapter against the canonical MemForge v2 schema."""
import sqlite3

import pytest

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


def test_init_validates_v2_schema_without_migrating_it(memory_db):
    database.init_database()

    with sqlite3.connect(memory_db) as conn:
        columns = {row[1] for row in conn.execute("PRAGMA table_info(memories)")}
        indexes = conn.execute(
            "SELECT name FROM sqlite_master WHERE type = 'index' "
            "AND tbl_name = 'memories' AND name NOT LIKE 'sqlite_autoindex_%'"
        ).fetchall()
    assert "key" not in columns
    assert indexes == []


def test_init_rejects_legacy_schema_without_modifying_it(tmp_path, monkeypatch):
    path = tmp_path / "legacy.db"
    with sqlite3.connect(path) as conn:
        conn.execute("CREATE TABLE memories (id INTEGER PRIMARY KEY, key TEXT)")
    monkeypatch.setattr(database, "DB_PATH", str(path))

    with pytest.raises(RuntimeError, match="schema mismatch"):
        database.init_database()

    with sqlite3.connect(path) as conn:
        assert conn.execute(
            "SELECT name FROM sqlite_master WHERE type = 'index'"
        ).fetchall() == []


def test_save_upserts_legacy_key_and_round_trips_metadata(memory_db):
    first = database.save_memory(
        key="decision-1",
        content="Use the modular stdio runner",
        namespace="shared_tech",
        metadata={"source": "test", "priority": 2},
        tags=["mcp", "architecture"],
        importance=8,
    )
    second = database.save_memory(
        key="decision-1",
        content="Keep the modular stdio runner",
        namespace="shared_tech",
        metadata={"source": "updated"},
        tags=["mcp"],
        importance=9,
    )

    assert first["action"] == "created"
    assert second["action"] == "updated"
    assert first["id"] == second["id"]
    result = database.list_memories("shared_tech")
    assert result["total"] == 1
    memory = result["memories"][0]
    assert memory["id"] == first["id"]
    assert memory["key"] == "decision-1"
    assert memory["content"] == "Keep the modular stdio runner"
    assert memory["metadata"] == {"source": "updated"}
    assert memory["tags"] == ["mcp"]


def test_search_and_delete_are_namespace_scoped(memory_db):
    saved = database.save_memory(
        key="one",
        content="copilot modular handshake",
        namespace="shared_tech",
        importance=7,
    )
    database.save_memory(
        key="two",
        content="copilot modular handshake",
        namespace="shared_general",
    )

    found = database.search_memories("modular", "shared_tech")
    assert found["total"] == 1
    assert found["results"][0]["id"] == saved["id"]
    assert database.delete_memory("one", "shared_general")["deleted"] is False
    assert database.delete_memory("one", "shared_tech")["deleted"] is True
    assert database.list_memories("shared_tech")["total"] == 0
    assert database.list_memories("shared_general")["total"] == 1


def test_v2_status_and_quantization_use_text_ids(memory_db):
    saved = database.save_memory(
        key="validate-me",
        content="A verified memory",
        namespace="shared_tech",
    )

    assert database.quantize_memory(
        saved["id"], "shared_tech", "summary"
    )["success"] is True
    assert database.evaluate_memory(
        saved["id"], "shared_tech", "verified"
    )["success"] is True
    assert database.quantize_memory(
        saved["id"], "shared_general", "compressed"
    )["success"] is False
    with sqlite3.connect(memory_db) as conn:
        row = conn.execute(
            "SELECT quant_level, validation_status FROM memories WHERE id = ?",
            (saved["id"],),
        ).fetchone()
    assert row == ("summary", "verified")


def test_rejects_default_namespace_and_unsupported_embeddings(memory_db):
    with pytest.raises(ValueError, match="namespace 'default' dilarang"):
        database.save_memory("key", "content", "default")
    with pytest.raises(ValueError, match="embedding manual tidak didukung"):
        database.save_memory(
            "key",
            "content",
            "shared_tech",
            embedding=[0.1, 0.2],
        )


def test_search_escapes_like_wildcards_and_rejects_expired_or_archived(memory_db):
    database.save_memory(
        key="percent",
        content="literal 100% complete",
        namespace="shared_tech",
    )
    database.save_memory(
        key="underscore",
        content="literal 100x complete",
        namespace="shared_tech",
    )
    with sqlite3.connect(memory_db) as conn:
        conn.execute(
            "UPDATE memories SET is_archived = 1 WHERE id = ?",
            (database._legacy_id("underscore", "shared_tech"),),
        )
    result = database.search_memories("100%", "shared_tech")
    assert result["total"] == 1
    assert result["results"][0]["key"] == "percent"


def test_fts_index_tracks_save_update_and_delete(memory_db):
    saved = database.save_memory(
        key="fts-key",
        content="first searchable phrase",
        namespace="shared_tech",
    )
    database.save_memory(
        key="fts-key",
        content="second searchable phrase",
        namespace="shared_tech",
    )
    with sqlite3.connect(memory_db) as conn:
        row = conn.execute(
            "SELECT content FROM memory_fts WHERE memory_id = ?",
            (saved["id"],),
        ).fetchone()
    assert row == ("second searchable phrase",)

    assert database.delete_memory("fts-key", "shared_tech")["deleted"] is True
    with sqlite3.connect(memory_db) as conn:
        assert conn.execute(
            "SELECT COUNT(*) FROM memory_fts WHERE memory_id = ?",
            (saved["id"],),
        ).fetchone()[0] == 0



def test_memori_kedaluwarsa_tidak_terlihat(memory_db):
    """S3-4: retensi — baris kedaluwarsa tidak boleh muncul pada list/search."""
    database.save_memory(
        key="expired-row",
        content="catatan kedaluwarsa",
        namespace="shared_tech",
        expires_at="2000-01-01T00:00:00+00:00",
    )

    daftar = database.list_memories(namespace="shared_tech")
    assert all(mem.get("key") != "expired-row" for mem in daftar["memories"])

    hasil = database.search_memories("kedaluwarsa", namespace="shared_tech")
    assert hasil["total"] == 0
