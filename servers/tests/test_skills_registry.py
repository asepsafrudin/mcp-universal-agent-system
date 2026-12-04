"""Tests for Agent Skill ingestion into the MCP skills registry."""
import asyncio
import textwrap
from pathlib import Path

import pytest

from servers.skills.tools import database, skill_load_registry


@pytest.fixture
def skills_db(tmp_path, monkeypatch):
    path = tmp_path / "skills.sqlite"
    monkeypatch.setattr(database, "DB_PATH", str(path))
    database.init_database()
    return path


def _write_skill(root, directory, *, name=None, description="A test skill.", body="# Instructions"):
    skill_dir = root / directory
    skill_dir.mkdir(parents=True)
    declared_name = name or skill_dir.name
    (skill_dir / "SKILL.md").write_text(
        textwrap.dedent(
            f"""\
            ---
            name: {declared_name}
            description: {description}
            metadata:
              version: "2"
            ---
            {body}
            """
        ),
        encoding="utf-8",
    )
    return skill_dir / "SKILL.md"


def test_agent_skill_index_preview_apply_and_stale_reporting(skills_db, tmp_path):
    source = tmp_path / "agent-skills"
    skill_file = _write_skill(source, "sample-skill", body="# Use the safe workflow")
    database.register_skill(
        name="removed-skill",
        description="No longer present on disk.",
        prompt_template="Old instructions",
        namespace=database.AGENT_SKILL_NAMESPACE,
    )

    preview = database.load_registry(str(source))

    assert preview["dry_run"] is True
    assert preview["registered"] == 1
    assert preview["updated"] == 0
    assert preview["errors"] == 0
    assert preview["stale_skills"] == ["removed-skill"]
    assert database.load_skill("sample-skill", database.AGENT_SKILL_NAMESPACE)["status"] == "not_found"

    applied = database.load_registry(str(source), dry_run=False)
    loaded = database.load_skill("sample-skill", database.AGENT_SKILL_NAMESPACE)

    assert applied["status"] == "loaded"
    assert applied["registered"] == 1
    assert loaded["success"] is True
    assert "# Use the safe workflow" in loaded["skill"]["prompt_template"]
    assert str(skill_file.resolve()) in loaded["skill"]["prompt_template"]

    unchanged = database.load_registry(str(source))
    assert unchanged["registered"] == 0
    assert unchanged["updated"] == 0
    assert unchanged["unchanged"] == 1


def test_invalid_and_duplicate_agent_skills_are_reported_without_writes(skills_db, tmp_path):
    source = tmp_path / "agent-skills"
    _write_skill(
        source,
        "invalid-skill",
        description="[unterminated",
    )
    _write_skill(source / "one", "duplicate-skill")
    _write_skill(source / "two", "duplicate-skill")

    result = database.load_registry(str(source))

    assert result["errors"] == 2
    assert result["registered"] == 1
    statuses = {detail["status"] for detail in result["details"]}
    assert "invalid_agent_skill" in statuses
    assert "duplicate_agent_skill_name" in statuses
    assert database.list_skills(namespace=database.AGENT_SKILL_NAMESPACE)["count"] == 0


def test_agent_skill_registry_rejects_symlink_outside_trusted_root(skills_db, tmp_path):
    source = tmp_path / "agent-skills"
    external = tmp_path / "external-skill"
    source.mkdir()
    _write_skill(tmp_path, "external-skill")
    (source / "linked-skill").symlink_to(external, target_is_directory=True)

    result = database.load_registry(str(source))

    assert result["success"] is False
    assert result["status"] == "invalid_registry_source"
    assert result["errors"] == 1
    assert database.list_skills(namespace=database.AGENT_SKILL_NAMESPACE)["count"] == 0


def test_yaml_registry_entries_remain_supported_in_dry_run(skills_db, tmp_path):
    source = tmp_path / "registry"
    source.mkdir()
    (source / "existing-format.yaml").write_text(
        textwrap.dedent(
            """\
            name: legacy-skill
            namespace: development
            category: operations
            description: Existing YAML registry format.
            prompt_template: Follow the existing YAML workflow.
            version: 1
            """
        ),
        encoding="utf-8",
    )

    result = database.load_registry(str(source))

    assert result["registered"] == 1
    assert result["errors"] == 0
    assert database.load_skill("legacy-skill", "development")["status"] == "not_found"


def test_skill_load_registry_tool_defaults_to_preview(monkeypatch):
    calls = []

    def fake_load_registry(registry_dir, *, dry_run):
        calls.append((registry_dir, dry_run))
        return {"success": True, "dry_run": dry_run}

    monkeypatch.setattr(skill_load_registry, "load_registry", fake_load_registry)

    result = asyncio.run(
        skill_load_registry.SkillLoadRegistryTool().execute({"registry_dir": "/tmp/skills"})
    )

    assert result.success is True
    assert calls == [("/tmp/skills", True)]


def test_skill_load_registry_tool_rejects_non_boolean_dry_run(monkeypatch):
    def unexpected_load(*args, **kwargs):
        pytest.fail("registry loader must not run for an invalid dry_run value")

    monkeypatch.setattr(skill_load_registry, "load_registry", unexpected_load)

    result = asyncio.run(skill_load_registry.SkillLoadRegistryTool().execute({"dry_run": 1}))

    assert result.success is False
    assert result.error_code == "INVALID_PARAMETERS"


def test_workspace_agent_skills_have_valid_frontmatter_and_preview_cleanly(skills_db):
    repo_root = Path(__file__).resolve().parents[2]
    skill_root = repo_root / ".agents" / "skills"
    skill_dirs = [path for path in skill_root.iterdir() if path.is_dir()]
    skill_files = sorted(
        path for path in database._iter_registry_files(skill_root)
        if path.name == "SKILL.md"
    )

    assert skill_files
    assert len(skill_files) == len(skill_dirs)
    for skill_file in skill_files:
        parsed = database._parse_agent_skill_file(skill_file)
        assert parsed["name"] == skill_file.parent.name
        assert parsed["description"]
        assert parsed["source_hash"]

    preview = database.load_registry(str(skill_root))
    assert preview["registered"] == len(skill_files)
    assert preview["errors"] == 0


def test_skill_recall_filters_common_words_and_requires_relevant_terms(skills_db):
    database.register_skill(
        name="mcp-handshake",
        description="Diagnose MCP stdio initialize and tools/list handshake failures.",
        prompt_template="Verify the initialize response and tool listing.",
    )
    database.register_skill(
        name="generic-workflow",
        description="A general reusable workflow.",
        prompt_template="Use the instructions and follow the process.",
    )

    relevant = database.recall_skills("What is the MCP stdio handshake?", limit=3)
    generic = database.recall_skills("What is 19 plus 24?", limit=3)

    assert [skill["name"] for skill in relevant["results"]] == ["mcp-handshake"]
    assert "prompt_template" not in relevant["results"][0]
    assert generic["results"] == []


def test_skill_recall_deduplicates_names_and_prefers_workspace_skill(skills_db):
    database.register_skill(
        name="frontend-dev",
        description="Frontend development patterns.",
        prompt_template="Legacy registry copy.",
        namespace="development",
    )
    database.register_skill(
        name="frontend-dev",
        description="React dashboard accessibility and performance.",
        prompt_template="Workspace Agent Skill.",
        namespace=database.AGENT_SKILL_NAMESPACE,
    )

    result = database.recall_skills("React dashboard accessibility", limit=3)

    assert [skill["name"] for skill in result["results"]] == ["frontend-dev"]
    assert result["results"][0]["namespace"] == database.AGENT_SKILL_NAMESPACE
