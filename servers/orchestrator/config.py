"""
Orchestrator configuration — downstream server registry.

Ports mirror config/port-registry.json. Each may be overridden with
ORCH_<NAME>_URL so the orchestrator can point at a remote host without code
changes.
"""
from __future__ import annotations

import os
from typing import Dict

# name -> default base URL
SERVER_ID = "orchestrator"
_DEFAULTS: Dict[str, str] = {
    "core": "http://127.0.0.1:8002",
    "memory": "http://127.0.0.1:8004",
    "knowledge": "http://127.0.0.1:8005",
    "skills": "http://127.0.0.1:8006",
    "document": "http://127.0.0.1:8007",
    "bridge": "http://127.0.0.1:8008",
    "decision": "http://127.0.0.1:8009",
    "orchestrator": "http://127.0.0.1:8010",
    "office": "http://127.0.0.1:8017",
    "ula": "http://127.0.0.1:8018",
    "legal": "http://127.0.0.1:8019",
    "fs": "http://127.0.0.1:8020",
}

# The orchestrator depends on the decision server for routing. It is a hard
# dependency: without it, planning cannot be honest (we refuse to invent a plan).
PLANNING_DEPENDENCY = "decision"

# Per-request timeouts (seconds)
PROBE_TIMEOUT = float(os.environ.get("ORCH_PROBE_TIMEOUT", "3"))
CALL_TIMEOUT = float(os.environ.get("ORCH_CALL_TIMEOUT", "60"))
MAX_RETRIES = int(os.environ.get("ORCH_MAX_RETRIES", "2"))

# When set, the orchestrator refuses to start if a hard dependency is missing
# (exit non-zero). Default off so a missing dependency is visible via /health
# instead of an opaque crash loop — but it is never masked either way.
REQUIRE_DEPS = os.environ.get("ORCH_REQUIRE_DEPS", "0").strip().lower() in (
    "1", "true", "yes", "on",
)


def server_url(name: str) -> str:
    """Base URL for a downstream server (env overridable)."""
    env_key = f"ORCH_{name.upper()}_URL"
    return os.environ.get(env_key, _DEFAULTS.get(name, "")).rstrip("/")


def server_urls() -> Dict[str, str]:
    """All downstream server URLs."""
    return {name: server_url(name) for name in _DEFAULTS}


def known_servers() -> list:
    return sorted(_DEFAULTS.keys())
