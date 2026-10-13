"""
Unit tests for TASK-169: build_and_lint MCP tool (Python/ruff path).

Fixtures live under storage/scratch-fixtures/ (storage isolation) so the path
validator accepts them.
"""
import json
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "core" / "mcp-unified"))

from execution.tools.build_lint_tools import build_and_lint  # noqa: E402

FIXTURES = Path("/home/aseps/MCP/tests/.tmp_buildlint")


def _make_project(name: str, py_body: str) -> Path:
    d = FIXTURES / name
    if d.exists():
        shutil.rmtree(d)
    d.mkdir(parents=True)
    # Local ruff config so results do not depend on the repo root config.
    (d / "pyproject.toml").write_text('[tool.ruff]\nselect = ["F"]\n', encoding="utf-8")
    (d / "module.py").write_text(py_body, encoding="utf-8")
    return d


def test_build_and_lint_ruff_passes():
    d = _make_project("task169_ok", "def add(a, b):\n    return a + b\n")
    try:
        res = json.loads(build_and_lint(path=str(d), action="lint"))
        assert res["tool"] == "ruff"
        assert res["ok"] is True
        assert res["status"] == "ok"
    finally:
        shutil.rmtree(d, ignore_errors=True)


def test_build_and_lint_ruff_reports_issues():
    d = _make_project("task169_bad", "import os\n\n\ndef add(a, b):\n    return a + b\n")
    try:
        res = json.loads(build_and_lint(path=str(d), action="lint"))
        assert res["ok"] is False
        assert res["status"] == "issues"
        assert res["issues"] >= 1
    finally:
        shutil.rmtree(d, ignore_errors=True)


def test_build_and_lint_rejects_invalid_action():
    res = json.loads(build_and_lint(path="/home/aseps/MCP/scripts", action="explode"))
    assert res["status"] == "rejected"


def test_build_and_lint_rejects_outside_workspace():
    res = json.loads(build_and_lint(path="/tmp", action="lint"))
    assert res["status"] == "rejected"


def test_build_and_lint_rejects_root_spill():
    res = json.loads(build_and_lint(path="/home/aseps/MCP", action="lint"))
    assert res["status"] == "rejected"


def test_build_and_lint_reports_no_files_for_gitignored_dir():
    """A gitignored dir yields no_files (never a false 'ok')."""
    d = Path("/home/aseps/MCP/storage/scratch-fixtures/task169_ignored")
    if d.exists():
        shutil.rmtree(d)
    d.mkdir(parents=True)
    (d / "module.py").write_text("import os\n", encoding="utf-8")
    try:
        res = json.loads(build_and_lint(path=str(d), action="lint"))
        assert res["status"] == "no_files"
        assert res["ok"] is False
    finally:
        shutil.rmtree(d, ignore_errors=True)
