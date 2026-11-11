"""Regression test derivasi status triase manifest (null-exempt + guard atestasi)."""

import importlib.util
from pathlib import Path

BASE = Path("/home/aseps/MCP")
MOD_PATH = BASE / "workspace/evaluasi-uu23-2014/scripts/build_doc_manifest.py"


def load_mod():
    spec = importlib.util.spec_from_file_location("build_doc_manifest_test", MOD_PATH)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


MOD = load_mod()
MASTER = "master-hash"
SUMBER = "sumber-hash"


def rec(**overrides):
    base = {
        "id_usulan": "SARM-DAERAH-99-001",
        "pokok_masalah": "masalah",
        "bunyi_rekomendasi_saran": None,
        "usulan_norma_baru": None,
        "rujukan_pasal": None,
        "substansi_sumber": None,
        "kewenangan_pusat": None,
        "kewenangan_provinsi": None,
        "kewenangan_kab_kota": None,
        "keterangan": None,
    }
    base.update(overrides)
    return base


def att(field="pokok_masalah", verdict="SETUJU", **overrides):
    row = {
        "id_usulan": "SARM-DAERAH-99-001",
        "field": field,
        "verdict": verdict,
        "nilai_koreksi": None,
        "sha256_master": MASTER,
        "sha256_sumber": SUMBER,
    }
    row.update(overrides)
    return row


def test_null_exempt_hanya_field_non_null_yang_wajib():
    status, r = MOD.derive_triase([rec()], MASTER, SUMBER, [att()])
    assert status == "TERVERIFIKASI"
    assert r["n_field_wajib"] == 1
    assert r["n_field_teratestasi"] == 1
    assert r["n_flag"] == 0


def test_field_wajib_tanpa_atestasi_belum():
    status, r = MOD.derive_triase([rec()], MASTER, SUMBER, [])
    assert status == "BELUM_DIVERIFIKASI"
    assert r["n_field_wajib"] == 1
    assert r["n_field_teratestasi"] == 0


def test_flag_menghalangi_status():
    status, r = MOD.derive_triase([rec()], MASTER, SUMBER, [att(verdict="FLAG")])
    assert status == "BELUM_DIVERIFIKASI"
    assert r["n_flag"] == 1


def test_hash_stale_tidak_dihitung():
    status, r = MOD.derive_triase(
        [rec()], MASTER, SUMBER, [att(sha256_master="hash-lama")])
    assert status == "BELUM_DIVERIFIKASI"
    assert r["n_baris_stale"] == 1
    assert r["n_baris_valid"] == 0


def test_kosongkan_dihitung_tuntas():
    status, r = MOD.derive_triase([rec()], MASTER, SUMBER, [att(verdict="KOSONGKAN")])
    assert status == "TERVERIFIKASI"
    assert r["n_field_teratestasi"] == 1


def test_koreksi_tanpa_nilai_diabaikan():
    status, r = MOD.derive_triase([rec()], MASTER, SUMBER, [att(verdict="KOREKSI")])
    assert status == "BELUM_DIVERIFIKASI"
    assert r["n_baris_valid"] == 0


def test_semua_field_non_null_wajib():
    rec2 = rec(bunyi_rekomendasi_saran="saran", rujukan_pasal="Pasal 1")
    status, r = MOD.derive_triase([rec2], MASTER, SUMBER, [att()])
    assert status == "BELUM_DIVERIFIKASI"
    assert r["n_field_wajib"] == 3
    assert r["n_field_teratestasi"] == 1
