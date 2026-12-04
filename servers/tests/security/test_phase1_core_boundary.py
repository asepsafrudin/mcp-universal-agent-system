"""Tes Fase 1B.2 — CRIT-A01 (shell.py). Recorder wajib: tes negatif tidak boleh mengeksekusi apa pun."""
import asyncio
import importlib
from pathlib import Path

import pytest

from servers import security_primitives as sp
from servers.core.tools import file_list, file_ops, file_read, file_write, path_security, shell

# Root repo diturunkan dari lokasi berkas agar tes portabel
# (CI memakai /home/runner/work/...). TASK-347 Fase E.
_REPO = str(Path(__file__).resolve().parents[3])


@pytest.fixture
def recorder(monkeypatch):
    calls = []

    async def fake(argv, **kw):
        calls.append(list(argv))
        return {"returncode": 0, "stdout": "ok", "stderr": "", "timed_out": False, "truncated": False, "elapsed_ms": 1}

    monkeypatch.setattr(shell, "run_exec_guarded", fake)
    return calls


POSITIVE = [
    "ls -la " + _REPO + "/servers",
    "ls docs",
    "git status",
    "git log --oneline -n 5",
    "pip show httpx",
    "grep -rn TODO " + _REPO + "/servers",
    "pwd",
    "python3 --version",
    "uname -a",
]

