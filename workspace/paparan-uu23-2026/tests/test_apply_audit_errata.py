import json
from pathlib import Path

import pytest

import apply_audit_errata as aae


def _write(path: Path, payload) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _project(tmp_path: Path) -> tuple[Path, Path, dict]:
    project = tmp_path / "project"
    path = project / "storage" / "semantic" / "dok.json"
    payload = {
        "slug": "dok",
        "model_cards": {
            "5": {"card": {"data": [{"nilai": "A", "konteks": "x"},
                                    {"nilai": "B", "konteks": "y"}]}},
            "11": {"card": {"data": [{"nilai": "1700", "konteks": "target"},
                                     {"nilai": "809.6", "konteks": "realisasi"}]}}
        }
    }
    _write(path, payload)
    return project, path, payload


def test_apply_operations_set_dan_delete_matching():
    payload = {"a": {"data": [{"nilai": "1700"}, {"nilai": "809.6"}]}}
    result, notes = aae.apply_operations(payload, [
        {"op": "set", "path": "/a/data/0/nilai", "value": "baru"},
        {"op": "delete_matching", "path": "/a/data", "match": {"nilai": "baru"}},
    ])
    assert result["a"]["data"] == [{"nilai": "809.6"}]
    assert len(notes) == 2
    assert payload["a"]["data"][0]["nilai"] == "1700"  # sumber tidak dimutasi


def test_apply_operations_idempoten():
    payload = {"a": [{"nilai": "1700"}]}
    once, _ = aae.apply_operations(payload, [
        {"op": "delete_matching", "path": "/a", "match": {"nilai": "1700"}}])
    twice, _ = aae.apply_operations(once, [
        {"op": "delete_matching", "path": "/a", "match": {"nilai": "1700"}}])
    assert once == twice == {"a": []}


def test_process_group_menulis_dan_idempoten(tmp_path):
    project, path, _ = _project(tmp_path)
    entry = {
        "id": "R1", "kind": "card_rewrite", "slug": "dok", "page": 11,
        "file": "storage/semantic/dok.json", "status": "pending",
        "approved_by": "test", "operations": [
            {"op": "delete_matching", "path": "/model_cards/11/card/data",
             "match": {"nilai": "1700"}},
        ],
    }
    first = aae.process_group([entry], project, write=True)
    assert first[0]["status"] == "applied"
    assert first[0]["before_sha256"] != first[0]["after_sha256"]
    second = aae.process_group([entry], project, write=True)
    assert second[0]["status"] == "already_applied"


def test_dry_run_tidak_menulis(tmp_path):
    project, path, payload = _project(tmp_path)
    entry = {
        "id": "R1", "kind": "card_rewrite", "slug": "dok", "page": 11,
        "file": "storage/semantic/dok.json", "status": "pending",
        "approved_by": "test", "operations": [
            {"op": "set", "path": "/model_cards/5/card/data/0/nilai", "value": "Z"},
        ],
    }
    record = aae.process_group([entry], project, write=False)
    assert record[0]["status"] == "planned"
    assert json.loads(path.read_text(encoding="utf-8")) == payload


def test_hash_mismatch_ditolak(tmp_path):
    project, _, _ = _project(tmp_path)
    entry = {
        "id": "R1", "kind": "card_rewrite", "slug": "dok", "page": 11,
        "file": "storage/semantic/dok.json", "status": "pending",
        "approved_by": "test", "expected_before_sha256": "salah",
        "operations": [{"op": "set", "path": "/model_cards/5/card/data/0/nilai", "value": "Z"}],
    }
    record = aae.process_group([entry], project, write=True)
    assert record[0]["status"] == "error"
    assert "sha256" in record[0]["reason"]


def test_validate_entry_mewajibkan_approval_dan_operasi(tmp_path):
    project, _, _ = _project(tmp_path)
    entry = {
        "id": "R9", "kind": "card_rewrite", "slug": "dok", "page": 5,
        "file": "storage/semantic/dok.json", "status": "pending",
        "evidence_ref": "x",
    }
    errors = aae.validate_entry(entry, project)
    assert any("approved_by" in error for error in errors)
    assert any("operations" in error for error in errors)


def test_validate_entry_menolak_path_keluar_proyek(tmp_path):
    project, _, _ = _project(tmp_path)
    entry = {
        "id": "R9", "kind": "card_rewrite", "slug": "dok", "page": 5,
        "file": "../../etc/passwd", "status": "deferred", "evidence_ref": "x",
    }
    errors = aae.validate_entry(entry, project)
    assert any("keluar dari proyek" in error for error in errors)
