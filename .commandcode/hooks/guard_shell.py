#!/usr/bin/env python3
"""PreToolUse guard (matcher: shell) — AGENT_RULES §7 & protokol data-loss.

Menolak perintah shell berbahaya sebelum dijalankan. Hook Command Code menerima
JSON payload di stdin dan menulis JSON keputusan ke stdout.
"""
import json
import re
import sys

DENY = [
    (re.compile(r"(^|[;&|]\s*)sudo(\s|$)"),
     "DILARANG sudo di dalam workspace (AGENT_RULES §7). Bila sebuah perintah butuh "
     "sudo, itu tanda konfigurasi salah — laporkan, jangan paksakan."),
    (re.compile(r"\brm\s+-\w*[rR]\w*\s+(/|~|\$HOME)(\s|/|$)"),
     "Penghapusan root/home ditolak (guard_shell)."),
    (re.compile(r":\(\)\s*\{"),
     "Pola fork bomb ditolak (guard_shell)."),
    (re.compile(r"\b(curl|wget)\b[^|]*\|\s*(sh|bash)\b"),
     "Pipa curl/wget ke shell ditolak (guard_shell)."),
    (re.compile(r"\bgit\s+push\b[^|;]*(\s--force|\s-f)(\s|$)"),
     "Force-push ditolak (guard_shell)."),
    (re.compile(r"\bgit\s+reset\s+--hard\b"),
     "git reset --hard ditolak (guard_shell)."),
]


def main() -> int:
    payload = json.load(sys.stdin)
    cmd = (payload.get("tool_input") or {}).get("command", "") or ""
    for rx, reason in DENY:
        if rx.search(cmd):
            print(json.dumps({
                "continue": True,
                "systemMessage": reason,
                "hookSpecificOutput": {
                    "hookEventName": "PreToolUse",
                    "permissionDecision": "deny",
                    "permissionDecisionReason": reason,
                },
            }))
            return 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
