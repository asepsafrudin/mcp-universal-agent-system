"""Tes alat migrasi namespace memori (TASK-320 / A4-1).

Migrasi DML pada data produksi harus punya: dry-run yang tidak mengubah apa pun,
jejak audit per baris, pembaruan tabel FTS yang konsisten, validasi, dan rollback.
Semua tes memakai basis data sementara.
"""
from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest


def _migrasi_module():
    from scripts.maintenance import migrate_memory_namespace

    return migrate_memory_namespace


SCHEMA = """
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
);
CREATE VIRTUAL TABLE memory_fts USING fts5(
    memory_id UNINDEXED, namespace UNINDEXED, content, summary, category, tags,
    tokenize='trigram'
);
"""


@pytest.fixture
def mem_db(tmp_path) -> Path:
    path = tmp_path / "memory_v2.db"
    with sqlite3.connect(path) as conn:
        conn.executescript(SCHEMA)
        for index in range(3):
            memory_id = f"default-{index}"
            conn.execute(
                "INSERT INTO memories (id, namespace, content, created_at, updated_at) "
                "VALUES (?, 'default', ?, '2026-11-11', '2026-11-11')",
                (memory_id, f"OCR dokumen {index}"),
            )
            conn.execute(
                "INSERT INTO memory_fts (memory_id, namespace, content, summary, category, tags) "
                "VALUES (?, 'default', ?, '', 'general', '[]')",
                (memory_id, f"OCR dokumen {index}"),
            )
        for index in range(2):
            memory_id = f"clean-{index}"
            conn.execute(
                "INSERT INTO memories (id, namespace, content, created_at, updated_at) "
                "VALUES (?, 'puu:dokumen:verifikator', ?, '2026-11-11', '2026-11-11')",
                (memory_id, f"verifikasi {index}"),
            )
            conn.execute(
                "INSERT INTO memory_fts (memory_id, namespace, content, summary, category, tags) "
                "VALUES (?, 'puu:dokumen:verifikator', ?, '', 'general', '[]')",
                (memory_id, f"verifikasi {index}"),
            )
    return path


def _count(path, sql, params=()):
    with sqlite3.connect(path) as conn:
        return conn.execute(sql, params).fetchone()[0]


def test_dry_run_tidak_mengubah_apa_pun(mem_db):
    mod = _migrasi_module()

    hasil = mod.plan(mem_db, "default", "puu:dokumen:verifikator")

    assert hasil["eligible"] == 3
    assert hasil["fts_rows"] == 3
    assert hasil["target_existing"] == 2
    assert _count(mem_db, "SELECT COUNT(*) FROM memories WHERE namespace='default'") == 3
    assert _count(
        mem_db,
        "SELECT COUNT(*) FROM sqlite_master WHERE type='table' "
        "AND name='memory_namespace_migration'",
    ) == 0


def test_apply_memindahkan_memories_dan_fts(mem_db):
    mod = _migrasi_module()

    hasil = mod.apply(mem_db, "default", "puu:dokumen:verifikator", task_id="TASK-320")

    assert hasil["moved"] == 3
    assert _count(mem_db, "SELECT COUNT(*) FROM memories WHERE namespace='default'") == 0
    assert _count(mem_db, "SELECT COUNT(*) FROM memory_fts WHERE namespace='default'") == 0
    assert _count(
        mem_db,
        "SELECT COUNT(*) FROM memories WHERE namespace='puu:dokumen:verifikator'",
    ) == 5
    assert _count(
        mem_db, "SELECT COUNT(*) FROM memory_fts WHERE namespace='puu:dokumen:verifikator'"
    ) == 5
    assert hasil["integrity"] == "ok"
    assert hasil["total_before"] == hasil["total_after"] == 5


def test_apply_mencatat_audit_per_baris(mem_db):
    mod = _migrasi_module()

    mod.apply(mem_db, "default", "puu:dokumen:verifikator", task_id="TASK-320")

    with sqlite3.connect(mem_db) as conn:
        rows = conn.execute(
            "SELECT id, old_namespace, new_namespace, task_id FROM memory_namespace_migration"
        ).fetchall()
    assert len(rows) == 3
    assert {row[1] for row in rows} == {"default"}
    assert {row[2] for row in rows} == {"puu:dokumen:verifikator"}
    assert {row[3] for row in rows} == {"TASK-320"}


def test_rollback_mengembalikan_namespace_dan_fts(mem_db):
    mod = _migrasi_module()
    mod.apply(mem_db, "default", "puu:dokumen:verifikator", task_id="TASK-320")

    hasil = mod.rollback(mem_db, task_id="TASK-320")

    assert hasil["restored"] == 3
    assert _count(mem_db, "SELECT COUNT(*) FROM memories WHERE namespace='default'") == 3
    assert _count(mem_db, "SELECT COUNT(*) FROM memory_fts WHERE namespace='default'") == 3
    assert _count(
        mem_db,
        "SELECT COUNT(*) FROM memories WHERE namespace='puu:dokumen:verifikator'",
    ) == 2


def test_apply_idempoten(mem_db):
    mod = _migrasi_module()
    mod.apply(mem_db, "default", "puu:dokumen:verifikator", task_id="TASK-320")

    kedua = mod.apply(mem_db, "default", "puu:dokumen:verifikator", task_id="TASK-320")

    assert kedua["moved"] == 0
    assert _count(mem_db, "SELECT COUNT(*) FROM memory_namespace_migration") == 3


@pytest.mark.parametrize(
    "sumber,tujuan",
    [
        ("default", "default"),
        ("default", "tanpa_konvensi"),
        ("default", ""),
        ("", "puu:dokumen:verifikator"),
    ],
)
def test_pasangan_namespace_tidak_sah_ditolak(mem_db, sumber, tujuan):
    mod = _migrasi_module()

    with pytest.raises(ValueError):
        mod.plan(mem_db, sumber, tujuan)


def test_target_terlarang_tidak_boleh_dijadikan_tujuan(mem_db):
    mod = _migrasi_module()

    with pytest.raises(ValueError, match="default"):
        mod.plan(mem_db, "puu:dokumen:verifikator", "default")


def test_basis_data_tidak_ada_ditolak(tmp_path):
    mod = _migrasi_module()

    with pytest.raises(FileNotFoundError):
        mod.plan(tmp_path / "tidak-ada.db", "default", "puu:dokumen:verifikator")


SCHEMA_TANPA_FTS = """
CREATE TABLE memories (
    id TEXT PRIMARY KEY,
    namespace TEXT NOT NULL,
    content TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
"""


def test_apply_bekerja_tanpa_tabel_fts(tmp_path):
    """Basis data legacy bisa saja belum punya `memory_fts`."""
    mod = _migrasi_module()
    db = tmp_path / "legacy.db"
    with sqlite3.connect(db) as conn:
        conn.executescript(SCHEMA_TANPA_FTS)
        conn.execute(
            "INSERT INTO memories (id, namespace, content, created_at, updated_at) "
            "VALUES ('x1', 'legacy_ns', 'isi', '2026-01-01', '2026-01-01')"
        )

    hasil = mod.apply(db, "legacy_ns", "shared_tech", task_id="TASK-329")

    assert hasil["moved"] == 1
    assert hasil["fts_moved"] == 0
    assert hasil["integrity"] == "ok"
