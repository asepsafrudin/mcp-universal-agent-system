"""Tes Fase 3: sapuan lintas-tab, slot key, duplikat, arsip legacy, verify state."""

import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
PROJECT_DIR = REPO_ROOT / "workspace" / "sikerja_kemendagri"
sys.path.insert(0, str(PROJECT_DIR))

from core.loader import compute_slot_key  # noqa: E402
from core.matcher import RemoteRecord, find_duplicate_slots  # noqa: E402
from core.portal import build_tab_plan  # noqa: E402
from core.state import SyncState, is_legacy_hash  # noqa: E402

LEGACY_HASH = "5ebef58a"
CURRENT_HASH = "a1b2c3d4e5f6"
SLOT_A = compute_slot_key("05-01-2026", "08:00", "Tugas A")
SLOT_B = compute_slot_key("05-01-2026", "08:00", "Tugas B")


def _remote(keterangan="Rapat koordinasi", slot_uraian="Tugas A", jam="08:00", sumber="Tahap Belum diperiksa"):
    return RemoteRecord(
        tanggal="05-01-2026",
        jam_mulai=jam,
        uraian_tugas=slot_uraian,
        keterangan=keterangan,
        sumber=sumber,
    )


# --- F3-B: rencana sapuan tab ---------------------------------------------


def test_tab_plan_pairs_tab_with_matching_table():
    inventory = {
        "tabs": [
            {"tab_id": "tab_belum_diperiksa", "label": "Tahap Belum diperiksa"},
            {"tab_id": "tab_disetujui", "label": " Tahap  Disetujui "},
        ],
        "tables": ["table_belum_diperiksa", "table_disetujui"],
    }
    plan = build_tab_plan(inventory)
    assert [tab.table_id for tab in plan] == ["table_belum_diperiksa", "table_disetujui"]
    assert plan[1].label == "Tahap Disetujui"
    assert plan[0].tab_id == "tab_belum_diperiksa"


def test_tab_plan_includes_tables_without_tab():
    inventory = {"tabs": [], "tables": ["table_ditolak"]}
    plan = build_tab_plan(inventory)
    assert len(plan) == 1
    assert plan[0].tab_id is None
    assert plan[0].table_id == "table_ditolak"


def test_tab_plan_skips_tab_without_table():
    inventory = {
        "tabs": [{"tab_id": "tab_hantu", "label": "Hantu"}],
        "tables": ["table_belum_diperiksa"],
    }
    plan = build_tab_plan(inventory)
    assert [tab.table_id for tab in plan] == ["table_belum_diperiksa"]


def test_tab_plan_empty_inventory_is_empty():
    assert build_tab_plan({}) == []


# --- F3-A / F3-C: slot dan duplikat ---------------------------------------


def test_slot_key_ignores_end_time_but_not_start_time():
    base = compute_slot_key("05-01-2026", "08:00", "Tugas A")
    assert base == compute_slot_key("05-01-2026", "8:00", "Tugas A".lower())
    assert base != compute_slot_key("05-01-2026", "09:00", "Tugas A")


def test_duplicate_detected_for_identical_slot_and_text():
    duplicates = find_duplicate_slots([_remote(), _remote()])
    assert len(duplicates) == 1
    assert duplicates[0][1][0].keterangan == "Rapat koordinasi"


def test_same_slot_different_text_is_not_duplicate():
    assert find_duplicate_slots([_remote("Rapat koordinasi"), _remote("Menyusun laporan")]) == []


def test_same_text_different_slot_is_not_duplicate():
    assert find_duplicate_slots([_remote(jam="08:00"), _remote(jam="13:00")]) == []


# --- F3-D: state legacy & arsip ------------------------------------------


def _state_with(tmp_path: Path, payload: dict) -> SyncState:
    path = tmp_path / "state.json"
    path.write_text(json.dumps(payload), encoding="utf-8")
    return SyncState(path)


def test_legacy_hash_detection():
    assert is_legacy_hash(LEGACY_HASH) is True
    assert is_legacy_hash(CURRENT_HASH) is False
    assert is_legacy_hash("_legacy") is False


def test_stats_separates_current_and_legacy(tmp_path):
    state = _state_with(
        tmp_path,
        {
            LEGACY_HASH: {"status": "SUCCESS", "timestamp": "2026-07-29 08:46:21"},
            CURRENT_HASH: {"status": "SUCCESS", "timestamp": "2026-11-29 10:00:00", "slot": SLOT_A},
        },
    )
    stats = state.stats()
    assert stats["total"] == 2
    assert stats["legacy"] == 1
    assert stats["current"] == 1
    assert stats["status"] == {"SUCCESS": 2}


def test_archive_legacy_is_dry_run_by_default(tmp_path):
    state = _state_with(tmp_path, {LEGACY_HASH: {"status": "SUCCESS"}})
    moved, preview = state.archive_legacy()

    assert moved == 1
    assert "_legacy" in preview
    on_disk = json.loads(state.path.read_text(encoding="utf-8"))
    assert LEGACY_HASH in on_disk  # belum berubah


def test_archive_legacy_apply_moves_entries_without_deleting(tmp_path):
    state = _state_with(
        tmp_path,
        {
            LEGACY_HASH: {"status": "SUCCESS", "keterangan": "lama"},
            CURRENT_HASH: {"status": "SUCCESS", "slot": SLOT_A},
        },
    )
    moved, _ = state.archive_legacy(apply=True)
    assert moved == 1

    on_disk = json.loads(state.path.read_text(encoding="utf-8"))
    assert LEGACY_HASH in on_disk["_legacy"]
    assert on_disk["_legacy"][LEGACY_HASH]["keterangan"] == "lama"
    assert LEGACY_HASH not in on_disk
    assert CURRENT_HASH in on_disk
    assert state.stats()["legacy"] == 0


def test_archive_legacy_noop_when_clean(tmp_path):
    state = _state_with(tmp_path, {CURRENT_HASH: {"status": "SUCCESS", "slot": SLOT_A}})
    moved, _ = state.archive_legacy(apply=True)
    assert moved == 0


def test_scrape_table_maps_columns_by_header():
    from core.portal import JS_SCRAPE_TABLE

    assert "thead th" in JS_SCRAPE_TABLE
    assert "tanggal, jam mulai" in JS_SCRAPE_TABLE
    assert "uraian tugas" in JS_SCRAPE_TABLE
    assert "keterangan pekerjaan" in JS_SCRAPE_TABLE
