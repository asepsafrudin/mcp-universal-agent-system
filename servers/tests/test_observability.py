import json
import logging
import re
from typing import Any, Dict

from fastapi import FastAPI
from fastapi.testclient import TestClient

from servers.base import BaseTool, ToolDefinition, ToolResult
from servers.security_primitives import install_http_hardening


class SuccessfulProbeTool(BaseTool):
    @property
    def tool_definition(self):
        return ToolDefinition(
            name="observability_probe",
            description="Probe observability event",
            parameters=[],
            returns="string",
        )

    async def execute(self, payload: Dict[str, Any]) -> ToolResult:
        return ToolResult.success("ok")


def test_tool_definitions_default_to_non_idempotent():
    definition = ToolDefinition(
        name="unknown_side_effect",
        description="Unclassified tool",
        parameters=[],
        returns="string",
    )

    assert definition.to_dict()["idempotent"] is False


def test_read_only_file_tools_declare_idempotency():
    from servers.core.tools.file_list import ListDirTool
    from servers.core.tools.file_read import ReadFileTool

    assert ListDirTool().tool_definition.to_dict()["idempotent"] is True
    assert ReadFileTool().tool_definition.to_dict()["idempotent"] is True


def _client(readiness_check=None, cors_origins=()):
    app = FastAPI()
    tool = SuccessfulProbeTool()

    @app.get("/health")
    async def health():
        return {"status": "ok"}

    @app.post("/tools/call")
    async def call_tool():
        result = await tool({})
        return {"success": result.success}

    install_http_hardening(
        app,
        server_id="observability-test",
        default_cors_origins=cors_origins,
        readiness_check=readiness_check,
    )
    return TestClient(app, base_url="http://127.0.0.1")


def test_request_and_tool_events_share_correlation_id(caplog):
    with caplog.at_level(logging.INFO, logger="mcp.observability"):
        response = _client().post(
            "/tools/call",
            headers={"X-Request-ID": "trace-123"},
        )

    assert response.status_code == 200
    assert response.headers["X-Request-ID"] == "trace-123"
    events = [
        json.loads(record.getMessage())
        for record in caplog.records
        if record.name == "mcp.observability"
    ]
    request_event = next(event for event in events if event["event"] == "http_request")
    tool_event = next(event for event in events if event["event"] == "tool_execution")
    assert request_event["request_id"] == "trace-123"
    assert request_event["status_code"] == 200
    assert request_event["duration_ms"] >= 0
    assert tool_event["request_id"] == "trace-123"
    assert tool_event["tool"] == "observability_probe"
    assert tool_event["success"] is True


def test_invalid_request_id_is_replaced():
    response = _client().get(
        "/health",
        headers={"X-Request-ID": "invalid id"},
    )

    request_id = response.headers["X-Request-ID"]
    assert request_id != "invalid id"
    assert re.fullmatch(r"[a-f0-9-]{36}", request_id)


def test_readiness_route_returns_unavailable_for_failed_hard_dependency():
    response = _client(readiness_check=lambda: False).get("/health/ready")

    assert response.status_code == 503
    assert response.json()["status"] == "not_ready"


def test_liveness_route_does_not_depend_on_readiness():
    client = _client(readiness_check=lambda: False)

    assert client.get("/health/live").status_code == 200
    assert client.get("/health/live").json()["status"] == "ok"


def test_readiness_check_exception_is_reported_as_not_ready():
    def boom():
        raise RuntimeError("dependency probe exploded: secret-token-abc")

    response = _client(readiness_check=boom).get("/health/ready")

    assert response.status_code == 503
    assert response.json()["status"] == "not_ready"
    assert response.json()["reason"] == "readiness_check_failed"
    assert "exploded" not in response.text
    assert "secret-token-abc" not in response.text


def test_cors_exposes_request_id_header():
    client = _client(cors_origins=("http://localhost:3000",))

    response = client.get(
        "/health/live",
        headers={"Origin": "http://localhost:3000"},
    )

    exposed = response.headers.get("access-control-expose-headers", "")
    assert "x-request-id" in exposed.lower()
