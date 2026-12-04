"""TASK-226: regresi merge matriks–catatan, provenance, atomizer, dan filter render."""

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
MERGE = ROOT / "scripts/merge_matriks_catatan.py"
ATOMIZER = ROOT / "scripts/atomize_saran_daerah_squad1.py"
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
def merge():
    return _load(MERGE, "merge_matriks_catatan")


@pytest.fixture(scope="module")
def records():
    return json.loads(MASTER.read_text(encoding="utf-8"))


def _by_id(records):
    return {r["id_usulan"]: r for r in records}


def test_plan_has_three_pairs_and_no_conflicts(merge, records):
    plan = merge.plan_merge(records)
    assert len(plan["pairs"]) == 3
    assert plan["conflicts"] == []
    assert {p["evidence"]["note"] for p in plan["pairs"]} == {
        "SARM-DAERAH-08-160", "SARM-DAERAH-08-161", "SARM-DAERAH-08-162",
    }
    assert {p["evidence"]["matrix"] for p in plan["pairs"]} == {
        "SARM-DAERAH-08-067", "SARM-DAERAH-08-068", "SARM-DAERAH-08-069",
    }


def test_apply_sets_provenance_and_is_idempotent(merge, records):
    work = copy.deepcopy(records)
    plan = merge.plan_merge(work)
    merge.apply_plan(work, plan)

    by_id = _by_id(work)
    for spec in merge.PILOT_PAIRS:
        matrix, note = by_id[spec["matrix"]], by_id[spec["note"]]
        assert matrix["pokok_masalah"] == merge.clean_note_text(note["pokok_masalah"])
        assert matrix["pokok_masalah_sumber"] == spec["note"]
        assert matrix["catatan_butir"] == spec["butir"]
        assert note["status_record"] == "DIGABUNG"
        assert note["digabung_ke"] == spec["matrix"]
        assert note["catatan_butir"] == spec["butir"]

    second = merge.plan_merge(work)
    assert second["changes"] == []
    assert second["conflicts"] == []
    assert all(p["already_applied"] for p in second["pairs"])


def test_text_conservation_and_protected_fields(merge, records):
    work = copy.deepcopy(records)
    plan = merge.plan_merge(work)
    merge.apply_plan(work, plan)
    conservation = merge._conservation(records, work)
    assert conservation["multiset_ok"] is True
    assert conservation["text_values_missing"] == 0
    assert conservation["protected_text_ok"] is True


def test_second_apply_is_noop(merge, records):
    work = copy.deepcopy(records)
    merge.apply_plan(work, merge.plan_merge(work))
    snapshot = copy.deepcopy(work)
    plan = merge.plan_merge(work)
    merge.apply_plan(work, plan)
    assert work == snapshot


def test_generator_filters_digabung():
    gen = _load(GENERATOR, "gen_matriks_v4_task226")
    assert gen.is_active_record({}) is True
    assert gen.is_active_record({"status_record": "AKTIF"}) is True
    assert gen.is_active_record({"status_record": "DIGABUNG"}) is False
    assert gen.is_active_record({"status_record": "FRAGMEN"}) is False


def test_atomizer_narrative_does_not_triplicate():
    atom = _load(ATOMIZER, "atomize_saran_daerah_squad1_task226")
    body = "Saat ini pelatihan fokus pasar dalam negeri. Ada potensi pasar internasional."
    rec = atom.build_narrative_record(
        "08", 1, "Pemerintah Provinsi Sulawesi Selatan", "doc.md",
        "G. PEMBAGIAN URUSAN PEMERINTAHAN BIDANG TENAGA KERJA (Halaman 79)",
        {"title": "Pelatihan Kerja", "body": [body]},
    )
    assert rec["pokok_masalah"] == body
    assert rec["bunyi_rekomendasi_saran"] is None
    assert rec["usulan_norma_baru"] is None
    assert not (
        rec["pokok_masalah"] == rec["bunyi_rekomendasi_saran"] == rec["usulan_norma_baru"]
    )


def test_linter_status_guards():
    lint = _load(LINTER, "lint_sarmak_atomik_task226")
    valid = {
        "id_usulan": "SARM-DAERAH-08-160",
        "status_record": "DIGABUNG",
        "digabung_ke": "SARM-DAERAH-08-067",
        "catatan_butir": "4",
    }
    assert lint._status_record_messages(valid) == []
    missing = {"id_usulan": "SARM-DAERAH-08-160", "status_record": "DIGABUNG"}
    assert lint._status_record_messages(missing)
    wrong = {"id_usulan": "SARM-DAERAH-08-160", "digabung_ke": "SARM-DAERAH-08-067"}
    assert lint._status_record_messages(wrong)

    matrix = {"id_usulan": "SARM-DAERAH-08-067", "pokok_masalah": "x",
              "pokok_masalah_sumber": "SARM-DAERAH-08-160"}
    assert lint._status_relation_messages([valid, matrix]) == []
    assert lint._status_relation_messages([valid])


def test_schema_accepts_provenance_fields(records):
    schema = json.loads(SCHEMA.read_text(encoding="utf-8"))
    validator = Draft7Validator(schema)
    by_id = _by_id(records)

    note = copy.deepcopy(by_id["SARM-DAERAH-08-160"])
    note.update({"status_record": "DIGABUNG", "digabung_ke": "SARM-DAERAH-08-067",
                 "catatan_butir": "4"})
    validator.validate(note)

    matrix = copy.deepcopy(by_id["SARM-DAERAH-08-067"])
    matrix.update({"pokok_masalah": "catatan", "pokok_masalah_sumber": "SARM-DAERAH-08-160",
                   "catatan_butir": "4"})
    validator.validate(matrix)

    note["status_record"] = "MERGED"
    with pytest.raises(ValidationError):
        validator.validate(note)
