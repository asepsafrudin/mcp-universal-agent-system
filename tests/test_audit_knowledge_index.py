"""Uji skrip audit knowledge index (TASK-352 Fase E).

Kontrak:
- koneksi audit **read-only** (menolak DELETE walau dipanggil langsung);
- DB tidak ada -> berhenti (fail-closed);
- laporan hanya memuat sidik isi, bukan cuplikan teks mentah (privasi/PII).
"""
import importlib.util
import sqlite3
from pathlib import Path

import pytest

from servers.knowledge.tools import database

BASE = Path(__file__).resolve().parents[1]
SCRIPT = BASE / "scripts" / "ops" / "audit_knowledge_index.py"


@pytest.fixture(scope="module")
def audit():
    spec = importlib.util.spec_from_file_location("audit_knowledge_index", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def db(tmp_path, monkeypatch):
    path = tmp_path / "knowledge.sqlite"
    monkeypatch.setattr(database, "DB_PATH", str(path))
    database.init_database()
    return path


def test_db_tidak_ada_ditolak(audit, tmp_path):
    with pytest.raises(SystemExit):
        audit.connect_readonly(str(tmp_path / "tidak-ada.sqlite"))


def test_koneksi_readonly_menolak_mutasi(audit, db):
    conn = audit.connect_readonly(str(db))
    try:
        with pytest.raises(sqlite3.OperationalError):
            conn.execute("DELETE FROM knowledge_chunks")
    finally:
        conn.close()


def test_audit_project_menghitung_distribusi_tanpa_cuplikan(audit, db, tmp_path, monkeypatch):
    root = tmp_path / "korpus"
    (root / ".next" / "server").mkdir(parents=True)
    (root / "src").mkdir()
    berkas = {
        root / "src" / "a.md": "# A\n\n" + "isi dokumen. " * 100,
        root / "src" / "b.py": "def uji():\n    return 1\n",
        root / ".next" / "server" / "page.js": "exports.x = 1;\n",
    }
    for path, isi in berkas.items():
        path.write_text(isi, encoding="utf-8")
        database.index_file(project="test_audit", file_path=str(path))

    monkeypatch.setattr(
        audit.kb_namespace, "registered_root", lambda project: root.resolve()
    )

    conn = audit.connect_readonly(str(db))
    try:
        hasil = audit.audit_project(conn, "test_audit", top_dirs=5, top_exts=5, top_dups=5)
    finally:
        conn.close()

    assert hasil["total_chunks"] > 0
    assert hasil["duplicate_fingerprints"] == 0
    direktori = {item["directory"] for item in hasil["per_directory"]}
    assert ".next/server" in direktori
    assert "src" in direktori
    ekstensi = {item["extension"] for item in hasil["per_extension"]}
    assert {".md", ".py", ".js"} <= ekstensi

    # Privasi: tidak boleh ada cuplikan teks mentah pada keluaran audit.
    for item in hasil["identical_examples"]:
        assert set(item) == {"sha256", "chars", "occurrences"}
        assert "preview" not in item


def test_render_markdown_memuat_tabel_dan_peringatan_mode(audit):
    audits = [
        {
            "project": "test_audit",
            "root": "/tmp/korpus",
            "total_chunks": 3,
            "total_files": 2,
            "duplicate_fingerprints": 0,
            "identical_chunks": 0,
            "identical_ratio_pct": 0.0,
            "per_directory": [{"directory": "src", "chunks": 3, "files": 2}],
            "per_extension": [{"extension": ".md", "chunks": 3}],
            "top_files": [{"file": "/tmp/korpus/src/a.md", "chunks": 3}],
            "identical_examples": [],
        }
    ]
    meta = {"created_at": "08 Dec 2026 16:00 WIB", "database": "/tmp/db.sqlite"}

    teks = audit.render_markdown(audits, meta)

    assert "query_only=1" in teks
    assert "| `src` | 3 | 2 |" in teks
    assert "| `test_audit`" not in teks
    assert "test_audit" in teks
