"""
ML classifier for the Decision Server.

Loads the trained TF-IDF + LogisticRegression artifact and returns a routing
decision with:
  * target server + confidence (`predict_proba`, not a fake number)
  * a *faithful* explanation: the top TF-IDF terms weighted by their learned
    coefficients for the predicted class — real evidence, not prose
  * an explicit `degraded` flag whenever deterministic rules had to be used

Nothing here sleeps, mocks or fabricates. If the model is unavailable the caller
is told so.
"""
from __future__ import annotations

import logging
import threading
import time
from typing import Any, Dict, List, Optional

from servers.decision.ml import rules
from servers.decision.ml.labels import (
    SERVER_TARGETS, priority_band, risk_rank, target_for,
)
from servers.decision.ml.trainer import (
    ARTIFACT_PATH, artifact_exists, ensure_model, load_metadata,
)

logger = logging.getLogger(__name__)

_LOCK = threading.Lock()
_MODEL = None
_LOAD_ERROR: Optional[str] = None

MAX_EXPLANATION_TERMS = 8

# Below this probability the routing is reported as uncertain rather than
# presented as a confident answer.
LOW_CONFIDENCE_THRESHOLD = 0.45


class ModelUnavailable(RuntimeError):
    """Raised when the ML artifact cannot be loaded."""


def _load_model():
    """Load the persisted pipeline once (thread-safe)."""
    global _MODEL, _LOAD_ERROR

    with _LOCK:
        if _MODEL is not None:
            return _MODEL

        try:
            import joblib
        except ImportError as exc:  # pragma: no cover
            _LOAD_ERROR = f"joblib unavailable: {exc}"
            raise ModelUnavailable(_LOAD_ERROR) from exc

        if not artifact_exists():
            _LOAD_ERROR = (
                f"model artifact missing at {ARTIFACT_PATH}; "
                "run `python3 -m servers.decision.ml.trainer` to build it"
            )
            raise ModelUnavailable(_LOAD_ERROR)

        try:
            _MODEL = joblib.load(ARTIFACT_PATH)
        except Exception as exc:  # noqa: BLE001
            _LOAD_ERROR = f"failed to load artifact: {exc}"
            raise ModelUnavailable(_LOAD_ERROR) from exc

        _LOAD_ERROR = None
        return _MODEL


def is_ml_available() -> bool:
    """True when the ML artifact can be loaded."""
    try:
        _load_model()
        return True
    except ModelUnavailable:
        return False


def load_error() -> Optional[str]:
    """Reason the model is unavailable (None when it loads fine)."""
    try:
        _load_model()
    except ModelUnavailable as exc:
        return str(exc)
    return None


def reload_model() -> None:
    """Drop the cached model so the next call re-reads the artifact."""
    global _MODEL
    with _LOCK:
        _MODEL = None


# --------------------------------------------------------------------------- #
# Explanation
# --------------------------------------------------------------------------- #
def _explain(pipeline, text: str, class_index: int, top_k: int = MAX_EXPLANATION_TERMS) -> List[Dict[str, Any]]:
    """
    Top TF-IDF terms for the predicted class, weighted by learned coefficients.

    This is the model's actual evidence for this input — the terms that pushed
    the decision toward the chosen class.
    """
    try:
        features = pipeline.named_steps["features"]
        clf = pipeline.named_steps["clf"]

        matrix = features.transform([text])
        coef = clf.coef_[class_index]

        contributions = matrix.multiply(coef).tocsr().getrow(0)
        names = features.get_feature_names_out()

        pairs = sorted(
            zip(contributions.indices, contributions.data),
            key=lambda p: abs(p[1]),
            reverse=True,
        )

        out: List[Dict[str, Any]] = []
        seen = set()
        for idx, value in pairs:
            term = str(names[idx])
            clean = term.replace("word__", "").replace("char__", "")
            if clean in seen:
                continue
            seen.add(clean)
            out.append({"term": clean, "weight": round(float(value), 4)})
            if len(out) >= top_k:
                break
        return out
    except Exception as exc:  # noqa: BLE001 - explanation must never break routing
        logger.warning("explanation_failed: %s", str(exc))
        return []


