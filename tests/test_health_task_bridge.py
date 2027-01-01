"""Uji bridge Health Agent -> Task Manager dan self-heal unit mcp-task-manager."""
from __future__ import annotations

import time
from typing import Any, Dict, List, Optional, Tuple

from scripts import mcp_health_monitor as monitor
from scripts.ops import health_task_bridge as bridge
from scripts.ops import mcp_self_heal as healer


def test_health_task_bridge_escalation_idempotent_and_recovery() -> None:
    prev_results: Dict[str, Any] = {
        "critical": {
            "postgresql-main": {"port": 5432, "status": "critical", "auto_restart": False},
        },
        "optional": {
            "mcp-legal-server": {"port": 8019, "status": "critical", "auto_restart": True},
            "mcp-task-manager": {"port": 8112, "status": "healthy"},
        },
    }
    curr_results: Dict[str, Any] = {
        "critical": {
            "postgresql-main": {
                "port": 5432,
                "status": "critical",
                "auto_restart": False,
                "diagnosis": {
                    "ops_mode": "docker",
                    "root_cause": "Container mcp-pg mati",
                    "recommended_action": "docker start mcp-pg",
                },
            },
        },
        "optional": {
            "mcp-legal-server": {"port": 8019, "status": "healthy"},
            "mcp-knowledge-server": {
                "port": 8005,
                "status": "warning",
                "auto_restart": True,
                "diagnosis": {
                    "ops_mode": "runner",
                    "root_cause": "Runner mati",
                    "recommended_action": "python3 scripts/ops/mcp_servers.py start knowledge",
                },
            },
            "mcp-task-manager": {"port": 8112, "status": "healthy"},
        },
    }
    heal_state = {
        "services": {
            "mcp-knowledge-server": {"consecutive_failures": 3},
        }
    }

    calls: List[Tuple[str, str, Optional[Dict[str, Any]]]] = []
    board_goals: List[Dict[str, Any]] = []

    def fake_req(
        method: str, url: str, payload: Optional[Dict[str, Any]], _timeout: float
    ) -> Optional[Dict[str, Any]]:
        calls.append((method, url, payload))
        if url.endswith("/api/v1/events/resume"):
            return {"count": 1, "resumed": [{"id": "tsk_1"}]}
        if "/api/v1/board" in url:
            return {"idea_inbox": list(board_goals)}
        if url.endswith("/api/v1/goals/idea"):
            goal = {"id": f"goal_{len(board_goals) + 1}", "metadata": (payload or {}).get("metadata", {})}
            board_goals.append(goal)
            return {"goal": goal}
        return {}

    first = bridge.sync_health_to_task_manager(
        prev_results, curr_results, heal_state=heal_state, request_fn=fake_req
    )
    assert first["skipped"] is False
    assert len(first["recovered_events"]) == 1
    assert first["recovered_events"][0]["service"] == "mcp-legal-server"
    assert len(first["created_goals"]) == 2
    assert first["dedup_skipped"] == []

    # Siklus ulang dengan temuan sama tidak boleh menduplikasi Goal
    second = bridge.sync_health_to_task_manager(
        curr_results, curr_results, heal_state=heal_state, request_fn=fake_req
    )
    assert second["created_goals"] == []
    assert len(second["dedup_skipped"]) == 2


def test_health_task_bridge_fail_soft_when_task_manager_down() -> None:
    curr_down = {
        "critical": {},
        "optional": {"mcp-task-manager": {"port": 8112, "status": "warning"}},
    }
    res = bridge.sync_health_to_task_manager({}, curr_down)
    assert res == {"skipped": True, "reason": "task_manager_unhealthy"}


def test_self_heal_and_monitor_support_mcp_task_manager_user_unit() -> None:
    assert healer.USER_UNIT_ALLOWLIST["mcp-task-manager"] == "mcp-task-manager.service"
    assert healer.USER_UNIT_HEALTH_TARGETS["mcp-task-manager"] == (8112, "/health")
    assert monitor.SERVICE_REMEDIATION_HINTS["mcp-task-manager"]["ops_mode"] == "user_unit"
    assert monitor.SERVICE_REMEDIATION_HINTS["mcp-task-manager"]["unit"] == "mcp-task-manager.service"

    eligible, skipped = healer.select_healable_user_units(
        {
            "critical": {},
            "optional": {
                "mcp-task-manager": {
                    "port": 8112,
                    "status": "warning",
                    "unit_installed": True,
                }
            },
        },
        {"services": {}},
        time.time(),
    )
    assert eligible == [("mcp-task-manager", "mcp-task-manager.service")]
    assert skipped == []


def test_self_heal_resets_recovered_modular_runners() -> None:
    health_data = {
        "critical": {},
        "optional": {
            "mcp-knowledge-server": {"port": 8005, "status": "healthy"},
            "mcp-memory-server": {"port": 8004, "status": "warning"},
        },
    }
    heal_state = {
        "services": {
            "mcp-knowledge-server": {
                "consecutive_failures": 3,
                "first_failure_ts": 1000.0,
                "last_error": "timeout",
            },
            "mcp-memory-server": {
                "consecutive_failures": 3,
                "first_failure_ts": 1000.0,
                "last_error": "timeout",
            },
        }
    }
    runners = {
        "mcp-knowledge-server": {"id": "knowledge", "ops_mode": "runner"},
        "mcp-memory-server": {"id": "memory", "ops_mode": "runner"},
    }

    changed = healer.reset_recovered_services(health_data, heal_state, runners=runners)
    assert changed is True
    assert heal_state["services"]["mcp-knowledge-server"]["consecutive_failures"] == 0
    assert heal_state["services"]["mcp-knowledge-server"]["last_result"] == "healthy"
    assert "first_failure_ts" not in heal_state["services"]["mcp-knowledge-server"]
    # Runner yang masih belum sehat tidak boleh di-reset
    assert heal_state["services"]["mcp-memory-server"]["consecutive_failures"] == 3
