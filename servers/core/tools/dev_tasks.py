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
import tempfile
from typing import Any, Dict, List, Optional, Sequence, Tuple

from servers import security_primitives
from servers.core.tools.base import BaseTool, ToolDefinition, ToolParameter, ToolResult, register_tool
from servers.security_primitives import (
    AccessMode, coerce_bool, current_request_id, run_exec_guarded, scrub_sensitive_data,
)

MAX_DEV_TIMEOUT = 300
MAX_OUTPUT_BYTES = 1_048_576
MAX_TARGETS = 50
MAX_PATCH_BYTES = 262_144
MAX_PATCH_FILES = 20
MAX_COMMIT_PATHS = 50
ALLOWED_RUNNERS = frozenset({"pytest", "npm_test"})
ALLOWED_LINTERS = frozenset({"ruff"})
_KEYWORD_RE = re.compile(r"^[A-Za-z0-9_ ()\[\].-]{1,120}$")
_NODEID_REST_RE = re.compile(r"^[A-Za-z0-9_:\[\].-]{1,200}$")
_HUNK_RE = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")
_COMMIT_MSG_RE = re.compile(r"^(feat|fix|docs|test|refactor|chore|perf|ci|build|security)\([a-z0-9._/-]+\): .{5,120}$")
_AHEAD_RE = re.compile(r"\bahead (\d+)\b")
_BEHIND_RE = re.compile(r"\bbehind (\d+)\b")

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


async def _fail(
    tool: str, cwd: str, count: int, code: str, detail: str,
    elapsed_ms: int = 0, dry_run: Optional[bool] = None,
) -> ToolResult:
    await _record_audit(tool, cwd, count, False, error_code=code, elapsed_ms=elapsed_ms, dry_run=dry_run)
    return ToolResult.failure(f"{code}: {detail}", code)


def _map_path_err(code: str) -> str:
    return "SECRET_PATH" if code == "SECRET_PATH" else "PATH_NOT_ALLOWED"


def _resolve_cwd(raw_cwd: Any, mode: AccessMode = AccessMode.READ) -> Tuple[Optional[Path], str]:
    ws = security_primitives.WORKSPACE_ROOT
    if raw_cwd is None or (isinstance(raw_cwd, str) and not raw_cwd.strip()):
        cand = str(ws)
    elif isinstance(raw_cwd, str):
        cand = raw_cwd if os.path.isabs(raw_cwd) else str(ws / raw_cwd)
    else:
        return None, "ARGUMENT_NOT_ALLOWED"
    resolved, err = security_primitives.resolve_safe_path(cand, mode)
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


def _validate_patch_relpath(rel: str, cwd: Path) -> Tuple[Optional[str], str]:
    if not rel or rel.startswith(("/", '"', "'")) or "\\" in rel or any(ord(c) < 32 for c in rel):
        return None, "PATH_NOT_ALLOWED"
    parts = Path(rel).parts
    if not parts or ".." in parts or "." in parts:
        return None, "PATH_NOT_ALLOWED"
    cur = cwd
    for seg in parts:
        cur = cur / seg
        if cur.is_symlink():
            return None, "PATH_NOT_ALLOWED"
    resolved, err = security_primitives.resolve_safe_path(str(cwd / rel), AccessMode.WRITE)
    if resolved is None:
        return None, _map_path_err(err)
    if not resolved.is_relative_to(cwd):
        return None, "PATH_NOT_ALLOWED"
    return str(Path(*parts)), ""


