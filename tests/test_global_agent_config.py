"""Drift-gate & invariant untuk config global agent Antigravity.

Dua hal yang dijaga:

1. **Invariant template** (`config/global/GEMINI.md`): memuat marker wajib dan
   TIDAK memuat token tool usang (mis. `view_file`, `memory_save`) yang menjadi
   ciri drift lama.
2. **Drift-gate**: salinan global di `~/.gemini` (bila ada di mesin ini) harus
   identik dengan sumber kanonik repo.

Perbaiki drift dengan: `python3 scripts/ops/sync_global_agent_config.py`.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts" / "ops"))
sys.path.insert(0, str(ROOT / "scripts"))

import sync_global_agent_config as sync  # noqa: E402

TEMPLATE = ROOT / "config" / "global" / "GEMINI.md"
SKILLS = ROOT / "config" / "global" / "skills.json"

# Norma generik yang wajib ada di aturan global.
REQUIRED_MARKERS = ("Bahasa Indonesia", "sudo", "AGENTS.md", "docs/00-meta/")
# Token tool usang yang tidak boleh muncul lagi (drift v2.4).
STALE_TOKENS = (
    "view_file",
    "replace_file_content",
    "multi_replace_file_content",
    "memory_save",
    "mcp://openhands",
)


class TestTemplateInvariants:
    def test_template_exists(self):
        assert TEMPLATE.is_file(), f"template tidak ada: {TEMPLATE}"

    def test_has_required_markers(self):
        text = TEMPLATE.read_text(encoding="utf-8")
        missing = [m for m in REQUIRED_MARKERS if m not in text]
        assert not missing, f"marker wajib hilang dari template global: {missing}"

    def test_no_stale_tokens(self):
        text = TEMPLATE.read_text(encoding="utf-8")
        found = [t for t in STALE_TOKENS if t in text]
        assert not found, f"token usang muncul di template global: {found}"


class TestSkillsConfig:
    def test_valid_json_with_exclude_list(self):
        data = json.loads(SKILLS.read_text(encoding="utf-8"))
        assert isinstance(data.get("exclude"), list) and data["exclude"]
        assert all(isinstance(x, str) for x in data["exclude"])


class TestDeployedInSync:
    def test_global_files_match_sources(self):
        for src, dst in sync.PAIRS:
            if not dst.is_file():
                pytest.skip(f"tidak ada di mesin ini: {dst}")
            assert src.read_bytes() == dst.read_bytes(), (
                f"{dst} drift dari {src} — jalankan "
                "`python3 scripts/ops/sync_global_agent_config.py`"
            )
