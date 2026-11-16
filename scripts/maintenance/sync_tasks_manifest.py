#!/usr/bin/env python3
"""Sinkronkan `tasks/tasks_manifest.json` dari disk.

Sumber kebenaran = berkas task di `tasks/`. Script ini meregenerasi seksi
active/backlog/completed/archived dari isi folder, mempertahankan teks `progress`
lama bila id-nya masih ada. Jalankan manual, atau andalkan gate `tests/test_tasks_manifest.py`
untuk mendeteksi drift.
"""
from __future__ import annotations

import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

BASE = next((p for p in Path(__file__).resolve().parents if (p / "config" / "modular-servers.json").exists()), Path(__file__).resolve().parents[2])
sys.path.insert(0, str(BASE / "scripts" / "maintenance"))
sys.path.insert(0, str(BASE / "scripts"))

from task_health import scan_all_tasks  # noqa: E402

MANIFEST = BASE / "tasks" / "tasks_manifest.json"
SECTION = {
    "01_active": "active_tasks",
    "04_backlog": "backlog_tasks",
    "02_completed": "completed_tasks",
    "03_archive": "archived_tasks",
}
SECTIONS_ORDER = ("active_tasks", "backlog_tasks", "completed_tasks", "archived_tasks")


def _now() -> str:
    return datetime.now(timezone(timedelta(hours=7))).replace(microsecond=0).isoformat()


def _previous_progress() -> dict:
    try:
        prev = json.loads(MANIFEST.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    out = {}
    for key in SECTIONS_ORDER:
        for entry in prev.get(key, []):
            if entry.get("id") and entry.get("progress"):
                out[entry["id"]] = entry["progress"]
    return out


def build() -> dict:
    progress = _previous_progress()
    sections = {name: [] for name in SECTIONS_ORDER}
    for task in scan_all_tasks():
        if not task.task_num:
            continue
        section = SECTION.get(task.relative_folder or "")
        if not section:
            continue
        tid = f"TASK-{task.task_num:03d}"
        sections[section].append({
            "id": tid,
            "title": task.title or "",
            "file": str(task.file_path.relative_to(BASE)),
            "progress": progress.get(tid, ""),
        })
    for name in sections:
        sections[name].sort(key=lambda e: e["id"])

    data = {"last_updated": _now(), "structure_version": "2.0"}
    data.update(sections)
    return data


def main() -> int:
    data = build()
    MANIFEST.write_text(
        json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    counts = {k: len(v) for k, v in data.items() if isinstance(v, list)}
    print("synced:", counts)
    return 0


if __name__ == "__main__":
    sys.exit(main())
