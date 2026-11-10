"""TASK-262 fase 1: gate validator Bagian I (FAIL/WARN/PASS)."""

import importlib.util
import json
from pathlib import Path

import pytest

BASE = Path("/home/aseps/MCP")
PROJECT = BASE / "workspace/evaluasi-uu23-2014"
VALIDATOR = PROJECT / "scripts/validate_bagian_i.py"
CLEAN = PROJECT / "scripts/clean_bagian_i.py"


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(scope="module")
def val():
    return _load("validate_bagian_i_262", VALIDATOR)


@pytest.fixture(scope="module")
def clean():
    return _load("clean_bagian_i_262", CLEAN)


@pytest.fixture(scope="module")
def baseline(clean):
    return clean.load_baseline()


@pytest.fixture(scope="module")
def master():
    return {r["id_usulan"]: r for r in json.loads(
        (BASE / "storage/processed/saran_masukan_atomik/json/sarmak_master_atomik.json").read_text(encoding="utf-8"))}


def test_imbauan_murni_dinilai_fail(val, clean, baseline):
    rec = {"usulan_norma_baru": "Perjelas pembagian kekuasaan dengan merujuk pada prinsip "
                                "desentralisasi dan dekonsentrasi."}
    tier, codes, _ = val.evaluate(rec, clean, baseline)
    assert tier == "FAIL"
    assert any(c.startswith("F2") for c in codes)


def test_instruksi_tanpa_klausul_dinilai_fail(val, clean, baseline):
    rec = {"usulan_norma_baru": "Tambahkan ayat yang memuat keharusan pemerintah daerah "
                                "melakukan pengharmonisasian rancangan perda."}
    tier, codes, _ = val.evaluate(rec, clean, baseline)
    assert tier == "FAIL"
    assert any(c.startswith("F3") for c in codes)


def test_narasi_plus_norma_jadi_warn_w6(val, clean, baseline, master):
    rec = master["SARM-DAERAH-08-009"]
    tier, codes, _ = val.evaluate(rec, clean, baseline)
    assert tier == "WARN"
    assert any(c.startswith("W6") for c in codes)


def test_draft_tanpa_cue_jadi_warn_bukan_fail(val, clean, baseline, master):
    rec = master["SARM-DAERAH-08-015"]
    tier, codes, _ = val.evaluate(rec, clean, baseline)
    assert tier == "WARN"
    assert tier != "FAIL"


def test_data_aktif_tidak_ada_fail(val, clean):
    result = val.run(clean)
    baseline = json.loads((BASE / "storage/reports/bagian_i_gate_baseline.json").read_text(encoding="utf-8"))
    assert {r[0] for r in result["FAIL"]} == set(baseline["fail"])
    assert len(result["FAIL"]) == 35
    assert len(result["WARN"]) == 69
    assert len(result["PASS"]) == 53


def test_baseline_mencerminkan_keadaan_aktif(val, clean):
    result = val.run(clean)
    baseline = json.loads((BASE / "storage/reports/bagian_i_gate_baseline.json").read_text(encoding="utf-8"))
    assert set(baseline["warn"]) == {r[0] for r in result["WARN"]}
    assert set(baseline["fail"]) == {r[0] for r in result["FAIL"]}


def test_decide_fail_selalu_gagal(val):
    result = {"FAIL": [("SARM-X", ["F1"], "")], "WARN": [], "PASS": []}
    assert val.decide(result, set(), "warn") == 1
    assert val.decide(result, set(), "strict") == 1


def test_decide_strict_warn_baru_gagal(val):
    result = {"FAIL": [], "WARN": [("SARM-BARU", ["W1"], "")], "PASS": []}
    assert val.decide(result, {"SARM-LAMA"}, "strict") == 1
    assert val.decide(result, {"SARM-LAMA"}, "warn") == 0


def test_decide_strict_warn_dalam_baseline_lolos(val):
    result = {"FAIL": [], "WARN": [("SARM-LAMA", ["W1"], "")], "PASS": []}
    assert val.decide(result, {"SARM-LAMA"}, "strict") == 0


def test_data_aktif_lolos_strict(val, clean):
    result = val.run(clean)
    baseline = json.loads((BASE / "storage/reports/bagian_i_gate_baseline.json").read_text(encoding="utf-8"))
    assert val.decide(result, set(baseline["warn"]), "strict", set(baseline["fail"])) == 0
