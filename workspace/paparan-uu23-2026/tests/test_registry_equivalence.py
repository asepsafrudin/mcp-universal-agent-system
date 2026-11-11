import hashlib
import json

import pytest

import common

BASELINE = common.PROJECT / "storage" / "legal" / "baseline-274.json"
REGISTRY = common.PROJECT / "storage" / "legal" / "registry.json"
SOURCES = common.PROJECT / "storage" / "legal" / "sources.json"

pytestmark = pytest.mark.skipif(
    not (BASELINE.exists() and REGISTRY.exists() and SOURCES.exists()),
    reason="artefak registry TASK-274 tidak tersedia",
)


def _keys_digest(law):
    keys = "\n".join(law["pasal"].keys())
    return hashlib.sha256(keys.encode("utf-8")).hexdigest()


def _projection():
    registry = json.loads(REGISTRY.read_text(encoding="utf-8"))
    sources = json.loads(SOURCES.read_text(encoding="utf-8"))
    laws = {
        law_id: {
            "pasal_count": registry["laws"][law_id]["pasal_count"],
            "pasal_keys_sha256": _keys_digest(registry["laws"][law_id]),
            "source_sha256": registry["laws"][law_id]["source"]["sha256"],
        }
        for law_id in ("UU-23-2014", "UUD-1945", "UU-1-2022")
    }
    revocations = registry["laws"]["UU-1-2022"]["revocations"]
    affects = [
        {
            "law_id": affect["law_id"],
            "lingkup": affect["lingkup"],
            "pasal": [
                {
                    "rujukan": item["rujukan"],
                    "pasal": item["pasal"],
                    "sebagian": item["sebagian"],
                    "pasal_terdampak": item["pasal_terdampak"],
                }
                for item in affect.get("pasal", [])
            ],
        }
        for affect in revocations["affects"]
        if affect["law_id"] != "UU-11-2020"
    ]
    return {
        "laws": laws,
        "revocations": {
            "pasal_uu23_terdampak": revocations["pasal_uu23_terdampak"],
            "affects": affects,
        },
        "sources": {
            entry["law_id"]: {"sha256": entry["sha256"], "pages": entry["pages"]}
            for entry in sources["sources"]
            if entry["law_id"] in ("UUD-1945", "UU-1-2022")
        },
    }


def test_registry_equivalent_to_task_274():
    baseline = json.loads(BASELINE.read_text(encoding="utf-8"))
    baseline_affects = [
        affect for affect in baseline["revocations"]["affects"] if affect["law_id"] != "UU-11-2020"
    ]
    expected = {
        "laws": baseline["laws"],
        "revocations": {
            "pasal_uu23_terdampak": baseline["revocations"]["pasal_uu23_terdampak"],
            "affects": baseline_affects,
        },
        "sources": baseline["sources"],
    }
    assert _projection() == expected


def test_revocations_uu11_memuat_dua_pasal():
    registry = json.loads(REGISTRY.read_text(encoding="utf-8"))
    affect = next(
        item for item in registry["laws"]["UU-1-2022"]["revocations"]["affects"]
        if item["law_id"] == "UU-11-2020"
    )
    assert affect["pasal_terdampak"] == ["114", "176"]
    assert affect["perlu_tinjau_manual"] is True
