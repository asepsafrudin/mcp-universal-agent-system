"""Kesadaran kesehatan layanan MCP untuk penjadwalan Task Manager."""
from __future__ import annotations

from datetime import datetime, timezone
import json
from pathlib import Path
from typing import Any, Dict, List, Optional

from apps.task_manager.models import TaskRecord

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_HEALTH_STATUS_PATH = PROJECT_ROOT / "logs" / "health_status.json"
DEFAULT_HEAL_STATE_PATH = PROJECT_ROOT / "storage" / "state" / "health_self_heal_state.json"

TARGET_SERVER_HEALTH_MAP: Dict[str, str] = {
    "core": "mcp-core-server",
    "memory": "mcp-memory-server",
    "knowledge": "mcp-knowledge-server",
    "skills": "mcp-skills-server",
    "office": "mcp-office-server",
    "bridge": "mcp-bridge-server",
    "legal": "mcp-legal-server",
    "ula": "mcp-ula-server",
    "decision": "mcp-decision-server",
    "orchestrator": "mcp-orchestrator-server",
    "document": "mcp-document-server",
    "execution": "mcp-execution-engine",
    "fs": "mcp-fs-server",
    "github": "mcp-github-bridge",
    "supabase": "mcp-supabase-bridge",
    "crawler": "rust-crawler",
    "ai-orchestrator": "mcp-ai-orchestrator",
}


def resolve_health_service_name(target_server: Optional[str]) -> str:
    """Petakan nama `target_server` task menjadi nama layanan di health_status.json."""
    raw = (target_server or "").strip().lower()
    if not raw:
        return ""
    return TARGET_SERVER_HEALTH_MAP.get(raw, raw)


def _parse_iso_ts(value: Any) -> Optional[datetime]:
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        dt = datetime.fromisoformat(value.strip())
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt
    except ValueError:
        return None


def read_fleet_health_snapshot(
    status_path: Optional[Path] = None,
    heal_state_path: Optional[Path] = None,
    *,
    max_age_seconds: int = 900,
    now: Optional[datetime] = None,
) -> Dict[str, Any]:
    """Baca status fleet terbaru secara fail-soft untuk Controller & Meta Overview."""
    s_path = status_path or DEFAULT_HEALTH_STATUS_PATH
    h_path = heal_state_path or DEFAULT_HEAL_STATE_PATH

    snapshot: Dict[str, Any] = {
        "available": False,
        "stale": False,
        "timestamp": None,
        "overall": "unknown",
        "summary": {"healthy": 0, "warning": 0, "critical": 0},
        "services": {},
        "unhealthy_services": [],
        "circuit_breakers_open": [],
    }

    if s_path.is_file():
        try:
            raw = json.loads(s_path.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            raw = None
        if isinstance(raw, dict):
            snapshot["available"] = True
            ts_str = raw.get("timestamp")
            snapshot["timestamp"] = ts_str
            summary = raw.get("summary") or {}
            snapshot["summary"] = {
                "healthy": int(summary.get("healthy", 0)),
                "warning": int(summary.get("warning", 0)),
                "critical": int(summary.get("critical", 0)),
            }

            parsed_ts = _parse_iso_ts(ts_str)
            if parsed_ts is not None and max_age_seconds > 0:
                ref_now = now or datetime.now(parsed_ts.tzinfo or timezone.utc)
                if ref_now.tzinfo is None:
                    ref_now = ref_now.replace(tzinfo=parsed_ts.tzinfo or timezone.utc)
                age = (ref_now - parsed_ts).total_seconds()
                snapshot["stale"] = age > max_age_seconds

            services: Dict[str, Dict[str, Any]] = {}
            unhealthy: List[Dict[str, Any]] = []
            for section in ("critical", "optional"):
                sec_map = raw.get(section)
                if not isinstance(sec_map, dict):
                    continue
                for svc_name, info in sec_map.items():
                    if not isinstance(info, dict):
                        continue
                    svc_status = str(info.get("status") or "unknown")
                    diag = info.get("diagnosis") if isinstance(info.get("diagnosis"), dict) else {}
                    services[svc_name] = {
                        "tier": section,
                        "status": svc_status,
                        "port": info.get("port"),
                        "root_cause": diag.get("root_cause"),
                        "ops_mode": diag.get("ops_mode"),
                    }
                    if svc_status != "healthy":
                        unhealthy.append(
                            {
                                "service": svc_name,
                                "tier": section,
                                "status": svc_status,
                                "port": info.get("port"),
                                "root_cause": diag.get("root_cause") or "tidak sehat",
                            }
                        )
            snapshot["services"] = services
            snapshot["unhealthy_services"] = unhealthy
            if snapshot["summary"]["critical"] > 0:
                snapshot["overall"] = "critical"
            elif snapshot["summary"]["warning"] > 0:
                snapshot["overall"] = "warning"
            else:
                snapshot["overall"] = "healthy"

    if h_path.is_file():
        try:
            heal_raw = json.loads(h_path.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            heal_raw = None
        if isinstance(heal_raw, dict):
            svc_states = heal_raw.get("services") or {}
            if isinstance(svc_states, dict):
                open_cbs = [
                    svc
                    for svc, entry in svc_states.items()
                    if isinstance(entry, dict) and int(entry.get("consecutive_failures", 0)) >= 3
                ]
                snapshot["circuit_breakers_open"] = sorted(open_cbs)

    return snapshot


def find_unhealthy_dependency(
    task: TaskRecord,
    *,
    snapshot: Optional[Dict[str, Any]] = None,
    status_path: Optional[Path] = None,
    check_dispatcher: bool = True,
    dispatcher_service: str = "mcp-orchestrator-server",
) -> Optional[Dict[str, Any]]:
    """Periksa apakah server target/dispatcher task sedang tidak sehat di telemetry terbaru."""
    if task.category == "hitl" or (
        task.requires_human_review
        and (task.resume_trigger or {}).get("approved") is not True
    ):
        return None

    snap = snapshot if snapshot is not None else read_fleet_health_snapshot(status_path=status_path)
    if not snap.get("available") or snap.get("stale"):
        return None

    services = snap.get("services") or {}
    candidates: List[str] = []
    if check_dispatcher and dispatcher_service:
        candidates.append(dispatcher_service)
    mapped_target = resolve_health_service_name(task.target_server)
    if mapped_target and mapped_target not in candidates:
        candidates.append(mapped_target)

    for svc_name in candidates:
        info = services.get(svc_name)
        if isinstance(info, dict) and info.get("status") not in (None, "healthy"):
            return {
                "service": svc_name,
                "status": info.get("status"),
                "root_cause": info.get("root_cause") or f"Layanan {svc_name} berstatus {info.get('status')}",
            }
    return None
