"""TASK-229: reklasifikasi fragmen section M/BB dan idempotensi."""

import copy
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
RECLASS = ROOT / "scripts/reclassify_fragmen_m_bb_sulsel.py"
MASTER = ROOT / "storage/processed/saran_masukan_atomik/json/sarmak_master_atomik.json"


def _load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(scope="module")
def reclass():
    return _load(RECLASS, "reclassify_fragmen_mbb_task229")


@pytest.fixture(scope="module")
def records():
    return json.loads(MASTER.read_text(encoding="utf-8"))


def test_plan_is_idempotent_after_apply(reclass, records):
    plan = reclass.plan_fix(records)
    assert plan["conflicts"] == []
    assert plan["changes"] == []


def test_plan_maps_four_fragments_and_applies_cleanly(reclass, records):
    base_counts = reclass._counts(records)
    work = copy.deepcopy(records)
    by_id = {r["id_usulan"]: r for r in work}
    for spec in reclass.TARGETS:
        rec = by_id[spec["fragmen"]]
        rec.pop("status_record", None)
        rec.pop("fragmen_dari", None)

    plan = reclass.plan_fix(work)
    assert len(plan["changes"]) == 4
    assert all(len(c["fields"]) == 2 for c in plan["changes"])
    assert {c["id_usulan"]: c["matrix"] for c in plan["changes"]} == {
        "SARM-DAERAH-08-170": "SARM-DAERAH-08-078",
        "SARM-DAERAH-08-171": "SARM-DAERAH-08-078",
        "SARM-DAERAH-08-172": "SARM-DAERAH-08-079",
        "SARM-DAERAH-08-177": "SARM-DAERAH-08-095",
    }

    reclass.apply_plan(work, plan)
    assert reclass._counts(work) == base_counts
    assert reclass.plan_fix(work)["changes"] == []
