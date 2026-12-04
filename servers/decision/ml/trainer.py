"""
Trainer for the Decision Server routing model.

Pipeline: TF-IDF (word + char n-grams) -> Logistic Regression.

Why this pipeline:
  * training runs in well under a second, so it can be rebuilt on demand
  * inference is a sparse dot-product: single-digit milliseconds, far inside the
    <500 ms budget required by TASK-146 (Opsi A)
  * `predict_proba` gives a genuine confidence score, and the linear weights give
    a per-term explanation instead of an opaque number

The holdout accuracy reported here is measured on a stratified split that the
model never sees during fitting — it is a real number, not a claim.
"""
from __future__ import annotations

import json
import logging
import statistics
import time
from pathlib import Path
from typing import Any, Dict

from servers.decision.ml.dataset import texts_and_labels, dataset_stats
from servers.decision.ml.labels import CLASSES
from servers.paths import REPO_ROOT_STR

logger = logging.getLogger(__name__)

MODEL_VERSION = "1.0.0"
ARTIFACT_DIR = Path(f"{REPO_ROOT_STR}/data/decision")
ARTIFACT_PATH = ARTIFACT_DIR / "decision_router.joblib"
METADATA_PATH = ARTIFACT_DIR / "decision_router.meta.json"

RANDOM_STATE = 42
CV_FOLDS = 5
LATENCY_PROBES = 30


def _build_pipeline():
    """Create the (unfitted) TF-IDF + LogisticRegression pipeline."""
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import Pipeline, FeatureUnion

    word_vec = TfidfVectorizer(
        analyzer="word",
        ngram_range=(1, 2),
        lowercase=True,
        min_df=1,
        sublinear_tf=True,
    )
    char_vec = TfidfVectorizer(
        analyzer="char_wb",
        ngram_range=(3, 5),
        lowercase=True,
        min_df=1,
        sublinear_tf=True,
    )

    return Pipeline([
        ("features", FeatureUnion([("word", word_vec), ("char", char_vec)])),
        ("clf", LogisticRegression(
            max_iter=3000,
            C=8.0,
            solver="lbfgs",          # multinomial-capable (liblinear is binary-only in sklearn >=1.8)
            random_state=RANDOM_STATE,
        )),
    ])


def _measure_latency(pipeline, samples, repeats: int = 3) -> float:
    """
    Measure mean single-request inference latency in milliseconds.

    Reports a real measured number so the <500 ms acceptance criterion can be
    checked rather than asserted.
    """
    if not samples:
        return 0.0

    # warm up (first call pays for any lazy initialisation)
    pipeline.predict_proba([samples[0]])

    durations = []
    for _ in range(repeats):
        for text in samples:
            t0 = time.perf_counter()
            pipeline.predict_proba([text])
            durations.append((time.perf_counter() - t0) * 1000.0)

    return statistics.fmean(durations) if durations else 0.0


