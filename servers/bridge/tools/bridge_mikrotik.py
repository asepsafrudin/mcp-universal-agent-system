"""
MikroTik Bridge Tools

RouterOS access over REST plus SSH for configuration export and free-form CLI.
All tools accept optional dynamic connection overrides; the password is never
returned.
"""
import logging
from typing import Any, Dict

from servers.base import BaseTool, ToolDefinition, ToolParameter, register_tool, ToolResult
from servers.bridge.tools import mikrotik

logger = logging.getLogger(__name__)


def _overrides(payload: Dict[str, Any]) -> Dict[str, Any]:
    """Collect the dynamic connection override keys present in a payload."""
    keys = (
        "router", "router_host", "router_port", "router_scheme",
        "router_user", "router_password", "router_tls_verify", "router_ssh_port",
    )
    return {k: payload[k] for k in keys if k in payload and payload[k] is not None}


def _finish(result: Dict[str, Any], code: str = "MIKROTIK_ERROR") -> ToolResult:
    if result.get("status") == "ok":
        return ToolResult.success(result)
    return ToolResult.failure(result.get("error", "MikroTik request failed"), result.get("error_code", code))


@register_tool
class MikrotikGetIdentityTool(BaseTool):
    """Tool to read the router identity (name)."""

    @property
    def tool_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="mikrotik_get_identity",
            description="Read the RouterOS system identity (router name)",
            parameters=[
                ToolParameter(name="router", type="string", description="Router profile: default or router2", required=False, default="default"),
            ],
            returns="Dict with status and data.name"
        )

    async def execute(self, payload: Dict[str, Any]) -> ToolResult:
        return _finish(await mikrotik.get_identity(**_overrides(payload)))


@register_tool
class MikrotikGetSystemResourceTool(BaseTool):
    """Tool to read router system resources."""

    @property
    def tool_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="mikrotik_get_system_resource",
            description="Get RouterOS version, uptime, CPU/board/memory info",
            parameters=[
                ToolParameter(name="router", type="string", description="Router profile: default or router2", required=False, default="default"),
            ],
            returns="Dict with status and data (version, uptime, cpu-load, free-memory)"
        )

    async def execute(self, payload: Dict[str, Any]) -> ToolResult:
        return _finish(await mikrotik.get_system_resource(**_overrides(payload)))


@register_tool
class MikrotikGetInterfacesTool(BaseTool):
    """Tool to list router interfaces."""

    @property
    def tool_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="mikrotik_get_interfaces",
            description="List network interfaces and their running/disabled status",
            parameters=[
                ToolParameter(name="router", type="string", description="Router profile: default or router2", required=False, default="default"),
            ],
            returns="Dict with status and data (array of interfaces)"
        )

    async def execute(self, payload: Dict[str, Any]) -> ToolResult:
        return _finish(await mikrotik.get_interfaces(**_overrides(payload)))


@register_tool
class MikrotikGetIpAddressesTool(BaseTool):
    """Tool to list router IP addresses."""

    @property
    def tool_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="mikrotik_get_ip_addresses",
            description="List configured IP addresses on the router",
            parameters=[
                ToolParameter(name="router", type="string", description="Router profile: default or router2", required=False, default="default"),
            ],
            returns="Dict with status and data (array of addresses)"
        )

    async def execute(self, payload: Dict[str, Any]) -> ToolResult:
        return _finish(await mikrotik.get_ip_addresses(**_overrides(payload)))


