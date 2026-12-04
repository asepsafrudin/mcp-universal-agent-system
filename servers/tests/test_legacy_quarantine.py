"""Penjaga karantina koleksi tests/ (TASK-345 Fase 5a).

Memastikan karantina tidak menjadi tempat sembunyi bug: setiap entri harus nyata,
masih benar-benar rusak impornya (kelompok monolit), dan koleksi ``tests/`` bersih.
"""
from __future__ import annotations

import ast
import importlib.util
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
TESTS = ROOT / "tests"
MANIFEST = json.loads((TESTS / "legacy_quarantine.json").read_text(encoding="utf-8"))
DEAD_ROOTS = {"execution", "integrations", "intelligence", "agents", "utils"}


def _imports(path: Path) -> list[str]:
    names: list[str] = []
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            names += [a.name for a in node.names]
        elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            names.append(node.module)
    return names


def _resolvable(module: str) -> bool:
    try:
        return importlib.util.find_spec(module) is not None
    except (ImportError, ValueError):
        return False


def test_semua_entri_karantina_ada_dan_beralasan() -> None:
    for name, group in MANIFEST["groups"].items():
        assert group["reason"].strip(), name
        for rel in group["files"]:
            assert (TESTS / rel).is_file(), f"entri karantina basi (berkas hilang): {rel}"


def test_kelompok_monolit_masih_rusak_impornya() -> None:
    monolit = MANIFEST["groups"].get("monolith_retired", {}).get("files", [])
    if not monolit:
        # TASK-346 Fase B: seluruh 31 berkas monolit sudah dihapus — mengimpor paket
        # pensiun (TASK-314) sehingga tidak mungkin lulus. Penjaga ini aktif kembali
        # otomatis bila grup diisi ulang.
        return
    sembuh = []
    for rel in MANIFEST["groups"]["monolith_retired"]["files"]:
        mods = _imports(TESTS / rel)
        rusak = [m for m in mods if m.split(".")[0] in DEAD_ROOTS or m.startswith("core.")]
        if not any(not _resolvable(m) for m in rusak):
            sembuh.append(rel)
    assert not sembuh, f"keluarkan dari karantina (impor sudah pulih): {sembuh}"


def test_koleksi_tests_root_nol_error() -> None:
    hasil = subprocess.run(
        [sys.executable, "-m", "pytest", "shared/tests", "servers", "tests", "--collect-only", "-q", "-p", "no:cacheprovider"],
        cwd=str(ROOT), capture_output=True, text=True, timeout=120,
    )
    assert hasil.returncode == 0, hasil.stdout[-1500:] + hasil.stderr[-500:]
    assert " error" not in hasil.stdout.strip().splitlines()[-1], hasil.stdout[-400:]
