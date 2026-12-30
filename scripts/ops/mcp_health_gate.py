#!/usr/bin/env python3
"""
Health gate for systemd units (ExecStartPost).

Without a gate, systemd reports a server as `active (running)` as soon as the
process exists — even if uvicorn never bound the port or the app crashed on
import. That is exactly the "looks fine but isn't" failure mode this project has
been removing.

This script polls /health, asserts the expected tool count from the manifest, and
exits non-zero (making the unit fail loudly) when the server is not actually
serving.

Usage:
    python3 scripts/ops/mcp_health_gate.py <server-id> [<server-id> ...]
"""
from __future__ import annotations

import importlib.util
import sys
import time
from pathlib import Path

ROOT = next((p for p in Path(__file__).resolve().parents if (p / "config" / "modular-servers.json").exists()), Path(__file__).resolve().parents[2])
MANAGER = ROOT / "scripts" / "ops" / "mcp_servers.py" if (ROOT / "scripts" / "ops" / "mcp_servers.py").exists() else ROOT / "scripts" / "mcp_servers.py"


def _load_manager():
    """Import mcp_servers.py without requiring it to be a package."""
    spec = importlib.util.spec_from_file_location("mcp_servers", MANAGER)
    if spec is None or spec.loader is None:
        raise SystemExit(f"cannot load {MANAGER}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def check(server_id: str, mgr, manifest) -> bool:
    spec = next((s for s in manifest["servers"] if s["id"] == server_id), None)
    if spec is None:
        print(f"health-gate: unknown server id '{server_id}'", file=sys.stderr)
        return False

    timeout = float(manifest.get("health_timeout_seconds", 25))
    interval = float(manifest.get("health_poll_interval_seconds", 0.5))
    deadline = time.time() + timeout

    while time.time() < deadline:
        health = mgr.probe_health(spec)
        if health.get("reachable"):
            if health.get("tools_match") is False:
                print(
                    f"health-gate: {server_id} is up but exposes "
                    f"{health['tools_available']} tools (expected {health['expected_tools']})",
                    file=sys.stderr,
                )
                return False
            if mgr.runtime_of(spec) == "rust":
                if health.get("tools_match") is not True or health.get("readiness") is not True:
                    print(
                        f"health-gate: {server_id} Rust readiness/tool gate failed "
                        f"(tools_match={health.get('tools_match')}, readiness={health.get('readiness')})",
                        file=sys.stderr,
                    )
                    return False
            return True
        time.sleep(interval)

    print(
        f"health-gate: {server_id} did not answer /health on port {spec['port']} "
        f"within {timeout:.0f}s",
        file=sys.stderr,
    )
    return False


def main(argv: list[str]) -> int:
    if not argv:
        print(__doc__, file=sys.stderr)
        return 2

    mgr = _load_manager()
    manifest = mgr.load_manifest()

    failed = [sid for sid in argv if not check(sid, mgr, manifest)]
    if failed:
        print(f"health-gate FAILED for: {', '.join(failed)}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
