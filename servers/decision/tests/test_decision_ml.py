"""
Tests for the Decision Server ML router (TASK-146 Opsi A).

These verify that inference is *real*: deterministic, input-sensitive, fast and
measurable. They also assert the absence of the deceptive pattern the audit
found in the reference implementation (`time.sleep` disguised as ML inference).
"""
from __future__ import annotations

import time
from pathlib import Path

import pytest

from servers.decision.ml import classifier, rules, trainer
from servers.decision.ml.dataset import LABELED_SAMPLES, dataset_stats
from servers.decision.ml.labels import CLASSES, RISK_LEVELS, priority_band

DECISION_DIR = Path(__file__).resolve().parents[1]

# A minimum cross-validated accuracy. Not a vanity number: it guards against a
# silent regression (e.g. a broken dataset edit) that would degrade routing.
MIN_CV_ACCURACY = 0.85

# Latency budget required by TASK-146 (Opsi A): well under 500 ms.
MAX_INFERENCE_MS = 500.0


@pytest.fixture(autouse=True)
def _pastikan_artefak_model():
    """Bangun artefak model bila belum ada.

    Artefak `data/decision/decision_router.joblib` adalah turunan dan tidak lagi
    di-track git (TASK-323), sehingga clone baru harus membangunnya lebih dulu.
    Pelatihan berjalan di bawah satu detik sesuai rancangan trainer.
    """
    trainer.ensure_model()


# --------------------------------------------------------------------------- #
# Dataset integrity
# --------------------------------------------------------------------------- #
class TestDataset:
    def test_dataset_is_populated(self):
        stats = dataset_stats()
        assert stats["total"] >= 150, "dataset is too small to train a useful router"

    def test_every_class_has_enough_samples(self):
        counts = dataset_stats()["per_class"]
        for cls in CLASSES:
            assert counts.get(cls, 0) >= 20, f"class '{cls}' has too few samples"

    def test_labels_are_known_classes(self):
        for text, label in LABELED_SAMPLES:
            assert label in CLASSES, f"unknown label '{label}' for {text!r}"

    def test_no_duplicate_samples(self):
        texts = [t for t, _ in LABELED_SAMPLES]
        assert len(texts) == len(set(texts)), "duplicate task strings in the dataset"


# --------------------------------------------------------------------------- #
# Model artifact
# --------------------------------------------------------------------------- #
class TestModelArtifact:
    def test_artifact_exists_after_training(self):
        if not trainer.artifact_exists():
            trainer.train(persist=True)
        assert trainer.artifact_exists(), "model artifact was not persisted"

    def test_metadata_is_present_and_honest(self):
        meta = trainer.load_metadata()
        assert meta, "metadata sidecar missing"
        ev = meta.get("evaluation") or {}
        assert ev.get("method", "").startswith("stratified k-fold")
        assert 0.0 < float(ev.get("cv_accuracy", 0)) <= 1.0
        # train accuracy is reported separately and must not be used as the headline
        assert "train_accuracy" in meta

    def test_model_loads(self):
        assert classifier.is_ml_available(), f"model failed to load: {classifier.load_error()}"


