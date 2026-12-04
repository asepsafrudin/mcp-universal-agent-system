#!/usr/bin/env python3
"""
run_mcp_office_stdio.py — Launcher untuk MCP Office Server (stdio mode).

Memuat environment variables dari config/env/ (hierarkis) lalu menjalankan
servers/office/stdio_server.py. Digunakan oleh mcp_config.json (Antigravity)
dan client MCP berbasis stdio lainnya.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

REPO_ROOT = str(Path(__file__).resolve().parents[2])
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

from scripts.load_env import load_env  # noqa: E402

load_env(verbose=False)

# Pastikan PYTHONPATH memuat root repositori
pythonpath_parts = [REPO_ROOT]
if "PYTHONPATH" in os.environ and os.environ["PYTHONPATH"]:
    pythonpath_parts.append(os.environ["PYTHONPATH"])
os.environ["PYTHONPATH"] = ":".join(pythonpath_parts)

server = str(Path(REPO_ROOT) / "servers" / "office" / "stdio_server.py")
# TASK-349 Fase F: di runner CI tidak ada `.venv`; pakai interpreter aktif.
_venv_python = Path(REPO_ROOT) / ".venv" / "bin" / "python"
python = str(_venv_python) if _venv_python.is_file() else sys.executable

os.execv(python, [python, server])
