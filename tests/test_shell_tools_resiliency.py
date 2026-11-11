"""
test_shell_tools_resiliency.py
------------------------------
Regresi untuk defect `run_shell` MCP yang membuat agent "kehilangan sinyal":

1. cwd harus workspace, bukan cwd client (VS Code dir).
2. stdin child tidak boleh mewarisi pipa JSON-RPC (perintah pembaca stdin
   tidak boleh menggantung / mencuri request).
3. Perintah berlapis (`|`, `&&`) didukung dan divalidasi per-segmen.
4. Timeout membunuh seluruh process group, tanpa proses sisa.
5. Output dipotong agar payload JSON-RPC tidak meledak.
"""

import asyncio
import sys
import time
from pathlib import Path

CORE_PATH = Path("/home/aseps/MCP/core/mcp-unified")
if str(CORE_PATH) not in sys.path:
    sys.path.insert(0, str(CORE_PATH))

from utils.process_guard import ProcessGuard  # noqa: E402
from execution.tools import shell_tools  # noqa: E402


class TestWorkingDirectory:
    def test_resolve_cwd_is_workspace(self):
        assert shell_tools.resolve_cwd() == str(shell_tools.WORKSPACE_ROOT)
        assert shell_tools.WORKSPACE_ROOT.is_dir()

    def test_run_shell_reports_workspace_cwd(self):
        result = asyncio.run(shell_tools._run_shell_impl("pwd"))
        assert result["success"] is True
        assert result["cwd"] == str(shell_tools.WORKSPACE_ROOT)
        assert result["stdout"] == str(shell_tools.WORKSPACE_ROOT)


class TestStdinIsolation:
    def test_process_guard_does_not_inherit_stdin(self):
        start = time.time()
        result = ProcessGuard.run_sync(["cat"], timeout=3.0)
        elapsed = time.time() - start
        assert result.timed_out is False
        assert elapsed < 2.0
        assert result.stdout == ""

    def test_run_shell_cat_does_not_hang(self):
        start = time.time()
        result = asyncio.run(shell_tools._run_shell_impl("cat", timeout_seconds=3))
        elapsed = time.time() - start
        assert result.get("timed_out") is not True
        assert elapsed < 2.0


class TestPipelineSupport:
    def test_split_pipeline_basic(self):
        segments, separators = shell_tools._split_pipeline("ls -la | grep python")
        assert segments == ["ls -la", "grep python"]
        assert separators == ["|"]

    def test_split_pipeline_and_chain(self):
        segments, separators = shell_tools._split_pipeline("cd docs && ls | grep x")
        assert segments == ["cd docs", "ls", "grep x"]
        assert separators == ["&&", "|"]

    def test_split_pipeline_quote_aware(self):
        segments, _ = shell_tools._split_pipeline('grep "a|b" file.txt | cat')
        assert segments == ['grep "a|b" file.txt', "cat"]

    def test_split_pipeline_unbalanced_quote_rejected(self):
        assert shell_tools._split_pipeline('grep "a | cat') is None

    def test_validate_line_accepts_whitelisted_pipeline(self):
        ok, err = shell_tools._validate_command_line("ls | grep docs")
        assert ok is True, err

    def test_validate_line_accepts_and_chain(self):
        ok, err = shell_tools._validate_command_line("echo satu && echo dua")
        assert ok is True, err

    def test_validate_line_rejects_injection(self):
        for command in [
            "ls; rm -rf /",
            "echo hi > out.txt",
            "echo `whoami`",
            "echo $(whoami)",
            "ls &",
            "echo hi\nrm -rf /",
        ]:
            ok, _ = shell_tools._validate_command_line(command)
            assert ok is False, f"harus ditolak: {command!r}"

    def test_validate_line_rejects_non_whitelisted_segment(self):
        ok, err = shell_tools._validate_command_line("ls | bash")
        assert ok is False
        assert "whitelist" in err

    def test_run_shell_pipeline_executes(self):
        result = asyncio.run(
            shell_tools._run_shell_impl("echo satu && echo dua | grep dua")
        )
        assert result["success"] is True
        assert "dua" in result["stdout"]


class TestTimeoutAndProcessGroup:
    def test_timeout_kills_pipeline_process_group(self):
        start = time.time()
        result = ProcessGuard.run_sync(
            ["bash", "-c", "sleep 30 | cat"], timeout=0.5
        )
        elapsed = time.time() - start
        assert result.timed_out is True
        assert result.success is False
        assert elapsed < 3.0

    def test_run_shell_returns_timed_out_flag(self):
        result = asyncio.run(
            shell_tools._run_shell_impl("grep -rn zzz /home/aseps/MCP", timeout_seconds=1)
        )
        if result.get("timed_out"):
            assert result["success"] is False
            assert "timed out" in result["error"]
        else:
            assert "returncode" in result


class TestOutputTruncation:
    def test_truncate_short_text_untouched(self):
        assert shell_tools._truncate("halo") == "halo"

    def test_truncate_long_text_marked(self):
        payload = "x" * (shell_tools.MAX_OUTPUT_BYTES + 5000)
        truncated = shell_tools._truncate(payload)
        assert len(truncated) < len(payload)
        assert truncated.endswith("...")
        assert "OUTPUT DIPOTONG" in truncated
