"""Bukti batas namespace/tenant antar-domain storage (Roadmap Fase 4).

Kriteria fase menuntut uji akses yang membuktikan batas namespace terdokumentasi
dan menolak namespace `default`. Tes ini memakai basis data sementara sehingga
tidak menyentuh data produksi.

Konteks temuan:
    - memory SQLite menolak `default` secara eksplisit (kode `_validate_namespace`).
    - knowledge memisahkan tenant memakai kolom `project`.
    - skills memakai kolom `namespace`, tetapi **belum** menolak `default`;
      celah itu dinyatakan eksplisit sebagai xfail ketat, bukan disembunyikan.
"""
from __future__ import annotations

import sqlite3

import pytest

from servers.knowledge.tools import database as knowledge_db
from servers.memory.tools import database as memory_db
from servers.skills.tools import database as skills_db

MEMORY_SCHEMA = """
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
MEMORY_FTS = """
CREATE VIRTUAL TABLE memory_fts USING fts5(
    memory_id UNINDEXED, namespace UNINDEXED, content, summary, category, tags,
    tokenize='trigram'
)
"""


@pytest.fixture
def memory_store(tmp_path, monkeypatch):
    path = tmp_path / "memory_v2.db"
    with sqlite3.connect(path) as conn:
        conn.execute(MEMORY_SCHEMA)
        conn.execute(MEMORY_FTS)
    monkeypatch.setattr(memory_db, "DB_PATH", str(path))
    return path


@pytest.fixture
def skills_store(tmp_path, monkeypatch):
    path = tmp_path / "skills.sqlite"
    monkeypatch.setattr(skills_db, "DB_PATH", str(path))
    skills_db.init_database()
    return path


@pytest.fixture
def knowledge_store(tmp_path, monkeypatch):
    path = tmp_path / "knowledge.sqlite"
    monkeypatch.setattr(knowledge_db, "DB_PATH", str(path))
    knowledge_db.init_database()
    return path


def test_memory_menolak_namespace_default(memory_store):
    with pytest.raises(ValueError, match="dilarang"):
        memory_db.save_memory(
            key="kunci-uji",
            content="konten uji",
            namespace="default",
        )


def test_memory_baca_tidak_menyeberang_namespace(memory_store):
    memory_db.save_memory(
        key="a", content="kebijakan fiskal daerah", namespace="puu:naskah:penyusun"
    )
    memory_db.save_memory(
        key="b", content="kebijakan fiskal daerah", namespace="shared_tech"
    )

    hasil = memory_db.search_memories("fiskal", namespace="shared_tech")

    assert hasil["total"] == 1
    assert hasil["results"][0]["namespace"] == "shared_tech"
    daftar = memory_db.list_memories(namespace="puu:naskah:penyusun")
    assert [item["namespace"] for item in daftar["memories"]] == ["puu:naskah:penyusun"]


def test_skills_listing_terisolasi_per_namespace(skills_store):
    skills_db.register_skill(
        name="alur-a",
        description="Skill A.",
        prompt_template="Langkah A.",
        namespace="puu:dokumen:verifikator",
    )
    skills_db.register_skill(
        name="alur-b",
        description="Skill B.",
        prompt_template="Langkah B.",
        namespace="shared_tech",
    )

    hanya_a = skills_db.list_skills(namespace="puu:dokumen:verifikator")
    hanya_b = skills_db.list_skills(namespace="shared_tech")

    assert [item["name"] for item in hanya_a["skills"]] == ["alur-a"]
    assert [item["name"] for item in hanya_b["skills"]] == ["alur-b"]


def test_skills_menolak_namespace_default(skills_store):
    """Celah Fase 4 ditutup (TASK-319): `default` bukan namespace yang sah."""
    with pytest.raises(ValueError, match="default"):
        skills_db.register_skill(
            name="celah-default",
            description="Skill pada namespace terlarang.",
            prompt_template="Langkah.",
            namespace="default",
        )


@pytest.mark.parametrize("namespace", ["", "   "])
def test_skills_menolak_namespace_kosong(skills_store, namespace):
    with pytest.raises(ValueError):
        skills_db.register_skill(
            name="kosong",
            description="Skill tanpa namespace.",
            prompt_template="Langkah.",
            namespace=namespace,
        )


@pytest.mark.parametrize(
    "panggilan",
    [
        lambda: skills_db.list_skills(namespace="default"),
        lambda: skills_db.load_skill("apa-saja", namespace="default"),
        lambda: skills_db.update_skill("apa-saja", "default", {"description": "x"}),
        lambda: skills_db.delete_skill("apa-saja", namespace="default"),
        lambda: skills_db.recall_skills("apa saja", namespace="default"),
    ],
)
def test_operasi_skills_menolak_namespace_default(skills_store, panggilan):
    with pytest.raises(ValueError, match="default"):
        panggilan()


def test_list_skills_tanpa_namespace_tetap_boleh(skills_store):
    skills_db.register_skill(
        name="alur", description="Skill.", prompt_template="Langkah.",
        namespace="workspace_agent_skills",
    )

    hasil = skills_db.list_skills()

    assert hasil["count"] == 1


def test_knowledge_pencarian_terisolasi_per_project(knowledge_store, tmp_path):
    dokumen_a = tmp_path / "a.md"
    dokumen_b = tmp_path / "b.md"
    dokumen_a.write_text("anggaran pendapatan daerah", encoding="utf-8")
    dokumen_b.write_text("anggaran pendapatan daerah", encoding="utf-8")

    knowledge_db.index_file(project="proyek-a", file_path=str(dokumen_a))
    knowledge_db.index_file(project="proyek-b", file_path=str(dokumen_b))

    hasil = knowledge_db.search_chunks("anggaran", project="proyek-a")

    assert hasil["total"] == 1
    assert {row["project"] for row in hasil["results"]} == {"proyek-a"}


def test_knowledge_forget_hanya_menghapus_project_sasaran(knowledge_store, tmp_path):
    dokumen_a = tmp_path / "a.md"
    dokumen_b = tmp_path / "b.md"
    dokumen_a.write_text("naskah dinas provinsi", encoding="utf-8")
    dokumen_b.write_text("naskah dinas kabupaten", encoding="utf-8")
    knowledge_db.index_file(project="proyek-a", file_path=str(dokumen_a))
    knowledge_db.index_file(project="proyek-b", file_path=str(dokumen_b))

    knowledge_db.forget_project("proyek-a")

    sisa = knowledge_db.search_chunks("naskah", project="proyek-b")
    hilang = knowledge_db.search_chunks("naskah", project="proyek-a")
    assert sisa["total"] == 1
    assert hilang["total"] == 0
