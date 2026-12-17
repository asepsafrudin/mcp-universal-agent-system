"""Pengujian unit untuk scripts/ops/update_librechat_agent_artifacts.py."""

from __future__ import annotations

from scripts.ops.update_librechat_agent_artifacts import (
    ARTIFACT_PLAYBOOK_BLOCK,
    ARTIFACT_PLAYBOOK_MARKER,
    ARTIFACT_PLAYBOOK_MARKER_V1,
    TARGET_AGENT_NAMES,
    upsert_playbook,
)


def test_target_agents_include_all_five_personas() -> None:
    expected = {
        "Build & Diagram",
        "Riset Regulasi",
        "Audit & Ekstraksi",
        "Draft Naskah",
        "Loket ULA Bangda",
    }
    assert set(TARGET_AGENT_NAMES) == expected


def test_upsert_playbook_append_and_idempotent() -> None:
    base = "Instruksi awal agent."
    updated, action = upsert_playbook(base)
    assert action == "append"
    assert updated.startswith(base)
    assert ARTIFACT_PLAYBOOK_MARKER in updated

    second, action2 = upsert_playbook(updated)
    assert action2 == "skip"
    assert second == updated


def test_upsert_playbook_upgrades_v1_to_v2() -> None:
    v1_doc = f"Instruksi inti.\n\n{ARTIFACT_PLAYBOOK_MARKER_V1}\nIsi v1 lama."
    upgraded, action = upsert_playbook(v1_doc)
    assert action == "upgrade"
    assert ARTIFACT_PLAYBOOK_MARKER_V1 not in upgraded
    assert ARTIFACT_PLAYBOOK_MARKER in upgraded
    assert upgraded.startswith("Instruksi inti.")
    assert upgraded.endswith(ARTIFACT_PLAYBOOK_BLOCK)
