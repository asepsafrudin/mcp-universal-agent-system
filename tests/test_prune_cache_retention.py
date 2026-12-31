"""Unit test untuk scripts/ops/prune_cache_retention.py (fail-closed & dry-run)."""

from __future__ import annotations

import os
import time
from pathlib import Path

import pytest

from scripts.ops.prune_cache_retention import CacheTarget, run_retention


def _touch_with_age(path: Path, age_days: float, now: float) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("data", encoding="utf-8")
    ts = now - (age_days * 86400.0)
    os.utime(path, (ts, ts))


def test_retention_dry_run_and_apply(tmp_path: Path) -> None:
    now = time.time()
    old_session = tmp_path / "storage/cache/browser_sessions/old.json"
    fresh_session = tmp_path / "storage/cache/browser_sessions/fresh.json"
    old_ocr = tmp_path / "storage/admin_data/ocr_cache/sub/old.txt"
    protected = tmp_path / "storage/admin_data/gdrive_index/cache.json"

    _touch_with_age(old_session, age_days=10, now=now)
    _touch_with_age(fresh_session, age_days=2, now=now)
    _touch_with_age(old_ocr, age_days=40, now=now)
    _touch_with_age(protected, age_days=90, now=now)

    targets = (
        CacheTarget("storage/cache/browser_sessions", 7.0),
        CacheTarget("storage/admin_data/ocr_cache", 30.0),
    )

    dry = run_retention(repo_root=tmp_path, targets=targets, apply=False, now=now)
    assert dry["mode"] == "DRY-RUN"
    assert dry["candidates"] == 2
    assert dry["deleted_files"] == 0
    assert old_session.exists()
    assert old_ocr.exists()
    assert Path(str(dry["report_path"])).is_file()

    applied = run_retention(repo_root=tmp_path, targets=targets, apply=True, now=now)
    assert applied["mode"] == "APPLY"
    assert applied["deleted_files"] == 2
    assert not old_session.exists()
    assert not old_ocr.exists()
    assert fresh_session.exists()
    assert protected.exists()


def test_retention_rejects_target_outside_storage(tmp_path: Path) -> None:
    bad_targets = (CacheTarget("scripts/ops", 1.0),)
    with pytest.raises(RuntimeError, match="di luar storage/"):
        run_retention(repo_root=tmp_path, targets=bad_targets, apply=False)
