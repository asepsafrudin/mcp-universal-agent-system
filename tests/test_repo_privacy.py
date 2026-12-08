"""Gerbang privasi repo (TASK-350): uji murni `scripts/ops/verify_repo_privacy.py`."""
from __future__ import annotations

import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

_spec = importlib.util.spec_from_file_location(
    "verify_repo_privacy", ROOT / "scripts" / "ops" / "verify_repo_privacy.py"
)
assert _spec and _spec.loader
priv = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(priv)

SEHAT = {"private": True, "visibility": "private", "allow_forking": True, "fork": False}


def test_repo_privat_sesuai_kebijakan_dinyatakan_aman():
    assert priv.periksa_kebijakan(SEHAT) == []


def test_repo_publik_adalah_pelanggaran():
    pelanggaran = priv.periksa_kebijakan({**SEHAT, "private": False, "visibility": "public"})

    assert any("TIDAK privat" in p for p in pelanggaran)
    assert any("visibility" in p for p in pelanggaran)


def test_fork_juga_pelanggaran():
    assert priv.periksa_kebijakan({**SEHAT, "fork": True})


def test_allow_forking_true_bukan_pelanggaran_tetapi_catatan():
    """Tidak dapat diubah pada repo privat milik user (HTTP 422) → catatan, bukan gagal."""
    assert priv.periksa_kebijakan(SEHAT) == []
    assert priv.catatan_informasi(SEHAT)
    assert priv.catatan_informasi({**SEHAT, "allow_forking": False}) == []


def test_kode_exit_pelanggaran_dan_galat_berbeda():
    assert priv._KODE_EXIT[priv.AMAN] == 0
    assert priv._KODE_EXIT[priv.GALAT] == 1
    assert priv._KODE_EXIT[priv.DILANGGAR] == 3
