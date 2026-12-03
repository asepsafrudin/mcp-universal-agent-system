"""Kontrak arsitektur & spesifikasi RED untuk tool dev MCP (TASK-345 Fase 1).

1. ``TestDevToolsContractDoc`` (aktif/hijau): menjaga kelengkapan dokumen kontrak
   ``docs/02-architecture/26-kontrak-tool-dev-mcp.md`` dan tautan navigasinya.
2. ``TestDevToolsPhase2Red`` & ``TestDevToolsPhase3Red``: ditandai
   ``@pytest.mark.xfail(strict=True)`` sesuai konvensi repo agar ``make test`` tidak
   rusak di ``main``, sekaligus terbukti RED saat dijalankan dengan ``--runxfail``
   dan otomatis gagal (``XPASS(strict)``) begitu Fase 2/3 diimplementasikan.
"""
from __future__ import annotations

import importlib
from pathlib import Path

import pytest

from servers.base import discover_tools, tool_registry

ROOT = Path(__file__).resolve().parents[2]
CONTRACT_DOC = ROOT / "docs" / "02-architecture" / "26-kontrak-tool-dev-mcp.md"
DOCS_INDEX = ROOT / "docs" / "README.md"
ARCH_INDEX = ROOT / "docs" / "02-architecture" / "README.md"

EXPECTED_DEV_TOOLS = ("run_tests", "run_lint", "apply_patch", "git_status", "git_commit")
EXPECTED_ERROR_CODES = (
    "TESTS_NOT_CONFIGURED",
    "SANDBOX_TIMEOUT",
    "PATCH_CONTEXT_MISMATCH",
    "PATH_NOT_ALLOWED",
    "SECRET_PATH",
    "ARGUMENT_NOT_ALLOWED",
    "CAPABILITY_DENIED",
)


@pytest.fixture
def isolated_core_registry(tmp_path, monkeypatch):
    """Pulihkan tool_registry global seusai tes & isolasi audit log ke tmp_path."""
    saved = dict(tool_registry._tools)
    try:
        dev_mod = importlib.import_module("servers.core.tools.dev_tasks")
        monkeypatch.setattr(dev_mod, "AUDIT_LOG_PATH", tmp_path / "devtools-audit.log")
    except ModuleNotFoundError:
        pass
    try:
        yield tool_registry
    finally:
        tool_registry._tools = saved


class TestDevToolsContractDoc:
    def test_dokumen_kontrak_ada_dan_ditautkan_dari_indeks(self) -> None:
        assert CONTRACT_DOC.is_file(), f"dokumen kontrak hilang: {CONTRACT_DOC}"
        docs_readme = DOCS_INDEX.read_text(encoding="utf-8")
        arch_readme = ARCH_INDEX.read_text(encoding="utf-8")
        assert "26-kontrak-tool-dev-mcp.md" in docs_readme
        assert "26-kontrak-tool-dev-mcp.md" in arch_readme

    def test_dokumen_memuat_lima_tool_dan_kode_error_wajib(self) -> None:
        text = CONTRACT_DOC.read_text(encoding="utf-8")
        for tool_name in EXPECTED_DEV_TOOLS:
            assert f"`{tool_name}`" in text, f"tool belum didefinisikan: {tool_name}"
        for code in EXPECTED_ERROR_CODES:
            assert f"`{code}`" in text, f"kode error belum didefinisikan: {code}"

    def test_dokumen_memuat_guard_batas_audit_dan_rbac(self) -> None:
        text = CONTRACT_DOC.read_text(encoding="utf-8")
        for token in (
            "shell=True",
            "run_exec_guarded",
            "1_048_576",
            "300",
            "logs/devtools-audit.log",
            "TOOL_REQUIRED_CAPABILITY",
            "admin_system",
            "dry_run",
            "--no-verify",
        ):
            assert token in text, f"klausa kontrak wajib hilang: {token}"


