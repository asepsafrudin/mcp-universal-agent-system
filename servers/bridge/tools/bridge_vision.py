"""
Vision Bridge Tool
"""
import asyncio
import logging
from typing import Any, Dict

from servers.base import BaseTool, ToolDefinition, ToolParameter, register_tool, ToolResult
from servers.bridge.tools import vision

logger = logging.getLogger(__name__)


@register_tool
class VisionOcrTool(BaseTool):
    """Tool to run Google Cloud Vision OCR."""

    @property
    def tool_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="vision_ocr",
            description="Run OCR on an image file using Google Cloud Vision (API key sent via header)",
            parameters=[
                ToolParameter(name="image_path", type="string", description="Absolute path to the image file", required=True),
                ToolParameter(name="feature", type="string", description="Vision feature (TEXT_DETECTION | DOCUMENT_TEXT_DETECTION)", required=False, default="TEXT_DETECTION"),
            ],
            returns="Dict with status, text, annotation_count, blocks"
        )

    async def execute(self, payload: Dict[str, Any]) -> ToolResult:
        image_path = payload.get("image_path")
        if not image_path:
            return ToolResult.failure("Missing required parameter: image_path", "MISSING_PARAMETERS")

        result = await asyncio.to_thread(
            vision.ocr,
            image_path,
            payload.get("feature", "TEXT_DETECTION") or "TEXT_DETECTION",
        )

        if result.get("status") == "ok":
            return ToolResult.success(result)
        return ToolResult.failure(result.get("error", "Vision OCR failed"), result.get("error_code", "VISION_ERROR"))


# Backward compatibility
vision_ocr = vision.ocr
