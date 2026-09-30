"""
Telegram Bridge Tools
"""
import logging
from typing import Any, Dict

from servers.base import BaseTool, ToolDefinition, ToolParameter, register_tool, ToolResult
from servers.bridge.tools import telegram

logger = logging.getLogger(__name__)


@register_tool
class TelegramSendMessageTool(BaseTool):
    """Tool to send a Telegram message."""

    @property
    def tool_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="telegram_send_message",
            description="Send a text message to a Telegram chat",
            parameters=[
                ToolParameter(name="text", type="string", description="Message text", required=True),
                ToolParameter(name="chat_id", type="string", description="Target chat ID (defaults to TELEGRAM_CHAT_ID)", required=False),
            ],
            returns="Dict with status, message_id, chat_id"
        )

    async def execute(self, payload: Dict[str, Any]) -> ToolResult:
        text = payload.get("text")
        if not text:
            return ToolResult.failure("Missing required parameter: text", "MISSING_PARAMETERS")

        result = await telegram.send_message(text=text, chat_id=payload.get("chat_id"))

        if result.get("status") == "sent":
            return ToolResult.success(result)
        return ToolResult.failure(
            result.get("error", "Telegram send failed"),
            result.get("error_code", "TELEGRAM_ERROR"),
        )


@register_tool
class TelegramGetUpdatesTool(BaseTool):
    """Tool to fetch recent Telegram updates."""

    @property
    def tool_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="telegram_get_updates",
            description="Get recent updates (incoming messages) for the configured Telegram bot",
            parameters=[
                ToolParameter(name="limit", type="integer", description="Max updates (1-100)", required=False, default=10),
            ],
            returns="Dict with count and updates array"
        )

    async def execute(self, payload: Dict[str, Any]) -> ToolResult:
        result = await telegram.get_updates(limit=int(payload.get("limit", 10) or 10))

        if result.get("status") == "ok":
            return ToolResult.success(result)
        return ToolResult.failure(
            result.get("error", "Telegram updates failed"),
            result.get("error_code", "TELEGRAM_ERROR"),
        )


@register_tool
class TelegramGetMeTool(BaseTool):
    """Tool to fetch the Telegram bot identity."""

    @property
    def tool_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="telegram_get_me",
            description="Return the Telegram bot identity (id, username) to verify credentials",
            parameters=[],
            returns="Dict with status, id, username"
        )

    async def execute(self, payload: Dict[str, Any]) -> ToolResult:
        result = await telegram.get_me()

        if result.get("status") == "ok":
            return ToolResult.success(result)
        return ToolResult.failure(
            result.get("error", "Telegram getMe failed"),
            result.get("error_code", "TELEGRAM_ERROR"),
        )


# Backward compatibility
telegram_send_message = telegram.send_message
telegram_get_updates = telegram.get_updates
telegram_get_me = telegram.get_me
