#!/usr/bin/env python3
"""Jembatan fail-soft antara MCP Health Agent dan Agentic Task Manager (:8112).

Tanggung jawab:
1. Mengeskalisikan temuan non-healable / circuit-breaker ke `/api/v1/goals/idea`
   secara idempoten memakai `metadata.incident_fingerprint`.
2. Mengirim event `service_recovered` ke `/api/v1/events/resume` saat layanan
   pulih agar task yang sempat `SUSPENDED` kembali menjadi `READY`.
"""
from __future__ import annotations

import json
import logging
import os
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Set
import urllib.error
import urllib.request

MCP_ROOT = next(
    (p for p in Path(__file__).resolve().parents if (p / "config" / "modular-servers.json").exists()),
    Path(__file__).resolve().parents[2],
)
DEFAULT_HEAL_STATE_FILE = MCP_ROOT / "storage" / "state" / "health_self_heal_state.json"
DEFAULT_MAX_CONSECUTIVE_FAILURES = 3

logger = logging.getLogger("health_task_bridge")

RequestFn = Callable[[str, str, Optional[Dict[str, Any]], float], Optional[Dict[str, Any]]]


def _default_api_url() -> str:
    return (os.getenv("TASK_MANAGER_URL") or "http://127.0.0.1:8112").rstrip("/")


