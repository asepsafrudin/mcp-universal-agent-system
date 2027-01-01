#!/usr/bin/env python3
"""Runner satu siklus autonomous dispatch untuk Agentic Task Manager (`:8010`).

Dapat dijalankan on-demand atau via cron terdaftar (`goal_dispatch`),
dengan keluaran log ke `logs/task_manager_tick.log`.
"""
from __future__ import annotations

import argparse
import json
import logging
import os
from pathlib import Path
import sys
import httpx

ROOT = Path(__file__).resolve().parents[2]
LOG_PATH = ROOT / "logs" / "task_manager_tick.log"


def _configure_logging() -> logging.Logger:
    LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    logger = logging.getLogger("task_manager_tick")
    logger.setLevel(logging.INFO)
    if not logger.handlers:
        fmt = logging.Formatter("%(asctime)s [%(levelname)s] %(message)s")
        fh = logging.FileHandler(LOG_PATH, encoding="utf-8")
        fh.setFormatter(fmt)
        logger.addHandler(fh)
        sh = logging.StreamHandler(sys.stdout)
        sh.setFormatter(fmt)
        logger.addHandler(sh)
    return logger


def run_tick(
    orchestrator_url: str = "http://127.0.0.1:8010",
    max_dispatches: int | None = None,
    timeout: float = 30.0,
) -> dict:
    payload: dict = {}
    if max_dispatches is not None:
        payload["max_dispatches"] = max_dispatches
    resp = httpx.post(
        f"{orchestrator_url.rstrip('/')}/tools/call",
        json={"tool": "goal_dispatch", "payload": payload},
        timeout=timeout,
    )
    resp.raise_for_status()
    return resp.json()


def main() -> int:
    parser = argparse.ArgumentParser(description="Jalankan 1 siklus goal_dispatch")
    parser.add_argument(
        "--url",
        default=os.getenv("MCP_ORCHESTRATOR_URL", "http://127.0.0.1:8010"),
        help="Base URL mcp-orchestrator-server",
    )
    parser.add_argument("--max-dispatches", type=int, default=None)
    args = parser.parse_args()

    logger = _configure_logging()
    try:
        res = run_tick(orchestrator_url=args.url, max_dispatches=args.max_dispatches)
        logger.info("tick ok: %s", json.dumps(res, ensure_ascii=False)[:600])
        return 0 if res.get("success") else 1
    except Exception as exc:  # noqa: BLE001
        logger.error("tick gagal: %s", exc)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
