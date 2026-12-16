"""Lapisan persistensi untuk Agentic Task Manager (SQLite & PostgreSQL)."""
from __future__ import annotations

import json
import sqlite3
import uuid
from abc import ABC, abstractmethod
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from apps.task_manager.config import settings
from apps.task_manager.models import (
    ApprovalDecision,
    ApprovalRequestRecord,
    GoalRecord,
    GoalStatus,
    TaskEventRecord,
    TaskRecord,
    TaskStatus,
)

SCHEMA_PATH = Path(__file__).resolve().parent / "schema.sql"

_SQLITE_DDL = """
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS tm_goals (
    id TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    raw_idea TEXT NOT NULL,
    source_channel TEXT NOT NULL DEFAULT 'ide',
    owner_id TEXT NOT NULL,
    namespace TEXT NOT NULL,
    status TEXT NOT NULL,
    priority_band TEXT NOT NULL DEFAULT 'medium',
    risk_level TEXT NOT NULL DEFAULT 'low',
    grounding_summary TEXT NOT NULL DEFAULT '{}',
    metadata TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS tm_tasks (
    id TEXT PRIMARY KEY,
    goal_id TEXT NOT NULL REFERENCES tm_goals(id) ON DELETE CASCADE,
    step_order INTEGER NOT NULL DEFAULT 1,
    title TEXT NOT NULL,
    description TEXT NOT NULL,
    target_server TEXT NOT NULL DEFAULT 'core',
    suggested_tool TEXT,
    category TEXT NOT NULL DEFAULT 'general',
    status TEXT NOT NULL,
    risk_level TEXT NOT NULL DEFAULT 'low',
    requires_human_review INTEGER NOT NULL DEFAULT 0,
    payload TEXT NOT NULL DEFAULT '{}',
    resume_trigger TEXT,
    result TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS tm_task_dependencies (
    task_id TEXT NOT NULL REFERENCES tm_tasks(id) ON DELETE CASCADE,
    depends_on_task_id TEXT NOT NULL REFERENCES tm_tasks(id) ON DELETE CASCADE,
    PRIMARY KEY (task_id, depends_on_task_id)
);

CREATE TABLE IF NOT EXISTS tm_approval_requests (
    id TEXT PRIMARY KEY,
    goal_id TEXT NOT NULL REFERENCES tm_goals(id) ON DELETE CASCADE,
    task_id TEXT REFERENCES tm_tasks(id) ON DELETE CASCADE,
    requested_by TEXT NOT NULL DEFAULT 'task-manager',
    reason TEXT NOT NULL,
    decision TEXT,
    decided_by TEXT,
    notes TEXT,
    created_at TEXT NOT NULL,
    decided_at TEXT
);

CREATE TABLE IF NOT EXISTS tm_task_events (
    id TEXT PRIMARY KEY,
    goal_id TEXT NOT NULL REFERENCES tm_goals(id) ON DELETE CASCADE,
    task_id TEXT REFERENCES tm_tasks(id) ON DELETE CASCADE,
    event_type TEXT NOT NULL,
    actor TEXT NOT NULL,
    detail TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL
);
"""


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _new_id(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex[:12]}"


def _parse_json(val: Any, default: Any) -> Any:
    if val is None:
        return default
    if isinstance(val, (dict, list)):
        return val
    return json.loads(val)


def _parse_dt(val: Any) -> Optional[datetime]:
    if val is None:
        return None
    if isinstance(val, datetime):
        return val
    return datetime.fromisoformat(str(val))