def _parse_patch(patch_text: Any, cwd: Path) -> Tuple[Optional[Tuple[List[str], int, int]], str]:
    if not isinstance(patch_text, str) or not patch_text.strip() or "\x00" in patch_text:
        return None, "PATCH_CONTEXT_MISMATCH"
    if len(patch_text.encode("utf-8")) > MAX_PATCH_BYTES:
        return None, "ARGUMENT_NOT_ALLOWED"

    srcs: List[str] = []
    dsts: List[str] = []
    extra_rels: List[str] = []
    hunks = 0
    rem_old = rem_new = 0

    for line in patch_text.splitlines():
        if rem_old > 0 or rem_new > 0:
            if line.startswith(" ") and rem_old > 0 and rem_new > 0:
                rem_old -= 1
                rem_new -= 1
            elif line.startswith("-") and rem_old > 0:
                rem_old -= 1
            elif line.startswith("+") and rem_new > 0:
                rem_new -= 1
            elif line.startswith("\\"):
                continue
            else:
                return None, "PATCH_CONTEXT_MISMATCH"
            continue

        if line.startswith(("GIT binary patch", "Binary files ")):
            return None, "PATCH_CONTEXT_MISMATCH"
        if line.startswith(("new mode 120000", "old mode 120000", "new file mode 120000", "deleted file mode 120000")):
            return None, "PATH_NOT_ALLOWED"
        for prefix in ("rename from ", "rename to ", "copy from ", "copy to "):
            if line.startswith(prefix):
                extra_rels.append(line[len(prefix):].strip())
        if line.startswith("--- "):
            srcs.append(line[4:].split("\t", 1)[0].strip())
        elif line.startswith("+++ "):
            dsts.append(line[4:].split("\t", 1)[0].strip())
        elif line.startswith("@@ "):
            m = _HUNK_RE.match(line)
            if not m:
                return None, "PATCH_CONTEXT_MISMATCH"
            rem_old = int(m.group(2)) if m.group(2) is not None else 1
            rem_new = int(m.group(4)) if m.group(4) is not None else 1
            hunks += 1

    if rem_old != 0 or rem_new != 0 or len(srcs) != len(dsts) or (not srcs and not extra_rels) or hunks == 0:
        return None, "PATCH_CONTEXT_MISMATCH"

    non_null_s = [p for p in srcs if p != "/dev/null"]
    non_null_d = [p for p in dsts if p != "/dev/null"]
    if not non_null_s and not non_null_d and not extra_rels:
        return None, "PATCH_CONTEXT_MISMATCH"

    ab_prefixed = all(p.startswith("a/") for p in non_null_s) and all(p.startswith("b/") for p in non_null_d)
    strip_level = 1 if ab_prefixed else 0
    raw_rels = [p[2:] if strip_level else p for p in (*non_null_s, *non_null_d)] + extra_rels

    seen: List[str] = []
    for rel in raw_rels:
        clean_rel, err = _validate_patch_relpath(rel, cwd)
        if clean_rel is None:
            return None, err
        if clean_rel not in seen:
            seen.append(clean_rel)
    if len(seen) > MAX_PATCH_FILES:
        return None, "ARGUMENT_NOT_ALLOWED"
    return (seen, hunks, strip_level), ""


