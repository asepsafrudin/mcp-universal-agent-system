#!/usr/bin/env python3
"""Unit test untuk scripts/ops/report_tool_telemetry.py."""

from __future__ import annotations

import json
from pathlib import Path

from scripts.ops.report_tool_telemetry import build_report, format_markdown, main


def _write_manifest(path: Path) -> None:
    payload = {
        "servers": [
            {"id": "core", "port": 8002, "expected_tools": 19},
            {"id": "document", "port": 8007, "expected_tools": 2},
            {"id": "bridge", "port": 8008, "expected_tools": 17},
            {"id": "decision", "port": 8009, "expected_tools": 6},
            {"id": "orchestrator", "port": 8010, "expected_tools": 5},
            {"id": "office", "port": 8017, "expected_tools": 26},
            {"id": "ula", "port": 8018, "expected_tools": 15},
            {"id": "legal", "port": 8019, "expected_tools": 12},
        ]
    }
    path.write_text(json.dumps(payload), encoding="utf-8")


def test_build_report_aggregates_phase3_and_sse_logs(tmp_path: Path) -> None:
    manifest = tmp_path / "modular-servers.json"
    _write_manifest(manifest)

    log_dir = tmp_path / "logs"
    log_dir.mkdir()
    jsonl = log_dir / "mcp-tool-calls.jsonl"
    rows = [
        {"ts": "2026-12-01T08:00:00Z", "server": "core", "tool": "read_file", "transport": "stdio", "caller": "ide", "success": True},
        {"ts": "2026-12-16T08:00:00Z", "server": "bridge", "tool": "gmail_list_messages", "transport": "http", "caller": "cron", "success": False, "error_code": "AUTH"},
        {"ts": "2026-12-16T08:05:00Z", "server": "office", "tool": "generate_nota_dinas", "transport": "http", "caller": "librechat", "success": True},
    ]
    jsonl.write_text("\n".join(json.dumps(r) for r in rows) + "\n{bad-json\n", encoding="utf-8")

    (log_dir / "mcp-office-server.log").write_text(
        'INFO:     127.0.0.1:1234 - "GET /sse HTTP/1.1" 200 OK\n'
        'INFO:     127.0.0.1:1234 - "POST /messages/?session_id=abc HTTP/1.1" 202 Accepted\n',
        encoding="utf-8",
    )

    rep = build_report(manifest_path=manifest, log_path=jsonl, log_dir=log_dir)
    assert rep.total_records == 3
    assert rep.malformed_lines == 1
    assert rep.span_days == 15.0
    assert rep.phase3_focus["decision_and_orchestrator"]["archive_telemetry_eligible"] is True
    assert rep.phase3_focus["bridge_audit"]["active_tools"] == {"gmail_list_messages": 1}
    assert "mikrotik_ping" in rep.phase3_focus["bridge_audit"]["zero_call_tools"]
    assert rep.sse_log_summary["office"] == {"/sse": 1, "/messages": 1}

    md = format_markdown(rep, min_days=14)
    assert "CUKUP" in md
    assert "`gmail_list_messages`" in md


def test_cli_check_window_returns_2_when_insufficient(tmp_path: Path) -> None:
    import contextlib
    import io

    manifest = tmp_path / "modular-servers.json"
    _write_manifest(manifest)
    log_dir = tmp_path / "logs"
    log_dir.mkdir()
    jsonl = log_dir / "mcp-tool-calls.jsonl"
    jsonl.write_text(
        json.dumps({"ts": "2026-12-16T00:00:00Z", "server": "core", "tool": "read_file", "transport": "stdio", "success": True}) + "\n",
        encoding="utf-8",
    )

    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = main(
            [
                "--manifest",
                str(manifest),
                "--log",
                str(jsonl),
                "--log-dir",
                str(log_dir),
                "--min-days",
                "14",
                "--check-window",
                "--json",
            ]
        )
    assert rc == 2
    out = json.loads(buf.getvalue())
    assert out["span_days"] == 0.0
