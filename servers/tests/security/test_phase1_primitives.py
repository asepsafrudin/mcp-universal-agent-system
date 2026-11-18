"""Tes Fase 1B.1 — primitif keamanan bersama."""
import asyncio
import os
import time
from pathlib import Path

import pytest

from servers import security_primitives as sp
from servers.security_primitives import AccessMode


@pytest.fixture
def ws(tmp_path, monkeypatch):
    root = (tmp_path / "ws").resolve()
    (root / "config" / "env").mkdir(parents=True)
    (root / ".git" / "hooks").mkdir(parents=True)
    (root / "servers").mkdir()
    monkeypatch.setattr(sp, "WORKSPACE_ROOT", root)
    return root


def test_path_positive(ws):
    assert sp.resolve_safe_path(str(ws / "servers" / "a.py"))[1] == ""
    assert sp.resolve_safe_path(str(ws / "storage" / "reports" / "x.json"), AccessMode.WRITE)[1] == ""


@pytest.mark.parametrize("arg,code", [
    ("", "EMPTY_PATH"),
    ("a\x00b", "NUL_BYTE"),
    ("relative/x", "RELATIVE_PATH"),
    ("/etc/hostname", "SYSTEM_PATH"),
    ("/tmp_evil/x", "OUTSIDE_ALLOWED"),
])
def test_path_basic_negative(ws, arg, code):
    assert sp.resolve_safe_path(arg)[1] == code


def test_prefix_collision(ws, monkeypatch):
    monkeypatch.setattr(sp, "_TMP_ROOT", Path("/nonexistent_tmp"))
    assert sp.resolve_safe_path(str(ws) + "_leak/x")[1] == "OUTSIDE_ALLOWED"


@pytest.mark.parametrize("rel", ["config/env/.env.core", "sub/.env.local", ".git/config", "k/x.pem"])
def test_secret_paths(ws, rel):
    assert sp.resolve_safe_path(str(ws / rel))[1] == "SECRET_PATH"


@pytest.mark.parametrize("rel", [".git/hooks/pre-commit", ".venv/bin/pip", "storage/admin_data/x", "x/ltm_snapshots/y"])
def test_protected_write(ws, rel):
    assert sp.resolve_safe_path(str(ws / rel), AccessMode.WRITE)[1] == "PROTECTED_PATH"


def test_root_delete(ws):
    assert sp.resolve_safe_path(str(ws), AccessMode.DELETE)[1] == "ROOT_PATH"
    assert sp.resolve_safe_path("/tmp", AccessMode.DELETE)[1] == "ROOT_PATH"


def test_symlink_escape(ws, tmp_path):
    link = tmp_path / "lnk"
    link.symlink_to("/etc/hostname")
    assert sp.resolve_safe_path(str(link))[1] in {"SYSTEM_PATH", "OUTSIDE_ALLOWED"}


def test_recursive_delete_allowed(ws, monkeypatch):
    monkeypatch.setattr(sp, "_TMP_ROOT", Path("/tmp_x"))
    assert sp.is_recursive_delete_allowed(ws / "x" / "__pycache__")
    assert sp.is_recursive_delete_allowed(Path("/tmp_x/abc"))
    assert not sp.is_recursive_delete_allowed(Path("/tmp_x"))
    assert not sp.is_recursive_delete_allowed(ws / "servers")


def test_scrub():
    ghp = "ghp_" + "a" * 36
    s = sp.scrub_sensitive_data({"e": f"x {ghp} y", "l": ["password=hunter22", "postgres://u:pw123@h/db"]})
    assert ghp not in str(s) and "hunter22" not in str(s) and "pw123" not in str(s)
    assert "abc123secret" not in sp.scrub_sensitive_data("token=abc123secret")
    assert sp.scrub_sensitive_data("zzzzzzzz", extra_values=["zzzzzzzz"]) == "<REDACTED>"
    assert sp.scrub_sensitive_data(5) == 5


def test_coerce_bool():
    for v in (True, "true", "1", 1, "YES"):
        assert sp.coerce_bool(v) is True
    for v in ("false", "0", 0, "", "off"):
        assert sp.coerce_bool(v) is False
    assert sp.coerce_bool(None, default=True) is True
    for v in ("maybe", 2, [1]):
        with pytest.raises(ValueError):
            sp.coerce_bool(v)


def test_coerce_int():
    assert sp.coerce_int("20", default=1, min_value=1, max_value=500) == 20
    assert sp.coerce_int(10**9, default=1, min_value=1, max_value=500) == 500
    assert sp.coerce_int(None, default=7, min_value=1, max_value=9) == 7
    for v in (True, "abc", 1.5):
        with pytest.raises(ValueError):
            sp.coerce_int(v, default=1, min_value=1, max_value=9)


def test_run_exec_echo(tmp_path):
    r = asyncio.run(sp.run_exec_guarded(["echo", "hi"], cwd=tmp_path))
    assert r["returncode"] == 0 and r["stdout"].strip() == "hi" and not r["timed_out"]


def test_run_exec_timeout_killpg(tmp_path):
    t = time.monotonic()
    r = asyncio.run(sp.run_exec_guarded(["sleep", "30"], cwd=tmp_path, timeout=0.5))
    assert r["timed_out"] and time.monotonic() - t < 5


def test_run_exec_truncate_and_env(tmp_path, monkeypatch):
    monkeypatch.setenv("SECRET_X", "leakme")
    r = asyncio.run(sp.run_exec_guarded(["env"], cwd=tmp_path))
    assert "leakme" not in r["stdout"]
    r = asyncio.run(sp.run_exec_guarded(["head", "-c", "100000", "/dev/zero"], cwd=tmp_path, max_output_bytes=1000))
    assert r["truncated"] and len(r["stdout"]) == 1000
