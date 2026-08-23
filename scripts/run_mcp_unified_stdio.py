#!/usr/bin/env python3
"""
run_mcp_unified_stdio.py — Launcher untuk MCP Unified (stdio mode) via Cline.

Memuat environment variables dari config/env/ (hierarkis) lalu exec
mcp_server.py. Digunakan sebagai command di cline_mcp_settings.json agar
secret (POSTGRES_PASSWORD, dll) TIDAK hardcoded di file settings.

Usage (dari cline_mcp_settings.json):
    "command": "/home/aseps/MCP/.venv/bin/python",
    "args": ["/home/aseps/MCP/scripts/run_mcp_unified_stdio.py"]
"""
import os
import sys

# Pastikan repo root ada di sys.path agar `from scripts.load_env import load_env` berhasil
REPO_ROOT = "/home/aseps/MCP"
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

from scripts.load_env import load_env  # noqa: E402

# Load semua env dari config/env/ + root .env (override)
load_env(verbose=False)

# Set PYTHONPATH standar (sama dengan .env.example)
pythonpath = (
    "/home/aseps/MCP/core/mcp-unified:."
    ":/home/aseps/MCP"
    ":/home/aseps/MCP/workspace/korespondensi-server"
)
os.environ["PYTHONPATH"] = pythonpath

# Exec mcp_server.py (menggantikan proses ini)
server = "/home/aseps/MCP/core/mcp-unified/mcp_server.py"
python = "/home/aseps/MCP/.venv/bin/python"
os.execv(python, [python, server])