NEGATIVE = [
    "ls & id", "ls\nid", "ls\rid", "cat ~/.ssh/id_rsa", "cat /etc/passwd",
    "cat " + _REPO + "/config/env/.env.core", "env", "git config --list",
    'python3 -c "print(1)"', "find . -exec rm {} +", "find /tmp -delete", "git reset --hard",
    "git clean -fdx", "git push --force", "git -c core.pager=id log",
    "git --upload-pack=x ls-remote ext::x", "git branch -D main", "git diff --output=/tmp/x",
    "pip install evilpkg", "grep -R x " + _REPO + "", "echo $HOME", "x" * 1100,
    "git show HEAD:config/env/.env.core", "git diff --no-index /etc/passwd /etc/hosts",
    "ls /etc", "cat " + _REPO + "/.git/config", "echo 'unterminated", "rm -rf /tmp/x", "",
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
    ok, _, argv = shell._build_argv("grep -rn TODO " + _REPO + "/servers")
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


# =====================  Fase 1B.3 — file tools  =====================



@pytest.fixture
def ws(tmp_path, monkeypatch):
    root = (tmp_path / "ws").resolve()
    for d in ("config/env", ".git/hooks", "servers", "sub", "storage/admin_data"):
        (root / d).mkdir(parents=True)
    (root / "config/env/.env.core").write_text("PASSWORD=x\n")
    (root / "sub/.env.local").write_text("PASSWORD=y\n")
    (root / "servers/a.py").write_text("def f():\n    pass\n")
    monkeypatch.setattr(sp, "WORKSPACE_ROOT", root)
    monkeypatch.setattr(sp, "_TMP_ROOT", tmp_path / "nonexistent_tmp")
    return root


def run(coro):
    return asyncio.run(coro)


def test_is_safe_path_delegator(ws):
    assert path_security.is_safe_path(str(ws / "servers/a.py"))
    assert not path_security.is_safe_path(str(ws) + "_leak/x")
    assert not path_security.is_safe_path(str(ws / "config/env/.env.core"))
    assert not path_security.is_safe_path(str(ws / ".git/hooks/x"), "write")
    assert not path_security.is_safe_path("relative/x")


def test_read_ok_and_secret_denied(ws):
    assert run(file_read.read_file_impl(str(ws / "servers/a.py")))["success"]
    r = run(file_read.read_file_impl(str(ws / "config/env/.env.core")))
    assert r["error_code"] == "SECRET_PATH"


def test_read_too_large(ws):
    big = ws / "big.txt"
    big.write_bytes(b"a" * (6 * 1024 * 1024))
    assert run(file_read.read_file_impl(str(big)))["error_code"] == "FILE_TOO_LARGE"


def test_write_ok_and_protected_denied(ws):
    assert run(file_write.write_file_impl(str(ws / "storage/reports/x.json"), "{}"))["success"]
    assert run(file_write.write_file_impl(str(ws / ".git/hooks/pre-commit"), "x"))["error_code"] == "PROTECTED_PATH"
    assert run(file_write.write_file_impl(str(ws / ".git/config"), "x"))["error_code"] == "SECRET_PATH"
    assert run(file_write.write_file_impl(str(ws / "storage/admin_data/x"), "x"))["error_code"] == "PROTECTED_PATH"
    assert run(file_write.write_file_impl(str(ws / "a.txt"), 123))["error_code"] == "INVALID_PARAMETER"


def test_write_refuses_symlink_final_component(ws, tmp_path):
    target = tmp_path / "outside.txt"
    target.write_text("orig")
    link = ws / "link.txt"
    link.symlink_to(target)
    r = run(file_write.write_file_impl(str(link), "pwn"))
    assert not r["success"] and target.read_text() == "orig"


def test_list_default_is_workspace(ws):
    r = run(file_list.list_dir_impl())
    assert r["success"] and r["path"] == str(ws)


def test_delete_root_and_protected(ws):
    assert run(file_ops.delete_file_impl(str(ws), True))["error_code"] == "ROOT_PATH"
    assert run(file_ops.delete_file_impl(str(ws / ".git"), True))["error_code"] == "PROTECTED_PATH"
    assert ws.exists() and (ws / ".git").exists()


def test_delete_recursive_requires_cache_location(ws):
    r = run(file_ops.delete_file_impl(str(ws / "servers"), True))
    assert r["error_code"] == "DESTRUCTIVE_OP_REQUIRES_CONFIRMATION" and (ws / "servers/a.py").exists()
    cache = ws / "x" / "__pycache__"
    cache.mkdir(parents=True)
    (cache / "m.pyc").write_text("1")
    assert run(file_ops.delete_file_impl(str(cache), True))["success"] and not cache.exists()


def test_delete_force_string_false_does_not_rmtree(ws):
    r = run(file_ops.delete_file_impl(str(ws / "servers"), "false"))
    assert r["error_code"] == "DIRECTORY_NOT_EMPTY" and (ws / "servers/a.py").exists()
    assert run(file_ops.delete_file_impl(str(ws / "servers"), "maybe"))["error_code"] == "INVALID_PARAMETER"


def test_delete_single_file_ok(ws):
    f = ws / "a.txt"
    f.write_text("x")
    assert run(file_ops.delete_file_impl(str(f)))["success"] and not f.exists()


def test_delete_symlink_removes_link_only(ws, tmp_path):
    target = tmp_path / "keep.txt"
    target.write_text("keep")
    link = ws / "l.txt"
    link.symlink_to(target)
    assert run(file_ops.delete_file_impl(str(link)))["success"]
    assert target.exists() and not link.exists()


def test_move_protected_and_inside_self(ws, tmp_path):
    assert run(file_ops.move_file_impl(str(ws / ".git"), str(tmp_path / "g")))["error_code"] == "PROTECTED_PATH"
    assert run(file_ops.move_file_impl(str(ws / "servers"), str(ws / "servers/sub")))["error_code"] == "INVALID_PARAMETER"


def test_copy_secret_denied_and_tree_skips_secrets(ws):
    assert run(file_ops.copy_file_impl(str(ws / "config/env/.env.core"), str(ws / "x.txt")))["error_code"] == "SECRET_PATH"
    r = run(file_ops.copy_file_impl(str(ws / "config"), str(ws / "copy")))
    assert r["success"] and not (ws / "copy/env/.env.core").exists()


def test_copy_preserves_symlink_not_target(ws, tmp_path):
    d = ws / "d"
    d.mkdir()
    (d / "lnk").symlink_to("/etc/hostname")
    assert run(file_ops.copy_file_impl(str(d), str(ws / "d2")))["success"]
    assert (ws / "d2/lnk").is_symlink()


def test_copy_ok(ws):
    assert run(file_ops.copy_file_impl(str(ws / "servers/a.py"), str(ws / "b.py")))["success"]


def test_grep_skips_secrets_symlink_big(ws, tmp_path):
    outside = tmp_path / "o.txt"
    outside.write_text("PASSWORD=z\n")
    (ws / "link.txt").symlink_to(outside)
    (ws / "big.txt").write_text("PASSWORD=" + "a" * (3 * 1024 * 1024))
    r = run(file_ops.grep_files_impl(str(ws), "PASSWORD"))
    assert r["success"] and r["total_matches"] == 0 and r["skipped_files"] >= 3


def test_grep_positive_and_limits(ws):
    r = run(file_ops.grep_files_impl(str(ws / "servers"), "def "))
    assert r["total_matches"] == 1
    (ws / "many.txt").write_text("hit\n" * 20)
    r = run(file_ops.grep_files_impl(str(ws), "hit", max_results=5))
    assert r["total_matches"] == 5 and r["truncated"]
    assert run(file_ops.grep_files_impl(str(ws), "hit", max_results=10**9))["success"]


def test_grep_invalid_params(ws):
    assert run(file_ops.grep_files_impl(str(ws), "("))["error_code"] == "INVALID_PATTERN"
    assert run(file_ops.grep_files_impl(str(ws), "x" * 600))["error_code"] == "INVALID_PATTERN"
    assert run(file_ops.grep_files_impl(str(ws), "x", max_results="abc"))["error_code"] == "INVALID_PARAMETER"
    assert run(file_ops.grep_files_impl(str(ws), "x", case_sensitive="maybe"))["error_code"] == "INVALID_PARAMETER"


# =====================  Fase 1B.5 — HTTP hardening  =====================
def _client(monkeypatch, token=None, hosts=None, origins=None):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    for k, v in (("MCP_API_TOKEN", token), ("MCP_ALLOWED_HOSTS", hosts), ("MCP_CORS_ORIGINS", origins)):
        if v is None:
            monkeypatch.delenv(k, raising=False)
        else:
            monkeypatch.setenv(k, v)
    app = FastAPI()

    @app.get("/health")
    async def health():
        return {"ok": True}

    @app.post("/tools/call")
    async def call():
        return {"called": True}

    sp.install_http_hardening(app, server_id="t")
    return TestClient(app, base_url="http://127.0.0.1")


def test_http_health_loopback_ok(monkeypatch):
    assert _client(monkeypatch).get("/health").status_code == 200


def test_http_evil_host_rejected(monkeypatch):
    r = _client(monkeypatch).get("/health", headers={"Host": "evil.example"})
    assert r.status_code == 400


def test_http_cors_preflight_denied(monkeypatch):
    r = _client(monkeypatch).options("/tools/call", headers={
        "Origin": "https://evil.example", "Access-Control-Request-Method": "POST"})
    assert "access-control-allow-origin" not in r.headers


def test_http_cors_allowlisted_origin(monkeypatch):
    r = _client(monkeypatch, origins="http://localhost:3000").options("/tools/call", headers={
        "Origin": "http://localhost:3000", "Access-Control-Request-Method": "POST"})
    assert r.headers.get("access-control-allow-origin") == "http://localhost:3000"
    assert "access-control-allow-credentials" not in r.headers


def test_http_token_required(monkeypatch):
    c = _client(monkeypatch, token="s3cr3t-token")
    assert c.post("/tools/call").status_code == 401
    assert c.post("/tools/call", headers={"Authorization": "Bearer wrong"}).status_code == 401
    assert c.post("/tools/call", headers={"Authorization": "Bearer s3cr3t-token"}).status_code == 200
    assert c.get("/health").status_code == 200


def test_http_no_token_configured_allows(monkeypatch):
    assert _client(monkeypatch).post("/tools/call").status_code == 200


def test_http_non_loopback_bind_requires_token_and_allowed_hosts(monkeypatch):
    from fastapi import FastAPI

    monkeypatch.setenv("MCP_BIND_HOST", "0.0.0.0")
    monkeypatch.setenv("MCP_ALLOWED_HOSTS", "mcp.example")
    monkeypatch.delenv("MCP_API_TOKEN", raising=False)
    with pytest.raises(RuntimeError, match="MCP_API_TOKEN"):
        sp.install_http_hardening(FastAPI(), server_id="remote")

    monkeypatch.setenv("MCP_API_TOKEN", "test-policy-token")
    monkeypatch.delenv("MCP_ALLOWED_HOSTS", raising=False)
    with pytest.raises(RuntimeError, match="MCP_ALLOWED_HOSTS"):
        sp.install_http_hardening(FastAPI(), server_id="remote")


def test_http_non_loopback_requires_token_for_routes_and_allows_configured_origin(monkeypatch):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    monkeypatch.setenv("MCP_BIND_HOST", "0.0.0.0")
    monkeypatch.setenv("MCP_API_TOKEN", "test-policy-token")
    monkeypatch.setenv("MCP_ALLOWED_HOSTS", "mcp.example")
    monkeypatch.setenv("MCP_CORS_ORIGINS", "https://ui.example")
    app = FastAPI()

    @app.get("/health")
    async def health():
        return {"ok": True}

    @app.get("/tools")
    async def tools():
        return {"tools": []}

    @app.post("/tools/call")
    async def call():
        return {"called": True}

    @app.patch("/records/1")
    async def update_record():
        return {"updated": True}

    sp.install_http_hardening(app, server_id="remote")
    client = TestClient(app, base_url="http://mcp.example")

    assert client.get("/health").status_code == 200
    assert client.get("/tools").status_code == 401
    assert client.post("/tools/call").status_code == 401
    auth = {"Authorization": "Bearer test-policy-token"}
    assert client.get("/tools", headers=auth).status_code == 200
    assert client.post("/tools/call", headers=auth).status_code == 200
    preflight = client.options(
        "/records/1",
        headers={
            "Origin": "https://ui.example",
            "Access-Control-Request-Method": "PATCH",
        },
    )
    assert preflight.headers.get("access-control-allow-origin") == "https://ui.example"
    assert "PATCH" in preflight.headers.get("access-control-allow-methods", "")
    assert "access-control-allow-credentials" not in preflight.headers


# =====================  Bind host aktual (argv uvicorn)  =====================
def test_effective_bind_host_prefers_env_then_argv(monkeypatch):
    monkeypatch.delenv("MCP_BIND_HOST", raising=False)
    monkeypatch.setattr("sys.argv", ["uvicorn", "servers.core.main:app", "--host", "0.0.0.0"])
    assert sp.effective_bind_host() == ("0.0.0.0", "argv")

    monkeypatch.setenv("MCP_BIND_HOST", "10.0.0.5")
    assert sp.effective_bind_host() == ("10.0.0.5", "env")

    monkeypatch.delenv("MCP_BIND_HOST", raising=False)
    monkeypatch.setattr("sys.argv", ["pytest", "-q"])
    assert sp.effective_bind_host() == ("127.0.0.1", "default")


def test_http_non_loopback_from_argv_requires_token(monkeypatch):
    """Unit yang bind 0.0.0.0 tanpa MCP_BIND_HOST tidak boleh lolos sebagai loopback."""
    from fastapi import FastAPI

    monkeypatch.delenv("MCP_BIND_HOST", raising=False)
    monkeypatch.delenv("MCP_API_TOKEN", raising=False)
    monkeypatch.setattr(
        "sys.argv",
        ["python", "-m", "uvicorn", "servers.core.main:app", "--host", "0.0.0.0"],
    )

    with pytest.raises(RuntimeError, match="MCP_API_TOKEN"):
        sp.install_http_hardening(FastAPI(), server_id="argv-remote")


def test_http_non_loopback_from_argv_protects_routes(monkeypatch):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    monkeypatch.delenv("MCP_BIND_HOST", raising=False)
    monkeypatch.setenv("MCP_API_TOKEN", "argv-token")
    monkeypatch.setenv("MCP_ALLOWED_HOSTS", "mcp.example")
    monkeypatch.setattr(
        "sys.argv",
        ["python", "-m", "uvicorn", "app:app", "--host=0.0.0.0"],
    )
    app = FastAPI()

    @app.get("/health/live")
    async def live():
        return {"status": "ok"}

    @app.get("/tools")
    async def tools():
        return {"tools": []}

    sp.install_http_hardening(app, server_id="argv-remote")
    client = TestClient(app, base_url="http://mcp.example")

    assert client.get("/health/live").status_code == 200
    assert client.get("/tools").status_code == 401
    auth = {"Authorization": "Bearer argv-token"}
    assert client.get("/tools", headers=auth).status_code == 200


def test_http_rejects_wildcard_cors_origin(monkeypatch):
    from fastapi import FastAPI

    monkeypatch.setenv("MCP_CORS_ORIGINS", "*")
    with pytest.raises(ValueError, match="wildcard"):
        sp.install_http_hardening(FastAPI(), server_id="wildcard")


@pytest.mark.parametrize(
    "module_name",
    [
        "servers.core.main",
        "servers.memory.main",
        "servers.knowledge.main",
        "servers.skills.main",
        "servers.document.main",
        "servers.bridge.main",
        "servers.decision.main",
        "servers.orchestrator.main",
        "servers.office.main",
        "servers.ula.main",
        "servers.legal.main",
    ],
)
def test_all_http_entrypoints_use_shared_hardening(module_name):
    from fastapi.middleware.cors import CORSMiddleware
    from starlette.middleware.trustedhost import TrustedHostMiddleware

    app = importlib.import_module(module_name).app
    middleware_by_class = {middleware.cls: middleware for middleware in app.user_middleware}

    assert CORSMiddleware in middleware_by_class
    assert TrustedHostMiddleware in middleware_by_class
    assert "*" not in middleware_by_class[CORSMiddleware].kwargs["allow_origins"]
    route_paths = {getattr(route, "path", None) for route in app.routes}
    assert "/health/live" in route_paths
    assert "/health/ready" in route_paths


def test_basetool_exception_scrubbed():
    from servers.base import BaseTool, ToolDefinition

    class Boom(BaseTool):
        @property
        def tool_definition(self):
            return ToolDefinition(name="boom", description="", parameters=[], returns="")

        async def execute(self, payload):
            raise RuntimeError("token=abc123secret failed")

    r = run(Boom()({}))
    assert r.error_code == "TOOL_EXCEPTION" and "abc123secret" not in r.error


def test_stdio_error_scrubbed_and_name_validated(monkeypatch):
    from servers import stdio_runner

    for bad in ("../etc", "core;x", "Core", "a" * 60):
        with pytest.raises(ValueError):
            stdio_runner._clean_server_name(bad)
    assert stdio_runner._clean_server_name("mcp-core-server") == "core"
    ghp = "ghp_" + "a" * 36
    assert ghp not in stdio_runner.scrub_sensitive_data(f"Error: {ghp}")


def test_core_app_wired(monkeypatch):
    from fastapi.testclient import TestClient

    monkeypatch.delenv("MCP_API_TOKEN", raising=False)
    from servers.core import main as core_main

    c = TestClient(core_main.app, base_url="http://127.0.0.1")
    assert c.get("/health").status_code == 200
    assert c.get("/health", headers={"Host": "evil.example"}).status_code == 400
    r = c.post("/messages/", json={"jsonrpc": "2.0", "id": 1, "method": "tools/call",
                                   "params": {"name": "nope", "arguments": {}}})
    assert r.status_code == 200 and "error" in r.json()["result"]
