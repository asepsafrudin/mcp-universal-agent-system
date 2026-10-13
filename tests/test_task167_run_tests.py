"""
Unit tests for TASK-167: run_tests MCP tool.

Uses real mini pytest projects created under storage/scratch-fixtures/ (storage
isolation) so the path validator accepts them.
"""
import json
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "core" / "mcp-unified"))

from execution.tools.test_runner_tools import run_tests  # noqa: E402

FIXTURES = Path("/home/aseps/MCP/storage/scratch-fixtures")


def _make_project(name: str, test_body: str) -> Path:
    d = FIXTURES / name
    if d.exists():
        shutil.rmtree(d)
    d.mkdir(parents=True)
    (d / "pytest.ini").write_text("[pytest]\n", encoding="utf-8")
    (d / "test_sample.py").write_text(test_body, encoding="utf-8")
    return d


def test_run_tests_detects_and_passes():
    d = _make_project("task167_pass", "def test_ok():\n    assert 1 + 1 == 2\n")
    try:
        res = json.loads(run_tests(path=str(d)))
        assert res["framework"] == "pytest"
        assert res["status"] == "passed"
        assert res["passed"] >= 1
        assert res["exit_code"] == 0
    finally:
        shutil.rmtree(d, ignore_errors=True)


def test_run_tests_reports_failure():
    d = _make_project("task167_fail", "def test_bad():\n    assert 1 == 2\n")
    try:
        res = json.loads(run_tests(path=str(d)))
        assert res["status"] == "failed"
        assert res["failed"] >= 1
        assert res["exit_code"] != 0
    finally:
        shutil.rmtree(d, ignore_errors=True)


def test_run_tests_rejects_outside_workspace():
    res = json.loads(run_tests(path="/tmp"))
    assert res["status"] == "rejected"


def test_run_tests_rejects_root_spill():
    res = json.loads(run_tests(path="/home/aseps/MCP"))
    assert res["status"] == "rejected"


def test_run_tests_rejects_sudo_pattern():
    d = _make_project("task167_sudo", "def test_noop():\n    assert True\n")
    try:
        res = json.loads(run_tests(path=str(d), pattern="sudo rm"))
        assert res["status"] == "rejected"
    finally:
        shutil.rmtree(d, ignore_errors=True)
