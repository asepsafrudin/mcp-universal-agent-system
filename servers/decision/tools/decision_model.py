"""
Decision Model Tools — honest model metadata and retraining.
"""
import asyncio
import logging
from typing import Any, Dict

from servers.base import BaseTool, ToolDefinition, register_tool, ToolResult
from servers.decision.ml import classifier, trainer
from servers.decision.ml.dataset import dataset_stats
from servers.decision.ml.labels import SERVER_TARGETS

logger = logging.getLogger(__name__)


def _retrain() -> Dict[str, Any]:
    """Retrain from the labeled dataset and swap in the new artifact."""
    meta = trainer.train(persist=True, verbose=True)
    classifier.reload_model()

    probes = [
        "baca isi berkas konfigurasi",
        "simpan fakta ini ke memori",
        "buat dokumen bisa dicari secara semantik",
        "daftarkan prosedur ini sebagai skill",
        "ekstrak teks dari pdf hasil scan",
        "kirim email ke pimpinan",
    ]
    smoke = [
        {
            "task": p,
            "predicted": classifier.predict(p, include_explanation=False).get("target_server"),
        }
        for p in probes
    ]

    return {
        "success": True,
        "model_name": meta.get("model_name"),
        "model_version": meta.get("model_version"),
        "trained_at": meta.get("trained_at"),
        "dataset": meta.get("dataset"),
        "cv_accuracy": (meta.get("evaluation") or {}).get("cv_accuracy"),
        "inference_latency_ms": meta.get("inference_latency_ms"),
        "smoke_predictions": smoke,
        "artifact_path": meta.get("artifact_path"),
    }


@register_tool
class DecisionModelInfoTool(BaseTool):
    """Tool to report the served model's identity and real metrics."""

    @property
    def tool_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="decision_model_info",
            description=(
                "Report the routing model actually being served: name, version, "
                "training time, cross-validated accuracy, measured inference latency "
                "and per-class recall. No claimed metrics — all measured."
            ),
            parameters=[],
            returns="Dict with model identity, evaluation metrics and load state"
        )

    async def execute(self, payload: Dict[str, Any]) -> ToolResult:
        status = await asyncio.to_thread(classifier.model_status)
        status["routing_targets"] = {
            name: {"port": meta.get("port"), "summary": meta.get("summary")}
            for name, meta in SERVER_TARGETS.items()
        }
        status["dataset_in_code"] = dataset_stats()
        return ToolResult.success(status)


@register_tool
class DecisionRetrainTool(BaseTool):
    """Tool to retrain the routing model from the labeled dataset."""

    @property
    def tool_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="decision_retrain",
            description=(
                "Retrain the ML routing model from the labeled dataset and hot-swap it in. "
                "Runs stratified k-fold cross-validation and reports the measured accuracy."
            ),
            parameters=[],
            returns="Dict with new model metadata, cv_accuracy and smoke-test predictions"
        )

    async def execute(self, payload: Dict[str, Any]) -> ToolResult:
        try:
            result = await asyncio.to_thread(_retrain)
        except Exception as exc:  # noqa: BLE001
            logger.error("decision_retrain_failed: %s", str(exc))
            return ToolResult.failure(f"retraining failed: {exc}", "RETRAIN_FAILED")
        return ToolResult.success(result)


# Backward compatibility
decision_model_info = classifier.model_status
decision_retrain = _retrain
