"""
Bridge Status Tool

Reports credential/configuration health for every bridge provider without ever
exposing secret values. Optionally performs lightweight live probes.
"""
import logging
from typing import Any, Dict

from servers.base import BaseTool, ToolDefinition, ToolParameter, register_tool, ToolResult
from servers.bridge.tools import credentials as creds
from servers.bridge.tools import gemini, gmail, mikrotik, telegram, vision

logger = logging.getLogger(__name__)


async def _probe_gemini() -> Dict[str, Any]:
    """Probe Gemini with a minimal prompt; never returns credential values."""
    result = await gemini.generate("ping", max_tokens=8, temperature=0.0)
    if result.get("status") == "ok":
        return {"ok": True, "credential_used": result.get("credential_used")}
    return {
        "ok": False,
        "error_code": result.get("error_code", "gemini_error"),
        "attempts": result.get("attempts", []),
    }


async def _probe_telegram() -> Dict[str, Any]:
    result = await telegram.get_me()
    if result.get("status") == "ok":
        return {"ok": True, "bot_username": result.get("username")}
    return {"ok": False, "error_code": result.get("error_code")}


async def _probe_mikrotik(profile: str) -> Dict[str, Any]:
    result = await mikrotik.get_identity(router=profile)
    if result.get("status") == "ok":
        data = result.get("data") or {}
        name = data.get("name") if isinstance(data, dict) else None
        return {"ok": True, "identity": name}
    return {"ok": False, "error_code": result.get("error_code")}


def _static_status() -> Dict[str, Any]:
    inv = creds.inventory()
    return {
        "providers": inv["providers"],
        "conflicts": inv["conflicts"],
        "process_env_shadowed": inv["process_env_shadowed"],
        "env_override_enabled": inv["env_override_enabled"],
        "gemini_model": gemini.default_model(),
        "gmail_token_configured": gmail.has_token(),
        "vision_auth_configured": vision.auth_configured(),
        "mikrotik_profiles": mikrotik.profiles_configured(),
        "env_sources": inv["env_sources"],
    }


@register_tool
class BridgeStatusTool(BaseTool):
    """Tool to report bridge provider credential health."""

    @property
    def tool_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="bridge_status",
            description=(
                "Report credential/configuration health for all bridge providers "
                "(masked values only, optionally with live probes)"
            ),
            parameters=[
                ToolParameter(name="probe", type="boolean", description="Also run lightweight live probes", required=False, default=False),
            ],
            returns="Dict with per-provider status, conflicts, and env sources"
        )

    async def execute(self, payload: Dict[str, Any]) -> ToolResult:
        status = _static_status()

        if payload.get("probe", False):
            probes: Dict[str, Any] = {}

            # Only probe providers that are actually configured
            configured = status["providers"]
            if configured.get("telegram", {}).get("configured"):
                probes["telegram"] = await _probe_telegram()
            if configured.get("gemini", {}).get("configured"):
                probes["gemini"] = await _probe_gemini()
            for profile, ready in status["mikrotik_profiles"].items():
                if ready:
                    probes[profile] = await _probe_mikrotik(profile)

            status["probes"] = probes

        return ToolResult.success({"status": "ok", **status})


# Backward compatibility
bridge_status = _static_status
