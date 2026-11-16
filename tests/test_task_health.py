"""Kunci perilaku scanner `scripts/task_health.py` (TASK-213).

Mengunci tiga cacat yang diperbaiki:
1. status file dibaca satu baris (tidak melintasi newline);
2. normalizer status tunggal (konstanta `STATUS_*`), bukan pembanding naive;
3. Acceptance Criteria terbaca (`re.MULTILINE`).
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts" / "maintenance"))
sys.path.insert(0, str(ROOT / "scripts"))

import task_health  # noqa: E402
from task_health import Task  # noqa: E402


def _write_task(tmp_path: Path, status: str) -> Path:
    path = tmp_path / "TASK-900-contoh.md"
    path.write_text(
        "# TASK-900: Contoh\n\n"
        f"**Dibuat:** 2026-01-01\n**Status:** {status}\n\n"
        "## 5. Acceptance Criteria\n\n- [ ] Kriteria satu\n- [ ] Kriteria dua\n",
        encoding="utf-8",
    )
    return path


def _write_status(tmp_path: Path, body: str) -> Path:
    path = tmp_path / "TASK-900-status.md"
    path.write_text(body, encoding="utf-8")
    return path


@pytest.fixture
def status_dir(tmp_path, monkeypatch):
    monkeypatch.setattr(task_health, "STATUS_DIR", tmp_path)
    return tmp_path


def _issue_types(task: Task) -> set[str]:
    return {issue["type"] for issue in task.get_health_issues()}


def test_consistent_status_is_not_reported(tmp_path, status_dir):
    task = Task(_write_task(tmp_path, "ACTIVE"))
    _write_status(tmp_path, "## Current Status: ACTIVE\n\n## Progress Checklist\n- [x] selesai\n")
    assert "status_mismatch" not in _issue_types(task)


def test_status_with_annotation_and_emoji_is_normalized(tmp_path, status_dir):
    task = Task(_write_task(tmp_path, "ACTIVE"))
    _write_status(tmp_path, "## Current Status: ACTIVE \u2705 (menunggu go-ahead)\n")
    assert "status_mismatch" not in _issue_types(task)


def test_real_mismatch_still_detected(tmp_path, status_dir):
    task = Task(_write_task(tmp_path, "BACKLOG"))
    _write_status(tmp_path, "## Current Status: ACTIVE\n")
    assert "status_mismatch" in _issue_types(task)


def test_status_line_does_not_capture_next_heading(tmp_path, status_dir):
    task = Task(_write_task(tmp_path, "ACTIVE"))
    _write_status(tmp_path, "## Current Status:\n\n## Progress Checklist\n- [x] selesai\n")
    task._check_status_file()
    assert task.status_file_status == "UNKNOWN"


def test_legacy_bold_status_format_is_supported(tmp_path, status_dir):
    task = Task(_write_task(tmp_path, "COMPLETED"))
    _write_status(tmp_path, "**Status:** \U0001F7E2 **COMPLETED**\n")
    assert "status_mismatch" not in _issue_types(task)


def test_acceptance_criteria_are_parsed(tmp_path, status_dir):
    task = Task(_write_task(tmp_path, "ACTIVE"))
    _write_status(tmp_path, "## Current Status: ACTIVE\n")
    assert len(task.acceptance_criteria) == 2
    assert "missing_acceptance_criteria" not in _issue_types(task)