@register_tool
class ApplyPatchTool(BaseTool):
    """Terapkan unified diff secara atomik dengan dry-run default."""

    @property
    def tool_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="apply_patch",
            description="Memvalidasi atau menerapkan unified diff di dalam workspace (dry_run=True secara bawaan)",
            parameters=[
                ToolParameter("patch", "string", "Isi unified diff (maks 256 KiB, maks 20 berkas)", required=True),
                ToolParameter("dry_run", "boolean", "Hanya periksa tanpa menulis berkas bila True", required=False, default=True),
                ToolParameter("cwd", "string", "Direktori kerja target di bawah workspace", required=False, default=None),
            ],
            returns="Dict dengan dry_run, applied, files_changed, hunks",
            idempotent=False,
        )

    async def execute(self, payload: Dict[str, Any]) -> ToolResult:
        try:
            dry_run = coerce_bool(payload.get("dry_run"), default=True)
        except ValueError:
            return await _fail("apply_patch", "", 0, "ARGUMENT_NOT_ALLOWED", "dry_run wajib boolean")

        cwd, err = _resolve_cwd(payload.get("cwd"), AccessMode.WRITE)
        if cwd is None:
            return await _fail("apply_patch", str(payload.get("cwd") or ""), 0, err, "cwd tidak diizinkan", dry_run=dry_run)

        parsed, err = _parse_patch(payload.get("patch"), cwd)
        if parsed is None:
            return await _fail("apply_patch", str(cwd), 0, err, "patch ditolak saat validasi header/hunk", dry_run=dry_run)
        files_changed, hunks, strip_level = parsed

        git_bin = shutil.which("git")
        if not git_bin:
            return await _fail("apply_patch", str(cwd), len(files_changed), "TESTS_NOT_CONFIGURED", "git tidak tersedia", dry_run=dry_run)

        patch_str = str(payload["patch"])
        if not patch_str.endswith("\n"):
            patch_str += "\n"

        tmp_fd, tmp_name = tempfile.mkstemp(prefix="mcp_patch_", suffix=".diff")
        try:
            with os.fdopen(tmp_fd, "w", encoding="utf-8") as fh:
                fh.write(patch_str)
            base_argv = [git_bin, "--no-pager", "--git-dir=/dev/null", "-c", "core.hooksPath=/dev/null", "apply"]
            chk = await run_exec_guarded([*base_argv, "--check", f"-p{strip_level}", "--", tmp_name], cwd=cwd, timeout=30.0)
            if chk["timed_out"]:
                return await _fail("apply_patch", str(cwd), len(files_changed), "SANDBOX_TIMEOUT", "git apply --check timeout", chk["elapsed_ms"], dry_run)
            if chk["returncode"] != 0:
                detail = scrub_sensitive_data((chk["stderr"] or chk["stdout"]).strip())[:300] or "konteks tidak cocok"
                return await _fail("apply_patch", str(cwd), len(files_changed), "PATCH_CONTEXT_MISMATCH", detail, chk["elapsed_ms"], dry_run)

            elapsed = chk["elapsed_ms"]
            if not dry_run:
                app_res = await run_exec_guarded([*base_argv, f"-p{strip_level}", "--", tmp_name], cwd=cwd, timeout=30.0)
                elapsed += app_res["elapsed_ms"]
                if app_res["timed_out"]:
                    return await _fail("apply_patch", str(cwd), len(files_changed), "SANDBOX_TIMEOUT", "git apply timeout", elapsed, dry_run)
                if app_res["returncode"] != 0:
                    detail = scrub_sensitive_data((app_res["stderr"] or "").strip())[:300] or "gagal menerapkan patch"
                    return await _fail("apply_patch", str(cwd), len(files_changed), "PATCH_CONTEXT_MISMATCH", detail, elapsed, dry_run)
        finally:
            try:
                os.unlink(tmp_name)
            except OSError:
                pass

        await _record_audit("apply_patch", str(cwd), len(files_changed), True, returncode=0, elapsed_ms=elapsed, dry_run=dry_run)
        return ToolResult.success({"dry_run": dry_run, "applied": not dry_run, "files_changed": files_changed, "hunks": hunks})


def _parse_porcelain_status(output: str) -> Dict[str, Any]:
    branch = "HEAD"
    ahead = behind = 0
    staged: List[str] = []
    modified: List[str] = []
    untracked: List[str] = []

    for line in output.splitlines():
        if line.startswith("## "):
            head_info = line[3:].strip()
            if head_info.startswith("No commits yet on "):
                branch = head_info[len("No commits yet on "):].strip()
            else:
                branch = head_info.split("...", 1)[0].split(" [", 1)[0].strip()
            m_a, m_b = _AHEAD_RE.search(head_info), _BEHIND_RE.search(head_info)
            ahead = int(m_a.group(1)) if m_a else 0
            behind = int(m_b.group(1)) if m_b else 0
            continue
        if len(line) < 4:
            continue
        x, y, raw_path = line[0], line[1], line[3:]
        clean_path = scrub_sensitive_data(raw_path.split(" -> ", 1)[-1])
        if x == "?" and y == "?":
            untracked.append(clean_path)
        else:
            if x not in (" ", "?", "!"):
                staged.append(clean_path)
            if y not in (" ", "?", "!"):
                modified.append(clean_path)

    return {
        "branch": scrub_sensitive_data(branch),
        "ahead": ahead,
        "behind": behind,
        "staged": staged,
        "modified": modified,
        "untracked": untracked,
        "clean": not (staged or modified or untracked),
    }


