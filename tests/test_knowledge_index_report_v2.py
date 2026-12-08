"""Uji report JSON v2 + idempotensi dua run (TASK-352 Fase A & C).

Kontrak yang diuji:
- ``index_corpus`` mengisi field report v2 tanpa menghapus field lama;
- dua run berurutan tanpa perubahan sumber menghasilkan ``chunk_delta == 0``
  dan ``idempotency_check == "pass"``.

Tanpa jaringan/Ollama: backend embedding di-fake, DB memakai tmp_path.
"""
import importlib.util
import json
import time
from pathlib import Path

import pytest

from servers.knowledge.tools import database, knowledge_index

BASE = Path(__file__).resolve().parents[1]
SCRIPT = BASE / "scripts" / "ops" / "index_knowledge_corpora.py"

REPORT_V2_KEYS = (
    "run_id",
    "scan_mode",
    "source_commit",
    "dirty",
    "files_scanned",
    "files_indexed",
    "files_skipped",
    "files_errors",
    "files_new",
    "files_changed",
    "files_unchanged",
    "files_skipped_other",
    "deleted_files_count",
    "chunks_added",
    "previous_chunk_count",
    "chunk_count",
    "chunk_delta",
    "embedding_delta",
    "chunk_config",
    "chunk_config_hash",
    "duration_breakdown",
    "idempotency_check",
)


@pytest.fixture(scope="module")
def job():
    spec = importlib.util.spec_from_file_location("index_knowledge_corpora", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def korpus(tmp_path, monkeypatch, job):
    """DB sementara + korpus 2 berkas + backend embedding palsu."""
    db_path = tmp_path / "knowledge.sqlite"
    monkeypatch.setattr(database, "DB_PATH", str(db_path))
    database.init_database()

    root = tmp_path / "korpus"
    root.mkdir()
    (root / "a.md").write_text(
        "# Dokumen A\n\n" + "kalimat uji untuk chunking. " * 120, encoding="utf-8"
    )
    (root / "b.py").write_text(
        "def uji():\n    return 'nilai'\n", encoding="utf-8"
    )

    # Root korpus diarahkan ke tmp_path (di luar workspace) agar tes portabel.
    monkeypatch.setattr(
        knowledge_index, "resolve_root", lambda project, root_arg: (root, "")
    )
    monkeypatch.setattr(
        job.knowledge_index,
        "_make_embedding_backend",
        lambda: (lambda chunks: [[0.1] * 8 for _ in chunks]),
    )
    return root


def test_index_corpus_mengisi_metrik_report_v2(job, korpus):
    result = job.index_corpus(
        "test_report_v2",
        force=False,
        use_embeddings=True,
        max_files=None,
        run_id="run-uji-1",
        scan_mode="incremental",
    )

    for key in REPORT_V2_KEYS:
        assert key in result, f"field report v2 hilang: {key}"

    assert result["run_id"] == "run-uji-1"
    assert result["scan_mode"] == "incremental"
    assert result["files_scanned"] == 2
    assert result["files_new"] == 2
    assert result["files_changed"] == 0
    assert result["chunk_config_hash"] == database.chunk_config_hash()
    assert set(result["duration_breakdown"]) >= {
        "scan", "hash", "read", "chunk", "embed", "write", "total",
    }
    assert result["chunk_count"] > 0
    assert result["chunk_delta"] == result["chunk_count"]
    assert result["idempotency_check"] == "not_applicable"
    assert result["gate"] == "PASS"
    # JSON harus serializable apa adanya.
    json.dumps(result)


def test_dua_run_berurutan_idempoten(job, korpus):
    started = time.monotonic()

    first = job.index_corpus(
        "test_idem", force=False, use_embeddings=True, max_files=None, run_id="run-1"
    )
    second = job.index_corpus(
        "test_idem", force=False, use_embeddings=True, max_files=None, run_id="run-2"
    )

    assert first["files_indexed"] == 2
    assert second["files_indexed"] == 0
    assert second["files_unchanged"] == 2
    assert second["chunk_count"] == first["chunk_count"]
    assert second["chunk_delta"] == 0
    assert second["embedding_delta"] == 0
    assert second["idempotency_check"] == "pass"

    assert time.monotonic() - started < 30, "tes idempotensi harus < 30 detik"


def test_perubahan_isi_terdeteksi_sebagai_changed(job, korpus):
    job.index_corpus(
        "test_changed", force=False, use_embeddings=True, max_files=None, run_id="run-1"
    )
    (korpus / "b.py").write_text(
        "def uji():\n    return 'nilai-baru'\n\n\ndef tambahan():\n    return 2\n",
        encoding="utf-8",
    )

    second = job.index_corpus(
        "test_changed", force=False, use_embeddings=True, max_files=None, run_id="run-2"
    )

    assert second["files_changed"] == 1
    assert second["files_unchanged"] == 1
    assert second["idempotency_check"] == "not_applicable"
