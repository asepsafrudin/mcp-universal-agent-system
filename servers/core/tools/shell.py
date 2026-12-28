"""
Shell Execution Tool - Core Server

Eksekusi perintah read-only dengan kebijakan per-binary (CRIT-A01, Fase 1B.2).
Tanpa shell: perintah ditokenisasi, divalidasi per binary, lalu dijalankan via
``run_exec_guarded`` (create_subprocess_exec, env minimal, killpg saat timeout).
"""
import logging
import re
import shlex
import shutil
from pathlib import Path
from typing import Any, Callable, Dict, FrozenSet, List, Optional, Tuple

from servers import security_primitives
from servers.core.tools.base import BaseTool, ToolDefinition, ToolParameter, register_tool, ToolResult
from servers.security_primitives import (
    AccessMode,
    resolve_safe_path,
    run_exec_guarded,
    scrub_sensitive_data,
)

logger = logging.getLogger(__name__)


def _workspace_root() -> Path:
    """Root workspace dibaca saat pemanggilan, bukan disalin saat import.

    Regresi TASK-345 (susulan): import-by-value membuat modul yang pertama kali diimpor
    di dalam jendela patch (fixture uji / override ``MCP_WORKSPACE_ROOT`` saat runtime)
    mengunci root sementara secara permanen. Sumber kebenaran tetap
    ``servers.security_primitives.WORKSPACE_ROOT``.
    """
    return security_primitives.WORKSPACE_ROOT


def __getattr__(name: str) -> Any:
    """Kompatibilitas: ``shell.WORKSPACE_ROOT`` selalu mengikuti nilai terbaru (PEP 562)."""
    if name == "WORKSPACE_ROOT":
        return _workspace_root()
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")

MAX_COMMAND_LEN = 1024
COMMAND_TIMEOUT = 10.0
MAX_OUTPUT_BYTES = 1_048_576

# Karakter yang ditolak pada string mentah (defense-in-depth; tanpa shell sudah inert).
_FORBIDDEN_CHARS = set("\n\r\x00;&|`$<>(){}*?[]~!#\\")

# Dipertahankan demi kompatibilitas ekspor.
DANGEROUS_PATTERNS = [
    ';', '&&', '||', '|', '>', '>>', '`', '$(', '${', '<(', '>&', '\x00', '../',
]

_NAME_RE = re.compile(r"^[A-Za-z0-9._-]{1,100}$")
_LS_FLAGS = {"-l", "-a", "-h", "-la", "-al", "-lah", "-lh", "-1"}
_GREP_FLAGS = {"-r", "-i", "-n", "-l", "-c", "-E", "-F", "-w", "-v"}
_FIND_PREDICATES = {"-name", "-iname", "-type", "-maxdepth", "-mindepth", "-path", "-ipath",
                    "-size", "-mtime", "-newer", "-print"}
_GIT_SUBCOMMANDS = {"status", "log", "diff", "show", "branch", "remote", "rev-parse", "ls-files", "blame"}
_GIT_BAD_ARG_PREFIXES = ("--output", "--ext-diff", "--textconv", "--upload-pack", "--exec",
                         "--receive-pack", "--no-index", "--git-dir", "--work-tree", "--exec-path",
                         "--config-env", "-O", "-c", "-C", "--open-files-in-pager")
_GIT_BRANCH_FLAGS = {"-a", "-r", "-v", "-vv", "--list", "--show-current"}
_GIT_PREFIX = ["--no-pager", "-c", "core.fsmonitor=", "-c", "core.hooksPath=/dev/null",
               "-c", "core.pager=cat", "-c", "diff.external=", "-c", "protocol.ext.allow=never"]

Policy = Callable[[List[str]], Tuple[bool, str, List[str]]]


def _err(code: str, msg: str = "") -> Tuple[bool, str, List[str]]:
    return False, f"{code}: {msg}" if msg else code, []


def _paths(args: List[str], lo: int, hi: int) -> Tuple[bool, str, List[str]]:
    """Validasi argumen path (READ). Path relatif diselesaikan terhadap WORKSPACE_ROOT."""
    if not (lo <= len(args) <= hi):
        return _err("ARGUMENT_NOT_ALLOWED", f"butuh {lo}..{hi} path")
    out: List[str] = []
    for a in args:
        cand = a if a.startswith("/") else str(_workspace_root() / a)
        resolved, code = resolve_safe_path(cand, AccessMode.READ)
        if resolved is None:
            return _err("PATH_NOT_ALLOWED", code)
        out.append(str(resolved))
    return True, "", out


def _split_flags(args: List[str], allowed: set) -> Tuple[Optional[List[str]], List[str], str]:
    flags: List[str] = []
    rest: List[str] = []
    for a in args:
        if a.startswith("-") and len(a) > 1 and not rest:
            if a not in allowed:
                return None, [], a
            flags.append(a)
        else:
            rest.append(a)
    return flags, rest, ""


def _p_noargs(args):
    return (True, "", []) if not args else _err("ARGUMENT_NOT_ALLOWED")


