#!/usr/bin/env python3
"""Laporan harian penggunaan token LLM per model — TASK-355 Fase F.

Membaca `storage/token_usage.sqlite3` (ditulis `memory/token_tracker.py`) lalu menulis
ringkasan per model + per agen ke `storage/reports/token-usage-YYYY-MM-DD.md`.
Hanya-membaca terhadap DB; menulis eksklusif ke `storage/` (Storage Isolation).
"""
from __future__ import annotations

import argparse
import os
import sqlite3
import sys
from datetime import date, datetime, timezone
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
DB_PATH = Path(os.getenv("TOKEN_USAGE_DB_PATH", str(REPO_ROOT / "storage" / "token_usage.sqlite3")))
REPORTS_DIR = REPO_ROOT / "storage" / "reports"


def _collect(day_start: str, day_end: str) -> list[dict]:
    if not DB_PATH.is_file():
        return []
    conn = sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True)
    try:
        rows = conn.execute(
            """
            SELECT model, agent_id, COUNT(*) AS requests,
                   COALESCE(SUM(prompt_tokens), 0),
                   COALESCE(SUM(completion_tokens), 0),
                   COALESCE(SUM(total_tokens), 0),
                   COALESCE(AVG(latency_ms), 0)
            FROM token_usage
            WHERE ts >= ? AND ts < ?
            GROUP BY model, agent_id
            ORDER BY total_tokens DESC
            """,
            (day_start, day_end),
        ).fetchall()
    finally:
        conn.close()
    return [
        {
            "model": row[0] or "unknown",
            "agent_id": row[1] or "-",
            "requests": row[2],
            "prompt_tokens": row[3],
            "completion_tokens": row[4],
            "total_tokens": row[5],
            "avg_latency_ms": round(row[6] or 0.0, 2),
        }
        for row in rows
    ]


def _render(day: str, items: list[dict]) -> str:
    lines = [f"# Laporan Penggunaan Token — {day}", ""]
    if not items:
        lines.append("_Tidak ada data penggunaan token pada rentang ini._")
        return "\n".join(lines) + "\n"

    lines.append("| Model | Agent | Permintaan | Prompt | Selesai | Total | Rerata latensi (ms) |")
    lines.append("|---|---|---:|---:|---:|---:|---:|")
    for item in items:
        lines.append(
            f"| {item['model']} | {item['agent_id']} | {item['requests']} | "
            f"{item['prompt_tokens']} | {item['completion_tokens']} | {item['total_tokens']} | "
            f"{item['avg_latency_ms']} |"
        )
    lines.append("")
    lines.append(
        f"**Total:** {sum(i['requests'] for i in items)} permintaan, "
        f"{sum(i['total_tokens'] for i in items)} token."
    )
    return "\n".join(lines) + "\n"


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Laporan harian penggunaan token per model.")
    parser.add_argument("--date", default=None, help="Tanggal YYYY-MM-DD (default: hari ini, UTC)")
    parser.add_argument("--out", default=None, help="Path keluar markdown (opsional)")
    args = parser.parse_args(argv)

    day = date.fromisoformat(args.date) if args.date else datetime.now(timezone.utc).date()
    day_start = f"{day.isoformat()}T00:00:00+00:00"
    day_end = f"{date.fromordinal(day.toordinal() + 1).isoformat()}T00:00:00+00:00"

    items = _collect(day_start, day_end)
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    out = Path(args.out) if args.out else REPORTS_DIR / f"token-usage-{day.isoformat()}.md"
    out.write_text(_render(day.isoformat(), items), encoding="utf-8")

    print(
        f"Laporan token {day.isoformat()}: {len(items)} model/agen, "
        f"{sum(i['requests'] for i in items)} permintaan -> {out}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())