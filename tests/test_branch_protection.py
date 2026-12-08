"""Proteksi branch (TASK-350): uji murni `scripts/ops/branch_protection.py` tanpa jaringan."""
from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]

_spec = importlib.util.spec_from_file_location(
    "branch_protection", ROOT / "scripts" / "ops" / "branch_protection.py"
)
assert _spec and _spec.loader
bp = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(bp)


def test_payload_wajib_memuat_contexts_dan_menolak_kosong():
    payload = bp.bangun_payload(["check-a", "check-b"])

    assert payload["required_status_checks"]["contexts"] == ["check-a", "check-b"]
    assert payload["required_status_checks"]["strict"] is False
    assert payload["allow_force_pushes"] is False
    assert payload["allow_deletions"] is False
    assert payload["enforce_admins"] is False

    with pytest.raises(ValueError):
        bp.bangun_payload([])


def test_payload_contexts_sama_dengan_manifest():
    manifest = bp.muat_manifest()
    payload = bp.bangun_payload(bp.nama_check_wajib(manifest))

    assert payload["required_status_checks"]["contexts"] == bp.nama_check_wajib(manifest)
    assert len(payload["required_status_checks"]["contexts"]) >= 3


def test_klasifikasi_http():
    assert bp.klasifikasi_http(200) == bp.SUKSES
    assert bp.klasifikasi_http(403) == bp.TERBLOKIR
    assert bp.klasifikasi_http(404) == bp.TERBLOKIR
    assert bp.klasifikasi_http(500) == bp.GALAT
    assert bp.klasifikasi_http(None) == bp.GALAT


def test_ekstrak_kode_http_dari_stderr_gh():
    pesan = (
        "gh: Upgrade to GitHub Pro or make this repository public to enable this "
        "feature. (HTTP 403)"
    )
    assert bp.ekstrak_kode_http(pesan) == 403
    assert bp.ekstrak_kode_http("") is None
    assert bp.ekstrak_kode_http("tanpa kode") is None


def test_konteks_terpasang_dari_respons_get():
    body = {"required_status_checks": {"strict": False, "contexts": ["a", "b"]}}

    assert bp.konteks_terpasang(body) == ["a", "b"]
    assert bp.konteks_terpasang({}) == []
    assert bp.konteks_terpasang({"required_status_checks": None}) == []


def test_kode_exit_terblokir_berbeda_dari_galat():
    assert bp._KODE_EXIT[bp.SUKSES] == 0
    assert bp._KODE_EXIT[bp.GALAT] == 1
    assert bp._KODE_EXIT[bp.TERBLOKIR] == 3
