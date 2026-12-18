"""
OCR Parse Document Tool - Document Server

Parse a document (image or PDF) into Markdown with reading order and block
structure preserved, using the docTR `layout` mode as the structure engine.

For PDFs with more pages than the chunking threshold, pages are rendered and
processed individually with explicit `--- Page Break (n) ---` separators.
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


def _markdown_from_local(path: str) -> str:
    """Best-effort Markdown wrapper around locally extracted text."""
    raw = ocr_client.local_fallback_text(path)
    if not raw.strip():
        return ""
    return raw.strip()


def _run_sync(path: str, include_geometry: bool, fallback: bool) -> Dict[str, Any]:
    """Blocking implementation executed in a worker thread."""
    started = time.monotonic()

    mode = ocr_client.STRUCTURE_MODE  # "layout"
    try:
        data = ocr_client.call_service(path, mode)
        markdown = ocr_client.layout_to_markdown(
            data if isinstance(data, str) else str(data)
        )

        result: Dict[str, Any] = {
            "success": True,
            "markdown": markdown,
            "char_count": len(markdown),
            "engine": ocr_client.get_last_engine_label(),
            "mode_used": mode,
            "elapsed_seconds": round(time.monotonic() - started, 2),
        }

        if include_geometry:
            try:
                geo_mode = "geometry" if ocr_client.is_oar_worker_available() else "layout_with_bbox"
                geo = ocr_client.call_service(path, geo_mode)
                result["geometry" if isinstance(geo, list) else "layout_with_bbox"] = (
                    geo if isinstance(geo, list) else ocr_client.layout_to_markdown(str(geo))
                )
            except ocr_client.OcrServiceError as exc:
                result["layout_with_bbox_error"] = str(exc)

        return result

    except ocr_client.OcrServiceError as exc:
        if not fallback:
            return {
                "success": False,
                "error": str(exc),
                "error_code": "ocr_service_unavailable",
            }

        logger.warning("parse_fallback_to_local: %s", str(exc))
        markdown = _markdown_from_local(path)
        return {
            "success": True,
            "markdown": markdown,
            "char_count": len(markdown),
            "engine": "local_text_extractor",
            "mode_used": "local_fallback",
            "degraded": True,
            "degraded_reason": str(exc),
            "note": (
                "OCR service was unavailable, so text was extracted locally. "
                "Block/structure detection (tables, headings, stamps) is NOT available "
                "in this degraded mode."
            ),
            "elapsed_seconds": round(time.monotonic() - started, 2),
        }


@register_tool
class OcrParseDocumentTool(BaseTool):
    """Tool to parse a document into structured Markdown."""

    @property
    def tool_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="ocr_parse_document",
            description=(
                "Parse a document into Markdown with reading order and block structure "
                "preserved (PP-StructureV3-style). Supports images AND PDFs."
            ),
            parameters=[
                ToolParameter(name="file_path", type="string", description="Absolute path to a local image or PDF", required=False),
                ToolParameter(name="image_base64", type="string", description="Base64-encoded image (not for PDF)", required=False),
                ToolParameter(name="include_geometry", type="boolean", description="Also return line-level bounding boxes", required=False, default=False),
                ToolParameter(name="fallback", type="boolean", description="Fall back to local text extraction when the OCR service is unavailable", required=False, default=True),
            ],
            returns="Dict with markdown, char_count, engine, elapsed_seconds"
        )

    async def execute(self, payload: Dict[str, Any]) -> ToolResult:
        try:
            path, tmp_path = ocr_client.resolve_input(
                payload.get("file_path"),
                payload.get("image_base64"),
            )
        except ValueError as exc:
            return ToolResult.failure(str(exc), "MISSING_PARAMETERS")

        try:
            if tmp_path is None:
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
                _run_sync,
                path,
                bool(payload.get("include_geometry", False)),
                payload.get("fallback", True),
            )
        finally:
            if tmp_path and os.path.exists(tmp_path):
                os.remove(tmp_path)

        if result.get("success"):
            return ToolResult.success(result)
        return ToolResult.failure(
            result.get("error", "Parse failed"),
            result.get("error_code", "OCR_PARSE_ERROR"),
        )


# Backward compatibility
ocr_parse_document = _run_sync