@register_tool
class GitStatusTool(BaseTool):
    """Baca status pohon kerja Git secara terstruktur tanpa shell."""

    @property
    def tool_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="git_status",
            description="Membaca branch, ahead/behind, serta daftar berkas staged/modified/untracked di repo Git",
            parameters=[
                ToolParameter("cwd", "string", "Direktori repositori di bawah workspace", required=False, default=None),
                ToolParameter("include_untracked", "boolean", "Sertakan berkas untracked bila True", required=False, default=True),
            ],
            returns="Dict dengan branch, ahead, behind, staged, modified, untracked, clean",
            idempotent=True,
        )

    async def execute(self, payload: Dict[str, Any]) -> ToolResult:
        try:
            inc_untracked = coerce_bool(payload.get("include_untracked"), default=True)
        except ValueError:
            return await _fail("git_status", "", 0, "ARGUMENT_NOT_ALLOWED", "include_untracked wajib boolean")

        cwd, err = _resolve_cwd(payload.get("cwd"), AccessMode.READ)
        if cwd is None:
            return await _fail("git_status", str(payload.get("cwd") or ""), 0, err, "cwd tidak diizinkan")

        git_bin = shutil.which("git")
        if not git_bin:
            return await _fail("git_status", str(cwd), 0, "TESTS_NOT_CONFIGURED", "git tidak tersedia")

        u_flag = "-uall" if inc_untracked else "-uno"
        argv = [git_bin, "--no-pager", "-c", "core.fsmonitor=", "-c", "core.hooksPath=/dev/null", "status", "--porcelain=v1", "-b", u_flag]
        res = await run_exec_guarded(argv, cwd=cwd, timeout=30.0)
        if res["timed_out"]:
            return await _fail("git_status", str(cwd), 0, "SANDBOX_TIMEOUT", "git status timeout", res["elapsed_ms"])
        if res["returncode"] != 0:
            detail = scrub_sensitive_data((res["stderr"] or "").strip())[:240] or "bukan repositori git"
            return await _fail("git_status", str(cwd), 0, "TESTS_NOT_CONFIGURED", detail, res["elapsed_ms"])

        await _record_audit("git_status", str(cwd), 0, True, returncode=0, elapsed_ms=res["elapsed_ms"])
        return ToolResult.success(_parse_porcelain_status(res["stdout"]))


def _validate_commit_paths(raw_paths: Any, cwd: Path) -> Tuple[Optional[List[str]], str]:
    if not isinstance(raw_paths, list) or not (1 <= len(raw_paths) <= MAX_COMMIT_PATHS):
        return None, "ARGUMENT_NOT_ALLOWED"
    rel_paths: List[str] = []
    for item in raw_paths:
        if not isinstance(item, str) or not item.strip():
            return None, "ARGUMENT_NOT_ALLOWED"
        tok = item.strip()
        if tok in {".", "./", ".."} or tok.startswith("-") or "*" in tok or "?" in tok:
            return None, "ARGUMENT_NOT_ALLOWED"
        cand = tok if os.path.isabs(tok) else str(cwd / tok)
        resolved, err = security_primitives.resolve_safe_path(cand, AccessMode.WRITE)
        if resolved is None:
            return None, _map_path_err(err)
        if resolved == cwd or not resolved.is_relative_to(cwd):
            return None, "PATH_NOT_ALLOWED"
        rel = str(resolved.relative_to(cwd))
        cur = cwd
        for seg in Path(rel).parts:
            cur = cur / seg
            if cur.is_symlink():
                return None, "PATH_NOT_ALLOWED"
        if rel not in rel_paths:
            rel_paths.append(rel)
    return rel_paths, ""


