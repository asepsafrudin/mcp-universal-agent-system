"""Tes Fase 1B.2 — CRIT-A01 (shell.py). Recorder wajib: tes negatif tidak boleh mengeksekusi apa pun."""
import asyncio

import pytest

from servers.core.tools import shell


@pytest.fixture
def recorder(monkeypatch):
    calls = []

    async def fake(argv, **kw):
        calls.append(list(argv))
        return {"returncode": 0, "stdout": "ok", "stderr": "", "timed_out": False, "truncated": False, "elapsed_ms": 1}

    monkeypatch.setattr(shell, "run_exec_guarded", fake)
    return calls


POSITIVE = [
    "ls -la /home/aseps/MCP/servers",
    "ls docs",
    "git status",
    "git log --oneline -n 5",
    "pip show httpx",
    "grep -rn TODO /home/aseps/MCP/servers",
    "pwd",
    "python3 --version",
    "uname -a",
]

NEGATIVE = [
    "ls & id", "ls\nid", "ls\rid", "cat ~/.ssh/id_rsa", "cat /etc/passwd",
    "cat /home/aseps/MCP/config/env/.env.core", "env", "git config --list",
    'python3 -c "print(1)"', "find . -exec rm {} +", "find /tmp -delete", "git reset --hard",
    "git clean -fdx", "git push --force", "git -c core.pager=id log",
    "git --upload-pack=x ls-remote ext::x", "git branch -D main", "git diff --output=/tmp/x",
    "pip install evilpkg", "grep -R x /home/aseps/MCP", "echo $HOME", "x" * 1100,
    "git show HEAD:config/env/.env.core", "git diff --no-index /etc/passwd /etc/hosts",
    "ls /etc", "cat /home/aseps/MCP/.git/config", "echo 'unterminated", "rm -rf /tmp/x", "",
]


@pytest.mark.parametrize("cmd", POSITIVE)
def test_positive_valid(cmd):
    ok, msg = shell._validate_command(cmd)
    assert ok, msg


def test_git_argv_hardened():
    ok, _, argv = shell._build_argv("git status")
    assert ok and "core.fsmonitor=" in argv and "core.hooksPath=/dev/null" in argv
    ok, _, argv = shell._build_argv("git log --oneline")
    assert "--no-ext-diff" in argv and "--no-textconv" in argv


def test_grep_recursive_excludes():
    ok, _, argv = shell._build_argv("grep -rn TODO /home/aseps/MCP/servers")
    assert ok and "--exclude=.env*" in argv and "--exclude-dir=.git" in argv and "--" in argv


@pytest.mark.parametrize("cmd", NEGATIVE)
def test_negative_never_executes(cmd, recorder):
    r = asyncio.run(shell._run_shell_impl(cmd))
    assert r["success"] is False and r["error_code"]
    assert recorder == []


def test_positive_executes_without_shell(recorder):
    r = asyncio.run(shell._run_shell_impl("git status"))
    assert r["success"] and len(recorder) == 1 and recorder[0][0].endswith("git")


def test_output_scrubbed(monkeypatch):
    async def fake(argv, **kw):
        return {"returncode": 0, "stdout": "origin https://u:ghp_" + "a" * 36 + "@github.com/x.git", "stderr": "",
                "timed_out": False, "truncated": False, "elapsed_ms": 1}
    monkeypatch.setattr(shell, "run_exec_guarded", fake)
    r = asyncio.run(shell._run_shell_impl("git remote -v"))
    assert "ghp_" not in r["stdout"]


def test_timeout_reported(monkeypatch):
    async def fake(argv, **kw):
        return {"returncode": None, "stdout": "", "stderr": "", "timed_out": True, "truncated": False, "elapsed_ms": 1}
    monkeypatch.setattr(shell, "run_exec_guarded", fake)
    r = asyncio.run(shell._run_shell_impl("pwd"))
    assert r["error_code"] == "COMMAND_TIMEOUT"


def test_real_pwd_executes():
    r = asyncio.run(shell._run_shell_impl("pwd"))
    assert r["success"] and r["stdout"] == str(shell.WORKSPACE_ROOT)


def test_compat_exports():
    assert "ls" in shell.ALLOWED_COMMANDS and "env" not in shell.ALLOWED_COMMANDS
    assert sorted(list(shell.ALLOWED_COMMANDS))