def _p_ls(args):
    flags, rest, bad = _split_flags(args, _LS_FLAGS)
    if flags is None:
        return _err("ARGUMENT_NOT_ALLOWED", bad)
    if not rest:
        return True, "", flags
    ok, e, paths = _paths(rest, 1, 20)
    return (True, "", flags + paths) if ok else (ok, e, paths)


def _p_cat(args):
    flags, rest, bad = _split_flags(args, {"-n"})
    if flags is None:
        return _err("ARGUMENT_NOT_ALLOWED", bad)
    ok, e, paths = _paths(rest, 1, 5)
    return (True, "", flags + paths) if ok else (ok, e, paths)


def _expand_short(args: List[str], allowed: set) -> List[str]:
    """Pecah klaster flag pendek (-rn -> -r -n) hanya jika SEMUA hurufnya diizinkan."""
    out: List[str] = []
    done = False
    for a in args:
        if (not done and a.startswith("-") and not a.startswith("--") and len(a) > 2
                and a not in allowed and all(("-" + ch) in allowed for ch in a[1:])):
            out.extend("-" + ch for ch in a[1:])
        else:
            if not a.startswith("-"):
                done = True
            out.append(a)
    return out


def _p_grep(args):
    args = _expand_short(args, _GREP_FLAGS)
    flags, rest, bad = _split_flags(args, _GREP_FLAGS)
    if flags is None:
        return _err("ARGUMENT_NOT_ALLOWED", bad)
    if len(rest) < 2:
        return _err("ARGUMENT_NOT_ALLOWED", "butuh pola dan >=1 path")
    pattern, targets = rest[0], rest[1:]
    ok, e, paths = _paths(targets, 1, 20)
    if not ok:
        return ok, e, paths
    extra = []
    if "-r" in flags:
        extra = ["--exclude=.env*", "--exclude=*.pem", "--exclude=*.key",
                 "--exclude-dir=.git", "--exclude-dir=.venv", "--exclude-dir=env"]
    return True, "", flags + extra + ["--", pattern] + paths


def _p_find(args):
    i = 0
    starts: List[str] = []
    while i < len(args) and not args[i].startswith("-"):
        starts.append(args[i])
        i += 1
    ok, e, paths = _paths(starts, 1, 10)
    if not ok:
        return ok, e, paths
    preds = args[i:]
    for tok in preds:
        if tok.startswith("-") and tok not in _FIND_PREDICATES:
            return _err("ARGUMENT_NOT_ALLOWED", tok)
    return True, "", paths + preds


def _p_echo(args):
    return True, "", list(args)


def _only_flags(allowed: set) -> Policy:
    def _p(args):
        return (True, "", list(args)) if all(a in allowed for a in args) else _err("ARGUMENT_NOT_ALLOWED")
    return _p


def _p_date(args):
    if not args or (len(args) == 1 and args[0].startswith("+")):
        return True, "", list(args)
    return _err("ARGUMENT_NOT_ALLOWED")


def _p_ps(args):
    return (True, "", list(args)) if args in ([], ["aux"]) else _err("ARGUMENT_NOT_ALLOWED")


def _p_top(args):
    return (True, "", list(args)) if args == ["-b", "-n", "1"] else _err("ARGUMENT_NOT_ALLOWED")


def _p_version(args):
    return (True, "", list(args)) if args == ["--version"] else _err("ARGUMENT_NOT_ALLOWED")


def _p_pip(args):
    if args in (["list"], ["freeze"]):
        return True, "", list(args)
    if len(args) == 2 and args[0] == "show" and _NAME_RE.match(args[1]):
        return True, "", list(args)
    return _err("ARGUMENT_NOT_ALLOWED")


def _p_git(args):
    if not args or args[0] not in _GIT_SUBCOMMANDS:
        return _err("ARGUMENT_NOT_ALLOWED", "subcommand git tidak diizinkan")
    sub, rest = args[0], args[1:]
    for a in rest:
        if a.startswith(_GIT_BAD_ARG_PREFIXES):
            return _err("ARGUMENT_NOT_ALLOWED", a)
        if "config/env" in a or re.search(r"(^|[/:])\.env", a):
            return _err("PATH_NOT_ALLOWED", "SECRET_PATH")
    if sub == "branch" and not all(a in _GIT_BRANCH_FLAGS for a in rest):
        return _err("ARGUMENT_NOT_ALLOWED", "git branch")
    if sub == "remote" and rest not in ([], ["-v"]):
        return _err("ARGUMENT_NOT_ALLOWED", "git remote")
    extra = ["--no-ext-diff", "--no-textconv"] if sub in ("diff", "show", "log") else []
    return True, "", [sub] + extra + rest


COMMAND_POLICIES: Dict[str, Policy] = {
    "ls": _p_ls, "pwd": _p_noargs, "whoami": _p_noargs, "date": _p_date,
    "cat": _p_cat, "grep": _p_grep, "find": _p_find, "echo": _p_echo,
    "df": _only_flags({"-h"}), "free": _only_flags({"-h"}),
    "uname": _only_flags({"-a", "-r", "-m", "-s"}),
    "ps": _p_ps, "top": _p_top, "python3": _p_version, "python": _p_version,
    "pip": _p_pip, "git": _p_git,
}

