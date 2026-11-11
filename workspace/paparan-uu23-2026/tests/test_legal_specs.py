import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

import common

SKILL = common.ROOT / ".commandcode" / "skills" / "legal-source-registry"
SKILL_SCRIPTS = SKILL / "scripts"
SPEC_DIR = SKILL / "references" / "laws"
REGISTRY = common.PROJECT / "storage" / "legal" / "registry.json"
SOURCES = common.PROJECT / "storage" / "legal" / "sources.json"

if str(SKILL_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SKILL_SCRIPTS))

import build_legal_registry as blr
import legal_specs as ls
import validate_legal_specs as v


def _specs():
    return {path.stem: json.loads(path.read_text(encoding="utf-8")) for path in SPEC_DIR.glob("*.json")}


def _project_path(spec) -> Path:
    path = Path(spec["source"]["local_path"])
    if path.is_absolute():
        return path
    root = common.ROOT if spec["source"].get("path_root") == "repo" else common.PROJECT
    return root / path


def _copy_specs(target: Path) -> None:
    for path in SPEC_DIR.glob("*.json"):
        shutil.copy(path, target / path.name)


def test_semua_spec_valid():
    assert v.validate_specs(SPEC_DIR) == []


def test_spec_wajib_ada():
    assert {"UU-23-2014", "UUD-1945", "UU-1-2022", "UU-12-2011", "PERPRES-141-2024",
            "PERMENKO-6-2024"} <= {spec["law_id"] for spec in _specs().values()}


def test_spec_local_path_ada():
    for name, spec in _specs().items():
        assert _project_path(spec).exists(), f"{name}: local_path hilang"


@pytest.mark.skipif(not REGISTRY.exists(), reason="registry belum dibangun")
def test_registry_dan_sources_valid():
    assert v.validate_file(REGISTRY, v.REGISTRY_SCHEMA, "registry") == []
    assert v.validate_file(SOURCES, v.SOURCES_SCHEMA, "sources") == []


@pytest.mark.skipif(not REGISTRY.exists(), reason="registry belum dibangun")
def test_spec_expectations_cocok_dengan_registry():
    registry = json.loads(REGISTRY.read_text(encoding="utf-8"))
    for name, spec in _specs().items():
        law = registry["laws"][spec["law_id"]]
        assert law["pasal_count"] == spec["expectations"]["pasal_count"], name
        assert set(spec["expectations"]["required_pasal"]) <= set(law["pasal"]), name

    hkpd = _specs()["uu-1-2022"]
    target = {item["law_id"]: set(item["expected_pasal"])
              for item in hkpd["revocations"]["article_targets"]}
    assert target["UU-23-2014"] == set(registry["laws"]["UU-1-2022"]["revocations"]["pasal_uu23_terdampak"])


@pytest.mark.skipif(not REGISTRY.exists(), reason="registry belum dibangun")
def test_permenko_6_2024_memuat_pasal_68():
    registry = json.loads(REGISTRY.read_text(encoding="utf-8"))
    law = registry["laws"]["PERMENKO-6-2024"]
    assert law["pasal_count"] == 355
    assert "68" in law["pasal"]
    assert "Asisten Deputi Koordinasi Desentralisasi" in law["pasal"]["68"]["teks"]


@pytest.mark.skipif(not REGISTRY.exists(), reason="registry belum dibangun")
def test_perpres_141_terdaftar_55_pasal():
    registry = json.loads(REGISTRY.read_text(encoding="utf-8"))
    law = registry["laws"]["PERPRES-141-2024"]
    assert law["pasal_count"] == 55
    assert "55" in law["pasal"]
    targets = {affect["law_id"] for affect in law["revocations"]["affects"]}
    assert "PERPRES-73-2020" in targets
    catalog_ids = {entry["law_id"] for entry in registry["catalog"]}
    assert "PERPPU-2-2022" in catalog_ids


@pytest.mark.skipif(not REGISTRY.exists(), reason="registry belum dibangun")
def test_uu12_terdaftar_104_pasal():
    registry = json.loads(REGISTRY.read_text(encoding="utf-8"))
    law = registry["laws"]["UU-12-2011"]
    assert law["pasal_count"] == 104
    assert "104" in law["pasal"]
    assert any(affect["law_id"] == "UU-10-2004" for affect in law["revocations"]["affects"])


def test_spec_tanpa_pasal_count_ditolak(tmp_path):
    spec = _specs()["uu-1-2022"]
    spec["expectations"].pop("pasal_count")
    (tmp_path / "rusak.json").write_text(json.dumps(spec), encoding="utf-8")
    problems = v.validate_specs(tmp_path)
    assert any("pasal_count" in problem for problem in problems)


