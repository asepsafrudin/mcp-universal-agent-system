"""TASK-230: verifikasi rekonstruksi Pengelolaan Hutan 08-094 + baseline BB."""

import importlib.util
import json
from pathlib import Path

import pytest

_DATA_ATOMIK = (
    Path(__file__).resolve().parents[1]
    / "storage/processed/saran_masukan_atomik/json/sarmak_master_atomik.json"
)
pytestmark = pytest.mark.skipif(
    not _DATA_ATOMIK.is_file(),
    reason=("butuh storage/processed/saran_masukan_atomik/json/sarmak_master_atomik.json "
            "(tidak tersedia di runner CI)"),
)

ROOT = Path(__file__).resolve().parents[1]
REPAIR = ROOT / "scripts/repair_pengelolaan_hutan_stitching.py"
MASTER = ROOT / "storage/processed/saran_masukan_atomik/json/sarmak_master_atomik.json"
BASELINE = ROOT / "storage/reports/matriks_komparasi_lampiran_uu23.json"
SOURCE = ROOT / "storage/reports/saran_masukan_daerah_extracted/08_Prov_Sulawesi_Selatan_Surat_Penyampaian_Usulan_UU_Pemda.md"


def _load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_plan_is_idempotent_after_apply():
    repair = _load(REPAIR, "repair_pengelolaan_hutan_task230")
    records = json.loads(MASTER.read_text(encoding="utf-8"))
    baseline = json.loads(BASELINE.read_text(encoding="utf-8"))
    plan = repair.plan_fix(records, baseline)
    assert plan["conflicts"] == []
    assert plan["changes"]["master"] == {}
    assert plan["changes"]["baseline"] is None
    assert plan["changes"]["source"] is None


def test_proposal_and_baseline_contain_full_text():
    repair = _load(REPAIR, "repair_pengelolaan_hutan_task230_text")
    records = json.loads(MASTER.read_text(encoding="utf-8"))
    baseline = json.loads(BASELINE.read_text(encoding="utf-8"))
    rec = next(r for r in records if r["id_usulan"] == "SARM-DAERAH-08-094")
    lines = [ln for ln in SOURCE.read_text(encoding="utf-8").splitlines()
             if ln.startswith("| 2 | Pengelolaan Hutan |")]
    assert lines
    verification = repair._verify_text(rec, baseline, lines[0])
    assert all(verification.values()), verification
    assert repair.PROPOSAL_PROVINSI.count("KHDTK") >= 1
    assert "inventarisasi potensi" in repair.PROPOSAL_PROVINSI
    eks = repair._new_eksisting()
    assert [b["huruf"] for b in eks["pusat"]["butir"]] == list("abcdefg")
    assert [b["huruf"] for b in eks["provinsi"]["butir"]] == list("abcdefgh")
