"""
Unit tests for TASK-171: edit_file_patch MCP tool.

Fixtures live under tests/.tmp_edit (inside workspace) so the path validator
accepts them.
"""
import json
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "core" / "mcp-unified"))

from execution.tools.edit_tools import edit_file_patch  # noqa: E402

FIXTURES = Path("/home/aseps/MCP/tests/.tmp_edit")


def _make_file(name: str, content: str) -> Path:
    FIXTURES.mkdir(parents=True, exist_ok=True)
    f = FIXTURES / name
    f.write_text(content, encoding="utf-8")
    return f


def test_search_replace_unique():
    f = _make_file("a.txt", "hello world\n")
    try:
        res = json.loads(edit_file_patch(path=str(f), old_string="world", new_string="there"))
        assert res["status"] == "ok"
        assert res["replacements"] == 1
        assert f.read_text(encoding="utf-8") == "hello there\n"
    finally:
        shutil.rmtree(FIXTURES, ignore_errors=True)


def test_search_replace_ambiguous_rejected():
    f = _make_file("b.txt", "x\nx\n")
    try:
        res = json.loads(edit_file_patch(path=str(f), old_string="x", new_string="y"))
        assert res["status"] == "rejected"
        assert f.read_text(encoding="utf-8") == "x\nx\n"  # unchanged
    finally:
        shutil.rmtree(FIXTURES, ignore_errors=True)


def test_search_replace_all():
    f = _make_file("c.txt", "x\nx\n")
    try:
        res = json.loads(edit_file_patch(path=str(f), old_string="x", new_string="y", replace_all=True))
        assert res["replacements"] == 2
        assert f.read_text(encoding="utf-8") == "y\ny\n"
    finally:
        shutil.rmtree(FIXTURES, ignore_errors=True)


def test_search_replace_no_match_rejected():
    f = _make_file("d.txt", "abc\n")
    try:
        res = json.loads(edit_file_patch(path=str(f), old_string="zzz", new_string="q"))
        assert res["status"] == "rejected"
    finally:
        shutil.rmtree(FIXTURES, ignore_errors=True)


def test_diff_mode_applies_unified_diff():
    f = _make_file("e.txt", "hello\n")
    rel = f.relative_to(Path("/home/aseps/MCP"))
    diff = f"--- a/{rel}\n+++ b/{rel}\n@@ -1 +1 @@\n-hello\n+goodbye\n"
    try:
        res = json.loads(edit_file_patch(path=str(f), mode="diff", diff=diff))
        assert res["status"] == "ok"
        assert f.read_text(encoding="utf-8") == "goodbye\n"
    finally:
        shutil.rmtree(FIXTURES, ignore_errors=True)


def test_rejects_outside_workspace():
    res = json.loads(edit_file_patch(path="/tmp/x.txt", old_string="a", new_string="b"))
    assert res["status"] == "rejected"


def test_rejects_root_spill():
    res = json.loads(edit_file_patch(path="/home/aseps/MCP/AGENTS.md", old_string="a", new_string="b"))
    assert res["status"] == "rejected"


def test_hash_guard_rejects_on_mismatch():
    f = _make_file("f.txt", "hello\n")
    try:
        res = json.loads(edit_file_patch(path=str(f), old_string="hello", new_string="hi", expected_sha256="deadbeef"))
        assert res["status"] == "conflict"
        assert f.read_text(encoding="utf-8") == "hello\n"  # unchanged
    finally:
        shutil.rmtree(FIXTURES, ignore_errors=True)


def test_hash_guard_passes_on_match_and_returns_new_hash():
    import hashlib

    f = _make_file("g.txt", "hello\n")
    try:
        sha = hashlib.sha256(f.read_bytes()).hexdigest()
        res = json.loads(edit_file_patch(path=str(f), old_string="hello", new_string="hi", expected_sha256=sha))
        assert res["status"] == "ok"
        assert res["sha256_before"] == sha
        assert res["sha256_after"] == hashlib.sha256(f.read_bytes()).hexdigest()
        assert f.read_text(encoding="utf-8") == "hi\n"
    finally:
        shutil.rmtree(FIXTURES, ignore_errors=True)
