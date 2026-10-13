"""
Unit tests for TASK-174: registry_health snapshot + fail-fast opt-in.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "core" / "mcp-unified"))

import pytest

from execution.registry_health import EXPECTED_CORE_TOOLS, safe_snapshot, snapshot, verify_after_bootstrap


class _FakeRegistry:
    def __init__(self, names):
        self._names = names

    def list_tools(self, slim=False):
        return [{"name": n, "category": "code"} for n in self._names]


def test_snapshot_reports_missing_expected():
    reg = _FakeRegistry(["read_file", "write_file"])
    snap = snapshot(reg)
    assert snap["total_tools"] == 2
    assert "run_tests" in snap["expected_missing"]
    assert snap["by_category"]["code"] == 2


def test_verify_no_raise_by_default(monkeypatch):
    monkeypatch.delenv("ENFORCE_REGISTRY", raising=False)
    monkeypatch.delenv("ORCH_REQUIRE_DEPS", raising=False)
    reg = _FakeRegistry(["read_file"])
    verify_after_bootstrap(reg)  # must not raise


def test_verify_raises_when_enforced(monkeypatch):
    monkeypatch.setenv("ENFORCE_REGISTRY", "1")
    reg = _FakeRegistry(["read_file"])
    with pytest.raises(RuntimeError):
        verify_after_bootstrap(reg)


def test_verify_passes_when_all_expected_present(monkeypatch):
    monkeypatch.setenv("ENFORCE_REGISTRY", "1")
    reg = _FakeRegistry(EXPECTED_CORE_TOOLS)
    snap = verify_after_bootstrap(reg)  # must not raise
    assert snap["expected_missing"] == []


class _BrokenRegistry:
    def list_tools(self, slim=False):
        raise RuntimeError("registry unavailable")


def test_safe_snapshot_ok():
    snap = safe_snapshot(_FakeRegistry(["read_file"]))
    assert snap["total_tools"] == 1
    assert "error" not in snap


def test_safe_snapshot_never_raises():
    snap = safe_snapshot(_BrokenRegistry())
    assert "error" in snap
    assert "registry unavailable" in snap["error"]
