"""TASK-228: status FRAGMEN, reklasifikasi section P, dan filter render."""

import copy
import importlib.util
import json
from pathlib import Path

import pytest
from jsonschema import Draft7Validator, ValidationError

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
RECLASS = ROOT / "scripts/reclassify_fragmen_p_sulsel.py"
LINTER = ROOT / "scripts/lint_sarmak_atomik.py"
GENERATOR = ROOT / "workspace/korespondensi-server/scripts/generate_matriks_komparasi_redline_v4.py"
SCHEMA = ROOT / "config/schemas/sarmak_atomik.schema.json"
MASTER = ROOT / "storage/processed/saran_masukan_atomik/json/sarmak_master_atomik.json"


def _load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(scope="module")
def reclass():
    return _load(RECLASS, "reclassify_fragmen_p_task228")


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
    assert {c["matrix"] for c in plan["changes"]} == {
        "SARM-DAERAH-08-080", "SARM-DAERAH-08-081",
    }

    reclass.apply_plan(work, plan)
    assert reclass._counts(work) == base_counts
    assert reclass.plan_fix(work)["changes"] == []


def test_generator_filters_fragmen():
    gen = _load(GENERATOR, "gen_matriks_v4_task228")
    assert gen.is_active_record({"status_record": "FRAGMEN"}) is False
    assert gen.is_active_record({"status_record": "DIGABUNG"}) is False
    assert gen.is_active_record({"status_record": "AKTIF"}) is True
    assert gen.is_active_record({}) is True


def test_linter_fragmen_guards():
    lint = _load(LINTER, "lint_sarmak_atomik_task228")
    ok = {
        "id_usulan": "SARM-DAERAH-08-176",
        "status_record": "FRAGMEN",
        "fragmen_dari": "SARM-DAERAH-08-081",
    }
    assert lint._status_record_messages(ok) == []
    assert lint._status_record_messages(
        {"id_usulan": "SARM-DAERAH-08-176", "status_record": "FRAGMEN"})
    assert lint._status_record_messages(
        {"id_usulan": "SARM-DAERAH-08-176", "fragmen_dari": "SARM-DAERAH-08-081"})

    target = {"id_usulan": "SARM-DAERAH-08-081"}
    assert lint._status_relation_messages([ok, target]) == []
    assert lint._status_relation_messages([ok])


def test_schema_accepts_fragmen(records):
    schema = json.loads(SCHEMA.read_text(encoding="utf-8"))
    validator = Draft7Validator(schema)
    rec = copy.deepcopy(next(r for r in records if r["id_usulan"] == "SARM-DAERAH-08-176"))
    rec.update({"status_record": "FRAGMEN", "fragmen_dari": "SARM-DAERAH-08-081"})
    validator.validate(rec)

    rec["status_record"] = "FRAGMENT"
    with pytest.raises(ValidationError):
        validator.validate(rec)