class TestDevToolsPhase2Red:
    @pytest.mark.asyncio
    async def test_modul_dev_tasks_terdaftar_tanpa_shell_true(
        self, isolated_core_registry
    ) -> None:
        from servers.core import main as core_main

        assert "servers.core.tools.dev_tasks" in core_main.TOOL_MODULES
        dev_mod = importlib.import_module("servers.core.tools.dev_tasks")
        source = Path(dev_mod.__file__).read_text(encoding="utf-8")
        assert "shell=True" not in source

        await discover_tools(["servers.core.tools.dev_tasks"])
        for name, expected_params in (
            ("run_tests", {"runner", "targets", "keyword", "cwd", "timeout_sec"}),
            ("run_lint", {"linter", "targets", "cwd", "timeout_sec"}),
        ):
            tool = isolated_core_registry.get_tool(name)
            assert tool is not None, f"tool {name} belum terdaftar"
            defn = tool.tool_definition
            assert defn.idempotent is True
            assert {p.name for p in defn.parameters} >= expected_params
            assert core_main.TOOL_REQUIRED_CAPABILITY.get(name) == "admin_system"

    @pytest.mark.asyncio
    async def test_run_tests_menolak_runner_asing_secret_dan_luar_workspace(
        self, isolated_core_registry
    ) -> None:
        await discover_tools(["servers.core.tools.dev_tasks"])

        bad_runner = await isolated_core_registry.execute_tool(
            "run_tests", {"runner": "bash"}
        )
        assert bad_runner.success is False
        assert bad_runner.error_code == "TESTS_NOT_CONFIGURED"

        secret_target = await isolated_core_registry.execute_tool(
            "run_tests", {"targets": ["config/env/.env.core"]}
        )
        assert secret_target.success is False
        assert secret_target.error_code == "SECRET_PATH"

        outside = await isolated_core_registry.execute_tool(
            "run_tests", {"targets": ["/etc/passwd"]}
        )
        assert outside.success is False
        assert outside.error_code == "PATH_NOT_ALLOWED"


@pytest.mark.xfail(
    strict=True,
    reason="TASK-345 Fase 1 (RED): apply_patch & git_status/git_commit diimplementasikan di Fase 3.",
)
class TestDevToolsPhase3Red:
    @pytest.mark.asyncio
    async def test_skema_patch_dan_git_beserta_default_dry_run(
        self, isolated_core_registry
    ) -> None:
        from servers.core import main as core_main

        await discover_tools(["servers.core.tools.dev_tasks"])
        patch_tool = isolated_core_registry.get_tool("apply_patch")
        assert patch_tool is not None
        assert patch_tool.tool_definition.idempotent is False
        params = {p.name: p for p in patch_tool.tool_definition.parameters}
        assert "patch" in params and params["patch"].required is True
        assert "dry_run" in params and params["dry_run"].default is True

        status_tool = isolated_core_registry.get_tool("git_status")
        commit_tool = isolated_core_registry.get_tool("git_commit")
        assert status_tool is not None and status_tool.tool_definition.idempotent is True
        assert commit_tool is not None and commit_tool.tool_definition.idempotent is False
        for name in ("apply_patch", "git_status", "git_commit"):
            assert core_main.TOOL_REQUIRED_CAPABILITY.get(name) == "admin_system"

    @pytest.mark.asyncio
    async def test_apply_patch_dan_git_commit_fail_closed(
        self, isolated_core_registry, tmp_path
    ) -> None:
        await discover_tools(["servers.core.tools.dev_tasks"])
        sample = tmp_path / "contoh.py"
        sample.write_text("x = 1\n", encoding="utf-8")
        bad_diff = (
            f"--- a/{sample.name}\n+++ b/{sample.name}\n"
            "@@ -1,1 +1,1 @@\n-baris_tidak_cocok\n+x = 2\n"
        )
        mismatch = await isolated_core_registry.execute_tool(
            "apply_patch", {"patch": bad_diff, "dry_run": False, "cwd": str(tmp_path)}
        )
        assert mismatch.success is False
        assert mismatch.error_code == "PATCH_CONTEXT_MISMATCH"
        assert sample.read_text(encoding="utf-8") == "x = 1\n"

        bad_msg = await isolated_core_registry.execute_tool(
            "git_commit", {"paths": ["README.md"], "message": "pesan bebas --no-verify"}
        )
        assert bad_msg.success is False
        assert bad_msg.error_code == "ARGUMENT_NOT_ALLOWED"
