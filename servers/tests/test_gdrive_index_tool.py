"""Tes kontrak dan batas eksekusi harness indeks GDrive."""
from __future__ import annotations

import sys

import pytest

from servers import security_primitives
from servers.base import tool_registry
from servers.core import main as core_main
from servers.core.tools import gdrive_index


@pytest.fixture
def gdrive_tool_env(tmp_path, monkeypatch):
    wrapper = tmp_path / "apps" / "gdrive-index" / "run_gdrive_index.py"
    wrapper.parent.mkdir(parents=True)
    wrapper.write_text("# test canonical app runner\n", encoding="utf-8")
    monkeypatch.setattr(security_primitives, "WORKSPACE_ROOT", tmp_path)

    calls = []

    async def fake_run_exec_guarded(argv, *, cwd, timeout, max_output_bytes):
        calls.append(
            {
                "argv": list(argv),
                "cwd": cwd,
                "timeout": timeout,
                "max_output_bytes": max_output_bytes,
            }
        )
        return {
            "returncode": 0,
            "stdout": "[summary] dry-run complete",
            "stderr": "",
            "timed_out": False,
            "truncated": False,
            "elapsed_ms": 12,
        }

    monkeypatch.setattr(gdrive_index, "run_exec_guarded", fake_run_exec_guarded)
    saved_tools = dict(tool_registry._tools)
    try:
        yield {"root": tmp_path, "wrapper": wrapper, "calls": calls}
    finally:
        tool_registry._tools = saved_tools


@pytest.mark.asyncio
async def test_tool_terdaftar_dengan_schema_dan_kapabilitas_terbatas(gdrive_tool_env):
    assert "servers.core.tools.gdrive_index" in core_main.TOOL_MODULES

    tool = tool_registry.get_tool("gdrive_index_refresh")
    assert tool is not None
    params = {item.name: item for item in tool.tool_definition.parameters}
    assert set(params) == {"year", "dry_run", "timeout_sec"}
    assert params["dry_run"].default is True
    assert tool.tool_definition.idempotent is False
    assert core_main.TOOL_REQUIRED_CAPABILITY["gdrive_index_refresh"] == "admin_system"


@pytest.mark.asyncio
async def test_default_dry_run_uses_only_fixed_wrapper_and_is_guarded(gdrive_tool_env):
    result = await tool_registry.execute_tool("gdrive_index_refresh", {})

    assert result.success is True
    assert result.data["mode"] == "dry-run"
    assert result.data["returncode"] == 0
    assert result.data["_security_context"]["untrusted_external_data"] is True
    assert gdrive_tool_env["calls"] == [
        {
            "argv": [
                sys.executable,
                str(gdrive_tool_env["wrapper"]),
                "--year",
                "2026",
                "--timeout",
                "600",
                "--dry-run",
            ],
            "cwd": gdrive_tool_env["root"],
            "timeout": 610,
            "max_output_bytes": 1_048_576,
        }
    ]


@pytest.mark.asyncio
async def test_apply_harus_diminta_eksplisit_dan_hanya_mengubah_mode(gdrive_tool_env):
    result = await tool_registry.execute_tool(
        "gdrive_index_refresh",
        {"year": 2027, "dry_run": False, "timeout_sec": 45},
    )

    assert result.success is True
    assert result.data["mode"] == "apply"
    assert gdrive_tool_env["calls"][0]["argv"] == [
        sys.executable,
        str(gdrive_tool_env["wrapper"]),
        "--year",
        "2027",
        "--timeout",
        "45",
    ]
    assert gdrive_tool_env["calls"][0]["timeout"] == 55


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "payload",
    [
        {"year": True},
        {"year": 0},
        {"year": "2026"},
        {"dry_run": "false"},
        {"timeout_sec": True},
        {"timeout_sec": 601},
        {"script_path": "/tmp/other.py"},
        {"args": ["--year", "2026"]},
    ],
)
async def test_rejects_invalid_or_arbitrary_execution_inputs(gdrive_tool_env, payload):
    result = await tool_registry.execute_tool("gdrive_index_refresh", payload)

    assert result.success is False
    assert result.error_code == "ARGUMENT_NOT_ALLOWED"
    assert gdrive_tool_env["calls"] == []


@pytest.mark.asyncio
async def test_failure_and_timeout_are_reported_without_success_fallback(
    gdrive_tool_env, monkeypatch
):
    async def failed_run(*args, **kwargs):
        return {
            "returncode": 2,
            "stdout": "",
            "stderr": "Drive API unavailable",
            "timed_out": False,
            "truncated": False,
            "elapsed_ms": 25,
        }

    monkeypatch.setattr(gdrive_index, "run_exec_guarded", failed_run)
    failed = await tool_registry.execute_tool("gdrive_index_refresh", {})
    assert failed.success is False
    assert failed.error_code == "GENERATOR_FAILED"
    assert failed.context["stderr"] == "Drive API unavailable"

    async def timed_out_run(*args, **kwargs):
        return {
            "returncode": -9,
            "stdout": "",
            "stderr": "",
            "timed_out": True,
            "truncated": False,
            "elapsed_ms": 610_000,
        }

    monkeypatch.setattr(gdrive_index, "run_exec_guarded", timed_out_run)
    timed_out = await tool_registry.execute_tool("gdrive_index_refresh", {})
    assert timed_out.success is False
    assert timed_out.error_code == "SANDBOX_TIMEOUT"


@pytest.mark.asyncio
async def test_fallback_ke_wrapper_transisi_scripts_bila_apps_belum_ada(gdrive_tool_env):
    gdrive_tool_env["wrapper"].unlink()
    legacy = gdrive_tool_env["root"] / "scripts" / "run_gdrive_index.py"
    legacy.parent.mkdir(parents=True, exist_ok=True)
    legacy.write_text("# legacy transition wrapper\n", encoding="utf-8")

    result = await tool_registry.execute_tool("gdrive_index_refresh", {})

    assert result.success is True
    assert gdrive_tool_env["calls"][0]["argv"][1] == str(legacy)


@pytest.mark.asyncio
async def test_missing_fixed_wrapper_fails_closed(gdrive_tool_env):
    gdrive_tool_env["wrapper"].unlink()

    result = await tool_registry.execute_tool("gdrive_index_refresh", {})

    assert result.success is False
    assert result.error_code == "SCRIPT_NOT_CONFIGURED"
    assert gdrive_tool_env["calls"] == []