def _admin_headers() -> Dict[str, str]:
    token = (os.getenv("TASK_MANAGER_ADMIN_TOKEN") or os.getenv("MCP_WEBHOOK_SECRET") or "").strip()
    headers = {"Content-Type": "application/json", "Accept": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
        headers["X-Admin-Token"] = token
    return headers


def _default_request(
    method: str,
    url: str,
    payload: Optional[Dict[str, Any]] = None,
    timeout: float = 3.0,
) -> Optional[Dict[str, Any]]:
    data = json.dumps(payload, ensure_ascii=False).encode("utf-8") if payload is not None else None
    req = urllib.request.Request(url, data=data, method=method.upper(), headers=_admin_headers())
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            if resp.status >= 400:
                return None
            raw = resp.read().decode("utf-8", errors="replace").strip()
            return json.loads(raw) if raw else {}
    except urllib.error.HTTPError as exc:  # subclass URLError -> harus ditangkap lebih dulu
        auth_fail = exc.code in (401, 403)
        logger.log(
            logging.ERROR if auth_fail else logging.WARNING,
            "Task Manager %s %s -> HTTP %s%s",
            method.upper(),
            url,
            exc.code,
            " (cek TASK_MANAGER_ADMIN_TOKEN)" if auth_fail else "",
        )
        return None
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        logger.warning(
            "Task Manager tak terjangkau (%s %s): %s", method.upper(), url, type(exc).__name__
        )
        return None
    except json.JSONDecodeError:
        logger.warning("Respons Task Manager bukan JSON valid (%s %s)", method.upper(), url)
        return None


def _extract_unhealthy_set(status_payload: Dict[str, Any]) -> Dict[str, str]:
    out: Dict[str, str] = {}
    if not isinstance(status_payload, dict):
        return out
    for section in ("critical", "optional"):
        sec = status_payload.get(section)
        if not isinstance(sec, dict):
            continue
        for svc, info in sec.items():
            if isinstance(info, dict) and info.get("status") not in (None, "healthy"):
                out[str(svc)] = str(info["status"])
    return out


def _load_heal_state(path: Optional[Path] = None) -> Dict[str, Any]:
    target = path or DEFAULT_HEAL_STATE_FILE
    if not target.is_file():
        return {}
    try:
        raw = json.loads(target.read_text(encoding="utf-8"))
        return raw if isinstance(raw, dict) else {}
    except Exception:  # noqa: BLE001
        return {}


def extract_escalatable_findings(
    curr_results: Dict[str, Any],
    heal_state: Optional[Dict[str, Any]] = None,
    *,
    max_failures: int = DEFAULT_MAX_CONSECUTIVE_FAILURES,
) -> List[Dict[str, Any]]:
    """Pilih temuan yang tidak bisa self-heal otomatis atau circuit-breaker-nya terbuka."""
    services_state = (heal_state or {}).get("services") or {}
    findings: List[Dict[str, Any]] = []

    for section, severity in (("critical", "critical"), ("optional", "warning")):
        sec_map = curr_results.get(section)
        if not isinstance(sec_map, dict):
            continue
        for svc, info in sec_map.items():
            if not isinstance(info, dict) or info.get("status") in (None, "healthy"):
                continue
            if svc in ("mcp-task-manager", "antigravity-runtime"):
                continue

            diag = info.get("diagnosis") if isinstance(info.get("diagnosis"), dict) else {}
            ops_mode = str(diag.get("ops_mode") or "unknown")
            auto_restart = bool(info.get("auto_restart", False))
            unit_installed = info.get("unit_installed")
            st = services_state.get(svc) if isinstance(services_state.get(svc), dict) else {}
            consecutive_failures = int(st.get("consecutive_failures", 0))

            circuit_open = consecutive_failures >= max_failures
            non_healable_critical = severity == "critical" and not auto_restart and ops_mode in (
                "unit",
                "docker",
                "unknown",
            )
            missing_user_unit = ops_mode == "user_unit" and unit_installed is False

            if not (circuit_open or non_healable_critical or missing_user_unit):
                continue

            reason_parts = [diag.get("root_cause") or f"Layanan {svc} berstatus {info.get('status')}"]
            if circuit_open:
                reason_parts.append(f"Circuit-breaker terbuka ({consecutive_failures}x gagal beruntun).")
            if diag.get("recommended_action"):
                reason_parts.append(f"Tindakan: {diag['recommended_action']}")
            if diag.get("log_path"):
                reason_parts.append(f"Log: {diag['log_path']}")

            findings.append(
                {
                    "service": svc,
                    "severity": severity,
                    "ops_mode": ops_mode,
                    "fingerprint": f"{svc}:{severity}:{ops_mode}",
                    "title": f"[Health Escalation] Pulihkan layanan {svc} ({severity})",
                    "raw_idea": " ".join(reason_parts)[:900],
                    "circuit_open": circuit_open,
                }
            )

    return findings


def _active_incident_fingerprints(board_payload: Optional[Dict[str, Any]]) -> Set[str]:
    active: Set[str] = set()
    if not isinstance(board_payload, dict):
        return active
    for col in ("idea_inbox", "approval_queue", "active_goals", "suspended_goals"):
        for goal in board_payload.get(col) or []:
            if not isinstance(goal, dict):
                continue
            meta = goal.get("metadata")
            if isinstance(meta, dict) and meta.get("incident_fingerprint"):
                active.add(str(meta["incident_fingerprint"]))
    return active


def sync_health_to_task_manager(
    prev_results: Dict[str, Any],
    curr_results: Dict[str, Any],
    *,
    heal_state: Optional[Dict[str, Any]] = None,
    heal_state_path: Optional[Path] = None,
    api_url: Optional[str] = None,
    request_fn: Optional[RequestFn] = None,
    timeout: float = 3.0,
) -> Dict[str, Any]:
    """Sinkronkan eskalasi insiden & sinyal pemulihan secara fail-soft ke Task Manager."""
    if os.getenv("HEALTH_TASK_BRIDGE_ENABLED", "1").strip() == "0":
        return {"skipped": True, "reason": "disabled"}

    tm_info = (curr_results.get("optional") or {}).get("mcp-task-manager")
    if isinstance(tm_info, dict) and tm_info.get("status") not in (None, "healthy"):
        return {"skipped": True, "reason": "task_manager_unhealthy"}

    base_url = (api_url or _default_api_url()).rstrip("/")
    req = request_fn or _default_request

    prev_bad = _extract_unhealthy_set(prev_results)
    curr_bad = _extract_unhealthy_set(curr_results)
    recovered_services = sorted(set(prev_bad.keys()) - set(curr_bad.keys()))

    resumed_events: List[Dict[str, Any]] = []
    for svc in recovered_services:
        res = req(
            "POST",
            f"{base_url}/api/v1/events/resume",
            {
                "event_type": "service_recovered",
                "event_payload": {"service": svc},
                "actor": "health-agent",
            },
            timeout,
        )
        resumed_events.append({"service": svc, "ok": res is not None, "response": res})

    resolved_heal_state = heal_state if heal_state is not None else _load_heal_state(heal_state_path)
    escalations = extract_escalatable_findings(curr_results, resolved_heal_state)
    created_goals: List[str] = []
    dedup_skipped: List[str] = []

    if escalations:
        board = req("GET", f"{base_url}/api/v1/board?limit=100", None, timeout)
        if board is None:
            return {
                "skipped": False,
                "unreachable": True,
                "recovered_events": resumed_events,
                "created_goals": created_goals,
                "dedup_skipped": dedup_skipped,
            }
        existing_fps = _active_incident_fingerprints(board)
        for item in escalations:
            fp = item["fingerprint"]
            if fp in existing_fps:
                dedup_skipped.append(fp)
                continue
            created = req(
                "POST",
                f"{base_url}/api/v1/goals/idea",
                {
                    "title": item["title"],
                    "raw_idea": item["raw_idea"],
                    "owner_id": "health-agent",
                    "namespace": "shared_tech",
                    "source_channel": "health_agent",
                    "metadata": {
                        "incident_fingerprint": fp,
                        "service": item["service"],
                        "severity": item["severity"],
                        "ops_mode": item["ops_mode"],
                        "circuit_open": item["circuit_open"],
                        "report_path": "storage/reports/health_incident_latest.md",
                    },
                },
                timeout,
            )
            if isinstance(created, dict) and isinstance(created.get("goal"), dict):
                gid = str(created["goal"].get("id") or fp)
                created_goals.append(gid)
                existing_fps.add(fp)

    return {
        "skipped": False,
        "unreachable": False,
        "recovered_events": resumed_events,
        "created_goals": created_goals,
        "dedup_skipped": dedup_skipped,
    }
