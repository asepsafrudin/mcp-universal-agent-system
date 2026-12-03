"""Perkakas siklus koding terproteksi di MCP Core Server (TASK-345 Fase 2).

Menyediakan ``run_tests`` dan ``run_lint`` tanpa shell (``run_exec_guarded``),
validasi path kanonik (``resolve_safe_path``), redaksi secret mutlak, serta
jejak audit deterministik JSONL di ``logs/devtools-audit.log``.
"""
from __future__ import annotations

import asyncio
from datetime import datetime, timezone
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import sys
from typing import Any, Dict, List, Optional, Sequence, Tuple

from servers import security_primitives
from servers.core.tools.base import BaseTool, ToolDefinition, ToolParameter, ToolResult, register_tool
from servers.security_primitives import AccessMode, current_request_id, run_exec_guarded, scrub_sensitive_data

MAX_DEV_TIMEOUT = 300
MAX_OUTPUT_BYTES = 1_048_576
MAX_TARGETS = 50
ALLOWED_RUNNERS = frozenset({"pytest", "npm_test"})
ALLOWED_LINTERS = frozenset({"ruff"})
_KEYWORD_RE = re.compile(r"^[A-Za-z0-9_ ()\[\].-]{1,120}$")
_NODEID_REST_RE = re.compile(r"^[A-Za-z0-9_:\[\].-]{1,200}$")

AUDIT_LOG_PATH: Optional[Path] = None


def _audit_file() -> Path:
    return AUDIT_LOG_PATH or (security_primitives.WORKSPACE_ROOT / "logs" / "devtools-audit.log")


