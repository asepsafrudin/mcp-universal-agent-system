"""
Unit tests for TASK-168: dependency_install MCP tool (plan/dry-run and guardrails).

Fixtures live under tests/.tmp_dep (inside workspace, not gitignored) so the path
validator accepts them. dry_run never executes anything.
"""
import json
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "core" / "mcp-unified"))

from execution.tools.dependency_tools import dependency_install  # noqa: E402

FIXTURES = Path("/home/aseps/MCP/tests/.tmp_dep")


def _make_pip_project(name: str) -> Path:
    d = FIXTURES / name
    if d.exists():
        shutil.rmtree(d)
    d.mkdir(parents=True)
    (d / "requirements.txt").write_text("requests\n", encoding="utf-8")
    return d


def test_dependency_install_dry_run_returns_plan():
    d = _make_pip_project("task168_pip")
    try:
        res = json.loads(dependency_install(path=str(d), dry_run=True))
        assert res["status"] == "dry_run"
        assert res["manager"] == "pip"
        assert res["executed"] is False
        assert any("pip" in part for part in res["command"])
    finally:
        shutil.rmtree(d, ignore_errors=True)


def test_dependency_install_detects_npm_dry_run():
    d = FIXTURES / "task168_npm"
    if d.exists():
        shutil.rmtree(d)
    d.mkdir(parents=True)
    (d / "package.json").write_text('{"name":"x","version":"1.0.0"}', encoding="utf-8")
    try:
        res = json.loads(dependency_install(path=str(d), dry_run=True))
        assert res["manager"] == "npm"
        assert res["executed"] is False
    finally:
        shutil.rmtree(d, ignore_errors=True)


def test_dependency_install_rejects_sudo():
    d = _make_pip_project("task168_sudo")
    try:
        res = json.loads(dependency_install(path=str(d), packages="sudo rm -rf /", dry_run=True))
        assert res["status"] == "rejected"
    finally:
        shutil.rmtree(d, ignore_errors=True)


def test_dependency_install_rejects_outside_workspace():
    res = json.loads(dependency_install(path="/tmp", dry_run=True))
    assert res["status"] == "rejected"


def test_dependency_install_rejects_root_spill():
    res = json.loads(dependency_install(path="/home/aseps/MCP", dry_run=True))
    assert res["status"] == "rejected"


def test_dependency_install_rejects_unknown_manager():
    d = _make_pip_project("task168_bad_manager")
    try:
        res = json.loads(dependency_install(path=str(d), manager="cargo", dry_run=True))
        assert res["status"] == "rejected"
    finally:
        shutil.rmtree(d, ignore_errors=True)
