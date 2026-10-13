"""
Unit tests for TASK-170: git_write tool guardrails.

Hanya menguji jalur PENOLAKAN & helper murni (tanpa memutasi repo git nyata).
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "core" / "mcp-unified"))

from execution.tools.git_write_tools import (  # noqa: E402
    COAUTHOR_TRAILER,
    ensure_coauthor_trailer,
    git_write,
    validate_ref,
)
from execution.middleware import EnforcementError  # noqa: E402
import pytest  # noqa: E402


def _parse(res: str) -> dict:
    return json.loads(res)


# ---------- helper murni ----------
def test_trailer_appended_and_idempotent():
    out = ensure_coauthor_trailer("fix: sesuatu")
    assert out.endswith(COAUTHOR_TRAILER)
    assert ensure_coauthor_trailer(out).count(COAUTHOR_TRAILER) == 1


def test_validate_ref_rejects_bad_names():
    for bad in ("bad name", "-x", "a..b", "x;rm -rf", ""):
        with pytest.raises(EnforcementError):
            validate_ref(bad, "branch")


def test_validate_ref_accepts_safe_names():
    assert validate_ref("task-170-git-write", "branch") == "task-170-git-write"
    assert validate_ref("feature/TASK-104", "branch") == "feature/TASK-104"


# ---------- guardrails tool (tanpa mutasi git) ----------
def test_unknown_op_rejected():
    assert _parse(git_write(op="frobnicate"))["status"] == "rejected"


def test_push_requires_confirm():
    res = _parse(git_write(op="push", branch="main"))
    assert res["status"] == "rejected"
    assert "confirm" in res["summary"].lower()


def test_create_pr_requires_confirm():
    assert _parse(git_write(op="create_pr", branch="feature/x"))["status"] == "rejected"


def test_commit_requires_message():
    assert _parse(git_write(op="commit"))["status"] == "rejected"


def test_commit_rejects_force_token():
    assert _parse(git_write(op="commit", message="please reset --hard now"))["status"] == "rejected"


def test_add_requires_path():
    assert _parse(git_write(op="add"))["status"] == "rejected"


def test_branch_invalid_name_rejected():
    assert _parse(git_write(op="branch", branch="bad name"))["status"] == "rejected"