def _write_audit_sync(path: Path, record: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    line = json.dumps(scrub_sensitive_data(record), ensure_ascii=False, separators=(",", ":"))
    with path.open("a", encoding="utf-8") as fh:
        fh.write(line + "\n")


async def _record_audit(
    tool: str, cwd: str, targets_count: int, success: bool,
    returncode: Optional[int] = None, error_code: Optional[str] = None,
    elapsed_ms: int = 0, dry_run: Optional[bool] = None,
) -> None:
    rec = {
        "ts": datetime.now(timezone.utc).isoformat(), "request_id": current_request_id(),
        "tool": tool, "caller": "local", "cwd": cwd, "targets_count": targets_count,
        "dry_run": dry_run, "returncode": returncode, "success": success,
        "error_code": error_code, "elapsed_ms": elapsed_ms,
    }
    try:
        await asyncio.to_thread(_write_audit_sync, _audit_file(), rec)
    except OSError:
        pass


async def _fail(tool: str, cwd: str, count: int, code: str, detail: str, elapsed_ms: int = 0) -> ToolResult:
    await _record_audit(tool, cwd, count, False, error_code=code, elapsed_ms=elapsed_ms)
    return ToolResult.failure(f"{code}: {detail}", code)


def _map_path_err(code: str) -> str:
    return "SECRET_PATH" if code == "SECRET_PATH" else "PATH_NOT_ALLOWED"


def _resolve_cwd(raw_cwd: Any) -> Tuple[Optional[Path], str]:
    ws = security_primitives.WORKSPACE_ROOT
    if raw_cwd is None or (isinstance(raw_cwd, str) and not raw_cwd.strip()):
        cand = str(ws)
    elif isinstance(raw_cwd, str):
        cand = raw_cwd if os.path.isabs(raw_cwd) else str(ws / raw_cwd)
    else:
        return None, "ARGUMENT_NOT_ALLOWED"
    resolved, err = security_primitives.resolve_safe_path(cand, AccessMode.READ)
    if resolved is None:
        return None, _map_path_err(err)
    return (resolved, "") if resolved.is_dir() else (None, "PATH_NOT_ALLOWED")


def _parse_timeout(raw_timeout: Any, default: int) -> Tuple[Optional[int], str]:
    if raw_timeout is None:
        return default, ""
    if isinstance(raw_timeout, bool) or not isinstance(raw_timeout, int):
        return None, "ARGUMENT_NOT_ALLOWED"
    return (raw_timeout, "") if 1 <= raw_timeout <= MAX_DEV_TIMEOUT else (None, "ARGUMENT_NOT_ALLOWED")


def _resolve_targets(
    raw_targets: Any, *, default_targets: Sequence[str], cwd: Path,
    allow_nodeid: bool, allow_empty: bool = False,
) -> Tuple[Optional[List[str]], str]:
    items = list(default_targets) if raw_targets is None else raw_targets
    if not isinstance(items, list) or len(items) > MAX_TARGETS:
        return None, "ARGUMENT_NOT_ALLOWED"
    if not items:
        return ([], "") if allow_empty else (None, "ARGUMENT_NOT_ALLOWED")
    out: List[str] = []
    for item in items:
        if not isinstance(item, str) or not item.strip() or item.lstrip().startswith("-"):
            return None, "ARGUMENT_NOT_ALLOWED"
        path_part, sep, node_rest = item.strip().partition("::")
        if sep and (not allow_nodeid or not _NODEID_REST_RE.fullmatch(node_rest)):
            return None, "ARGUMENT_NOT_ALLOWED"
        cand = path_part if os.path.isabs(path_part) else str(cwd / path_part)
        resolved, err = security_primitives.resolve_safe_path(cand, AccessMode.READ)
        if resolved is None:
            return None, _map_path_err(err)
        if not resolved.exists():
            return None, "PATH_NOT_ALLOWED"
        out.append(f"{resolved}::{node_rest}" if sep else str(resolved))
    return out, ""


def _build_pytest_argv(targets: Sequence[str], keyword: str) -> Tuple[Optional[List[str]], str]:
    if importlib.util.find_spec("pytest") is None:
        return None, "TESTS_NOT_CONFIGURED"
    argv = [sys.executable, "-m", "pytest", "-q", "--no-header"]
    return ([*argv, "-k", keyword, "--", *targets] if keyword else [*argv, "--", *targets]), ""


def _build_npm_test_argv(cwd: Path) -> Tuple[Optional[List[str]], str]:
    npm_bin, pkg_path = shutil.which("npm"), cwd / "package.json"
    if not npm_bin or not pkg_path.is_file():
        return None, "TESTS_NOT_CONFIGURED"
    try:
        pkg = json.loads(pkg_path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None, "TESTS_NOT_CONFIGURED"
    scripts = pkg.get("scripts") if isinstance(pkg, dict) else None
    if not isinstance(scripts, dict) or not str(scripts.get("test") or "").strip():
        return None, "TESTS_NOT_CONFIGURED"
    return [npm_bin, "test", "--silent"], ""


def _build_ruff_argv(targets: Sequence[str]) -> Tuple[Optional[List[str]], str]:
    if importlib.util.find_spec("ruff") is not None:
        base = [sys.executable, "-m", "ruff"]
    elif shutil.which("ruff"):
        base = [str(shutil.which("ruff"))]
    else:
        return None, "TESTS_NOT_CONFIGURED"
    return [*base, "check", "--output-format", "concise", "--", *targets], ""


async def _run_and_report(
    tool: str, label_key: str, label_val: str, ok_key: str, argv: List[str], cwd: Path, count: int, timeout_sec: int
) -> ToolResult:
    res = await run_exec_guarded(argv, cwd=cwd, timeout=float(timeout_sec), max_output_bytes=MAX_OUTPUT_BYTES)
    if res["timed_out"]:
        return await _fail(tool, str(cwd), count, "SANDBOX_TIMEOUT", f"melebihi {timeout_sec} detik", res["elapsed_ms"])
    await _record_audit(tool, str(cwd), count, True, returncode=res["returncode"], elapsed_ms=res["elapsed_ms"])
    return ToolResult.success({
        label_key: label_val, "argv": argv, "cwd": str(cwd), "returncode": res["returncode"],
        ok_key: res["returncode"] == 0, "stdout": scrub_sensitive_data(res["stdout"]),
        "stderr": scrub_sensitive_data(res["stderr"]), "truncated": bool(res["truncated"]),
        "elapsed_ms": res["elapsed_ms"],
    })


@register_tool
class RunTestsTool(BaseTool):
    """Jalankan test suite terisolasi tanpa shell."""

    @property
    def tool_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="run_tests",
            description="Menjalankan suite pengujian (pytest atau npm_test) secara aman tanpa shell",
            parameters=[
                ToolParameter("runner", "string", "Runner uji: pytest atau npm_test", required=False, default="pytest"),
                ToolParameter("targets", "array", "Daftar berkas/direktori uji di dalam workspace", required=False, default=["shared/tests", "servers"]),
                ToolParameter("keyword", "string", "Ekspresi filter -k untuk pytest", required=False, default=""),
                ToolParameter("cwd", "string", "Direktori kerja di bawah workspace", required=False, default=None),
                ToolParameter("timeout_sec", "integer", "Batas waktu detik (1..300)", required=False, default=120),
            ],
            returns="Dict dengan returncode, passed_run, stdout, stderr, truncated, elapsed_ms",
            idempotent=True,
        )

    async def execute(self, payload: Dict[str, Any]) -> ToolResult:
        runner = payload.get("runner", "pytest")
        if not isinstance(runner, str) or runner not in ALLOWED_RUNNERS:
            return await _fail("run_tests", "", 0, "TESTS_NOT_CONFIGURED", f"runner tidak didukung: {runner!r}")
        cwd, err = _resolve_cwd(payload.get("cwd"))
        if cwd is None:
            return await _fail("run_tests", str(payload.get("cwd") or ""), 0, err, "cwd tidak diizinkan")
        timeout_sec, err = _parse_timeout(payload.get("timeout_sec"), 120)
        if timeout_sec is None:
            return await _fail("run_tests", str(cwd), 0, err, f"timeout_sec wajib integer 1..{MAX_DEV_TIMEOUT}")

        raw_kw = "" if payload.get("keyword") is None else payload.get("keyword")
        if not isinstance(raw_kw, str):
            return await _fail("run_tests", str(cwd), 0, "ARGUMENT_NOT_ALLOWED", "keyword harus string")
        keyword = raw_kw.strip()
        if keyword and (keyword.startswith("-") or not _KEYWORD_RE.fullmatch(keyword) or runner != "pytest"):
            return await _fail("run_tests", str(cwd), 0, "ARGUMENT_NOT_ALLOWED", "keyword tidak diizinkan")

        is_npm = runner == "npm_test"
        if is_npm and payload.get("targets") not in (None, []):
            return await _fail("run_tests", str(cwd), 0, "ARGUMENT_NOT_ALLOWED", "npm_test tidak menerima targets")
        targets, err = _resolve_targets(
            payload.get("targets"), default_targets=() if is_npm else ("shared/tests", "servers"),
            cwd=cwd, allow_nodeid=not is_npm, allow_empty=is_npm,
        )
        if targets is None:
            return await _fail("run_tests", str(cwd), 0, err, "target uji ditolak")
        argv, err = _build_npm_test_argv(cwd) if is_npm else _build_pytest_argv(targets, keyword)
        if argv is None:
            return await _fail("run_tests", str(cwd), len(targets), err, f"runner {runner} belum terkonfigurasi")
        return await _run_and_report("run_tests", "runner", runner, "passed_run", argv, cwd, len(targets), timeout_sec)


@register_tool
class RunLintTool(BaseTool):
    """Jalankan pemeriksaan statis linter read-only tanpa shell."""

    @property
    def tool_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="run_lint",
            description="Menjalankan linter statis read-only (ruff check tanpa --fix) secara aman",
            parameters=[
                ToolParameter("linter", "string", "Linter statis: ruff", required=False, default="ruff"),
                ToolParameter("targets", "array", "Daftar berkas/direktori kode di dalam workspace", required=False, default=["shared", "servers"]),
                ToolParameter("cwd", "string", "Direktori kerja di bawah workspace", required=False, default=None),
                ToolParameter("timeout_sec", "integer", "Batas waktu detik (1..300)", required=False, default=60),
            ],
            returns="Dict dengan returncode, clean, stdout, stderr, truncated, elapsed_ms",
            idempotent=True,
        )

    async def execute(self, payload: Dict[str, Any]) -> ToolResult:
        linter = payload.get("linter", "ruff")
        if not isinstance(linter, str) or linter not in ALLOWED_LINTERS:
            return await _fail("run_lint", "", 0, "TESTS_NOT_CONFIGURED", f"linter tidak didukung: {linter!r}")
        cwd, err = _resolve_cwd(payload.get("cwd"))
        if cwd is None:
            return await _fail("run_lint", str(payload.get("cwd") or ""), 0, err, "cwd tidak diizinkan")
        timeout_sec, err = _parse_timeout(payload.get("timeout_sec"), 60)
        if timeout_sec is None:
            return await _fail("run_lint", str(cwd), 0, err, f"timeout_sec wajib integer 1..{MAX_DEV_TIMEOUT}")
        targets, err = _resolve_targets(payload.get("targets"), default_targets=("shared", "servers"), cwd=cwd, allow_nodeid=False)
        if targets is None:
            return await _fail("run_lint", str(cwd), 0, err, "target lint ditolak")
        argv, err = _build_ruff_argv(targets)
        if argv is None:
            return await _fail("run_lint", str(cwd), len(targets), err, f"linter {linter} belum terkonfigurasi")
        return await _run_and_report("run_lint", "linter", linter, "clean", argv, cwd, len(targets), timeout_sec)
