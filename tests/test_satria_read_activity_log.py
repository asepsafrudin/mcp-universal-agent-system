"""test_satria_read_activity_log.py — TASK-157.

Memverifikasi tool MCP read_activity_log (masking, otorisasi admin,
agregasi, filter intent) dan cleanup_old_activity_logs pada dir terisolasi.
"""

import asyncio
import json
import sys
import tempfile
from datetime import datetime, timedelta
from pathlib import Path

CORE_ROOT = Path(__file__).resolve().parent.parent / "core" / "mcp-unified"
if str(CORE_ROOT) not in sys.path:
    sys.path.insert(0, str(CORE_ROOT))

from integrations.whatsapp.interaction_logger import InteractionLogger  # noqa: E402
from integrations.whatsapp.tools import (  # noqa: E402
    _aggregate_activity_logs,
    _entry_intent,
    _mask_phone_number,
    cleanup_old_activity_logs,
    read_activity_log,
)

ADMIN_PHONE = "+6285717223889"  # hardcoded super-admin di whitelist_guard.is_admin_user
NON_ADMIN_PHONE = "6281000000000"


def _write_sample_logs(log_dir: Path) -> None:
    now = datetime.now()
    entries = [
        {
            "logged_at": now.isoformat(),
            "user_phone": "6285717223889",
            "input_text": "cek surat masuk",
            "intent": "ADMIN_WHITELIST",
            "response_time_ms": 1200,
            "tool_calls": [{"name": "cari_surat_korespondensi"}],
            "fallback_used": False,
        },
        {
            "timestamp": (now - timedelta(hours=2)).isoformat(),
            "user_phone": "6281299988877",
            "input_text": "halo bot",
            "is_non_service": True,
            "non_service_category": "greeting",
            "response_time_ms": 800,
            "fallback_used": True,
        },
        {
            "logged_at": (now - timedelta(days=1)).isoformat(),
            "user_phone": "6285717223889",
            "latency_breakdown": {"total_response_ms": 2500},
            "tool_name": "search_web_realtime",
        },
    ]
    log_file = log_dir / f"interactions_{now.strftime('%Y%m%d')}.jsonl"
    with open(log_file, "w", encoding="utf-8") as f:
        for e in entries:
            f.write(json.dumps(e, ensure_ascii=False) + "\n")


def test_mask_phone_number():
    assert _mask_phone_number("6285717223889") == "6285***"
    assert _mask_phone_number("+62 857-1722-3889") == "6285***"
    assert _mask_phone_number("12") == "***"
    assert _mask_phone_number(None) == "***"


def test_entry_intent_normalization():
    assert _entry_intent({"intent": "ADMIN_WHITELIST"}) == "ADMIN_WHITELIST"
    assert _entry_intent({"non_service_category": "greeting"}) == "greeting"
    assert _entry_intent({"is_non_service": True}) == "non_service"
    assert _entry_intent({"tool_name": "search_web_realtime"}) == "tool:search_web_realtime"
    assert _entry_intent({}) == "unknown"


def test_aggregate_stats():
    entries = [
        {"logged_at": "2026-10-05T10:00:00", "user_phone": "6285717223889",
         "intent": "A", "response_time_ms": 1000},
        {"logged_at": "2026-10-05T11:00:00", "user_phone": "6281299988877",
         "intent": "A", "response_time_ms": 3000,
         "tool_calls": [{"name": "t1"}, "t2"], "fallback_used": True},
    ]
    stats = _aggregate_activity_logs(entries)
    assert stats["total_interactions"] == 2
    assert stats["by_intent"] == {"A": 2}
    assert stats["unique_users_masked"] == 2
    assert stats["response_time_ms"]["avg"] == 2000.0
    assert stats["response_time_ms"]["samples"] == 2
    assert stats["tool_usage"] == {"t1": 1, "t2": 1}
    assert stats["fallback_count"] == 1
    # Tidak ada nomor penuh di output agregat
    assert "6285717223889" not in json.dumps(stats)


def test_read_activity_log_unauthorized():
    out = json.loads(asyncio.run(read_activity_log(None, NON_ADMIN_PHONE)))
    assert out["success"] is False
    assert "unauthorized" in out["error"]


def test_read_activity_log_authorized(tmp_path, monkeypatch):
    log_dir = tmp_path / "logs"
    log_dir.mkdir()
    _write_sample_logs(log_dir)
    monkeypatch.setattr(
        "integrations.whatsapp.interaction_logger.INTERACTIONS_DIR", log_dir
    )
    out = json.loads(asyncio.run(read_activity_log(None, ADMIN_PHONE, days=7)))
    assert out["success"] is True
    assert out["stats"]["total_interactions"] == 3
    assert out["stats"]["by_intent"]["ADMIN_WHITELIST"] == 1
    assert "samples" not in out  # default include_content=False
    assert "6285717223889" not in json.dumps(out)


def test_read_activity_log_with_content_and_filter(tmp_path, monkeypatch):
    log_dir = tmp_path / "logs"
    log_dir.mkdir()
    _write_sample_logs(log_dir)
    monkeypatch.setattr(
        "integrations.whatsapp.interaction_logger.INTERACTIONS_DIR", log_dir
    )
    out = json.loads(asyncio.run(
        read_activity_log(None, ADMIN_PHONE, days=7, intent="greeting",
                          limit=10, include_content=True)
    ))
    assert out["success"] is True
    assert out["stats"]["total_interactions"] == 1
    assert out["samples_count"] == 1
    assert out["samples"][0]["user_phone_masked"] == "6281***"
    assert "6281299988877" not in json.dumps(out)


def test_cleanup_old_activity_logs(tmp_path):
    log_dir = tmp_path / "logs"
    log_dir.mkdir()
    old_date = (datetime.now() - timedelta(days=100)).strftime("%Y%m%d")
    new_date = datetime.now().strftime("%Y%m%d")
    (log_dir / f"interactions_{old_date}.jsonl").write_text("{}\n")
    (log_dir / f"interactions_{new_date}.jsonl").write_text("{}\n")
    res = cleanup_old_activity_logs(retention_days=90, log_dir=log_dir)
    assert res["deleted_files"] == [f"interactions_{old_date}.jsonl"]
    assert res["kept_files"] == [f"interactions_{new_date}.jsonl"]
    assert not (log_dir / f"interactions_{old_date}.jsonl").exists()