# --------------------------------------------------------------------------- #
# Real inference behaviour
# --------------------------------------------------------------------------- #
class TestInferenceIsReal:
    def test_prediction_is_deterministic(self):
        """Same input twice must give byte-identical routing."""
        task = "baca isi berkas konfigurasi ini"
        a = classifier.predict(task)
        b = classifier.predict(task)
        assert a["target_server"] == b["target_server"]
        assert a["confidence"] == b["confidence"]
        assert a["explanation_terms"] == b["explanation_terms"]

    def test_distinct_inputs_produce_distinct_predictions(self):
        """A constant/random stub would fail this."""
        probes = [
            "hapus file sementara",
            "simpan fakta ini ke memori jangka panjang",
            "buat indeks dokumen agar bisa dicari",
            "daftarkan prosedur ini sebagai skill",
            "ekstrak teks dari pdf hasil scan",
            "kirim email ke pimpinan",
        ]
        preds = {classifier.predict(p)["target_server"] for p in probes}
        assert len(preds) >= 4, f"routing looks degenerate, only got {preds}"

    def test_confidence_is_a_valid_probability(self):
        for task in ["baca file", "kirim email", "ocr pdf"]:
            c = classifier.predict(task)["confidence"]
            assert 0.0 <= c <= 1.0

    def test_confidence_varies_with_input(self):
        """Proves a real probability is computed, not a canned constant."""
        confidences = {
            classifier.predict(t)["confidence"]
            for t in [
                "kirim email ke pimpinan sekarang",
                "hapus",
                "berapa sisa memori router",
            ]
        }
        assert len(confidences) > 1

    def test_engine_is_ml_and_not_degraded(self):
        r = classifier.predict("buat indeks dokumen proyek")
        assert r["engine"] == "ml"
        assert r["degraded"] is False

    def test_explanation_terms_are_returned(self):
        r = classifier.predict("ekstrak teks dari pdf hasil pindai")
        assert r["explanation_terms"], "no evidence terms returned"
        assert all("term" in t for t in r["explanation_terms"])

    @pytest.mark.parametrize("task,expected", [
        ("read the config file and show its contents", "core"),
        ("simpan fakta ini agar diingat sesi berikutnya", "memory"),
        ("buat dokumen proyek bisa dicari secara semantik", "knowledge"),
        ("daftarkan pola prompt ini sebagai skill", "skills"),
        ("ambil teks dari berkas pdf hasil pindai", "document"),
        ("kirim pesan ke kanal chat telegram", "bridge"),
    ])
    def test_routes_canonical_intents(self, task, expected):
        assert classifier.predict(task)["target_server"] == expected

    def test_inference_latency_within_budget(self):
        classifier.predict("warmup")
        start = time.perf_counter()
        classifier.predict("baca isi berkas konfigurasi")
        elapsed_ms = (time.perf_counter() - start) * 1000
        assert elapsed_ms < MAX_INFERENCE_MS, f"inference took {elapsed_ms:.1f}ms"

    def test_cross_validated_accuracy_meets_threshold(self):
        ev = (trainer.load_metadata().get("evaluation") or {})
        assert float(ev.get("cv_accuracy", 0)) >= MIN_CV_ACCURACY


# --------------------------------------------------------------------------- #
# Explicit degradation (never silent)
# --------------------------------------------------------------------------- #
class TestExplicitDegradation:
    def test_missing_artifact_falls_back_with_visible_flag(self, monkeypatch):
        monkeypatch.setattr(classifier, "artifact_exists", lambda: False)
        classifier.reload_model()
        try:
            r = classifier.predict("baca isi berkas konfigurasi ini")
            assert r["degraded"] is True
            assert r["degraded_reason"]
            assert r["engine"] == "rule_based_fallback"
        finally:
            classifier.reload_model()

    def test_classify_escalates_when_degraded(self, monkeypatch):
        monkeypatch.setattr(classifier, "artifact_exists", lambda: False)
        classifier.reload_model()
        try:
            d = classifier.classify("baca isi berkas konfigurasi")
            assert d["requires_human_review"] is True
            assert any("rules used" in r for r in d["review_reasons"])
        finally:
            classifier.reload_model()


# --------------------------------------------------------------------------- #
# Deterministic safety logic
# --------------------------------------------------------------------------- #
class TestDeterministicSafety:
    def test_risk_escalates_for_destructive_verbs(self):
        level, reasons = rules.assess_risk("hapus semua file lama", "core")
        assert RISK_LEVELS.index(level) >= RISK_LEVELS.index("high")
        assert any("hapus" in r for r in reasons)

    def test_risk_is_deterministic(self):
        a = rules.assess_risk("reboot router produksi", "bridge")
        b = rules.assess_risk("reboot router produksi", "bridge")
        assert a == b

    def test_priority_bands(self):
        assert priority_band(100) == "P0-critical"
        assert priority_band(20) == "P3-low"
        assert priority_band(0) == "P4-backlog"

    def test_urgent_production_task_scores_high(self):
        score, _ = rules.score_priority("segera reboot router produksi", "bridge", "critical")
        assert score >= 80

    def test_fallback_chain_always_includes_primary(self):
        for target in CLASSES:
            assert rules.fallback_chain(target)[0] == target


# --------------------------------------------------------------------------- #
# Anti-deception guard (directly encodes the audit finding)
# --------------------------------------------------------------------------- #
class TestNoDeceptivePatterns:
    def test_no_time_sleep_in_decision_server(self):
        """
        TASK-146: the reference implementation faked ML with `time.sleep(1.1)`.
        A sleep in the inference path is either deception or dead latency.
        """
        offenders = []
        for path in DECISION_DIR.rglob("*.py"):
            if path.name == Path(__file__).name:
                continue
            source = path.read_text(encoding="utf-8")
            if "time.sleep(" in source:
                offenders.append(str(path.relative_to(DECISION_DIR)))
        assert not offenders, f"time.sleep found in decision server: {offenders}"

    def test_no_silent_mock_fallback(self):
        """Degradation must always be flagged, never silent."""
        source = (DECISION_DIR / "ml" / "classifier.py").read_text(encoding="utf-8")
        assert "degraded" in source
        assert "degraded_reason" in source
