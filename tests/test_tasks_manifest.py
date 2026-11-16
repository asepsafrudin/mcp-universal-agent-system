"""Drift-test: `tasks/tasks_manifest.json` harus mencerminkan berkas task di disk.

Melanjutkan filosofi `servers/tests/test_modular_manifest.py`. Manifest mengaku sebagai
source of truth, jadi ia tidak boleh diam-diam menyimpang dari `tasks/*/TASK-*.md`.

Perbandingan dilakukan **per seksi** (folder → seksi), bukan per id global, agar tahan
terhadap task yang (keliru) berada di dua folder — duplikat lintas folder adalah temuan
higienis terpisah, bukan penyebab gate palsu.

Perbaiki drift dengan: `python3 scripts/maintenance/sync_tasks_manifest.py`.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts" / "maintenance"))
sys.path.insert(0, str(ROOT / "scripts"))

from task_health import scan_all_tasks  # noqa: E402

MANIFEST = ROOT / "tasks" / "tasks_manifest.json"
SECTION = {
    "01_active": "active_tasks",
    "04_backlog": "backlog_tasks",
    "02_completed": "completed_tasks",
    "03_archive": "archived_tasks",
}


def _manifest() -> dict:
    assert MANIFEST.is_file(), f"manifest tidak ada: {MANIFEST}"
    return json.loads(MANIFEST.read_text(encoding="utf-8"))


def _disk_by_section() -> dict:
    out = {name: set() for name in SECTION.values()}
    for task in scan_all_tasks():
        folder = task.relative_folder or ""
        if task.task_num and folder in SECTION:
            out[SECTION[folder]].add(f"TASK-{task.task_num:03d}")
    return out


class TestTasksManifest:
    def test_manifest_parses(self):
        assert isinstance(_manifest(), dict)

    def test_each_section_matches_its_folder(self):
        data = _manifest()
        for section, expected in _disk_by_section().items():
            actual = {e.get("id") for e in data.get(section, [])}
            only_disk = expected - actual
            only_manifest = actual - expected
            assert not only_disk and not only_manifest, (
                f"{section} tidak sinkron dengan disk "
                f"(di disk belum terdaftar: {sorted(only_disk)}, "
                f"di manifest tanpa berkas: {sorted(only_manifest)}) — "
                "jalankan `python3 scripts/maintenance/sync_tasks_manifest.py`"
            )

    def test_listed_files_exist(self):
        missing = [
            e["file"]
            for section in SECTION.values()
            for e in _manifest().get(section, [])
            if e.get("file") and not (ROOT / e["file"]).is_file()
        ]
        assert not missing, f"berkas task di manifest tidak ada: {missing}"
