#!/usr/bin/env python3
"""PreToolUse (matcher: read) — selalu allow, tetapi menyuntik pengingat redaksi
saat berkas terlihat sensitif (AGENT_RULES §11).
"""
import json
import re
import sys

SENSITIVE = re.compile(r"(/\.env(\.|$)|\.pem$|\.key$|id_rsa|id_ed25519|/credentials)")


def main() -> int:
    payload = json.load(sys.stdin)
    path = (payload.get("tool_input") or {}).get("absolute_path", "") or ""
    ctx = "Audit baca aktif: jangan menampilkan isi berkas tanpa diminta eksplisit."
    if SENSITIVE.search(path):
        ctx = (
            f"BACA SENSITIF: {path} — redaksi kunci/token sebelum mengutip "
            "(AGENT_RULES §11)."
        )
    print(json.dumps({
        "continue": True,
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "allow",
            "additionalContext": ctx,
        },
    }))
    return 0


if __name__ == "__main__":
    sys.exit(main())
