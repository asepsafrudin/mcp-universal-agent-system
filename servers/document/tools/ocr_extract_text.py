"""
OCR Extract Text Tool - Document Server

Extract plain text from a document image or PDF.

High-level modes:
  - fast       : speed-oriented, no structure reconstruction  -> backend `text`
  - standard   : default pipeline                             -> backend `text`
  - deep       : accuracy-oriented, layout reconstruction      -> backend `layout`
  - structured : layout-aware output for downstream parsing    -> backend `layout`
  - vision     : VLM transcription (requires a vision model in Ollama)
  - handwriting: VLM transcription tuned for handwriting/disposition
"""
import asyncio
import logging
import os
import time
from typing import Any, Dict

from servers.base import BaseTool, ToolDefinition, ToolParameter, register_tool, ToolResult
from servers.document.tools import ocr_client
from servers.document.tools.path_guard import (
    is_safe_path,
    validate_extension,
    SUPPORTED_DOC_EXTENSIONS,
)

logger = logging.getLogger(__name__)

VALID_MODES = ("fast", "standard", "deep", "structured", "vision", "handwriting")

VLM_PROMPTS = {
    "vision": (
        "Transcribe ALL text in this document image exactly as it appears. "
        "Preserve line breaks and reading order. Output only the transcription."
    ),
    "handwriting": (
        "This document contains handwriting, marginal notes or dispositions. "
        "Transcribe every handwritten and printed text exactly, preserving order. "
        "Output only the transcription."
    ),
}


def _run_sync(path: str, mode: str, fallback: bool) -> Dict[str, Any]:
    """Blocking implementation executed in a worker thread."""
    started = time.monotonic()
    requested_mode = mode

    # --- VLM-backed modes -------------------------------------------------
    if mode in ocr_client.VLM_MODES:
        available, models = ocr_client.vlm_available()
        if not available:
            return {
                "success": False,
                "error": (
                    f"VLM mode '{mode}' requires model '{ocr_client.VISION_VLM_MODEL}' "
                    f"in Ollama at {ocr_client.OLLAMA_URL}, which is not installed. "
                    f"Installed models: {models or 'none'}. "
                    "Install it (e.g. `ollama pull minicpm-v:8b`) or use another mode."
                ),
                "error_code": "vlm_unavailable",
                "mode_requested": requested_mode,
                "installed_models": models,
            }
        try:
            text = ocr_client.run_vlm(path, VLM_PROMPTS[mode])
        except ocr_client.OcrServiceError as exc:
            return {
                "success": False,
                "error": str(exc),
                "error_code": "vlm_failed",
                "mode_requested": requested_mode,
            }
        return {
            "success": True,
            "full_text": text,
            "mode_requested": requested_mode,
            "mode_used": mode,
            "engine": f"vlm:{ocr_client.VISION_VLM_MODEL}",
            "elapsed_seconds": round(time.monotonic() - started, 2),
        }

    # --- docTR-backed modes ----------------------------------------------
    backend_mode = ocr_client.MODE_MAP.get(mode, "text")
    try:
        data = ocr_client.call_service(path, backend_mode)
        text = data if isinstance(data, str) else str(data)
        return {
            "success": True,
            "full_text": text,
            "mode_requested": requested_mode,
            "mode_used": mode,
            "backend_mode": backend_mode,
            "engine": f"doctr:{ocr_client.DOCTR_OCR_URL}",
            "elapsed_seconds": round(time.monotonic() - started, 2),
        }
    except ocr_client.OcrServiceError as exc:
        if not fallback:
            return {
                "success": False,
                "error": str(exc),
                "error_code": "ocr_service_unavailable",
                "mode_requested": requested_mode,
            }
        logger.warning("ocr_service_failed_using_fallback: %s", str(exc))
        local_text = ocr_client.local_fallback_text(path)
        return {
            "success": True,
            "full_text": local_text,
            "mode_requested": requested_mode,
            "mode_used": "local_fallback",
            "engine": "local_text_extractor",
            "degraded": True,
            "degraded_reason": str(exc),
            "note": (
                "OCR service was unavailable, so text was extracted locally. "
                "Digital PDFs/text files extract well; scanned images may yield little or no text."
            ),
            "elapsed_seconds": round(time.monotonic() - started, 2),
        }


@register_tool
class OcrExtractTextTool(BaseTool):
    """Tool to extract text from a document image or PDF."""

    @property
    def tool_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="ocr_extract_text",
            description=(
                "Extract text from a document image or PDF "
                "(modes: fast | standard | deep | structured | vision | handwriting)"
            ),
            parameters=[
                ToolParameter(name="image_path", type="string", description="Absolute path to a local image or PDF", required=False),
                ToolParameter(name="image_base64", type="string", description="Base64-encoded image (not for PDF)", required=False),
                ToolParameter(name="mode", type="string", description="Processing mode (default: standard)", required=False, default="standard"),
                ToolParameter(name="fallback", type="boolean", description="Fall back to local text extraction when the OCR service is unavailable", required=False, default=True),
            ],
            returns="Dict with full_text, mode_requested, mode_used, engine, elapsed_seconds"
        )

    async def execute(self, payload: Dict[str, Any]) -> ToolResult:
        mode = payload.get("mode", "standard") or "standard"
        if mode not in VALID_MODES:
            return ToolResult.failure(
                f"Invalid mode '{mode}'. Valid modes: {list(VALID_MODES)}",
                "INVALID_MODE"
            )

        try:
            path, tmp_path = ocr_client.resolve_input(
                payload.get("image_path"),
                payload.get("image_base64"),
            )
        except ValueError as exc:
            return ToolResult.failure(str(exc), "MISSING_PARAMETERS")

        try:
            if tmp_path is None:
                # Only user-supplied paths need validation
                if not is_safe_path(path):
                    return ToolResult.failure(
                        f"Path '{path}' is not safe or not allowed",
                        "UNSAFE_PATH"
                    )
                ok, err = validate_extension(path, SUPPORTED_DOC_EXTENSIONS)
                if not ok:
                    return ToolResult.failure(err, "UNSUPPORTED_FILE_TYPE")
                if not os.path.exists(path):
                    return ToolResult.failure(f"File not found: {path}", "FILE_NOT_FOUND")

            result = await asyncio.to_thread(
                _run_sync, path, mode, payload.get("fallback", True)
            )
        finally:
            if tmp_path and os.path.exists(tmp_path):
                os.remove(tmp_path)

        if result.get("success"):
            from servers.security_primitives import tag_untrusted
            return ToolResult.success(tag_untrusted(result, text_fields=("full_text",)))
        return ToolResult.failure(
            result.get("error", "OCR failed"),
            result.get("error_code", "OCR_EXTRACT_ERROR"),
            context={"mode_requested": mode},
        )


# Backward compatibility
ocr_extract_text = _run_sync
