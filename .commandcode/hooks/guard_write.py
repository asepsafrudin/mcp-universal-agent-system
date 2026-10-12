#!/usr/bin/env python3
"""PreToolUse guard (matcher: write|edit).

Menolak penulisan ke berkas rahasia dan area kontrol (.git/.ssh), serta artefak data
di root repo (storage isolation, AGENT_RULES §4). Memberi pengingat (allow) saat menulis
berkas mirip-data di bawah core/ atau scripts/.
"""
import json
import os
import sys

SECRET_NAMES = {"id_rsa", "id_ed25519", "credentials", "credentials.json"}


def is_secret(base: str) -> bool:
    return (
        base == ".env"
        or base.startswith(".env.")
        or base in SECRET_NAMES
        or base.endswith((".pem", ".key"))
    )


def is_data_artifact(base: str) -> bool:
    return base.endswith((".log", ".db", ".csv")) or (
        base.startswith("state") and base.endswith(".json")
    )


def main() -> int:
    payload = json.load(sys.stdin)
    path = (payload.get("tool_input") or {}).get("file_path", "") or ""
    if not path:
        return 0
    proj = os.environ.get("COMMANDCODE_PROJECT_DIR") or payload.get("cwd") or ""
    base = os.path.basename(path)
    try:
        rel = os.path.relpath(path, proj) if proj else path
    except ValueError:
        rel = path
    rel = rel.replace(os.sep, "/")

    def deny(reason: str) -> int:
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

    def allow_ctx(ctx: str) -> int:
        print(json.dumps({
            "continue": True,
            "hookSpecificOutput": {
                "hookEventName": "PreToolUse",
                "permissionDecision": "allow",
                "additionalContext": ctx,
            },
        }))
        return 0

    if is_secret(base):
        return deny(f"Menulis berkas rahasia ({base}) ditolak oleh guard_write.")

    if rel.startswith((".git/", ".ssh/")) or "/.git/" in rel or "/.ssh/" in rel:
        return deny(f"Menulis ke area kontrol ({rel}) ditolak oleh guard_write.")

    if "/" not in rel and is_data_artifact(base):
        return deny(
            f"Artefak data di root repo ({base}) ditolak — simpan ke storage/ atau "
            "logs/ (AGENT_RULES §4)."
        )

    if rel.startswith(("core/", "scripts/")) and is_data_artifact(base):
        return allow_ctx(
            "Pengingat storage isolation (AGENT_RULES §4): berkas data sebaiknya di "
            f"storage/ atau logs/, bukan di {rel}."
        )

    return 0


if __name__ == "__main__":
    sys.exit(main())