@register_tool
class GitCommitTool(BaseTool):
    """Buat commit atomik eksplisit tanpa push dan tanpa --no-verify."""

    @property
    def tool_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="git_commit",
            description="Men-stage daftar berkas eksplisit dan membuat commit berformat tipe(area): ringkasan (tanpa push, tanpa --no-verify)",
            parameters=[
                ToolParameter("paths", "array", "Daftar path eksplisit (1..50 berkas, tanpa wildcard)", required=True),
                ToolParameter("message", "string", "Pesan commit berformat tipe(area): ringkasan", required=True),
                ToolParameter("cwd", "string", "Direktori repositori di bawah workspace", required=False, default=None),
            ],
            returns="Dict dengan commit_sha, branch, message, files_committed",
            idempotent=False,
        )

    async def execute(self, payload: Dict[str, Any]) -> ToolResult:
        cwd, err = _resolve_cwd(payload.get("cwd"), AccessMode.WRITE)
        if cwd is None:
            return await _fail("git_commit", str(payload.get("cwd") or ""), 0, err, "cwd tidak diizinkan")

        raw_msg = payload.get("message")
        if not isinstance(raw_msg, str):
            return await _fail("git_commit", str(cwd), 0, "ARGUMENT_NOT_ALLOWED", "message wajib string")
        msg = raw_msg.strip()
        if any(c in msg for c in ("\x00", "\n", "\r")) or "--no-verify" in msg or "--amend" in msg or not _COMMIT_MSG_RE.fullmatch(msg):
            return await _fail("git_commit", str(cwd), 0, "ARGUMENT_NOT_ALLOWED", "format pesan wajib tipe(area): ringkasan tanpa --no-verify")

        rel_paths, err = _validate_commit_paths(payload.get("paths"), cwd)
        if rel_paths is None:
            return await _fail("git_commit", str(cwd), 0, err, "daftar paths ditolak")

        git_bin = shutil.which("git")
        if not git_bin:
            return await _fail("git_commit", str(cwd), len(rel_paths), "TESTS_NOT_CONFIGURED", "git tidak tersedia")

        add_res = await run_exec_guarded([git_bin, "--no-pager", "add", "--", *rel_paths], cwd=cwd, timeout=30.0)
        if add_res["timed_out"]:
            return await _fail("git_commit", str(cwd), len(rel_paths), "SANDBOX_TIMEOUT", "git add timeout", add_res["elapsed_ms"])
        if add_res["returncode"] != 0:
            detail = scrub_sensitive_data((add_res["stderr"] or "").strip())[:240] or "git add gagal"
            code = "PATH_NOT_ALLOWED" if "did not match" in detail.lower() else "ARGUMENT_NOT_ALLOWED"
            return await _fail("git_commit", str(cwd), len(rel_paths), code, detail, add_res["elapsed_ms"])

        commit_res = await run_exec_guarded([git_bin, "--no-pager", "commit", "-m", msg, "--", *rel_paths], cwd=cwd, timeout=60.0)
        elapsed = add_res["elapsed_ms"] + commit_res["elapsed_ms"]
        if commit_res["timed_out"]:
            return await _fail("git_commit", str(cwd), len(rel_paths), "SANDBOX_TIMEOUT", "git commit timeout", elapsed)
        if commit_res["returncode"] != 0:
            detail = scrub_sensitive_data((commit_res["stderr"] or commit_res["stdout"]).strip())[:300] or "git commit gagal"
            return await _fail("git_commit", str(cwd), len(rel_paths), "ARGUMENT_NOT_ALLOWED", detail, elapsed)

        sha_res = await run_exec_guarded([git_bin, "--no-pager", "rev-parse", "--short", "HEAD"], cwd=cwd, timeout=10.0)
        br_res = await run_exec_guarded([git_bin, "--no-pager", "rev-parse", "--abbrev-ref", "HEAD"], cwd=cwd, timeout=10.0)
        await _record_audit("git_commit", str(cwd), len(rel_paths), True, returncode=0, elapsed_ms=elapsed)
        return ToolResult.success({
            "commit_sha": (sha_res["stdout"] or "").strip(),
            "branch": scrub_sensitive_data((br_res["stdout"] or "").strip()),
            "message": scrub_sensitive_data(msg),
            "files_committed": rel_paths,
        })
