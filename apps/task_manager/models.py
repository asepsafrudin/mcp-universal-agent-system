"""Model domain untuk Agentic Task Manager (Proposal #29)."""
from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field, field_validator


class GoalStatus(str, Enum):
    """Siklus hidup Goal dari gagasan hingga selesai."""

    IDEA = "idea"
    GROUNDING = "grounding"
    PLANNED = "planned"
    AWAITING_APPROVAL = "awaiting_approval"
    RUNNING = "running"
    SUSPENDED = "suspended"
    WAITING_HUMAN = "waiting_human"
    COMPLETED = "completed"
    PARKED = "parked"
    CANCELLED = "cancelled"


class TaskStatus(str, Enum):
    """Siklus hidup Sub-tugas di bawah sebuah Goal."""

    PENDING = "pending"
    BLOCKED = "blocked"
    READY = "ready"
    RUNNING = "running"
    SUSPENDED = "suspended"
    WAITING_HUMAN = "waiting_human"
    DONE = "done"
    FAILED = "failed"
    CANCELLED = "cancelled"


class ApprovalDecision(str, Enum):
    """Keputusan manusia pada HITL Go/No-Go Gate."""

    APPROVE = "approve"
    REVISE = "revise"
    PARK = "park"
    REJECT = "reject"


class GoalRecord(BaseModel):
    """Representasi persisten sebuah Goal / Gagasan."""

    id: str
    title: str
    raw_idea: str
    source_channel: str = "ide"
    owner_id: str
    namespace: str
    status: GoalStatus = GoalStatus.IDEA
    priority_band: str = "medium"
    risk_level: str = "low"
    grounding_summary: Dict[str, Any] = Field(default_factory=dict)
    metadata: Dict[str, Any] = Field(default_factory=dict)
    created_at: datetime
    updated_at: datetime

    @field_validator("namespace")
    @classmethod
    def _reject_default_namespace(cls, value: str) -> str:
        if not value or value.strip().lower() == "default":
            raise ValueError("Namespace 'default' dilarang oleh kebijakan isolasi LTM")
        return value.strip()


class TaskRecord(BaseModel):
    """Representasi persisten sub-tugas hasil dekomposisi Goal."""

    id: str
    goal_id: str
    step_order: int
    title: str
    description: str
    target_server: str = "core"
    suggested_tool: Optional[str] = None
    category: str = "general"
    status: TaskStatus = TaskStatus.PENDING
    risk_level: str = "low"
    requires_human_review: bool = False
    payload: Dict[str, Any] = Field(default_factory=dict)
    depends_on: List[str] = Field(default_factory=list)
    resume_trigger: Optional[Dict[str, Any]] = None
    result: Optional[Dict[str, Any]] = None
    created_at: datetime
    updated_at: datetime


class ApprovalRequestRecord(BaseModel):
    """Permintaan persetujuan HITL untuk Goal atau Task berisiko."""

    id: str
    goal_id: str
    task_id: Optional[str] = None
    requested_by: str = "task-manager"
    reason: str
    decision: Optional[ApprovalDecision] = None
    decided_by: Optional[str] = None
    notes: Optional[str] = None
    created_at: datetime
    decided_at: Optional[datetime] = None


class TaskEventRecord(BaseModel):
    """Audit trail perubahan state Goal & Task."""

    id: str
    goal_id: str
    task_id: Optional[str] = None
    event_type: str
    actor: str
    detail: Dict[str, Any] = Field(default_factory=dict)
    created_at: datetime
