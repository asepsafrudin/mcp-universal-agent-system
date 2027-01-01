"""Tes regresi jalur agen MAF & Smolagents orchestrator (TASK-345 Fase 4: G2, G3, G7).

Memastikan tanpa meluncurkan proses server nyata:
1. ``DynamicMCPRegistry`` mengarahkan stdio tool ke ``-m servers.stdio_runner <domain>``
   (bukan skrip monolit yang sudah dipensiunkan) dan melengkapi profil ``coding``.
2. ``tool_bindings.run_tests`` terhubung ke ``servers.core.tools.dev_tasks.RunTestsTool``
   (menutup G2 ``ModuleNotFoundError``).
3. ``tool_bindings.run_sandbox_command`` bebas ``shell=True`` dan didelegasikan ke guard
   ``servers.core.tools.shell`` (menutup G7).
4. Gate anti-regresi: tidak ada rujukan paket eksekusi monolit lama pada
   pohon ``servers/`` dan ``core/agent-framework/``.
"""
from __future__ import annotations

import ast
from pathlib import Path
from typing import Any, List

import pytest

from core.agent_framework import mcp_registry as reg_mod
from servers.orchestrator.workflows import tool_bindings

# Root repo diturunkan dari lokasi berkas agar tes portabel
# (CI memakai /home/runner/work/...). TASK-347 Fase E.
_REPO = str(Path(__file__).resolve().parents[2])

ROOT = Path(__file__).resolve().parents[2]
LEGACY_PATH_TOKEN = "/".join(("core", "mcp-unified"))
LEGACY_EXEC_TOKEN = ".".join(("execution", "tools"))


class _DummyStdioTool:
    """Pengganti ringan MCPStdioTool agar tes tidak pernah meluncurkan subprocess."""

    def __init__(self, **kwargs: Any) -> None:
        self.name = kwargs.get("name")
        self.command = kwargs.get("command")
        self.args = list(kwargs.get("args") or [])
        self.env = dict(kwargs.get("env") or {})
        self.allowed_tools = list(kwargs.get("allowed_tools") or [])
        self.description = kwargs.get("description", "")


class TestDynamicMcpRegistryModular:
    def test_modular_stdio_tool_menunjuk_stdio_runner(self, monkeypatch) -> None:
        monkeypatch.setattr(reg_mod, "MCPStdioTool", _DummyStdioTool)
        # Jalur fallback Python dipaksa agar tes tidak bergantung pada ada/tidaknya binary Rust.
        monkeypatch.setenv("MAF_MCP_RUNTIME", "python")
        registry = reg_mod.DynamicMCPRegistry(ROOT)

        tool = registry.get_modular_stdio_tool("core", allowed_tools=["read_file"])
        assert tool.name == "mcp-core"
        assert tool.args == ["-m", "servers.stdio_runner", "core"]
        assert tool.allowed_tools == ["read_file"]
        assert Path(tool.command).exists()

        with pytest.raises(ValueError):
            registry.get_modular_stdio_tool("domain_asing")

    def test_shim_unified_tetap_kompatibel_tanpa_path_mati(self, monkeypatch) -> None:
        monkeypatch.setattr(reg_mod, "MCPStdioTool", _DummyStdioTool)
        # Jalur fallback Python dipaksa agar tes tidak bergantung pada ada/tidaknya binary Rust.
        monkeypatch.setenv("MAF_MCP_RUNTIME", "python")
        registry = reg_mod.DynamicMCPRegistry(ROOT)

        shim = registry.get_unified_stdio_tool(allowed_tools=["read_file"])
        assert shim.name == "mcp-unified"
        assert shim.args == ["-m", "servers.stdio_runner", "core"]
        joined_args = " ".join(shim.args)
        assert "mcp_server.py" not in joined_args
        assert "scripts/run_mcp_unified_stdio.py" not in joined_args

    def test_profil_coding_memuat_primitif_file_shell_dan_test(self, monkeypatch) -> None:
        monkeypatch.setattr(reg_mod, "MCPStdioTool", _DummyStdioTool)
        # Jalur fallback Python dipaksa agar tes tidak bergantung pada ada/tidaknya binary Rust.
        monkeypatch.setenv("MAF_MCP_RUNTIME", "python")
        registry = reg_mod.DynamicMCPRegistry(ROOT)

        tools: List[_DummyStdioTool] = registry.get_tools_for_profile("coding")
        assert len(tools) >= 2
        gabungan_allow = {name for t in tools for name in t.allowed_tools}
        wajib = {"read_file", "write_file", "grep_files", "list_dir", "run_shell", "run_tests", "run_lint", "memory_search", "memory_save"}
        assert wajib.issubset(gabungan_allow), f"tool wajib hilang: {wajib - gabungan_allow}"
        for t in tools:
            # Sandbox Rust mcp-execution-engine (opsional, bila binary ada) bukan tool modular stdio_runner.
            if t.name == "mcp-execution-engine":
                assert t.args[0] == "--workspace"
                continue
            assert t.args[:2] == ["-m", "servers.stdio_runner"]

    def test_modular_stdio_tool_memakai_rust_hub_bila_tersedia(self, monkeypatch, tmp_path) -> None:
        """Pasca-cutover: domain di RUST_HUB_DOMAINS diarahkan ke binary mcp-rust-hub."""
        monkeypatch.setattr(reg_mod, "MCPStdioTool", _DummyStdioTool)
        monkeypatch.delenv("MAF_MCP_RUNTIME", raising=False)
        fake_bin = tmp_path / "mcp-rust-hub"
        fake_bin.write_text("")
        monkeypatch.setattr(reg_mod.DynamicMCPRegistry, "_rust_hub_bin", lambda self: fake_bin)
        registry = reg_mod.DynamicMCPRegistry(ROOT)

        tool = registry.get_modular_stdio_tool("core", allowed_tools=["read_file"])
        assert "core" in reg_mod.RUST_HUB_DOMAINS
        assert tool.command == str(fake_bin)
        assert tool.args == ["--module", "core", "--transport", "stdio"]

    def test_profil_gdrive_index_mengekspos_harness_tanpa_shell(self, monkeypatch) -> None:
        monkeypatch.setattr(reg_mod, "MCPStdioTool", _DummyStdioTool)
        registry = reg_mod.DynamicMCPRegistry(ROOT)

        tools: List[_DummyStdioTool] = registry.get_tools_for_profile("gdrive-index")
        allowed = {name for tool in tools for name in tool.allowed_tools}

        assert "gdrive_index_refresh" in allowed
        assert "gdrive_tree_refresh" in allowed
        assert "run_shell" not in allowed


