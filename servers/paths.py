"""Sumber kebenaran tunggal untuk root repo (TASK-348 Fase A).

Sebelum modul ini ada, 15+ modul menuliskan ``"/home/aseps/MCP"`` secara literal sehingga
kode hanya berjalan di satu mesin (dan gagal di runner CI yang memakai ``/home/runner/...``).

Aturan:
- ``MCP_ROOT`` (atau ``MCP_WORKSPACE_ROOT``) menang bila diset — perilaku lama tetap terjaga.
- Bila tidak, root diturunkan dari lokasi berkas ini (``<repo>/servers/paths.py`` → ``<repo>``).
- Jangan menambahkan ketergantungan baru di sini: modul ini hanya stdlib dan tidak mengimpor
  domain server lain, supaya aman dipakai lintas server tanpa efek samping.
"""
from __future__ import annotations

import os
from pathlib import Path


def repo_root() -> Path:
    """Root repo: env lebih diutamakan, lalu lokasi berkas."""
    for key in ("MCP_ROOT", "MCP_WORKSPACE_ROOT"):
        raw = os.environ.get(key)
        if raw and raw.strip():
            return Path(raw.strip()).resolve()
    return Path(__file__).resolve().parents[1]


REPO_ROOT: Path = repo_root()
REPO_ROOT_STR: str = str(REPO_ROOT)

__all__ = ["REPO_ROOT", "REPO_ROOT_STR", "repo_root"]
