"""Uji skrip reset korpus knowledge fail-closed (TASK-353 Fase B).

Kontrak: dry-run default, wajib snapshot segar + integritas ok + sha256 cocok,
manifest ditulis lebih dulu, abort bila korpus kosong, verifikasi pasca-aksi.
"""
import hashlib
import importlib.util
import json
import os
import time
from pathlib import Path

import pytest

from servers.knowledge.tools import database

BASE = Path(__file__).resolve().parents[1]
SCRIPT = BASE / "scripts" / "ops" / "reset_knowledge_corpus.py"


@pytest.fixture(scope="module")
def reset():
    spec = importlib.util.spec_from_file_location("reset_knowledge_corpus", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def db(tmp_path, monkeypatch):
    path = tmp_path / "knowledge.sqlite"
    monkeypatch.setattr(database, "DB_PATH", str(path))
    database.init_database()
    return path


@pytest.fixture
def korpus(db, tmp_path):
    root = tmp_path / "korpus"
    root.mkdir()
    for name, isi in {
        "a.md": "# A\n\n" + "isi uji. " * 120,
        "b.md": "# B\n\n" + "isi lain. " * 120,
    }.items():
        path = root / name
        path.write_text(isi, encoding="utf-8")
        database.index_file(project="test_reset", file_path=str(path))
    return root


def _snapshot(tmp_path, db_path, *, sha=None, integrity="ok", age_hours=0.0, chunks=10):
    directory = tmp_path / "snapshots"
    directory.mkdir(exist_ok=True)
    gz = directory / "knowledge_v2_test.db.gz"
    gz.write_bytes(b"snapshot-palsu")
    mtime = time.time() - age_hours * 3600
    Path(gz).touch()

    os.utime(gz, (mtime, mtime))
    payload = {
        "storage_id": "knowledge_v2",
        "source": str(db_path),
        "snapshot": str(gz),
        "created_at": "2026-12-09T03:00:00+00:00",
        "sha256": sha if sha is not None else hashlib.sha256(gz.read_bytes()).hexdigest(),
        "integrity": integrity,
        "rows": {"knowledge_chunks": chunks},
    }
    gz.with_suffix("").with_suffix(".json").write_text(json.dumps(payload), encoding="utf-8")
    return directory


def test_snapshot_hilang_membatalkan(reset, db, korpus, tmp_path):
    hasil = reset.reset_corpus(
        "test_reset",
        apply=True,
        snapshot_dir=tmp_path / "tidak-ada",
        manifest_dir=tmp_path / "manifest",
        db_path=str(db),
    )

    assert hasil["success"] is False
    assert hasil["error_code"] == "SNAPSHOT_REQUIRED"
    assert database.get_stats("test_reset")["chunk_count"] > 0, "tidak boleh menghapus"


def test_snapshot_basi_ditolak(reset, db, korpus, tmp_path):
    directory = _snapshot(tmp_path, db, age_hours=48)

    hasil = reset.reset_corpus(
        "test_reset",
        apply=True,
        snapshot_dir=directory,
        manifest_dir=tmp_path / "manifest",
        db_path=str(db),
        max_snapshot_age_hours=6,
    )

    assert hasil["error_code"] == "SNAPSHOT_STALE"


def test_integritas_snapshot_bukan_ok_ditolak(reset, db, korpus, tmp_path):
    directory = _snapshot(tmp_path, db, integrity="corrupt")

    hasil = reset.reset_corpus(
        "test_reset", snapshot_dir=directory, manifest_dir=tmp_path / "manifest", db_path=str(db)
    )

    assert hasil["error_code"] == "SNAPSHOT_INTEGRITY_FAILED"


def test_sha_snapshot_tidak_cocok_ditolak(reset, db, korpus, tmp_path):
    directory = _snapshot(tmp_path, db, sha="0" * 64)

    hasil = reset.reset_corpus(
        "test_reset", snapshot_dir=directory, manifest_dir=tmp_path / "manifest", db_path=str(db)
    )

    assert hasil["error_code"] == "SNAPSHOT_SHA_MISMATCH"


def test_dry_run_tidak_menghapus_dan_menulis_manifest(reset, db, korpus, tmp_path):
    directory = _snapshot(tmp_path, db)
    awal = database.get_stats("test_reset")["chunk_count"]

    hasil = reset.reset_corpus(
        "test_reset",
        apply=False,
        snapshot_dir=directory,
        manifest_dir=tmp_path / "manifest",
        db_path=str(db),
    )

    assert hasil["success"] is True
    assert hasil["dry_run"] is True
    assert hasil["deleted_chunks"] == 0
    assert hasil["expected_chunks"] == awal
    manifest = json.loads(Path(hasil["manifest_path"]).read_text(encoding="utf-8"))
    assert manifest["snapshot"]["integrity"] == "ok"
    assert database.get_stats("test_reset")["chunk_count"] == awal


def test_apply_menghapus_dan_terverifikasi(reset, db, korpus, tmp_path):
    directory = _snapshot(tmp_path, db)
    awal = database.get_stats("test_reset")["chunk_count"]

    hasil = reset.reset_corpus(
        "test_reset",
        apply=True,
        snapshot_dir=directory,
        manifest_dir=tmp_path / "manifest",
        db_path=str(db),
    )

    assert hasil["success"] is True
    assert hasil["verified"] is True
    assert hasil["deleted_chunks"] == awal
    assert hasil["remaining_chunks"] == 0
    assert hasil["remaining_files"] == 0
    assert database.get_stats("test_reset")["chunk_count"] == 0


def test_korpus_kosong_ditolak_tanpa_snapshot(reset, db, tmp_path):
    hasil = reset.reset_corpus(
        "test_kosong",
        apply=True,
        snapshot_dir=tmp_path / "tidak-ada",
        manifest_dir=tmp_path / "manifest",
        db_path=str(db),
    )

    assert hasil["error_code"] == "EMPTY_TARGET"


def test_namespace_tidak_terdaftar_ditolak(reset, db, tmp_path):
    hasil = reset.reset_corpus(
        "shared_tidak_ada", snapshot_dir=tmp_path, manifest_dir=tmp_path, db_path=str(db)
    )

    assert hasil["success"] is False
    assert hasil["error_code"] == "UNREGISTERED_PROJECT"