class TaskStore(ABC):
    """Kontrak penyimpanan persisten untuk Goal, Task, Approval, dan Event."""

    @abstractmethod
    def init_schema(self) -> None:
        ...

    @abstractmethod
    def create_goal(
        self,
        title: str,
        raw_idea: str,
        owner_id: str,
        namespace: str,
        source_channel: str = "ide",
        metadata: Optional[Dict[str, Any]] = None,
    ) -> GoalRecord:
        ...

    @abstractmethod
    def get_goal(self, goal_id: str) -> Optional[GoalRecord]:
        ...

    @abstractmethod
    def list_goals(
        self,
        status: Optional[GoalStatus] = None,
        owner_id: Optional[str] = None,
        limit: int = 50,
    ) -> List[GoalRecord]:
        ...

    @abstractmethod
    def update_goal(
        self,
        goal_id: str,
        *,
        status: Optional[GoalStatus] = None,
        priority_band: Optional[str] = None,
        risk_level: Optional[str] = None,
        grounding_summary: Optional[Dict[str, Any]] = None,
    ) -> GoalRecord:
        ...

    @abstractmethod
    def replace_goal_tasks(
        self, goal_id: str, tasks_spec: List[Dict[str, Any]]
    ) -> List[TaskRecord]:
        ...

    @abstractmethod
    def list_tasks(
        self,
        goal_id: Optional[str] = None,
        status: Optional[TaskStatus] = None,
        limit: int = 100,
    ) -> List[TaskRecord]:
        ...

    @abstractmethod
    def update_task_status(
        self, task_id: str, status: TaskStatus
    ) -> TaskRecord:
        ...

    @abstractmethod
    def update_task_state(
        self,
        task_id: str,
        *,
        status: Optional[TaskStatus] = None,
        result: Optional[Dict[str, Any]] = None,
        resume_trigger: Optional[Dict[str, Any]] = None,
        clear_resume_trigger: bool = False,
    ) -> TaskRecord:
        ...

    @abstractmethod
    def recover_interrupted_tasks(self) -> List[TaskRecord]:
        ...

    @abstractmethod
    def create_approval_request(
        self,
        goal_id: str,
        reason: str,
        task_id: Optional[str] = None,
        requested_by: str = "task-manager",
    ) -> ApprovalRequestRecord:
        ...

    @abstractmethod
    def decide_latest_approval(
        self,
        goal_id: str,
        decision: ApprovalDecision,
        decided_by: str,
        notes: Optional[str] = None,
    ) -> Optional[ApprovalRequestRecord]:
        ...

    @abstractmethod
    def record_event(
        self,
        goal_id: str,
        event_type: str,
        actor: str,
        detail: Optional[Dict[str, Any]] = None,
        task_id: Optional[str] = None,
    ) -> TaskEventRecord:
        ...

    @abstractmethod
    def list_events(self, goal_id: str, limit: int = 50) -> List[TaskEventRecord]:
        ...