def test_spec_url_kosong_ditolak(tmp_path):
    spec = _specs()["uud-1945"]
    spec["source"]["file_url"] = ""
    (tmp_path / "rusak.json").write_text(json.dumps(spec), encoding="utf-8")
    problems = v.validate_specs(tmp_path)
    assert any("file_url" in problem for problem in problems)


def test_spec_law_id_duplikat_ditolak(tmp_path):
    spec = _specs()["uud-1945"]
    (tmp_path / "a.json").write_text(json.dumps(spec), encoding="utf-8")
    (tmp_path / "b.json").write_text(json.dumps(spec), encoding="utf-8")
    problems = v.validate_specs(tmp_path)
    assert any("duplikat" in problem for problem in problems)


def test_check_law_daftar_isi_kurang_satu_pasal():
    law = {"pasal_count": 2, "pasal": {"1": {}, "2": {}}}
    spec = {
        "law_id": "UU-9-2020",
        "expectations": {
            "pasal_count": 2,
            "required_pasal": ["1"],
            "toc_pasal": ["1", "2", "3"],
            "require_contiguous": True,
        },
    }
    problems = ls.check_law(law, spec)
    assert any("daftar isi" in problem and "3" in problem for problem in problems)


def test_check_law_pasal_wajib_hilang():
    law = {"pasal_count": 1, "pasal": {"1": {}}}
    spec = {
        "law_id": "UU-9-2020",
        "expectations": {"pasal_count": 1, "required_pasal": ["1", "2"]},
    }
    assert any("pasal wajib hilang" in problem for problem in ls.check_law(law, spec))


def test_check_law_lubang_numerik_ditolak():
    law = {"pasal_count": 2, "pasal": {"1": {}, "3": {}}}
    spec = {
        "law_id": "UU-9-2020",
        "expectations": {"pasal_count": 2, "required_pasal": ["1"], "require_contiguous": True},
    }
    assert any("tidak kontinu" in problem for problem in ls.check_law(law, spec))


@pytest.mark.skipif(not SOURCES.exists(), reason="sources.json belum ada")
def test_verify_sources_menolak_hash_berubah():
    sources = json.loads(SOURCES.read_text(encoding="utf-8"))
    sources["sources"][0]["sha256"] = "0" * 64
    problems = blr.verify_sources(sources)
    assert any("sha256 sumber berubah" in problem for problem in problems)


@pytest.mark.skipif(not REGISTRY.exists(), reason="registry belum dibangun")
def test_build_gagal_bila_daftar_isi_tidak_lengkap(tmp_path):
    _copy_specs(tmp_path)
    uud_path = tmp_path / "uud-1945.json"
    spec = json.loads(uud_path.read_text(encoding="utf-8"))
    keys = sorted(json.loads(REGISTRY.read_text(encoding="utf-8"))["laws"]["UUD-1945"]["pasal"])
    spec["expectations"]["toc_pasal"] = [key for key in keys if key != "37"]
    uud_path.write_text(json.dumps(spec), encoding="utf-8")

    result = subprocess.run(
        [sys.executable, "scripts/build_legal_registry.py",
         "--specs-dir", str(tmp_path), "--out", str(tmp_path / "registry.json")],
        cwd=common.PROJECT,
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert result.returncode == 1
    assert "daftar isi" in result.stdout


@pytest.mark.skipif(not REGISTRY.exists(), reason="registry belum dibangun")
def test_build_gagal_bila_frasa_pencabutan_hilang(tmp_path):
    _copy_specs(tmp_path)
    hkpd_path = tmp_path / "uu-1-2022.json"
    spec = json.loads(hkpd_path.read_text(encoding="utf-8"))
    spec["revocations"]["phrase"] = "frasa yang tidak ada di naskah"
    hkpd_path.write_text(json.dumps(spec), encoding="utf-8")

    result = subprocess.run(
        [sys.executable, "scripts/build_legal_registry.py",
         "--specs-dir", str(tmp_path), "--out", str(tmp_path / "registry.json")],
        cwd=common.PROJECT,
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert result.returncode == 1
    assert "pencabutan gagal" in result.stdout


@pytest.mark.skipif(not SOURCES.exists(), reason="sources.json belum ada")
def test_build_gagal_bila_hash_sumber_berubah(tmp_path):
    sources = json.loads(SOURCES.read_text(encoding="utf-8"))
    sources["sources"][0]["sha256"] = "0" * 64
    sources_path = tmp_path / "sources.json"
    sources_path.write_text(json.dumps(sources), encoding="utf-8")

    result = subprocess.run(
        [sys.executable, "scripts/build_legal_registry.py",
         "--sources", str(sources_path), "--out", str(tmp_path / "registry.json")],
        cwd=common.PROJECT,
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert result.returncode == 1
    assert "sha256 sumber berubah" in result.stdout
