#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Wrapper re-export ke sumber kanonik `/home/aseps/MCP/scripts/render_matriks_html.py`.

Mencegah code drift antara salinan upstream proyek evaluasi-uu23-2014 dan skrip
utama di `/home/aseps/MCP/scripts/render_matriks_html.py`.
"""

import importlib.util
from pathlib import Path

_CANONICAL = Path("/home/aseps/MCP/scripts/render_matriks_html.py")
_spec = importlib.util.spec_from_file_location("_canonical_render_matriks_html", _CANONICAL)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)

for _k, _v in _mod.__dict__.items():
    if not _k.startswith("__"):
        globals()[_k] = _v

if __name__ == "__main__":
    _mod.main()