# Diekspor sebagai nama binary (dipakai security.py: sorted(list(ALLOWED_COMMANDS))).
ALLOWED_COMMANDS: FrozenSet[str] = frozenset(COMMAND_POLICIES)


def _build_argv(command: str) -> Tuple[bool, str, List[str]]:
    """Validasi + bangun argv. Mengembalikan (ok, pesan/kode, argv)."""
    if not isinstance(command, str) or not command.strip():
        return _err("COMMAND_NOT_ALLOWED", "perintah kosong")
    if len(command) > MAX_COMMAND_LEN:
        return _err("FORBIDDEN_METACHARACTER", "perintah terlalu panjang")
    if any(ch in _FORBIDDEN_CHARS for ch in command):
        return _err("FORBIDDEN_METACHARACTER")
    try:
        parts = shlex.split(command, posix=True)
    except ValueError:
        return _err("PARSE_ERROR")
    if not parts:
        return _err("COMMAND_NOT_ALLOWED", "perintah kosong")
    base, args = parts[0], parts[1:]
    policy = COMMAND_POLICIES.get(base)
    if policy is None:
        return _err("COMMAND_NOT_ALLOWED", base)
    ok, msg, built = policy(args)
    if not ok:
        return ok, msg, []
    exe = shutil.which(base)
    if not exe:
        return _err("COMMAND_NOT_ALLOWED", f"{base} tidak ditemukan")
    prefix = _GIT_PREFIX if base == "git" else []
    return True, "", [exe] + prefix + built


def _validate_command(command: str) -> Tuple[bool, str]:
    """Kompatibel: (is_valid, error_message)."""
    ok, msg, _ = _build_argv(command)
    return ok, msg


async def _run_shell_impl(command: str, user_context: str = "unknown") -> Dict[str, Any]:
    """Execute command (tanpa shell) setelah validasi kebijakan."""
    ok, msg, argv = _build_argv(command)
    if not ok:
        logger.warning("shell_command_rejected: command=%s user_context=%s error=%s", str(command)[:100], user_context, msg)
        return {"success": False, "error": msg, "error_code": msg.split(":")[0]}

    try:
        res = await run_exec_guarded(argv, cwd=_workspace_root(), timeout=COMMAND_TIMEOUT,
                                     max_output_bytes=MAX_OUTPUT_BYTES)
    except Exception as e:  # noqa: BLE001
        logger.error("shell_command_exception: command=%s user_context=%s", command[:100], user_context)
        return {"success": False, "error": scrub_sensitive_data(str(e)), "error_code": "SHELL_COMMAND_ERROR"}

    if res.get("timed_out"):
        logger.error("shell_command_timeout: command=%s user_context=%s", command[:100], user_context)
        return {"success": False, "error": "COMMAND_TIMEOUT: Command timed out after 10 seconds",
                "error_code": "COMMAND_TIMEOUT"}

    out = scrub_sensitive_data((res.get("stdout") or "").strip())
    err = scrub_sensitive_data((res.get("stderr") or "").strip())
    logger.info("shell_command_done: command=%s user_context=%s rc=%s", command[:100], user_context, res.get("returncode"))
    return {
        "success": res.get("returncode") == 0,
        "stdout": out,
        "stderr": err,
        "returncode": res.get("returncode"),
        "truncated": bool(res.get("truncated")),
    }


@register_tool
class RunShellTool(BaseTool):
    """Tool to execute safe shell commands."""
    
    @property
    def tool_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="run_shell",
            description="Execute a safe shell command with strict whitelist validation",
            parameters=[
                ToolParameter(
                    name="command",
                    type="string",
                    description="The shell command to execute (must be in whitelist)",
                    required=True
                ),
                ToolParameter(
                    name="user_context",
                    type="string",
                    description="Identifier for who/what is calling this",
                    required=False,
                    default="unknown"
                )
            ],
            returns="Dict with stdout, stderr, returncode"
        )
    
    async def execute(self, payload: Dict[str, Any]) -> ToolResult:
        command = payload.get("command")
        user_context = payload.get("user_context", "unknown")
        
        if not command:
            return ToolResult.failure(
                "Missing required parameter: command",
                "MISSING_PARAMETERS"
            )
        
        result = await _run_shell_impl(command, user_context)
        
        if result.get("success"):
            return ToolResult.success(result)
        return ToolResult.failure(result.get("error") or result.get("stderr") or "Error", result.get("error_code", "SHELL_COMMAND_ERROR"))


# Backward compatibility
async def run_shell(command: str, user_context: str = "unknown") -> Dict[str, Any]:
    """Execute a safe shell command (backward compatible)."""
    return await _run_shell_impl(command, user_context)


def run_shell_sync(command: str, user_context: str = "unknown") -> Dict[str, Any]:
    """Synchronous wrapper for run_shell."""
    import asyncio
    return asyncio.run(run_shell(command, user_context))


# Export for backward compatibility
__all__ = [
    "run_shell",
    "run_shell_sync",
    "ALLOWED_COMMANDS",
    "DANGEROUS_PATTERNS",
    "_validate_command",
]