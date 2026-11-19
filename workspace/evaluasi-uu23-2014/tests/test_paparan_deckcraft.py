"""Uji regresi untuk generator paparan deterministik DeckCraft."""

from __future__ import annotations

import json
import sys
from pathlib import Path

WORKSPACE_DIR = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = WORKSPACE_DIR / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import build_paparan_deckcraft as bpd  # noqa: E402


def test_parse_decision_sheet_real():
    """Pastikan seluruh 7 kasus prioritas di decision-sheet.md terurai lengkap."""
    md_path = WORKSPACE_DIR / "storage" / "reports" / "decision-sheet.md"
    cases = bpd.parse_decision_sheet(md_path.read_text(encoding="utf-8"))
    assert len(cases) == 7
    assert cases[0]["id"] == "SARM-KL-24-006"
    assert cases[0]["rekomendasi"] == "PENJELASAN"
    assert all(c["id"] and c["judul"] and c["rekomendasi"] for c in cases)


def test_build_commands_design_system_and_data_integrity():
    """Pastikan 10 slide valid JSON, mematuhi Design System, dan akurat angka."""
    status = json.loads(bpd.DEFAULT_STATUS_JSON.read_text(encoding="utf-8"))
    strict_final = json.loads(bpd.DEFAULT_STRICT_FINAL.read_text(encoding="utf-8"))
    with bpd.DEFAULT_STRICT_PRESENTASI.open(encoding="utf-8") as f:
        rows = [json.loads(line) for line in f if line.strip()]
    cases = bpd.parse_decision_sheet(bpd.DEFAULT_DECISION_SHEET.read_text(encoding="utf-8"))

    lines = bpd.build_commands(status, strict_final, rows, cases)
    cmd_lines = [l for l in lines if l.strip() and not l.lstrip().startswith("#")]

    # Validasi setiap baris perintah JSON
    parsed: list[tuple[str, dict]] = []
    for line in cmd_lines:
        name, raw_json = line.split("=", 1)
        parsed.append((name, json.loads(raw_json)))

    slide_starts = [n for n, _ in parsed if n in ("slide.layout", "slide.new")]
    assert len(slide_starts) == 10, f"Harusnya 10 slide, dapat {len(slide_starts)}"

    # Setiap roundRect harus diikuti shape.smoothCorners
    for idx, (name, params) in enumerate(parsed):
        if name == "shape.insert" and params.get("preset") == "roundRect":
            assert parsed[idx + 1][0] == "shape.smoothCorners"

    # Setiap insert.table harus memiliki table.columnWidth
    table_count = sum(1 for n, _ in parsed if n == "insert.table")
    col_width_count = sum(1 for n, _ in parsed if n == "table.columnWidth")
    assert table_count == 3
    assert col_width_count >= 12  # 5 + 3 + 4 kolom

    joined = "\n".join(cmd_lines)
    assert str(status["summary"]["record"]) in joined
    assert str(strict_final["ringkasan"]["final_total"]) in joined


def test_cli_dry_run(tmp_path: Path, monkeypatch):
    """Pastikan mode --dry-run menulis paparan_uu23_commands.txt tanpa memanggil binary."""
    monkeypatch.setattr(
        sys,
        "argv",
        ["build_paparan_deckcraft.py", "--out-dir", str(tmp_path), "--dry-run"],
    )
    rc = bpd.main()
    assert rc == 0
    out_file = tmp_path / "paparan_uu23_commands.txt"
    assert out_file.exists()
    assert out_file.stat().st_size > 1000
