"""Uji rekonsiliasi skema knowledge index (drift legacy -> kanonik).

Konteks: `storage/admin_data/knowledge_v2.db` pernah berisi tabel
`knowledge_chunks` versi lama (id TEXT, tanpa `char_count`/`embedding`) sehingga
`knowledge_stats`/`knowledge_search` gagal. `init_database()` kini mendeteksi
drift tersebut, mengarsipkan tabel legacy lewat rename, lalu menyalin baris yang
kompatibel ke skema kanonik.
"""
import sqlite3

import pytest

from servers.knowledge.tools import database

LEGACY_CHUNKS_DDL = """
CREATE TABLE knowledge_chunks (
    id TEXT PRIMARY KEY,
    project TEXT NOT NULL,
    file_path TEXT NOT NULL,
    file_hash TEXT NOT NULL,
    file_type TEXT NOT NULL,
    chunk_index INTEGER NOT NULL,
    total_chunks INTEGER NOT NULL,
    content TEXT NOT NULL,
    metadata TEXT DEFAULT '{}',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
)
"""

LEGACY_INSERT = """
INSERT INTO knowledge_chunks (
    id, project, file_path, file_hash, file_type, chunk_index,
    total_chunks, content, metadata, created_at, updated_at
) VALUES (
    'c1', 'demo', '/tmp/a.md', 'hash-a', 'md', 0,
    1, 'isi penting kebijakan', '{}', '2026-01-01', '2026-01-01'
)
"""


@pytest.fixture
def knowledge_db(tmp_path, monkeypatch):
    path = tmp_path / "knowledge.sqlite"
    monkeypatch.setattr(database, "DB_PATH", str(path))
    return path


def _columns(path, table):
    with sqlite3.connect(path) as conn:
        return {row[1] for row in conn.execute(f'PRAGMA table_info("{table}")')}


def _legacy_tables(path, prefix="knowledge_chunks_legacy_"):
    with sqlite3.connect(path) as conn:
        return [
            row[0]
            for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name LIKE ?",
                (f"{prefix}%",),
            )
        ]


def test_init_membuat_skema_kanonik_dan_idempoten(knowledge_db):
    database.init_database()
    database.init_database()

    assert set(database.CHUNK_REQUIRED_COLUMNS).issubset(
        _columns(knowledge_db, "knowledge_chunks")
    )
    assert set(database.INDEXED_FILE_REQUIRED_COLUMNS).issubset(
        _columns(knowledge_db, "indexed_files")
    )
    assert database.get_stats()["chunk_count"] == 0
    assert _legacy_tables(knowledge_db) == []


def test_init_mengarantina_tabel_legacy_dan_menyalin_baris(knowledge_db):
    with sqlite3.connect(knowledge_db) as conn:
        conn.execute(LEGACY_CHUNKS_DDL)
        conn.execute(LEGACY_INSERT)

    database.init_database()

    assert set(database.CHUNK_REQUIRED_COLUMNS).issubset(
        _columns(knowledge_db, "knowledge_chunks")
    )
    legacy_tables = _legacy_tables(knowledge_db)
    assert legacy_tables, "tabel legacy harus diarsipkan, bukan dihapus"

    with sqlite3.connect(knowledge_db) as conn:
        legacy_rows = conn.execute(
            f'SELECT COUNT(*) FROM "{legacy_tables[0]}"'
        ).fetchone()[0]
        row = conn.execute(
            "SELECT project, file_path, content, char_count, embedding"
            " FROM knowledge_chunks"
        ).fetchone()

    assert legacy_rows == 1
    assert row[0] == "demo"
    assert row[1] == "/tmp/a.md"
    assert row[2] == "isi penting kebijakan"
    assert row[3] == len("isi penting kebijakan")
    assert row[4] is None


def test_init_tidak_mengubah_skema_kanonik_yang_sudah_ada(knowledge_db):
    database.init_database()
    with sqlite3.connect(knowledge_db) as conn:
        conn.execute(
            "INSERT INTO knowledge_chunks"
            " (project, file_path, chunk_index, content, file_hash, char_count)"
            " VALUES ('demo', '/tmp/b.md', 0, 'teks', 'hash-b', 4)"
        )

    database.init_database()

    stats = database.get_stats()
    assert stats["chunk_count"] == 1
    assert stats["total_chars"] == 4
    assert _legacy_tables(knowledge_db) == []


def test_search_bekerja_setelah_rekonsiliasi(knowledge_db):
    with sqlite3.connect(knowledge_db) as conn:
        conn.execute(LEGACY_CHUNKS_DDL)
        conn.execute(LEGACY_INSERT)

    database.init_database()

    result = database.search_chunks("kebijakan", limit=3)
    assert result["success"] is True
    assert result["total"] == 1
    assert result["results"][0]["project"] == "demo"
    assert result["results"][0]["char_count"] == len("isi penting kebijakan")
