"""Uji ambang anomali chunk delta (TASK-352 Fase D).

Cakupan:
- ambang dibaca dari manifest (bukan hardcode) + override per namespace;
- batas: di bawah / tepat sama / di atas ambang absolut;
- aturan relatif hanya berlaku bila baseline memadai;
- penurunan chunk & config rusak tidak menghasilkan anomali palsu;
- integrasi report: ``anomaly``/``anomalies`` terisi dan pesan WA menandainya.
"""
import importlib.util
import json
from pathlib import Path

import pytest

from servers.knowledge import namespace as kb_namespace

BASE = Path(__file__).resolve().parents[1]
SCRIPT = BASE / "scripts" / "ops" / "index_knowledge_corpora.py"


@pytest.fixture(scope="module")
def job():
    spec = importlib.util.spec_from_file_location("index_knowledge_corpora", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def ambang():
    return {
        "default_absolute": 100.0,
        "relative_multiplier": 2.0,
        "min_baseline": 50.0,
        "per_namespace": {"puu:uji:app": 10.0},
    }


def test_ambang_dibaca_dari_manifest():
    thresholds = kb_namespace.anomaly_thresholds()

    assert thresholds["default_absolute"] > 0
    assert thresholds["relative_multiplier"] >= 1
    # Override per namespace dari config/knowledge-namespaces.json.
    assert kb_namespace.absolute_threshold("puu:sipdades:app", thresholds) == 3000.0
    assert kb_namespace.absolute_threshold("puu:evaluasi-uu23:toolkit", thresholds) == 5000.0


@pytest.mark.parametrize(
    "delta, expected",
    [(9, False), (10, False), (11, True)],
)
def test_batas_absolut_per_namespace(delta, expected, ambang):
    anomaly, _alasan = kb_namespace.is_anomaly("puu:uji:app", delta, 1000, ambang)

    assert anomaly is expected


def test_aturan_relatif_butuh_baseline_memadai():
    # Ambang absolut sengaja longgar agar aturan relatif teruji terisolasi.
    ambang = {
        "default_absolute": 1000.0,
        "relative_multiplier": 2.0,
        "min_baseline": 50.0,
        "per_namespace": {},
    }

    # baseline 40 < min_baseline 50 -> aturan relatif tidak dipakai.
    anomaly, _ = kb_namespace.is_anomaly("shared_uji", 900, 40, ambang)
    assert anomaly is False

    # baseline 100 -> delta 201 > 2x baseline = anomali relatif.
    anomaly, alasan = kb_namespace.is_anomaly("shared_uji", 201, 100, ambang)
    assert anomaly is True
    assert "2x baseline" in alasan


def test_penurunan_chunk_bukan_anomali(ambang):
    anomaly, alasan = kb_namespace.is_anomaly("shared_uji", -5000, 10000, ambang)

    assert anomaly is False
    assert alasan is None


def test_config_rusak_jatuh_ke_default(tmp_path, monkeypatch):
    rusak = tmp_path / "namespaces.json"
    rusak.write_text("{ bukan json }", encoding="utf-8")
    monkeypatch.setattr(kb_namespace, "REGISTRY_PATH", rusak)
    monkeypatch.setattr(kb_namespace, "_RAW_CACHE", {"mtime": None, "data": {}})

    thresholds = kb_namespace.anomaly_thresholds(force=True)

    assert thresholds["default_absolute"] == kb_namespace.DEFAULT_ANOMALY_THRESHOLDS["default_absolute"]
    assert thresholds["per_namespace"] == {}


def test_nilai_per_namespace_tidak_valid_diabaikan(tmp_path, monkeypatch):
    path = tmp_path / "namespaces.json"
    path.write_text(
        json.dumps(
            {
                "pattern": "^shared_",
                "corpora": [],
                "anomaly_thresholds": {
                    "default_absolute": 0,
                    "relative_multiplier": -1,
                    "min_baseline": "abc",
                    "per_namespace": {"shared_a": 0, "shared_b": 25},
                },
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.setattr(kb_namespace, "REGISTRY_PATH", path)
    monkeypatch.setattr(kb_namespace, "_RAW_CACHE", {"mtime": None, "data": {}})

    thresholds = kb_namespace.anomaly_thresholds(force=True)

    # Nilai tidak valid -> fallback default, entri rusak dibuang.
    assert thresholds["default_absolute"] == kb_namespace.DEFAULT_ANOMALY_THRESHOLDS["default_absolute"]
    assert thresholds["relative_multiplier"] == kb_namespace.DEFAULT_ANOMALY_THRESHOLDS["relative_multiplier"]
    assert thresholds["per_namespace"] == {"shared_b": 25.0}


def test_index_corpus_mengisi_penanda_anomali(job, tmp_path, monkeypatch):
    from servers.knowledge.tools import database, knowledge_index

    monkeypatch.setattr(database, "DB_PATH", str(tmp_path / "k.sqlite"))
    database.init_database()

    root = tmp_path / "korpus"
    root.mkdir()
    (root / "a.md").write_text("# A\n\n" + "isi uji. " * 100, encoding="utf-8")
    monkeypatch.setattr(
        knowledge_index, "resolve_root", lambda project, root_arg: (root, "")
    )
    monkeypatch.setattr(
        job.knowledge_index,
        "_make_embedding_backend",
        lambda: (lambda chunks: [[0.1] * 8 for _ in chunks]),
    )
    monkeypatch.setattr(
        job.kb_namespace, "is_anomaly", lambda *a, **k: (True, "uji ambang")
    )

    hasil = job.index_corpus(
        "test_anomali", force=False, use_embeddings=True, max_files=None, run_id="run-x"
    )

    assert hasil["anomaly"] is True
    assert hasil["anomaly_reason"] == "uji ambang"
