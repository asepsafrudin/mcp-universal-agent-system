"""
Gmail Bridge Tools

The Gmail client is blocking (google-api-python-client), so each tool runs it
in a worker thread to keep the event loop responsive.
"""
import asyncio
import logging
from typing import Any, Dict

from servers.base import BaseTool, ToolDefinition, ToolParameter, register_tool, ToolResult
from servers.bridge.tools import gmail

logger = logging.getLogger(__name__)


@register_tool
class GmailListMessagesTool(BaseTool):
    """Tool to list Gmail messages."""

    @property
    def tool_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="gmail_list_messages",
            description="List recent Gmail messages matching an optional query (parsed headers included)",
            parameters=[
                ToolParameter(name="max_results", type="integer", description="Max messages (1-100)", required=False, default=10),
                ToolParameter(name="query", type="string", description="Gmail search query (e.g. 'from:x@y is:unread')", required=False, default=""),
            ],
            returns="Dict with count and messages (id, subject, from, date, snippet)"
        )

    async def execute(self, payload: Dict[str, Any]) -> ToolResult:
        result = await asyncio.to_thread(
            gmail.list_messages,
            int(payload.get("max_results", 10) or 10),
            payload.get("query", "") or "",
        )
        if result.get("status") == "ok":
            return ToolResult.success(result)
        return ToolResult.failure(result.get("error", "Gmail list failed"), result.get("error_code", "GMAIL_ERROR"))


@register_tool
class GmailGetMessageTool(BaseTool):
    """Tool to fetch a Gmail message."""

    @property
    def tool_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="gmail_get_message",
            description="Fetch and parse a Gmail message by ID (headers + plain-text body)",
            parameters=[
                ToolParameter(name="message_id", type="string", description="Gmail message ID", required=True),
            ],
            returns="Dict with subject, from, to, date, body_text"
        )

    async def execute(self, payload: Dict[str, Any]) -> ToolResult:
        message_id = payload.get("message_id")
        if not message_id:
            return ToolResult.failure("Missing required parameter: message_id", "MISSING_PARAMETERS")

        result = await asyncio.to_thread(gmail.get_message, message_id)
        if result.get("status") == "ok":
            return ToolResult.success(result)
        return ToolResult.failure(result.get("error", "Gmail get failed"), result.get("error_code", "GMAIL_ERROR"))


@register_tool
class GmailSendMessageTool(BaseTool):
    """Tool to send a Gmail message."""

    @property
    def tool_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="gmail_send_message",
            description="Send a plain-text email via Gmail",
            parameters=[
                ToolParameter(name="to", type="string", description="Recipient email address", required=True),
                ToolParameter(name="subject", type="string", description="Email subject", required=True),
                ToolParameter(name="body", type="string", description="Email body (plain text)", required=True),
            ],
            returns="Dict with status, id, thread_id"
        )

    async def execute(self, payload: Dict[str, Any]) -> ToolResult:
        to = payload.get("to")
        subject = payload.get("subject")
        body = payload.get("body")

        if not to or not subject or body is None:
            return ToolResult.failure(
                "Missing required parameters: to, subject, body",
                "MISSING_PARAMETERS"
            )

        result = await asyncio.to_thread(gmail.send_message, to, subject, body)
        if result.get("status") == "sent":
            return ToolResult.success(result)
        return ToolResult.failure(result.get("error", "Gmail send failed"), result.get("error_code", "GMAIL_ERROR"))


# Backward compatibility
gmail_list_messages = gmail.list_messages
gmail_get_message = gmail.get_message
gmail_send_message = gmail.send_message
