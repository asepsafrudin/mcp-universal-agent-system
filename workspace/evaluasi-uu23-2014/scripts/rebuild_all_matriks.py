#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""rebuild_all_matriks.py — Orkestrator 1-komando build & verifikasi Matriks UU 23/2014.

Menjalankan secara berurutan dan atomik:
  1. Generator Markdown & Audit JSON (`generate_matriks_komparasi_redline_v4.py`)
  2. Renderer HTML ber-navigasi (`scripts/render_matriks_html.py`)
  3. Publikasi ke `public/assets/` (`scripts/publish_public.py`)
  4. Pembangunan kanal `/arsip/` ber-sidebar (`workspace/evaluasi-uu23-2014/scripts/build_arsip_uu23.py`)
  5. Gate pengujian penuh (`pytest workspace/evaluasi-uu23-2014/tests/`)

Pemakaian:
    /home/aseps/MCP/.venv/bin/python workspace/evaluasi-uu23-2014/scripts/rebuild_all_matriks.py
"""

import subprocess
import sys
from pathlib import Path

BASE = Path("/home/aseps/MCP")
PY = str(BASE / ".venv/bin/python")
PYTEST = str(BASE / ".venv/bin/pytest")

STEPS = [
    ("1/5 Generate Markdown & Audit JSON",
     [PY, str(BASE / "workspace/korespondensi-server/scripts/generate_matriks_komparasi_redline_v4.py")]),
    ("2/5 Render HTML Mandiri",
     [PY, str(BASE / "scripts/render_matriks_html.py")]),
    ("3/5 Publish ke Public Assets",
     [PY, str(BASE / "scripts/publish_public.py")]),
    ("4/5 Build Kanal /arsip/ & Sidebar",
     [PY, str(BASE / "workspace/evaluasi-uu23-2014/scripts/build_arsip_uu23.py")]),
    ("5/5 Verifikasi Pytest Gate (70 Tests)",
     [PYTEST, str(BASE / "workspace/evaluasi-uu23-2014/tests/"), "-q"]),
]


def main() -> int:
    print("=" * 74)
    print("REBUILD ALL MATRIKS KOMPARASI UU 23/2014 (PIPELINE ATOMIK)")
    print("=" * 74)
    for label, cmd in STEPS:
        print(f"\n▶ [{label}]")
        res = subprocess.run(cmd, cwd=str(BASE))
        if res.returncode != 0:
            print(f"❌ GAGAL pada tahap: {label} (exit code {res.returncode})", file=sys.stderr)
            return res.returncode
    print("\n✅ SELURUH PIPELINE & 70 PENGUJIAN GATE BERHASIL.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

