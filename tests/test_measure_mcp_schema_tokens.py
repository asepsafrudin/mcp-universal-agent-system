"""Test determinisme laporan token skema MCP (TASK-366 / Proposal 42 Fase A)."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts" / "ops"))

pytest.importorskip("tiktoken")
import measure_mcp_schema_tokens as mm  # noqa: E402


def test_report_struktur_dan_konsistensi_hitungan(tmp_path):
    rc = mm.main(["--out-dir", str(tmp_path), "--out-name", "uji"])
    assert rc == 0

    report = json.loads((tmp_path / "uji.json").read_text(encoding="utf-8"))
    sc = report["scenarios"]

    baselines = {}
    for path in (ROOT / "servers" / "tests" / "baselines").glob("*.json"):
        data = json.loads(path.read_text(encoding="utf-8"))
        baselines[data["server_id"]] = data["tool_count"]

    allm = sc["all_modular"]
    assert allm["tool_count"] == sum(baselines.values())
    assert allm["tokens"] > 0

    cli = sc["cli_projection"]
    assert cli["covered_tools"] + cli["uncovered_tools"] == allm["tool_count"]
    assert cli["covered_tokens"] > 0 and cli["uncovered_tokens"] > 0
    assert cli["facade"]["savings_pct_6_tasks"] <= 100.0

    md = (tmp_path / "uji.md").read_text(encoding="utf-8")
    assert "Baseline Token Skema MCP Lokal" in md
    assert "Gerbang G1" in md


def test_deterministik_dua_kali_jalan(tmp_path):
    assert mm.main(["--out-dir", str(tmp_path / "a"), "--out-name", "r"]) == 0
    assert mm.main(["--out-dir", str(tmp_path / "b"), "--out-name", "r"]) == 0
    a = json.loads((tmp_path / "a" / "r.json").read_text(encoding="utf-8"))
    b = json.loads((tmp_path / "b" / "r.json").read_text(encoding="utf-8"))
    assert a["scenarios"] == b["scenarios"]