class SQLiteTaskStore(TaskStore):
    """Implementasi TaskStore berbasis SQLite (untuk lokal/offline/test)."""

    def __init__(self, db_path: str = ":memory:") -> None:
        self.db_path = db_path
        if db_path != ":memory:":
            Path(db_path).parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(db_path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self.init_schema()

    def init_schema(self) -> None:
        self._conn.executescript(_SQLITE_DDL)
        self._conn.commit()

    def _row_to_goal(self, row: sqlite3.Row) -> GoalRecord:
        return GoalRecord(
            id=row["id"],
            title=row["title"],
            raw_idea=row["raw_idea"],
            source_channel=row["source_channel"],
            owner_id=row["owner_id"],
            namespace=row["namespace"],
            status=GoalStatus(row["status"]),
            priority_band=row["priority_band"],
            risk_level=row["risk_level"],
            grounding_summary=_parse_json(row["grounding_summary"], {}),
            metadata=_parse_json(row["metadata"], {}),
            created_at=_parse_dt(row["created_at"]) or _now(),
            updated_at=_parse_dt(row["updated_at"]) or _now(),
        )

    def _row_to_task(self, row: sqlite3.Row, deps: List[str]) -> TaskRecord:
        return TaskRecord(
            id=row["id"],
            goal_id=row["goal_id"],
            step_order=row["step_order"],
            title=row["title"],
            description=row["description"],
            target_server=row["target_server"],
            suggested_tool=row["suggested_tool"],
            category=row["category"],
            status=TaskStatus(row["status"]),
            risk_level=row["risk_level"],
            requires_human_review=bool(row["requires_human_review"]),
            payload=_parse_json(row["payload"], {}),
            depends_on=deps,
            resume_trigger=_parse_json(row["resume_trigger"], None),
            result=_parse_json(row["result"], None),
            created_at=_parse_dt(row["created_at"]) or _now(),
            updated_at=_parse_dt(row["updated_at"]) or _now(),
        )

    def create_goal(
        self,
        title: str,
        raw_idea: str,
        owner_id: str,
        namespace: str,
        source_channel: str = "ide",
        metadata: Optional[Dict[str, Any]] = None,
    ) -> GoalRecord:
        now = _now().isoformat()
        goal = GoalRecord(
            id=_new_id("goal"),
            title=title.strip(),
            raw_idea=raw_idea.strip(),
            source_channel=source_channel,
            owner_id=owner_id,
            namespace=namespace,
            status=GoalStatus.IDEA,
            metadata=metadata or {},
            created_at=_parse_dt(now) or _now(),
            updated_at=_parse_dt(now) or _now(),
        )
        self._conn.execute(
            """
            INSERT INTO tm_goals (
                id, title, raw_idea, source_channel, owner_id, namespace,
                status, priority_band, risk_level, grounding_summary, metadata,
                created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                goal.id,
                goal.title,
                goal.raw_idea,
                goal.source_channel,
                goal.owner_id,
                goal.namespace,
                goal.status.value,
                goal.priority_band,
                goal.risk_level,
                json.dumps(goal.grounding_summary),
                json.dumps(goal.metadata),
                now,
                now,
            ),
        )
        self._conn.commit()
        return goal

    def get_goal(self, goal_id: str) -> Optional[GoalRecord]:
        row = self._conn.execute(
            "SELECT * FROM tm_goals WHERE id = ?", (goal_id,)
        ).fetchone()
        return self._row_to_goal(row) if row else None

    def list_goals(
        self,
        status: Optional[GoalStatus] = None,
        owner_id: Optional[str] = None,
        limit: int = 50,
    ) -> List[GoalRecord]:
        clauses: List[str] = []
        params: List[Any] = []
        if status is not None:
            clauses.append("status = ?")
            params.append(status.value)
        if owner_id is not None:
            clauses.append("owner_id = ?")
            params.append(owner_id)
        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        params.append(limit)
        rows = self._conn.execute(
            f"SELECT * FROM tm_goals {where} ORDER BY updated_at DESC LIMIT ?",
            params,
        ).fetchall()
        return [self._row_to_goal(r) for r in rows]

    def update_goal(
        self,
        goal_id: str,
        *,
        status: Optional[GoalStatus] = None,
        priority_band: Optional[str] = None,
        risk_level: Optional[str] = None,
        grounding_summary: Optional[Dict[str, Any]] = None,
    ) -> GoalRecord:
        existing = self.get_goal(goal_id)
        if existing is None:
            raise KeyError(f"Goal tidak ditemukan: {goal_id}")
        now = _now().isoformat()
        self._conn.execute(
            """
            UPDATE tm_goals
            SET status = ?, priority_band = ?, risk_level = ?,
                grounding_summary = ?, updated_at = ?
            WHERE id = ?
            """,
            (
                (status or existing.status).value,
                priority_band or existing.priority_band,
                risk_level or existing.risk_level,
                json.dumps(
                    grounding_summary
                    if grounding_summary is not None
                    else existing.grounding_summary
                ),
                now,
                goal_id,
            ),
        )
        self._conn.commit()
        updated = self.get_goal(goal_id)
        assert updated is not None
        return updated

    def replace_goal_tasks(
        self, goal_id: str, tasks_spec: List[Dict[str, Any]]
    ) -> List[TaskRecord]:
        self._conn.execute("DELETE FROM tm_tasks WHERE goal_id = ?", (goal_id,))
        now = _now().isoformat()
        created: List[TaskRecord] = []
        # Map step_order -> generated task_id so specs can reference prior step_order
        order_to_id: Dict[int, str] = {}
        for idx, spec in enumerate(tasks_spec, start=1):
            step_order = int(spec.get("step_order", idx))
            task_id = spec.get("id") or _new_id("task")
            order_to_id[step_order] = task_id

        for idx, spec in enumerate(tasks_spec, start=1):
            step_order = int(spec.get("step_order", idx))
            task_id = order_to_id[step_order]
            raw_deps = spec.get("depends_on_steps") or []
            deps = [
                order_to_id[s] for s in raw_deps if s in order_to_id and order_to_id[s] != task_id
            ]
            status = TaskStatus(spec.get("status", TaskStatus.PENDING.value))
            self._conn.execute(
                """
                INSERT INTO tm_tasks (
                    id, goal_id, step_order, title, description, target_server,
                    suggested_tool, category, status, risk_level,
                    requires_human_review, payload, resume_trigger, result,
                    created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    task_id,
                    goal_id,
                    step_order,
                    spec["title"],
                    spec["description"],
                    spec.get("target_server", "core"),
                    spec.get("suggested_tool"),
                    spec.get("category", "general"),
                    status.value,
                    spec.get("risk_level", "low"),
                    1 if spec.get("requires_human_review") else 0,
                    json.dumps(spec.get("payload") or {}),
                    json.dumps(spec["resume_trigger"]) if spec.get("resume_trigger") else None,
                    None,
                    now,
                    now,
                ),
            )
            for dep_id in deps:
                self._conn.execute(
                    "INSERT INTO tm_task_dependencies (task_id, depends_on_task_id) VALUES (?, ?)",
                    (task_id, dep_id),
                )
            created.append(
                TaskRecord(
                    id=task_id,
                    goal_id=goal_id,
                    step_order=step_order,
                    title=spec["title"],
                    description=spec["description"],
                    target_server=spec.get("target_server", "core"),
                    suggested_tool=spec.get("suggested_tool"),
                    category=spec.get("category", "general"),
                    status=status,
                    risk_level=spec.get("risk_level", "low"),
                    requires_human_review=bool(spec.get("requires_human_review")),
                    payload=spec.get("payload") or {},
                    depends_on=deps,
                    resume_trigger=spec.get("resume_trigger"),
                    created_at=_parse_dt(now) or _now(),
                    updated_at=_parse_dt(now) or _now(),
                )
            )
        self._conn.commit()
        return created

    def list_tasks(
        self,
        goal_id: Optional[str] = None,
        status: Optional[TaskStatus] = None,
        limit: int = 100,
    ) -> List[TaskRecord]:
        clauses: List[str] = []
        params: List[Any] = []
        if goal_id is not None:
            clauses.append("goal_id = ?")
            params.append(goal_id)
        if status is not None:
            clauses.append("status = ?")
            params.append(status.value)
        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        params.append(limit)
        rows = self._conn.execute(
            f"SELECT * FROM tm_tasks {where} ORDER BY step_order ASC, created_at ASC LIMIT ?",
            params,
        ).fetchall()
        tasks: List[TaskRecord] = []
        for row in rows:
            dep_rows = self._conn.execute(
                "SELECT depends_on_task_id FROM tm_task_dependencies WHERE task_id = ?",
                (row["id"],),
            ).fetchall()
            tasks.append(
                self._row_to_task(row, [d["depends_on_task_id"] for d in dep_rows])
            )
        return tasks

    def update_task_status(self, task_id: str, status: TaskStatus) -> TaskRecord:
        return self.update_task_state(task_id, status=status)

    def update_task_state(
        self,
        task_id: str,
        *,
        status: Optional[TaskStatus] = None,
        result: Optional[Dict[str, Any]] = None,
        resume_trigger: Optional[Dict[str, Any]] = None,
        clear_resume_trigger: bool = False,
    ) -> TaskRecord:
        row = self._conn.execute(
            "SELECT * FROM tm_tasks WHERE id = ?", (task_id,)
        ).fetchone()
        if row is None:
            raise KeyError(f"Task tidak ditemukan: {task_id}")
        now = _now().isoformat()
        next_status = (status or TaskStatus(row["status"])).value
        next_result = (
            json.dumps(result) if result is not None else row["result"]
        )
        if clear_resume_trigger:
            next_trigger = None
        elif resume_trigger is not None:
            next_trigger = json.dumps(resume_trigger)
        else:
            next_trigger = row["resume_trigger"]

        self._conn.execute(
            """
            UPDATE tm_tasks
            SET status = ?, result = ?, resume_trigger = ?, updated_at = ?
            WHERE id = ?
            """,
            (next_status, next_result, next_trigger, now, task_id),
        )
        self._conn.commit()
        updated = self._conn.execute(
            "SELECT * FROM tm_tasks WHERE id = ?", (task_id,)
        ).fetchone()
        assert updated is not None
        dep_rows = self._conn.execute(
            "SELECT depends_on_task_id FROM tm_task_dependencies WHERE task_id = ?",
            (task_id,),
        ).fetchall()
        return self._row_to_task(updated, [d["depends_on_task_id"] for d in dep_rows])

    def recover_interrupted_tasks(self) -> List[TaskRecord]:
        running = self.list_tasks(status=TaskStatus.RUNNING, limit=500)
        recovered: List[TaskRecord] = []
        for task in running:
            recovered.append(self.update_task_state(task.id, status=TaskStatus.READY))
        return recovered

    def create_approval_request(
        self,
        goal_id: str,
        reason: str,
        task_id: Optional[str] = None,
        requested_by: str = "task-manager",
    ) -> ApprovalRequestRecord:
        now = _now().isoformat()
        req = ApprovalRequestRecord(
            id=_new_id("appr"),
            goal_id=goal_id,
            task_id=task_id,
            requested_by=requested_by,
            reason=reason,
            created_at=_parse_dt(now) or _now(),
        )
        self._conn.execute(
            """
            INSERT INTO tm_approval_requests (
                id, goal_id, task_id, requested_by, reason, created_at
            ) VALUES (?, ?, ?, ?, ?, ?)
            """,
            (req.id, req.goal_id, req.task_id, req.requested_by, req.reason, now),
        )
        self._conn.commit()
        return req

    def decide_latest_approval(
        self,
        goal_id: str,
        decision: ApprovalDecision,
        decided_by: str,
        notes: Optional[str] = None,
    ) -> Optional[ApprovalRequestRecord]:
        row = self._conn.execute(
            """
            SELECT * FROM tm_approval_requests
            WHERE goal_id = ? AND decision IS NULL
            ORDER BY created_at DESC LIMIT 1
            """,
            (goal_id,),
        ).fetchone()
        if row is None:
            return None
        now = _now().isoformat()
        self._conn.execute(
            """
            UPDATE tm_approval_requests
            SET decision = ?, decided_by = ?, notes = ?, decided_at = ?
            WHERE id = ?
            """,
            (decision.value, decided_by, notes, now, row["id"]),
        )
        self._conn.commit()
        return ApprovalRequestRecord(
            id=row["id"],
            goal_id=row["goal_id"],
            task_id=row["task_id"],
            requested_by=row["requested_by"],
            reason=row["reason"],
            decision=decision,
            decided_by=decided_by,
            notes=notes,
            created_at=_parse_dt(row["created_at"]) or _now(),
            decided_at=_parse_dt(now),
        )

    def record_event(
        self,
        goal_id: str,
        event_type: str,
        actor: str,
        detail: Optional[Dict[str, Any]] = None,
        task_id: Optional[str] = None,
    ) -> TaskEventRecord:
        now = _now().isoformat()
        ev = TaskEventRecord(
            id=_new_id("evt"),
            goal_id=goal_id,
            task_id=task_id,
            event_type=event_type,
            actor=actor,
            detail=detail or {},
            created_at=_parse_dt(now) or _now(),
        )
        self._conn.execute(
            """
            INSERT INTO tm_task_events (id, goal_id, task_id, event_type, actor, detail, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (ev.id, ev.goal_id, ev.task_id, ev.event_type, ev.actor, json.dumps(ev.detail), now),
        )
        self._conn.commit()
        return ev

    def list_events(self, goal_id: str, limit: int = 50) -> List[TaskEventRecord]:
        rows = self._conn.execute(
            "SELECT * FROM tm_task_events WHERE goal_id = ? ORDER BY created_at DESC LIMIT ?",
            (goal_id, limit),
        ).fetchall()
        return [
            TaskEventRecord(
                id=r["id"],
                goal_id=r["goal_id"],
                task_id=r["task_id"],
                event_type=r["event_type"],
                actor=r["actor"],
                detail=_parse_json(r["detail"], {}),
                created_at=_parse_dt(r["created_at"]) or _now(),
            )
            for r in rows
        ]


class PostgresTaskStore(TaskStore):
    """Implementasi TaskStore berbasis PostgreSQL (produksi)."""

    def __init__(self, dsn: Optional[str] = None) -> None:
        import psycopg
        from psycopg.rows import dict_row

        self._psycopg = psycopg
        self._dict_row = dict_row
        self._dsn = dsn or settings.pg_dsn()
        self.init_schema()

    def _connect(self):
        return self._psycopg.connect(self._dsn, row_factory=self._dict_row)

    def init_schema(self) -> None:
        ddl = SCHEMA_PATH.read_text(encoding="utf-8")
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute(ddl)
            conn.commit()

    def _row_to_goal(self, row: Dict[str, Any]) -> GoalRecord:
        return GoalRecord(
            id=row["id"],
            title=row["title"],
            raw_idea=row["raw_idea"],
            source_channel=row["source_channel"],
            owner_id=row["owner_id"],
            namespace=row["namespace"],
            status=GoalStatus(row["status"]),
            priority_band=row["priority_band"],
            risk_level=row["risk_level"],
            grounding_summary=_parse_json(row["grounding_summary"], {}),
            metadata=_parse_json(row["metadata"], {}),
            created_at=row["created_at"],
            updated_at=row["updated_at"],
        )

    def _row_to_task(self, row: Dict[str, Any], deps: List[str]) -> TaskRecord:
        return TaskRecord(
            id=row["id"],
            goal_id=row["goal_id"],
            step_order=row["step_order"],
            title=row["title"],
            description=row["description"],
            target_server=row["target_server"],
            suggested_tool=row["suggested_tool"],
            category=row["category"],
            status=TaskStatus(row["status"]),
            risk_level=row["risk_level"],
            requires_human_review=bool(row["requires_human_review"]),
            payload=_parse_json(row["payload"], {}),
            depends_on=deps,
            resume_trigger=_parse_json(row["resume_trigger"], None),
            result=_parse_json(row["result"], None),
            created_at=row["created_at"],
            updated_at=row["updated_at"],
        )

    def create_goal(
        self,
        title: str,
        raw_idea: str,
        owner_id: str,
        namespace: str,
        source_channel: str = "ide",
        metadata: Optional[Dict[str, Any]] = None,
    ) -> GoalRecord:
        now = _now()
        goal = GoalRecord(
            id=_new_id("goal"),
            title=title.strip(),
            raw_idea=raw_idea.strip(),
            source_channel=source_channel,
            owner_id=owner_id,
            namespace=namespace,
            status=GoalStatus.IDEA,
            metadata=metadata or {},
            created_at=now,
            updated_at=now,
        )
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO tm_goals (
                        id, title, raw_idea, source_channel, owner_id, namespace,
                        status, priority_band, risk_level, grounding_summary, metadata,
                        created_at, updated_at
                    ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s::jsonb, %s::jsonb, %s, %s)
                    """,
                    (
                        goal.id,
                        goal.title,
                        goal.raw_idea,
                        goal.source_channel,
                        goal.owner_id,
                        goal.namespace,
                        goal.status.value,
                        goal.priority_band,
                        goal.risk_level,
                        json.dumps(goal.grounding_summary),
                        json.dumps(goal.metadata),
                        now,
                        now,
                    ),
                )
            conn.commit()
        return goal

    def get_goal(self, goal_id: str) -> Optional[GoalRecord]:
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT * FROM tm_goals WHERE id = %s", (goal_id,))
                row = cur.fetchone()
        return self._row_to_goal(row) if row else None

    def list_goals(
        self,
        status: Optional[GoalStatus] = None,
        owner_id: Optional[str] = None,
        limit: int = 50,
    ) -> List[GoalRecord]:
        clauses: List[str] = []
        params: List[Any] = []
        if status is not None:
            clauses.append("status = %s")
            params.append(status.value)
        if owner_id is not None:
            clauses.append("owner_id = %s")
            params.append(owner_id)
        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        params.append(limit)
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    f"SELECT * FROM tm_goals {where} ORDER BY updated_at DESC LIMIT %s",
                    params,
                )
                rows = cur.fetchall()
        return [self._row_to_goal(r) for r in rows]

    def update_goal(
        self,
        goal_id: str,
        *,
        status: Optional[GoalStatus] = None,
        priority_band: Optional[str] = None,
        risk_level: Optional[str] = None,
        grounding_summary: Optional[Dict[str, Any]] = None,
    ) -> GoalRecord:
        existing = self.get_goal(goal_id)
        if existing is None:
            raise KeyError(f"Goal tidak ditemukan: {goal_id}")
        now = _now()
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    UPDATE tm_goals
                    SET status = %s, priority_band = %s, risk_level = %s,
                        grounding_summary = %s::jsonb, updated_at = %s
                    WHERE id = %s
                    """,
                    (
                        (status or existing.status).value,
                        priority_band or existing.priority_band,
                        risk_level or existing.risk_level,
                        json.dumps(
                            grounding_summary
                            if grounding_summary is not None
                            else existing.grounding_summary
                        ),
                        now,
                        goal_id,
                    ),
                )
            conn.commit()
        updated = self.get_goal(goal_id)
        assert updated is not None
        return updated

    def replace_goal_tasks(
        self, goal_id: str, tasks_spec: List[Dict[str, Any]]
    ) -> List[TaskRecord]:
        now = _now()
        created: List[TaskRecord] = []
        order_to_id: Dict[int, str] = {}
        for idx, spec in enumerate(tasks_spec, start=1):
            step_order = int(spec.get("step_order", idx))
            order_to_id[step_order] = spec.get("id") or _new_id("task")

        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute("DELETE FROM tm_tasks WHERE goal_id = %s", (goal_id,))
                for idx, spec in enumerate(tasks_spec, start=1):
                    step_order = int(spec.get("step_order", idx))
                    task_id = order_to_id[step_order]
                    raw_deps = spec.get("depends_on_steps") or []
                    deps = [
                        order_to_id[s]
                        for s in raw_deps
                        if s in order_to_id and order_to_id[s] != task_id
                    ]
                    status = TaskStatus(spec.get("status", TaskStatus.PENDING.value))
                    cur.execute(
                        """
                        INSERT INTO tm_tasks (
                            id, goal_id, step_order, title, description, target_server,
                            suggested_tool, category, status, risk_level,
                            requires_human_review, payload, resume_trigger, result,
                            created_at, updated_at
                        ) VALUES (
                            %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s,
                            %s::jsonb, %s::jsonb, %s::jsonb, %s, %s
                        )
                        """,
                        (
                            task_id,
                            goal_id,
                            step_order,
                            spec["title"],
                            spec["description"],
                            spec.get("target_server", "core"),
                            spec.get("suggested_tool"),
                            spec.get("category", "general"),
                            status.value,
                            spec.get("risk_level", "low"),
                            bool(spec.get("requires_human_review")),
                            json.dumps(spec.get("payload") or {}),
                            json.dumps(spec["resume_trigger"]) if spec.get("resume_trigger") else None,
                            None,
                            now,
                            now,
                        ),
                    )
                    for dep_id in deps:
                        cur.execute(
                            "INSERT INTO tm_task_dependencies (task_id, depends_on_task_id) VALUES (%s, %s)",
                            (task_id, dep_id),
                        )
                    created.append(
                        TaskRecord(
                            id=task_id,
                            goal_id=goal_id,
                            step_order=step_order,
                            title=spec["title"],
                            description=spec["description"],
                            target_server=spec.get("target_server", "core"),
                            suggested_tool=spec.get("suggested_tool"),
                            category=spec.get("category", "general"),
                            status=status,
                            risk_level=spec.get("risk_level", "low"),
                            requires_human_review=bool(spec.get("requires_human_review")),
                            payload=spec.get("payload") or {},
                            depends_on=deps,
                            resume_trigger=spec.get("resume_trigger"),
                            created_at=now,
                            updated_at=now,
                        )
                    )
            conn.commit()
        return created

    def list_tasks(
        self,
        goal_id: Optional[str] = None,
        status: Optional[TaskStatus] = None,
        limit: int = 100,
    ) -> List[TaskRecord]:
        clauses: List[str] = []
        params: List[Any] = []
        if goal_id is not None:
            clauses.append("goal_id = %s")
            params.append(goal_id)
        if status is not None:
            clauses.append("status = %s")
            params.append(status.value)
        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        params.append(limit)
        tasks: List[TaskRecord] = []
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    f"SELECT * FROM tm_tasks {where} ORDER BY step_order ASC, created_at ASC LIMIT %s",
                    params,
                )
                rows = cur.fetchall()
                for row in rows:
                    cur.execute(
                        "SELECT depends_on_task_id FROM tm_task_dependencies WHERE task_id = %s",
                        (row["id"],),
                    )
                    deps = [d["depends_on_task_id"] for d in cur.fetchall()]
                    tasks.append(self._row_to_task(row, deps))
        return tasks

    def update_task_status(self, task_id: str, status: TaskStatus) -> TaskRecord:
        return self.update_task_state(task_id, status=status)

    def update_task_state(
        self,
        task_id: str,
        *,
        status: Optional[TaskStatus] = None,
        result: Optional[Dict[str, Any]] = None,
        resume_trigger: Optional[Dict[str, Any]] = None,
        clear_resume_trigger: bool = False,
    ) -> TaskRecord:
        now = _now()
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT * FROM tm_tasks WHERE id = %s", (task_id,))
                row = cur.fetchone()
                if row is None:
                    raise KeyError(f"Task tidak ditemukan: {task_id}")
                next_status = (status or TaskStatus(row["status"])).value
                next_result = (
                    json.dumps(result)
                    if result is not None
                    else (json.dumps(row["result"]) if row["result"] is not None else None)
                )
                if clear_resume_trigger:
                    next_trigger = None
                elif resume_trigger is not None:
                    next_trigger = json.dumps(resume_trigger)
                else:
                    next_trigger = (
                        json.dumps(row["resume_trigger"])
                        if row["resume_trigger"] is not None
                        else None
                    )
                cur.execute(
                    """
                    UPDATE tm_tasks
                    SET status = %s, result = %s::jsonb, resume_trigger = %s::jsonb, updated_at = %s
                    WHERE id = %s
                    """,
                    (next_status, next_result, next_trigger, now, task_id),
                )
                cur.execute("SELECT * FROM tm_tasks WHERE id = %s", (task_id,))
                updated = cur.fetchone()
                cur.execute(
                    "SELECT depends_on_task_id FROM tm_task_dependencies WHERE task_id = %s",
                    (task_id,),
                )
                deps = [d["depends_on_task_id"] for d in cur.fetchall()]
            conn.commit()
        assert updated is not None
        return self._row_to_task(updated, deps)

    def recover_interrupted_tasks(self) -> List[TaskRecord]:
        running = self.list_tasks(status=TaskStatus.RUNNING, limit=500)
        recovered: List[TaskRecord] = []
        for task in running:
            recovered.append(self.update_task_state(task.id, status=TaskStatus.READY))
        return recovered

    def create_approval_request(
        self,
        goal_id: str,
        reason: str,
        task_id: Optional[str] = None,
        requested_by: str = "task-manager",
    ) -> ApprovalRequestRecord:
        now = _now()
        req = ApprovalRequestRecord(
            id=_new_id("appr"),
            goal_id=goal_id,
            task_id=task_id,
            requested_by=requested_by,
            reason=reason,
            created_at=now,
        )
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO tm_approval_requests (
                        id, goal_id, task_id, requested_by, reason, created_at
                    ) VALUES (%s, %s, %s, %s, %s, %s)
                    """,
                    (req.id, req.goal_id, req.task_id, req.requested_by, req.reason, now),
                )
            conn.commit()
        return req

    def decide_latest_approval(
        self,
        goal_id: str,
        decision: ApprovalDecision,
        decided_by: str,
        notes: Optional[str] = None,
    ) -> Optional[ApprovalRequestRecord]:
        now = _now()
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT * FROM tm_approval_requests
                    WHERE goal_id = %s AND decision IS NULL
                    ORDER BY created_at DESC LIMIT 1
                    """,
                    (goal_id,),
                )
                row = cur.fetchone()
                if row is None:
                    return None
                cur.execute(
                    """
                    UPDATE tm_approval_requests
                    SET decision = %s, decided_by = %s, notes = %s, decided_at = %s
                    WHERE id = %s
                    """,
                    (decision.value, decided_by, notes, now, row["id"]),
                )
            conn.commit()
        return ApprovalRequestRecord(
            id=row["id"],
            goal_id=row["goal_id"],
            task_id=row["task_id"],
            requested_by=row["requested_by"],
            reason=row["reason"],
            decision=decision,
            decided_by=decided_by,
            notes=notes,
            created_at=row["created_at"],
            decided_at=now,
        )

    def record_event(
        self,
        goal_id: str,
        event_type: str,
        actor: str,
        detail: Optional[Dict[str, Any]] = None,
        task_id: Optional[str] = None,
    ) -> TaskEventRecord:
        now = _now()
        ev = TaskEventRecord(
            id=_new_id("evt"),
            goal_id=goal_id,
            task_id=task_id,
            event_type=event_type,
            actor=actor,
            detail=detail or {},
            created_at=now,
        )
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO tm_task_events (
                        id, goal_id, task_id, event_type, actor, detail, created_at
                    ) VALUES (%s, %s, %s, %s, %s, %s::jsonb, %s)
                    """,
                    (ev.id, ev.goal_id, ev.task_id, ev.event_type, ev.actor, json.dumps(ev.detail), now),
                )
            conn.commit()
        return ev

    def list_events(self, goal_id: str, limit: int = 50) -> List[TaskEventRecord]:
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT * FROM tm_task_events WHERE goal_id = %s ORDER BY created_at DESC LIMIT %s",
                    (goal_id, limit),
                )
                rows = cur.fetchall()
        return [
            TaskEventRecord(
                id=r["id"],
                goal_id=r["goal_id"],
                task_id=r["task_id"],
                event_type=r["event_type"],
                actor=r["actor"],
                detail=_parse_json(r["detail"], {}),
                created_at=r["created_at"],
            )
            for r in rows
        ]


def get_store(backend: Optional[str] = None, sqlite_path: Optional[str] = None) -> TaskStore:
    """Factory untuk mendapatkan TaskStore sesuai konfigurasi."""
    chosen = (backend or settings.backend).lower()
    if chosen == "postgres":
        return PostgresTaskStore()
    return SQLiteTaskStore(sqlite_path or settings.sqlite_path)
