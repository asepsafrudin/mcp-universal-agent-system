"""
Task executor for the Orchestrator.

Responsibilities:
  * build an execution plan for a task (routing delegated to the Decision Server)
  * execute steps against the modular servers with retries and the decision
    layer's fallback chain
  * aggregate results, including *why* each attempt failed

Design rule (TASK-143): nothing is mocked. When a downstream dependency is
missing the orchestrator raises or returns an explicit error naming the server —
it never substitutes an empty result that could pass for success.
"""
from __future__ import annotations

import logging
import time
from typing import Any, Dict, List, Optional

from servers.orchestrator import client, config
from servers.security_primitives import (
    current_request_id,
    emit_observability_event,
)

logger = logging.getLogger(__name__)


def build_plan(task: str, tool: Optional[str] = None, payload: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """
    Produce an execution plan for a task.

    Routing and tool suggestion come from the Decision Server (ML). If that
    server is unreachable this raises — we refuse to invent a plan.
    """
    started = time.perf_counter()
    decision = client.route_task(task)

    routing = decision.get("routing") or {}
    target = routing.get("target_server") or "core"
    suggested = decision.get("suggested_tools") or []
    chosen_tool = tool or (suggested[0] if suggested else None)
    chain = [c.get("server") for c in (decision.get("fallback_chain") or []) if c.get("server")]
    if not chain:
        chain = [target]

    step = {
        "id": "step-1",
        "server": target,
        "tool": chosen_tool,
        "payload": payload or {},
        "depends_on": [],
        "fallback_chain": chain,
        "risk_level": decision.get("risk_level"),
        "requires_human_review": decision.get("requires_human_review"),
    }

    return {
        "success": True,
        "task": task,
        "steps": [step] if chosen_tool else [],
        "planning_ms": round((time.perf_counter() - started) * 1000, 2),
        "planning_source": "decision_server:decision_classify",
        "decision": {
            "target_server": target,
            "confidence": routing.get("confidence"),
            "low_confidence": routing.get("low_confidence"),
            "engine": routing.get("engine"),
            "degraded": routing.get("degraded"),
            "risk_level": decision.get("risk_level"),
            "priority_band": decision.get("priority_band"),
            "requires_human_review": decision.get("requires_human_review"),
            "review_reasons": decision.get("review_reasons"),
        },
        "notes": (
            ["no tool suggested by the decision server; supply `tool` explicitly"]
            if not chosen_tool else []
        ),
    }


def execute_step(step: Dict[str, Any]) -> Dict[str, Any]:
    """
    Execute a single plan step with retries and server fallback.

    Records every attempt so a partial failure is fully explained.
    """
    server = step.get("server") or "core"
    tool = step.get("tool")
    payload = step.get("payload") or {}
    chain = step.get("fallback_chain") or [server]

    if not tool:
        return {
            "step_id": step.get("id"),
            "ok": False,
            "error": "step has no tool to execute",
            "error_code": "missing_tool",
            "attempts": [],
        }

    attempts: List[Dict[str, Any]] = []
    started = time.perf_counter()
    final_success = False
    final_error_code: Optional[str] = None

    try:
        primary_idempotent = client.is_idempotent(server, tool)

        # 1) Retry the primary only when its tool definition guarantees idempotency.
        max_attempts = config.MAX_RETRIES if primary_idempotent else 1
        for attempt in range(1, max_attempts + 1):
            attempt_started = time.perf_counter()
            result = client.call_tool(server, tool, payload)
            attempts.append({
                "server": server, "tool": tool, "attempt": attempt,
                "ok": result.get("ok"),
                "error_code": result.get("error_code"),
                "error": result.get("error"),
            })
            emit_observability_event(
                "tool_attempt",
                request_id=current_request_id(),
                server=server,
                tool=tool,
                attempt=attempt,
                success=bool(result.get("ok")),
                error_code=result.get("error_code"),
                duration_ms=round((time.perf_counter() - attempt_started) * 1000, 2),
            )
            if result.get("ok"):
                final_success = True
                return {
                    "step_id": step.get("id"),
                    "ok": True,
                    "server": server,
                    "tool": tool,
                    "data": result.get("data"),
                    "used_fallback": False,
                    "attempts": attempts,
                    "elapsed_ms": round((time.perf_counter() - started) * 1000, 2),
                }
            if result.get("error_code") in (
                "TOOL_NOT_FOUND",
                "MISSING_PARAMETERS",
                "UNKNOWN_TOOL",
            ):
                break

        # 2) Fallback is allowed only when both definitions explicitly permit replay.
        if primary_idempotent:
            for fallback in chain:
                if fallback == server or not client.is_idempotent(fallback, tool):
                    continue
                attempt_started = time.perf_counter()
                result = client.call_tool(fallback, tool, payload)
                attempts.append({
                    "server": fallback, "tool": tool, "attempt": "fallback",
                    "ok": result.get("ok"),
                    "error_code": result.get("error_code"),
                    "error": result.get("error"),
                })
                emit_observability_event(
                    "tool_attempt",
                    request_id=current_request_id(),
                    server=fallback,
                    tool=tool,
                    attempt="fallback",
                    success=bool(result.get("ok")),
                    error_code=result.get("error_code"),
                    duration_ms=round((time.perf_counter() - attempt_started) * 1000, 2),
                )
                if result.get("ok"):
                    final_success = True
                    return {
                        "step_id": step.get("id"),
                        "ok": True,
                        "server": fallback,
                        "tool": tool,
                        "data": result.get("data"),
                        "used_fallback": True,
                        "attempts": attempts,
                        "elapsed_ms": round((time.perf_counter() - started) * 1000, 2),
                    }

        final_error_code = "EXECUTION_FAILED"
        return {
            "step_id": step.get("id"),
            "ok": False,
            "server": server,
            "tool": tool,
            "error": "all attempts failed (primary + fallback chain)",
            "error_code": final_error_code,
            "attempts": attempts,
            "elapsed_ms": round((time.perf_counter() - started) * 1000, 2),
        }
    finally:
        emit_observability_event(
            "tool_execution",
            request_id=current_request_id(),
            server=server,
            tool=tool,
            success=final_success,
            error_code=final_error_code,
            attempt_count=len(attempts),
            duration_ms=round((time.perf_counter() - started) * 1000, 2),
        )


def execute_steps(steps: List[Dict[str, Any]], stop_on_failure: bool = True) -> Dict[str, Any]:
    """Execute plan steps in order, aggregating results."""
    started = time.perf_counter()
    results: List[Dict[str, Any]] = []

    for step in steps:
        result = execute_step(step)
        results.append(result)
        if not result.get("ok") and stop_on_failure:
            break

    succeeded = sum(1 for r in results if r.get("ok"))
    failed = len(results) - succeeded

    return {
        "success": failed == 0 and len(results) == len(steps),
        "steps_total": len(steps),
        "steps_executed": len(results),
        "steps_succeeded": succeeded,
        "steps_failed": failed,
        "results": results,
        "elapsed_ms": round((time.perf_counter() - started) * 1000, 2),
    }


def run_task(
    task: str,
    tool: Optional[str] = None,
    payload: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    One-shot: classify the task, then execute the chosen tool.

    If `payload` is omitted the target tool will usually reject the call for
    missing parameters — that error is returned verbatim rather than hidden.
    """
    plan = build_plan(task, tool=tool, payload=payload)
    if not plan.get("steps"):
        return {
            "success": False,
            "task": task,
            "plan": plan,
            "error": "no executable step could be planned; specify `tool` explicitly",
            "error_code": "NO_STEP",
        }

    execution = execute_steps(plan["steps"])
    return {
        "success": execution.get("success"),
        "task": task,
        "plan": plan,
        "execution": execution,
    }


def preflight() -> Dict[str, Any]:
    """
    Startup dependency check (fail-fast reporting).

    Returns a report; `ok` is False when a hard dependency is missing.
    """
    statuses = client.all_status()
    by_name = {s["server"]: s for s in statuses}

    dependency = config.PLANNING_DEPENDENCY
    planning_ok = bool(by_name.get(dependency, {}).get("reachable"))

    reachable = [s["server"] for s in statuses if s.get("reachable")]
    unreachable = [s["server"] for s in statuses if not s.get("reachable")]

    return {
        "ok": planning_ok,
        "hard_dependency": dependency,
        "hard_dependency_reachable": planning_ok,
        "reachable_servers": reachable,
        "unreachable_servers": unreachable,
        "details": statuses,
        "note": (
            "Planning requires the Decision Server. Without it, build_plan raises "
            "rather than inventing a route."
        ),
    }
