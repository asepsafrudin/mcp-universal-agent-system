"""Tes `scripts/validate_workflows.py` (TASK-153 Fase A).

Menegakkan bahwa gate CI **benar-benar menangkap** kelas kesalahan yang pernah
membuat workflow gagal di-parse GitHub (`": "` di dalam plain scalar `run:`),
bukan sekadar "ada skrip".
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import validate_workflows as vw  # noqa: E402

VALID = """
name: CI
on:
  push:
jobs:
  build:
    runs-on: ubuntu-latest
    steps:
      - name: Checkout
        uses: actions/checkout@v4
      - name: Test
        run: python -m pytest -q
"""


def _write(tmp_path: Path, body: str, name: str = "wf.yml") -> Path:
    path = tmp_path / name
    path.write_text(body, encoding="utf-8")
    return path


def test_workflow_valid_lolos(tmp_path) -> None:
    assert vw.validate_file(_write(tmp_path, VALID)) == []


def test_menangkap_kolon_di_plain_scalar(tmp_path) -> None:
    # Gejala historis 2026-09-29: `": "` di plain scalar membuat YAML tidak dapat diparse
    # (GitHub Actions menolak workflow mentah-mentah).
    broken = VALID.replace("run: python -m pytest -q", "run: echo hasil: 42")
    problems = vw.validate_file(_write(tmp_path, broken))
    assert any("YAML tidak valid" in p for p in problems), problems


def test_menangkap_run_berupa_mapping(tmp_path) -> None:
    # Varian lain dari bug yang sama: `run:` berubah menjadi mapping, bukan string.
    body = VALID.replace(
        "run: python -m pytest -q",
        "run:\n          command: echo hi",
    )
    problems = vw.validate_file(_write(tmp_path, body))
    assert any("`run` harus string" in p for p in problems), problems


def test_menangkap_yaml_tidak_valid(tmp_path) -> None:
    problems = vw.validate_file(_write(tmp_path, "name: CI\n  jobs: [\n"))
    assert any("YAML tidak valid" in p for p in problems), problems


@pytest.mark.parametrize(
    "payload,penanda",
    [
        ("jobs:\n  build:\n    steps:\n      - run: echo hi\n", "runs-on"),
        ("jobs:\n  build:\n    runs-on: ubuntu-latest\n    needs: tidak_ada\n    steps:\n      - run: echo hi\n", "needs"),
        ("jobs:\n  build:\n    runs-on: ubuntu-latest\n    steps:\n      - uses: checkout\n", "referensi action"),
        (
            "jobs:\n  build:\n    runs-on: ubuntu-latest\n    strategy:\n      matrix:\n        py: ['3.12']\n"
            "    steps:\n      - run: echo ${{ matrix.python }}\n",
            "matrix.python",
        ),
        ("jobs:\n  build:\n    runs-on: ubuntu-latest\n    steps:\n      - name: tanpa aksi\n", "tepat satu"),
    ],
)
def test_menangkap_struktur_salah(tmp_path, payload, penanda) -> None:
    problems = vw.validate_file(_write(tmp_path, "name: CI\non:\n  push:\n" + payload))
    assert any(penanda in p for p in problems), problems


def test_main_mengembalikan_1_saat_ada_masalah(tmp_path, capsys) -> None:
    bad = _write(tmp_path, VALID.replace("runs-on: ubuntu-latest", ""))
    assert vw.main([str(bad)]) == 1
    assert "GAGAL" in capsys.readouterr().err


def test_workflow_repo_sendiri_valid() -> None:
    """Semua workflow di repo ini harus lolos gate."""
    files = vw._iter_workflows([])
    assert files, "tidak ada workflow ditemukan"
    for path in files:
        assert vw.validate_file(path) == []
