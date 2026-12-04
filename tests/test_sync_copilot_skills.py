"""Tes drift dan sinkronisasi aman skill native Copilot."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts" / "ops"))

import sync_copilot_skills as sync  # noqa: E402


def _write(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def test_compare_reports_missing_changed_and_stale_without_writing(tmp_path):
    source = tmp_path / "source"
    destination = tmp_path / "destination"
    _write(source / "alpha" / "SKILL.md", "canonical")
    _write(source / "alpha" / "references" / "guide.md", "guide")
    _write(destination / "alpha" / "SKILL.md", "local edit")
    _write(destination / "old-skill" / "SKILL.md", "stale")

    state = sync.compare_mirror(source, destination)

    assert state.missing == ("alpha/references/guide.md",)
    assert state.changed == ("alpha/SKILL.md",)
    assert state.stale == ("old-skill/SKILL.md",)
    assert (source / "alpha" / "references" / "guide.md").exists()
    assert (destination / "alpha" / "SKILL.md").read_text(encoding="utf-8") == "local edit"


def test_sync_copies_missing_files_and_preserves_stale_files(tmp_path):
    source = tmp_path / "source"
    destination = tmp_path / "destination"
    _write(source / "alpha" / "SKILL.md", "canonical")
    _write(source / "alpha" / "__pycache__" / "ignored.pyc", "cache")
    _write(destination / "old-skill" / "SKILL.md", "stale")

    result = sync.synchronize_mirror(source, destination)

    assert result.copied == ("alpha/SKILL.md",)
    assert (destination / "alpha" / "SKILL.md").read_text(encoding="utf-8") == "canonical"
    assert (destination / "old-skill" / "SKILL.md").is_file()
    assert not (destination / "alpha" / "__pycache__").exists()
    assert result.after.stale == ("old-skill/SKILL.md",)


def test_sync_refuses_to_overwrite_changed_files_without_explicit_flag(tmp_path):
    source = tmp_path / "source"
    destination = tmp_path / "destination"
    _write(source / "alpha" / "SKILL.md", "canonical")
    _write(destination / "alpha" / "SKILL.md", "local edit")

    result = sync.synchronize_mirror(source, destination)

    assert result.conflicts == ("alpha/SKILL.md",)
    assert result.copied == ()
    assert (destination / "alpha" / "SKILL.md").read_text(encoding="utf-8") == "local edit"


def test_explicit_overwrite_replaces_changed_files_but_does_not_delete_stale(tmp_path):
    source = tmp_path / "source"
    destination = tmp_path / "destination"
    _write(source / "alpha" / "SKILL.md", "canonical")
    _write(destination / "alpha" / "SKILL.md", "local edit")
    _write(destination / "old-skill" / "SKILL.md", "stale")

    result = sync.synchronize_mirror(source, destination, overwrite=True)

    assert result.copied == ("alpha/SKILL.md",)
    assert (destination / "alpha" / "SKILL.md").read_text(encoding="utf-8") == "canonical"
    assert (destination / "old-skill" / "SKILL.md").is_file()
    assert result.after.stale == ("old-skill/SKILL.md",)


def test_real_source_includes_compatibility_symlink_skills_and_excludes_caches():
    files = sync.collect_source_files(sync.SOURCE_ROOT)
    skill_names = {path.parts[0] for path in files if path.name == "SKILL.md"}

    assert len(skill_names) == len([path for path in sync.SOURCE_ROOT.iterdir() if path.is_dir()])
    assert {
        "code-and-ui-audit",
        "frontend-design",
        "gdrive-index",
        "legal-source-registry",
    }.issubset(skill_names)
    assert not any("__pycache__" in path.parts or path.suffix == ".pyc" for path in files)


def test_source_rejects_symlink_outside_trusted_skill_root(tmp_path):
    source = tmp_path / "source"
    external = tmp_path / "external"
    source.mkdir()
    external.mkdir()
    _write(external / "SKILL.md", "external")
    (source / "linked-skill").symlink_to(external, target_is_directory=True)

    with pytest.raises(sync.SyncError, match="tidak tepercaya"):
        sync.collect_source_files(source)
