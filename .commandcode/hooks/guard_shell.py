#!/usr/bin/env python3
"""PreToolUse guard (matcher: shell) — AGENT_RULES §7 & protokol data-loss.

Menolak perintah shell berbahaya sebelum dijalankan. Hook Command Code menerima
JSON payload di stdin dan menulis JSON keputusan ke stdout.
"""
import json
import re
import sys

INTERPRETER_NAME = re.compile(r"(?:python[0-9.]*|bash|sh)")
STDIN_REDIR = re.compile(r"<<<|<<-?")

OPAQUE_STDIN_REASON = (
    "Perintah heredoc/here-string ke interpreter (python/bash/sh) tidak dapat "
    "diverifikasi lapisan izin: parser tidak bisa mengurai subperintah sehingga "
    "allow-list konservatif tidak pernah auto-allow dan panggilan jatuh ke ASK — "
    "pada harness non-interaktif ini ASK dipetakan menjadi \"Permission denied by "
    "the user\" tanpa alasan, dan satu penolakan membatalkan tool lain dalam batch "
    "yang sama. Pakai bentuk yang terverifikasi: (a) `python -c \"...\"` untuk satu "
    "baris, atau (b) tulis skrip ke berkas (scratchpad/storage) lalu jalankan "
    "`python3 path/ke/script.py`. Jangan mengulang bentuk heredoc."
)


def _strip_quoted(line: str) -> str:
    """Ganti isi string berkutip dengan spasi; hanya operator di luar kutip yang diuji."""
    out: list[str] = []
    quote = ""
    escaped = False
    for ch in line:
        if quote:
            if escaped:
                escaped = False
            elif ch == "\\" and quote == '"':
                escaped = True
            elif ch == quote:
                quote = ""
            out.append(" ")
        elif ch in ('"', "'"):
            quote = ch
            out.append(" ")
        else:
            out.append(ch)
    return "".join(out)


def _segment_is_interpreter(segment: str) -> bool:
    tokens = segment.strip().split(None, 1)
    if not tokens:
        return False
    base = tokens[0].rsplit("/", 1)[-1]
    return INTERPRETER_NAME.fullmatch(base) is not None


def _is_opaque_interpreter_stdin(cmd: str) -> bool:
    for line in cmd.splitlines():
        for segment in re.split(r"[;&|]", _strip_quoted(line)):
            if STDIN_REDIR.search(segment) and _segment_is_interpreter(segment):
                return True
    return False


DENY = [
    (re.compile(r"(^|[;&|]\s*)sudo(\s|$)"),
     "DILARANG sudo di dalam workspace (AGENT_RULES §7). Bila sebuah perintah butuh "
     "sudo, itu tanda konfigurasi salah — laporkan, jangan paksakan."),
    (re.compile(r"\brm\s+-\w*[rR]\w*\s+(/|~|\$HOME)(\s|/|$)"),
     "Penghapusan root/home ditolak (guard_shell)."),
    (re.compile(
        r"\brm\s+-[^\n;|]*[rR][^\n;|]*(?:[^\n;|]*[\s/\"']|\s+)"
        r"(\.git|\.venv|storage/admin_data|ltm_snapshots)(?:[\s/\"']|$)"
     ),
     "Penghapusan path terproteksi (.git/.venv/storage/admin_data/ltm_snapshots) "
     "ditolak (guard_shell — AGENTS.md §1)."),
    (re.compile(
        r"\brm\s+-[^\n;|]*[rR][^\n;|]*\s+(?:\./|/home/aseps/MCP/)?"
        r"(servers|services|core|deployments|config|archive|apps|docs|tasks|scripts|vendor|skills|src|storage/backups)"
        r"(?:[\s/\"']|$)"
     ),
     "Penghapusan rekursif direktori kode/arsip/backup di luar manifest ditolak "
     "(guard_shell — PRD v3.1 Fase 0); wajib lewat prosedur manifest + dry-run."),
    (re.compile(
        r"\b(?:git\s+)?mv\b[^\n;|]+\s+(?:\./|/home/aseps/MCP/)?archive(?:/|\s|$)"
     ),
     "Pemindahan manual ke archive/ di luar manifest ditolak (guard_shell — PRD v3.1); "
     "gunakan skrip arsip berbasis manifest + dry-run."),
    (re.compile(r":\(\)\s*\{"),
     "Pola fork bomb ditolak (guard_shell)."),
    (re.compile(r"\b(curl|wget)\b[^|]*\|\s*(sh|bash)\b"),
     "Pipa curl/wget ke shell ditolak (guard_shell)."),
    (re.compile(r"\bgit(?:\s+-C\s+\S+)?\s+push\b[^|;]*(\s--force(?:-with-lease)?|\s-f)(\s|$)"),
     "Force-push ditolak (guard_shell)."),
    (re.compile(r"\bgit(?:\s+-C\s+\S+)?\s+reset\s+--hard\b"),
     "git reset --hard ditolak (guard_shell)."),
]


def _deny(reason: str) -> None:
    print(json.dumps({
        "continue": True,
        "systemMessage": reason,
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "deny",
            "permissionDecisionReason": reason,
        },
    }))


def main() -> int:
    payload = json.load(sys.stdin)
    cmd = (payload.get("tool_input") or {}).get("command", "") or ""
    if _is_opaque_interpreter_stdin(cmd):
        _deny(OPAQUE_STDIN_REASON)
        return 0
    for rx, reason in DENY:
        if rx.search(cmd):
            _deny(reason)
            return 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
