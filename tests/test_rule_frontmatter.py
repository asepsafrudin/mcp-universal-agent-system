"""Drift-gate: berkas rule tidak boleh memicu salah-parse frontmatter (Antigravity).

Konteks: 1334 kegagalan parse / 28 jam pada .agents/rules/micro_precision_engineering.md
karena memakai garis `---` sebagai pemisah horizontal tanpa frontmatter (2026-10-27).
Loader Antigravity memperlakukan `---`, `***`, dan `___` sama-sama sebagai pagar
frontmatter — terbukti dari pesan YAML yang berubah setelah `---` diganti `***`.
"""
from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = REPO_ROOT / "scripts" / "check_rule_frontmatter.py"
FENCE_MARKERS = ["---", "***", "___"]


def _load_module():
    spec = importlib.util.spec_from_file_location("check_rule_frontmatter", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


checker = _load_module()


def test_clean_file_without_fences_passes():
    assert checker.find_violations("# Judul\n\nisi biasa\n") == []


@pytest.mark.parametrize("marker", FENCE_MARKERS)
def test_single_fence_is_reported_as_unclosed(marker):
    problems = checker.find_violations(f"# Judul\n\n{marker}\n\nisi\n")
    assert len(problems) == 1
    assert "ganjil" in problems[0]


def test_valid_leading_frontmatter_passes():
    text = "---\nname: contoh\ndescription: uji\n---\n\n# Isi\n\nteks\n"
    assert checker.find_violations(text) == []


def test_valid_frontmatter_after_comment_passes():
    text = '<!-- Adapted from ECC -->\n---\npaths:\n  - "**/*.py"\n---\n\n# Isi\n'
    assert checker.find_violations(text) == []


@pytest.mark.parametrize("marker", FENCE_MARKERS)
def test_prose_between_fences_is_rejected(marker):
    text = f"# Judul\n\n{marker}\n\n## Prinsip\nKetelitian leksikal.\n\n{marker}\n"
    problems = checker.find_violations(text)
    assert len(problems) == 1
    assert "baris 3-8" in problems[0]


def test_thematic_break_after_frontmatter_is_rejected():
    text = "---\nname: contoh\n---\n\n# Isi\n\n***\nsah\n\n---\n\ntidak sah\n"
    problems = checker.find_violations(text)
    assert len(problems) == 1
    assert "baris 7-10" in problems[0]


def test_repo_rule_classes_are_clean():
    files = list(checker.iter_rule_files([REPO_ROOT / ".agents" / "rules"]))
    assert files, "tidak ada berkas rule ditemukan di .agents/rules"
    offenders = {
        str(path.relative_to(REPO_ROOT)): checker.find_violations(
            path.read_text(encoding="utf-8", errors="replace")
        )
        for path in files
    }
    offenders = {k: v for k, v in offenders.items() if v}
    assert not offenders, f"berkas rule melanggar aturan delimiter: {offenders}"


def test_micro_precision_rule_has_no_separator_lines():
    """Regresi TASK: 6 garis '---' pada berkas ini memicu 1334 error parse."""
    path = REPO_ROOT / ".agents" / "rules" / "micro_precision_engineering.md"
    lines = path.read_text(encoding="utf-8", errors="replace").split("\n")
    fences = [i + 1 for i, line in enumerate(lines) if checker.FENCE_RE.match(line)]
    assert not fences, f"garis pemisah tidak boleh ada (ditemukan di baris {fences})"


@pytest.mark.parametrize(
    "name",
    ["AGENTS.md", ".agents/AGENTS.md", "config/global/GEMINI.md"],
)
def test_instruction_files_start_without_frontmatter(name):
    path = REPO_ROOT / name
    if not path.exists():
        pytest.skip(f"{path} tidak ada")
    first_line = path.read_text(encoding="utf-8", errors="replace").split("\n", 1)[0]
    assert first_line.strip() != "---", f"{name} tidak boleh diawali frontmatter YAML"