class TestOrchestratorToolBindingsHardened:
    def test_tidak_ada_shell_true_di_tool_bindings(self) -> None:
        source = Path(tool_bindings.__file__).read_text(encoding="utf-8")
        tree = ast.parse(source)
        for node in ast.walk(tree):
            if isinstance(node, ast.keyword) and node.arg == "shell":
                assert not (isinstance(node.value, ast.Constant) and node.value.value is True), (
                    "shell=True dilarang di tool_bindings.py (G7)"
                )

    def test_run_sandbox_command_menolak_injeksi_dan_perintah_berbahaya(self) -> None:
        out_inject = tool_bindings.run_sandbox_command("echo halo; id")
        assert "ditolak" in out_inject.lower() or "forbidden" in out_inject.lower()

        out_secret = tool_bindings.run_sandbox_command("cat config/env/.env.core")
        assert "ditolak" in out_secret.lower() or "path_not_allowed" in out_secret.lower()

        out_ok = tool_bindings.run_sandbox_command("pwd")
        assert _REPO + "" in out_ok

    def test_run_tests_binding_memakai_dev_tasks_bukan_modul_mati(self, tmp_path, monkeypatch) -> None:
        from servers import security_primitives

        ws = tmp_path / "ws"
        ws.mkdir()
        (ws / "test_mini.py").write_text("def test_satu():\n    assert 2 * 2 == 4\n", encoding="utf-8")
        monkeypatch.setattr(security_primitives, "WORKSPACE_ROOT", ws)
        monkeypatch.setattr(tool_bindings, "_WORKSPACE_ROOT", ws)

        hasil = tool_bindings.run_tests(path="test_mini.py", framework="pytest")
        assert "No module named 'execution'" not in hasil
        assert "tidak tersedia" not in hasil.lower()
        assert "1 passed" in hasil


class TestAntiRegressionLegacyReferences:
    def test_nol_rujukan_execution_tools_dan_monolit_di_servers_dan_maf(self) -> None:
        pelanggaran: List[str] = []
        for base in (ROOT / "servers", ROOT / "core" / "agent-framework"):
            for path in base.rglob("*"):
                if not path.is_file() or "__pycache__" in path.parts or path.suffix == ".pyc":
                    continue
                # Abaikan berkas tes ini sendiri yang menyusun token secara terpisah.
                if path.resolve() == Path(__file__).resolve():
                    continue
                try:
                    text = path.read_text(encoding="utf-8")
                except UnicodeDecodeError:
                    continue
                if LEGACY_EXEC_TOKEN in text or LEGACY_PATH_TOKEN in text:
                    pelanggaran.append(str(path.relative_to(ROOT)))
        assert not pelanggaran, f"rujukan monolit/legacy ditemukan: {pelanggaran}"