def train(persist: bool = True, verbose: bool = False) -> Dict[str, Any]:
    """
    Train the routing model and optionally persist it.

    Returns a metadata dict containing the honest holdout metrics.
    """
    from sklearn.metrics import accuracy_score, classification_report
    from sklearn.model_selection import StratifiedKFold, cross_val_predict
    import sklearn

    started = time.time()
    texts, labels = texts_and_labels()

    if len(set(labels)) < 2:
        raise RuntimeError("dataset must contain at least two classes")

    # --- Honest generalisation estimate -------------------------------------
    # Stratified k-fold with *out-of-fold* predictions: every sample is predicted
    # by a model that never saw it, so the score uses the whole dataset instead
    # of a single lucky/unlucky split.
    cv = StratifiedKFold(n_splits=CV_FOLDS, shuffle=True, random_state=RANDOM_STATE)
    cv_pred = cross_val_predict(_build_pipeline(), texts, labels, cv=cv, n_jobs=1)

    cv_acc = float(accuracy_score(labels, cv_pred))
    report = classification_report(labels, cv_pred, output_dict=True, zero_division=0)

    fold_accs = []
    for tr_idx, te_idx in cv.split(texts, labels):
        model = _build_pipeline()
        model.fit([texts[i] for i in tr_idx], [labels[i] for i in tr_idx])
        fold_accs.append(float(accuracy_score(
            [labels[i] for i in te_idx],
            model.predict([texts[i] for i in te_idx]),
        )))

    # --- Final model fitted on ALL data (this is what gets served) -----------
    pipeline = _build_pipeline()
    pipeline.fit(texts, labels)
    train_acc = float(accuracy_score(labels, pipeline.predict(texts)))

    per_class_recall = {
        cls: round(float(report.get(cls, {}).get("recall", 0.0)), 4)
        for cls in CLASSES
    }

    # Inference latency must sit far below the 500 ms budget.
    latency_ms = _measure_latency(pipeline, texts[:LATENCY_PROBES])

    metadata: Dict[str, Any] = {
        "model_name": "tfidf-logreg-intent-router",
        "model_version": MODEL_VERSION,
        "sklearn_version": sklearn.__version__,
        "trained_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "train_seconds": round(time.time() - started, 3),
        "dataset": dataset_stats(),
        "classes": CLASSES,
        "feature_space": "word(1,2) + char_wb(3,5) TF-IDF",
        "estimator": "LogisticRegression(lbfgs, multinomial, C=8.0)",
        "evaluation": {
            "method": "stratified k-fold cross-validation (out-of-fold predictions)",
            "folds": CV_FOLDS,
            "random_state": RANDOM_STATE,
            "cv_accuracy": round(cv_acc, 4),
            "cv_macro_f1": round(float(report.get("macro avg", {}).get("f1-score", 0.0)), 4),
            "fold_accuracies": [round(a, 4) for a in fold_accs],
            "fold_accuracy_std": round(float(statistics.pstdev(fold_accs)), 4),
        },
        "train_accuracy": round(train_acc, 4),
        "inference_latency_ms": round(latency_ms, 3),
        "per_class_recall": per_class_recall,
        "artifact_path": str(ARTIFACT_PATH),
    }

    if persist:
        _persist(pipeline, metadata)

    if verbose:
        logger.info(
            "decision model trained: cv_acc=%.4f (folds=%d) latency=%.2fms",
            cv_acc, CV_FOLDS, latency_ms,
        )

    return metadata


def _persist(pipeline, metadata: Dict[str, Any]) -> None:
    """Write the fitted pipeline + metadata sidecar to disk."""
    import joblib

    ARTIFACT_DIR.mkdir(parents=True, exist_ok=True)
    joblib.dump(pipeline, ARTIFACT_PATH)
    ARTIFACT_PATH.chmod(0o600)

    METADATA_PATH.write_text(json.dumps(metadata, indent=2), encoding="utf-8")
    METADATA_PATH.chmod(0o600)

    logger.info("decision model persisted: %s", ARTIFACT_PATH)


def load_metadata() -> Dict[str, Any]:
    """Read the metadata sidecar, or an empty dict when absent."""
    if not METADATA_PATH.exists():
        return {}
    try:
        return json.loads(METADATA_PATH.read_text(encoding="utf-8"))
    except Exception as exc:  # noqa: BLE001
        logger.warning("decision_metadata_unreadable: %s", str(exc))
        return {}


def artifact_exists() -> bool:
    return ARTIFACT_PATH.exists()


def ensure_model() -> Dict[str, Any]:
    """
    Guarantee a trained artifact exists, training one if needed.

    Returns the metadata of the model now on disk.
    """
    if artifact_exists():
        meta = load_metadata()
        if meta:
            return meta
        # artifact without metadata -> retrain to keep them consistent
        logger.warning("decision_model_without_metadata: retraining")

    return train(persist=True)


if __name__ == "__main__":  # pragma: no cover - manual CLI
    logging.basicConfig(level=logging.INFO)
    print(json.dumps(train(persist=True, verbose=True), indent=2))
