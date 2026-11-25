#!/usr/bin/env python3
"""Shim stdio legacy → runner modular kanonik.

Launcher lama (`core/mcp-unified/mcp_server.py`) sudah **dihapus** pada
retirement monolit (TASK-314). Skrip ini dipertahankan agar pemanggil lama
tidak gagal dengan error yang membingungkan, lalu meneruskan ke runner
modular kanonik `servers.stdio_runner`.

Usage:
    python3 scripts/ops/run_mcp_unified_stdio.py [domain]

`domain` default `core`; pakai argumen pertama untuk domain lain (memory,
knowledge, skills, document, bridge, decision, orchestrator, office, ula,
legal). Konfigurasi `.mcp.json`/`.kimi-code/mcp.json` sebaiknya memakai
`python -m servers.stdio_runner <domain>` secara langsung.
"""
from __future__ import annotations

import os
import sys

REPO_ROOT = "/home/aseps/MCP"
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

KNOWN_DOMAINS = {
    "core",
    "memory",
    "knowledge",
    "skills",
    "document",
    "bridge",
    "decision",
    "orchestrator",
    "office",
    "ula",
    "legal",
}


def main(argv: list[str]) -> int:
    domain = argv[1] if len(argv) > 1 else "core"
    if domain not in KNOWN_DOMAINS:
        print(
            f"[run_mcp_unified_stdio] domain tidak dikenal: {domain}. "
            f"Pilihan: {', '.join(sorted(KNOWN_DOMAINS))}",
            file=sys.stderr,
        )
        return 2

    # Muat env hierarkis resmi agar secret tidak perlu hardcoded di config klien.
    from scripts.load_env import load_env

    load_env(verbose=False)
    os.environ["PYTHONPATH"] = REPO_ROOT

    python = os.environ.get(
        "MCP_VENV_PYTHON", os.path.join(REPO_ROOT, ".venv", "bin", "python")
    )
    os.execv(python, [python, "-m", "servers.stdio_runner", domain])
    return 1  # tidak tercapai


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