@register_tool
class MikrotikPingTool(BaseTool):
    """Tool to ping a host from the router."""

    @property
    def tool_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="mikrotik_ping",
            description="Ping a host from the router (via /tool/ping)",
            parameters=[
                ToolParameter(name="host", type="string", description="Target IP or hostname", required=True),
                ToolParameter(name="count", type="integer", description="Number of ICMP packets (1-20)", required=False, default=4),
                ToolParameter(name="router", type="string", description="Router profile: default or router2", required=False, default="default"),
            ],
            returns="Dict with status and data (sent, received, packet-loss)"
        )

    async def execute(self, payload: Dict[str, Any]) -> ToolResult:
        host = payload.get("host")
        if not host:
            return ToolResult.failure("Missing required parameter: host", "MISSING_PARAMETERS")

        return _finish(
            await mikrotik.ping(host, int(payload.get("count", 4) or 4), **_overrides(payload))
        )


@register_tool
class MikrotikRunRestTool(BaseTool):
    """Tool to call an arbitrary RouterOS REST endpoint."""

    @property
    def tool_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="mikrotik_run_rest",
            description="Call an arbitrary RouterOS REST endpoint (e.g. 'ip/address', 'system/reboot')",
            parameters=[
                ToolParameter(name="path", type="string", description="Resource path without leading slash", required=True),
                ToolParameter(name="method", type="string", description="HTTP method (GET, PUT, POST, PATCH, DELETE)", required=False, default="GET"),
                ToolParameter(name="params", type="object", description="Optional query-string parameters", required=False),
                ToolParameter(name="json_body", type="object", description="Optional JSON payload for PUT/POST/PATCH", required=False),
                ToolParameter(name="router", type="string", description="Router profile: default or router2", required=False, default="default"),
            ],
            returns="Dict with status and data"
        )

    async def execute(self, payload: Dict[str, Any]) -> ToolResult:
        path = payload.get("path")
        if not path:
            return ToolResult.failure("Missing required parameter: path", "MISSING_PARAMETERS")

        return _finish(
            await mikrotik.rest_request(
                method=payload.get("method", "GET") or "GET",
                path=path,
                params=payload.get("params"),
                json_body=payload.get("json_body"),
                **_overrides(payload),
            )
        )


@register_tool
class MikrotikSshCommandTool(BaseTool):
    """Tool to run a RouterOS CLI command over SSH."""

    @property
    def tool_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="mikrotik_ssh_command",
            description="Run a free-form RouterOS CLI command over SSH (e.g. '/export', '/log print')",
            parameters=[
                ToolParameter(name="command", type="string", description="RouterOS CLI command", required=True),
                ToolParameter(name="timeout", type="number", description="Max seconds to wait", required=False, default=20),
                ToolParameter(name="router", type="string", description="Router profile: default or router2", required=False, default="default"),
            ],
            returns="Dict with status, stdout, stderr, exit_status"
        )

    async def execute(self, payload: Dict[str, Any]) -> ToolResult:
        command = payload.get("command")
        if not command:
            return ToolResult.failure("Missing required parameter: command", "MISSING_PARAMETERS")

        return _finish(
            await mikrotik.ssh_command(
                command,
                float(payload.get("timeout", 20) or 20),
                **_overrides(payload),
            )
        )


@register_tool
class MikrotikExportConfigTool(BaseTool):
    """Tool to export the full RouterOS configuration."""

    @property
    def tool_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="mikrotik_export_config",
            description="Export the full RouterOS configuration via SSH (/export)",
            parameters=[
                ToolParameter(name="router", type="string", description="Router profile: default or router2", required=False, default="default"),
            ],
            returns="Dict with status and stdout (configuration text)"
        )

    async def execute(self, payload: Dict[str, Any]) -> ToolResult:
        return _finish(await mikrotik.export_config(**_overrides(payload)))


# Backward compatibility
mikrotik_run_rest = mikrotik.rest_request
mikrotik_get_identity = mikrotik.get_identity
mikrotik_get_system_resource = mikrotik.get_system_resource
mikrotik_get_interfaces = mikrotik.get_interfaces
mikrotik_get_ip_addresses = mikrotik.get_ip_addresses
mikrotik_ping = mikrotik.ping
mikrotik_ssh_command = mikrotik.ssh_command
mikrotik_export_config = mikrotik.export_config
