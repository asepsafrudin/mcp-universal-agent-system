"""
Gemini Bridge Tool
"""
import logging
from typing import Any, Dict

from servers.base import BaseTool, ToolDefinition, ToolParameter, register_tool, ToolResult
from servers.bridge.tools import gemini

logger = logging.getLogger(__name__)


@register_tool
class GeminiGenerateTool(BaseTool):
    """Tool to generate text with Google Gemini."""

    @property
    def tool_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="gemini_generate",
            description="Generate text with Google Gemini (API key sent via header, never in the URL)",
            parameters=[
                ToolParameter(name="prompt", type="string", description="Prompt text", required=True),
                ToolParameter(name="model", type="string", description="Model name (defaults to GEMINI_MODEL)", required=False),
                ToolParameter(name="max_tokens", type="integer", description="Max output tokens", required=False, default=1024),
                ToolParameter(name="temperature", type="number", description="Sampling temperature", required=False, default=0.7),
            ],
            returns="Dict with status, text, model, credential_used"
        )

    async def execute(self, payload: Dict[str, Any]) -> ToolResult:
        prompt = payload.get("prompt")
        if not prompt:
            return ToolResult.failure("Missing required parameter: prompt", "MISSING_PARAMETERS")

        result = await gemini.generate(
            prompt=prompt,
            model=payload.get("model"),
            max_tokens=int(payload.get("max_tokens", 1024) or 1024),
            temperature=float(payload.get("temperature", 0.7) or 0.7),
        )

        if result.get("status") == "ok":
            return ToolResult.success(result)
        return ToolResult.failure(
            result.get("error", "Gemini generation failed"),
            result.get("error_code", "GEMINI_ERROR"),
        )


# Backward compatibility
gemini_generate = gemini.generate