# --------------------------------------------------------------------------- #
# Prediction
# --------------------------------------------------------------------------- #
def predict(text: str, include_explanation: bool = True) -> Dict[str, Any]:
    """
    Route a task description to a target server.

    Uses the ML model when available; otherwise falls back to deterministic rules
    and reports that explicitly.
    """
    started = time.perf_counter()

    try:
        pipeline = _load_model()
        proba = pipeline.predict_proba([text])[0]
        classes = list(pipeline.named_steps["clf"].classes_)

        ranked = sorted(zip(classes, proba), key=lambda p: p[1], reverse=True)
        target, confidence = ranked[0][0], float(ranked[0][1])
        class_index = classes.index(target)

        top_k = [
            {"server": c, "probability": round(float(p), 4)}
            for c, p in ranked[:3]
        ]

        result: Dict[str, Any] = {
            "success": True,
            "engine": "ml",
            "model": "tfidf-logreg-intent-router",
            "target_server": target,
            "port": target_for(target).get("port"),
            "confidence": round(confidence, 4),
            "confidence_percent": round(confidence * 100, 2),
            "low_confidence": confidence < LOW_CONFIDENCE_THRESHOLD,
            "top_candidates": top_k,
            "degraded": False,
            "inference_ms": round((time.perf_counter() - started) * 1000, 3),
        }

        if include_explanation:
            result["explanation_terms"] = _explain(pipeline, text, class_index)
        return result

    except ModelUnavailable as exc:
        # Explicit, observable degradation — never silent.
        target, confidence, evidence = rules.rule_predict(text)
        logger.warning("decision_ml_unavailable_using_rules: %s", str(exc))
        return {
            "success": bool(target),
            "engine": "rule_based_fallback",
            "model": None,
            "target_server": target or None,
            "port": target_for(target).get("port") if target else None,
            "confidence": confidence,
            "confidence_percent": round(confidence * 100, 2),
            "low_confidence": True,   # rule-based routing is inherently weaker
            "top_candidates": [],
            "explanation_terms": [{"term": e, "weight": None} for e in evidence],
            "degraded": True,
            "degraded_reason": str(exc),
            "inference_ms": round((time.perf_counter() - started) * 1000, 3),
            "error": None if target else "no rule matched the request with enough evidence",
        }


def classify(text: str) -> Dict[str, Any]:
    """
    Full decision: routing + risk + priority + fallback chain + recommended tools.

    Routing is ML; risk/priority/fallback are deliberately deterministic so the
    safety-relevant parts stay inspectable and auditable.
    """
    routing = predict(text)
    target = routing.get("target_server") or "core"

    risk, risk_reasons = rules.assess_risk(text, target)
    priority, priority_reasons = rules.score_priority(text, target, risk)
    chain = rules.fallback_chain(target)
    meta = target_for(target)

    decision: Dict[str, Any] = {
        "success": True,
        "routing": routing,
        "risk_level": risk,
        "risk_reasons": risk_reasons,
        "priority_score": priority,
        "priority_band": priority_band(priority),
        "priority_reasons": priority_reasons,
        "fallback_chain": [
            {"server": s, "port": target_for(s).get("port")} for s in chain
        ],
        "recommended_servers": [s for s in [target] + chain[1:] if s in SERVER_TARGETS],
        "suggested_tools": list(meta.get("tool_hints", []))[:6],
        # Escalate for human review when the action is destructive OR the router
        # was not confident — uncertainty should never be hidden.
        "requires_human_review": (
            risk_rank(risk) >= risk_rank("critical")
            or bool(routing.get("low_confidence"))
            or bool(routing.get("degraded"))
        ),
        "review_reasons": [
            *(["critical risk action"] if risk_rank(risk) >= risk_rank("critical") else []),
            *(["router confidence below threshold"] if routing.get("low_confidence") else []),
            *(["ML model unavailable; rules used"] if routing.get("degraded") else []),
        ],
    }
    return decision


def model_status() -> Dict[str, Any]:
    """Honest report of the served model: identity, metrics and load state."""
    meta = load_metadata()
    available = is_ml_available()
    return {
        "ml_available": available,
        "load_error": None if available else load_error(),
        "artifact_path": str(ARTIFACT_PATH),
        "artifact_exists": artifact_exists(),
        "model_name": meta.get("model_name"),
        "model_version": meta.get("model_version"),
        "trained_at": meta.get("trained_at"),
        "sklearn_version": meta.get("sklearn_version"),
        "dataset": meta.get("dataset"),
        "feature_space": meta.get("feature_space"),
        "estimator": meta.get("estimator"),
        "evaluation": meta.get("evaluation"),
        "train_accuracy": meta.get("train_accuracy"),
        "inference_latency_ms": meta.get("inference_latency_ms"),
        "per_class_recall": meta.get("per_class_recall"),
        "note": (
            "Metrics come from stratified k-fold cross-validation (out-of-fold "
            "predictions). `train_accuracy` is reported separately because a high "
            "value there only reflects fitting, not generalisation."
        ),
    }


def ensure_ready() -> Dict[str, Any]:
    """Startup preflight: make sure a model exists, else train one."""
    if not artifact_exists():
        logger.warning("decision_model_missing: training at startup")
        ensure_model()
    reload_model()
    return model_status()
