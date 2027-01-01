//! SQLite-backed task store for the Orchestrator.

use std::path::PathBuf;
use std::sync::{Arc, Mutex};

use chrono::{DateTime, Utc};
use rusqlite::{Connection, OptionalExtension, params};
use serde_json::{Value, json};
use uuid::Uuid;

use crate::paths::repo_root;

/// Goal status enum.
#[derive(Debug, Clone, Copy, PartialEq, Eq, serde::Serialize, serde::Deserialize)]
pub enum GoalStatus {
    Idea,
    Grounding,
    Planned,
    AwaitingApproval,
    Running,
    Suspended,
    WaitingHuman,
    Completed,
    Parked,
    Cancelled,
}

impl GoalStatus {
    pub fn as_str(&self) -> &'static str {
        match self {
            GoalStatus::Idea => "idea",
            GoalStatus::Grounding => "grounding",
            GoalStatus::Planned => "planned",
            GoalStatus::AwaitingApproval => "awaiting_approval",
            GoalStatus::Running => "running",
            GoalStatus::Suspended => "suspended",
            GoalStatus::WaitingHuman => "waiting_human",
            GoalStatus::Completed => "completed",
            GoalStatus::Parked => "parked",
            GoalStatus::Cancelled => "cancelled",
        }
    }
}

impl std::str::FromStr for GoalStatus {
    type Err = String;
    fn from_str(s: &str) -> Result<Self, String> {
        match s {
            "idea" => Ok(GoalStatus::Idea),
            "grounding" => Ok(GoalStatus::Grounding),
            "planned" => Ok(GoalStatus::Planned),
            "awaiting_approval" => Ok(GoalStatus::AwaitingApproval),
            "running" => Ok(GoalStatus::Running),
            "suspended" => Ok(GoalStatus::Suspended),
            "waiting_human" => Ok(GoalStatus::WaitingHuman),
            "completed" => Ok(GoalStatus::Completed),
            "parked" => Ok(GoalStatus::Parked),
            "cancelled" => Ok(GoalStatus::Cancelled),
            _ => Err(format!("{} is not a valid GoalStatus", s)),
        }
    }
}

/// Task status enum.
#[derive(Debug, Clone, Copy, PartialEq, Eq, serde::Serialize, serde::Deserialize)]
pub enum TaskStatus {
    Pending,
    Blocked,
    Ready,
    Running,
    Suspended,
    WaitingHuman,
    Done,
    Failed,
    Cancelled,
}

impl TaskStatus {
    pub fn as_str(&self) -> &'static str {
        match self {
            TaskStatus::Pending => "pending",
            TaskStatus::Blocked => "blocked",
            TaskStatus::Ready => "ready",
            TaskStatus::Running => "running",
            TaskStatus::Suspended => "suspended",
            TaskStatus::WaitingHuman => "waiting_human",
            TaskStatus::Done => "done",
            TaskStatus::Failed => "failed",
            TaskStatus::Cancelled => "cancelled",
        }
    }
}

impl std::str::FromStr for TaskStatus {
    type Err = String;
    fn from_str(s: &str) -> Result<Self, String> {
        match s {
            "pending" => Ok(TaskStatus::Pending),
            "blocked" => Ok(TaskStatus::Blocked),
            "ready" => Ok(TaskStatus::Ready),
            "running" => Ok(TaskStatus::Running),
            "suspended" => Ok(TaskStatus::Suspended),
            "waiting_human" => Ok(TaskStatus::WaitingHuman),
            "done" => Ok(TaskStatus::Done),
            "failed" => Ok(TaskStatus::Failed),
            "cancelled" => Ok(TaskStatus::Cancelled),
            _ => Err(format!("{} is not a valid TaskStatus", s)),
        }
    }
}

/// Approval decision enum.
#[derive(Debug, Clone, Copy, PartialEq, Eq, serde::Serialize, serde::Deserialize)]
pub enum ApprovalDecision {
    Approve,
    Revise,
    Park,
    Reject,
}

impl ApprovalDecision {
    pub fn as_str(&self) -> &'static str {
        match self {
            ApprovalDecision::Approve => "approve",
            ApprovalDecision::Revise => "revise",
            ApprovalDecision::Park => "park",
            ApprovalDecision::Reject => "reject",
        }
    }
}

impl std::str::FromStr for ApprovalDecision {
    type Err = String;
    fn from_str(s: &str) -> Result<Self, String> {
        match s {
            "approve" => Ok(ApprovalDecision::Approve),
            "revise" => Ok(ApprovalDecision::Revise),
            "park" => Ok(ApprovalDecision::Park),
            "reject" => Ok(ApprovalDecision::Reject),
            _ => Err(format!("{} is not a valid ApprovalDecision", s)),
        }
    }
}

/// Goal record.
#[derive(Debug, Clone, serde::Serialize, serde::Deserialize)]
pub struct GoalRecord {
    pub id: String,
    pub title: String,
    pub raw_idea: String,
    pub source_channel: String,
    pub owner_id: String,
    pub namespace: String,
    pub status: GoalStatus,
    pub priority_band: String,
    pub risk_level: String,
    pub grounding_summary: Value,
    pub metadata: Value,
    pub created_at: DateTime<Utc>,
    pub updated_at: DateTime<Utc>,
}

/// Task record.
#[derive(Debug, Clone, serde::Serialize, serde::Deserialize)]
pub struct TaskRecord {
    pub id: String,
    pub goal_id: String,
    pub step_order: i64,
    pub title: String,
    pub description: String,
    pub target_server: String,
    pub suggested_tool: Option<String>,
    pub category: String,
    pub status: TaskStatus,
    pub risk_level: String,
    pub requires_human_review: bool,
    pub payload: Value,
    pub depends_on: Vec<String>,
    pub resume_trigger: Option<Value>,
    pub result: Option<Value>,
    pub created_at: DateTime<Utc>,
    pub updated_at: DateTime<Utc>,
}

/// Approval request record.
#[derive(Debug, Clone, serde::Serialize, serde::Deserialize)]
pub struct ApprovalRequestRecord {
    pub id: String,
    pub goal_id: String,
    pub task_id: Option<String>,
    pub requested_by: String,
    pub reason: String,
    pub decision: Option<ApprovalDecision>,
    pub decided_by: Option<String>,
    pub notes: Option<String>,
    pub created_at: DateTime<Utc>,
    pub decided_at: Option<DateTime<Utc>>,
}

/// Task event record.
#[derive(Debug, Clone, serde::Serialize, serde::Deserialize)]
pub struct TaskEventRecord {
    pub id: String,
    pub goal_id: String,
    pub task_id: Option<String>,
    pub event_type: String,
    pub actor: String,
    pub detail: Value,
    pub created_at: DateTime<Utc>,
}

/// SQLite-backed task store.
pub struct TaskStore {
    conn: Arc<Mutex<Connection>>,
}

impl TaskStore {
    /// Create a new task store with the default database path.
    pub fn new() -> Result<Self, String> {
        let db_path = Self::db_path();
        let conn = Connection::open(&db_path).map_err(|e| e.to_string())?;
        conn.execute_batch(
            "PRAGMA synchronous=NORMAL;\n\
             PRAGMA busy_timeout=5000;\n\
             PRAGMA cache_size=-32768;\n\
             PRAGMA temp_store=MEMORY;\n\
             PRAGMA mmap_size=268435456;",
        )
        .map_err(|e| e.to_string())?;
        let store = Self {
            conn: Arc::new(Mutex::new(conn)),
        };
        store.init_schema()?;
        Ok(store)
    }

    fn db_path() -> PathBuf {
        std::env::var("ORCH_TASK_DB_PATH")
            .ok()
            .filter(|v| !v.trim().is_empty())
            .map(PathBuf::from)
            .unwrap_or_else(|| repo_root().join("storage/admin_data/orchestrator_tasks.db"))
    }

    fn init_schema(&self) -> Result<(), String> {
        let conn = self.conn.lock().map_err(|e| e.to_string())?;
        conn.execute_batch(
            "CREATE TABLE IF NOT EXISTS goals (\n\
                id TEXT PRIMARY KEY,\n\
                title TEXT NOT NULL,\n\
                raw_idea TEXT NOT NULL,\n\
                source_channel TEXT NOT NULL DEFAULT 'ide',\n\
                owner_id TEXT NOT NULL,\n\
                namespace TEXT NOT NULL,\n\
                status TEXT NOT NULL DEFAULT 'idea',\n\
                priority_band TEXT NOT NULL DEFAULT 'medium',\n\
                risk_level TEXT NOT NULL DEFAULT 'low',\n\
                grounding_summary TEXT NOT NULL DEFAULT '{}',\n\
                metadata TEXT NOT NULL DEFAULT '{}',\n\
                created_at TEXT NOT NULL,\n\
                updated_at TEXT NOT NULL\n\
            );\n\
            CREATE INDEX IF NOT EXISTS idx_goals_owner ON goals(owner_id);\n\
            CREATE INDEX IF NOT EXISTS idx_goals_status ON goals(status);\n\
            CREATE INDEX IF NOT EXISTS idx_goals_namespace ON goals(namespace);\n\
            \n\
            CREATE TABLE IF NOT EXISTS tasks (\n\
                id TEXT PRIMARY KEY,\n\
                goal_id TEXT NOT NULL,\n\
                step_order INTEGER NOT NULL,\n\
                title TEXT NOT NULL,\n\
                description TEXT NOT NULL,\n\
                target_server TEXT NOT NULL DEFAULT 'core',\n\
                suggested_tool TEXT,\n\
                category TEXT NOT NULL DEFAULT 'general',\n\
                status TEXT NOT NULL DEFAULT 'pending',\n\
                risk_level TEXT NOT NULL DEFAULT 'low',\n\
                requires_human_review INTEGER NOT NULL DEFAULT 0,\n\
                payload TEXT NOT NULL DEFAULT '{}',\n\
                depends_on TEXT NOT NULL DEFAULT '[]',\n\
                resume_trigger TEXT,\n\
                result TEXT,\n\
                created_at TEXT NOT NULL,\n\
                updated_at TEXT NOT NULL,\n\
                FOREIGN KEY(goal_id) REFERENCES goals(id) ON DELETE CASCADE\n\
            );\n\
            CREATE INDEX IF NOT EXISTS idx_tasks_goal ON tasks(goal_id);\n\
            CREATE INDEX IF NOT EXISTS idx_tasks_status ON tasks(status);\n\
            \n\
            CREATE TABLE IF NOT EXISTS approval_requests (\n\
                id TEXT PRIMARY KEY,\n\
                goal_id TEXT NOT NULL,\n\
                task_id TEXT,\n\
                requested_by TEXT NOT NULL DEFAULT 'task-manager',\n\
                reason TEXT NOT NULL,\n\
                decision TEXT,\n\
                decided_by TEXT,\n\
                notes TEXT,\n\
                created_at TEXT NOT NULL,\n\
                decided_at TEXT,\n\
                FOREIGN KEY(goal_id) REFERENCES goals(id) ON DELETE CASCADE\n\
            );\n\
            CREATE INDEX IF NOT EXISTS idx_approvals_goal ON approval_requests(goal_id);\n\
            \n\
            CREATE TABLE IF NOT EXISTS task_events (\n\
                id TEXT PRIMARY KEY,\n\
                goal_id TEXT NOT NULL,\n\
                task_id TEXT,\n\
                event_type TEXT NOT NULL,\n\
                actor TEXT NOT NULL,\n\
                detail TEXT NOT NULL DEFAULT '{}',\n\
                created_at TEXT NOT NULL,\n\
                FOREIGN KEY(goal_id) REFERENCES goals(id) ON DELETE CASCADE\n\
            );\n\
            CREATE INDEX IF NOT EXISTS idx_events_goal ON task_events(goal_id);\n",
        )
        .map_err(|e| e.to_string())?;
        Ok(())
    }

    fn now() -> DateTime<Utc> {
        Utc::now()
    }

    fn parse_rfc3339_utc(col_idx: usize, raw: &str) -> rusqlite::Result<DateTime<Utc>> {
        DateTime::parse_from_rfc3339(raw)
            .map(|dt| dt.with_timezone(&Utc))
            .map_err(|err| {
                rusqlite::Error::FromSqlConversionFailure(
                    col_idx,
                    rusqlite::types::Type::Text,
                    Box::new(err),
                )
            })
    }

    fn new_id() -> String {
        Uuid::new_v4().to_string()
    }

    fn row_to_goal(row: &rusqlite::Row) -> rusqlite::Result<GoalRecord> {
        let status_str: String = row.get(6)?;
        let created_at_str: String = row.get(12)?;
        let updated_at_str: String = row.get(13)?;
        Ok(GoalRecord {
            id: row.get(0)?,
            title: row.get(1)?,
            raw_idea: row.get(2)?,
            source_channel: row.get(3)?,
            owner_id: row.get(4)?,
            namespace: row.get(5)?,
            status: status_str.parse::<GoalStatus>().unwrap_or(GoalStatus::Idea),
            priority_band: row.get(7)?,
            risk_level: row.get(8)?,
            grounding_summary: serde_json::from_str(&row.get::<_, String>(9)?).unwrap_or(json!({})),
            metadata: serde_json::from_str(&row.get::<_, String>(10)?).unwrap_or(json!({})),
            created_at: Self::parse_rfc3339_utc(12, &created_at_str)?,
            updated_at: Self::parse_rfc3339_utc(13, &updated_at_str)?,
        })
    }

    fn row_to_task(row: &rusqlite::Row) -> rusqlite::Result<TaskRecord> {
        let status_str: String = row.get(8)?;
        let created_at_str: String = row.get(15)?;
        let updated_at_str: String = row.get(16)?;
        Ok(TaskRecord {
            id: row.get(0)?,
            goal_id: row.get(1)?,
            step_order: row.get(2)?,
            title: row.get(3)?,
            description: row.get(4)?,
            target_server: row.get(5)?,
            suggested_tool: row.get(6)?,
            category: row.get(7)?,
            status: status_str
                .parse::<TaskStatus>()
                .unwrap_or(TaskStatus::Pending),
            risk_level: row.get(9)?,
            requires_human_review: row.get::<_, i64>(10)? != 0,
            payload: serde_json::from_str(&row.get::<_, String>(11)?).unwrap_or(json!({})),
            depends_on: serde_json::from_str(&row.get::<_, String>(12)?).unwrap_or(vec![]),
            resume_trigger: row
                .get::<_, Option<String>>(13)?
                .and_then(|s| serde_json::from_str(&s).ok()),
            result: row
                .get::<_, Option<String>>(14)?
                .and_then(|s| serde_json::from_str(&s).ok()),
            created_at: Self::parse_rfc3339_utc(15, &created_at_str)?,
            updated_at: Self::parse_rfc3339_utc(16, &updated_at_str)?,
        })
    }

    fn row_to_approval(row: &rusqlite::Row) -> rusqlite::Result<ApprovalRequestRecord> {
        let decision_str: Option<String> = row.get(5)?;
        let created_at_str: String = row.get(8)?;
        let decided_at_str: Option<String> = row.get(9)?;
        Ok(ApprovalRequestRecord {
            id: row.get(0)?,
            goal_id: row.get(1)?,
            task_id: row.get(2)?,
            requested_by: row.get(3)?,
            reason: row.get(4)?,
            decision: decision_str.and_then(|s| s.parse::<ApprovalDecision>().ok()),
            decided_by: row.get(6)?,
            notes: row.get(7)?,
            created_at: Self::parse_rfc3339_utc(8, &created_at_str)?,
            decided_at: decided_at_str
                .and_then(|s| DateTime::parse_from_rfc3339(&s).ok())
                .map(|d| d.with_timezone(&Utc)),
        })
    }

    fn row_to_event(row: &rusqlite::Row) -> rusqlite::Result<TaskEventRecord> {
        let created_at_str: String = row.get(6)?;
        Ok(TaskEventRecord {
            id: row.get(0)?,
            goal_id: row.get(1)?,
            task_id: row.get(2)?,
            event_type: row.get(3)?,
            actor: row.get(4)?,
            detail: serde_json::from_str(&row.get::<_, String>(5)?).unwrap_or(json!({})),
            created_at: Self::parse_rfc3339_utc(6, &created_at_str)?,
        })
    }

    /// Create a new goal (Stage 0: capture idea).
    pub fn create_goal(
        &self,
        title: &str,
        raw_idea: &str,
        owner_id: &str,
        namespace: &str,
        source_channel: &str,
        metadata: Option<&Value>,
    ) -> Result<GoalRecord, String> {
        if namespace.trim().to_lowercase() == "default" {
            return Err("Namespace 'default' dilarang oleh kebijakan isolasi LTM".to_string());
        }
        let id = Self::new_id();
        let now = Self::now();
        let conn = self.conn.lock().map_err(|e| e.to_string())?;
        conn.execute(
            "INSERT INTO goals (id, title, raw_idea, source_channel, owner_id, namespace, status, priority_band, risk_level, grounding_summary, metadata, created_at, updated_at)
             VALUES (?1, ?2, ?3, ?4, ?5, ?6, ?7, ?8, ?9, ?10, ?11, ?12, ?13)",
            params![
                &id,
                title,
                raw_idea,
                source_channel,
                owner_id,
                namespace,
                GoalStatus::Idea.as_str(),
                "medium",
                "low",
                "{}",
                metadata.cloned().unwrap_or(json!({})).to_string(),
                now.to_rfc3339(),
                now.to_rfc3339(),
            ],
        )
        .map_err(|e| e.to_string())?;
        self.record_event(
            &id,
            "idea_captured",
            owner_id,
            &json!({"source_channel": source_channel, "namespace": namespace}),
            None,
        )?;
        Ok(GoalRecord {
            id,
            title: title.to_string(),
            raw_idea: raw_idea.to_string(),
            source_channel: source_channel.to_string(),
            owner_id: owner_id.to_string(),
            namespace: namespace.to_string(),
            status: GoalStatus::Idea,
            priority_band: "medium".to_string(),
            risk_level: "low".to_string(),
            grounding_summary: json!({}),
            metadata: metadata.cloned().unwrap_or(json!({})),
            created_at: now,
            updated_at: now,
        })
    }

    /// Get a goal by ID.
    pub fn get_goal(&self, goal_id: &str) -> Result<Option<GoalRecord>, String> {
        let conn = self.conn.lock().map_err(|e| e.to_string())?;
        let mut stmt = conn
            .prepare("SELECT id, title, raw_idea, source_channel, owner_id, namespace, status, priority_band, risk_level, grounding_summary, metadata, created_at, updated_at FROM goals WHERE id = ?1")
            .map_err(|e| e.to_string())?;
        let goal = stmt
            .query_row(params![goal_id], Self::row_to_goal)
            .optional()
            .map_err(|e| e.to_string())?;
        Ok(goal)
    }

    /// List goals with optional filters.
    pub fn list_goals(
        &self,
        status: Option<GoalStatus>,
        owner_id: Option<&str>,
        limit: usize,
    ) -> Result<Vec<GoalRecord>, String> {
        let conn = self.conn.lock().map_err(|e| e.to_string())?;
        let mut query = "SELECT id, title, raw_idea, source_channel, owner_id, namespace, status, priority_band, risk_level, grounding_summary, metadata, created_at, updated_at FROM goals WHERE 1=1".to_string();
        let mut params_vec: Vec<Box<dyn rusqlite::ToSql>> = Vec::new();
        if let Some(s) = status {
            query.push_str(" AND status = ?");
            params_vec.push(Box::new(s.as_str().to_string()));
        }
        if let Some(o) = owner_id {
            query.push_str(" AND owner_id = ?");
            params_vec.push(Box::new(o.to_string()));
        }
        query.push_str(" ORDER BY created_at DESC LIMIT ?");
        params_vec.push(Box::new(limit as i64));

        let mut stmt = conn.prepare(&query).map_err(|e| e.to_string())?;
        let param_refs: Vec<&dyn rusqlite::ToSql> = params_vec.iter().map(|b| b.as_ref()).collect();
        let rows = stmt
            .query_map(param_refs.as_slice(), Self::row_to_goal)
            .map_err(|e| e.to_string())?;
        let mut goals = Vec::new();
        for row in rows {
            goals.push(row.map_err(|e| e.to_string())?);
        }
        Ok(goals)
    }

    /// Update a goal.
    pub fn update_goal(
        &self,
        goal_id: &str,
        status: Option<GoalStatus>,
        priority_band: Option<&str>,
        risk_level: Option<&str>,
        grounding_summary: Option<&Value>,
    ) -> Result<GoalRecord, String> {
        let conn = self.conn.lock().map_err(|e| e.to_string())?;
        let now = Self::now().to_rfc3339();
        let mut updates = Vec::new();
        let mut params_vec: Vec<Box<dyn rusqlite::ToSql>> = Vec::new();
        if let Some(s) = status {
            updates.push("status = ?");
            params_vec.push(Box::new(s.as_str().to_string()));
        }
        if let Some(p) = priority_band {
            updates.push("priority_band = ?");
            params_vec.push(Box::new(p.to_string()));
        }
        if let Some(r) = risk_level {
            updates.push("risk_level = ?");
            params_vec.push(Box::new(r.to_string()));
        }
        if let Some(g) = grounding_summary {
            updates.push("grounding_summary = ?");
            params_vec.push(Box::new(g.to_string()));
        }
        updates.push("updated_at = ?");
        params_vec.push(Box::new(now));

        if updates.is_empty() {
            return self
                .get_goal(goal_id)?
                .ok_or_else(|| "Goal not found".to_string());
        }

        let query = format!("UPDATE goals SET {} WHERE id = ?", updates.join(", "));
        params_vec.push(Box::new(goal_id.to_string()));
        let param_refs: Vec<&dyn rusqlite::ToSql> = params_vec.iter().map(|b| b.as_ref()).collect();
        conn.execute(&query, param_refs.as_slice())
            .map_err(|e| e.to_string())?;
        self.get_goal(goal_id)?
            .ok_or_else(|| "Goal not found".to_string())
    }

    /// Replace all tasks for a goal (used during planning).
    pub fn replace_goal_tasks(
        &self,
        goal_id: &str,
        steps: Vec<Value>,
    ) -> Result<Vec<TaskRecord>, String> {
        let mut conn = self.conn.lock().map_err(|e| e.to_string())?;
        let tx = conn.transaction().map_err(|e| e.to_string())?;

        // Delete existing tasks
        tx.execute("DELETE FROM tasks WHERE goal_id = ?1", params![goal_id])
            .map_err(|e| e.to_string())?;

        let now = Self::now().to_rfc3339();
        let mut tasks = Vec::new();
        for (i, step) in steps.into_iter().enumerate() {
            let id = Self::new_id();
            let step_order = (i + 1) as i64;
            let title = step
                .get("title")
                .and_then(Value::as_str)
                .unwrap_or("")
                .to_string();
            let description = step
                .get("description")
                .and_then(Value::as_str)
                .unwrap_or("")
                .to_string();
            let target_server = step
                .get("target_server")
                .and_then(Value::as_str)
                .unwrap_or("core")
                .to_string();
            let suggested_tool = step
                .get("suggested_tool")
                .and_then(Value::as_str)
                .map(str::to_string);
            let category = step
                .get("category")
                .and_then(Value::as_str)
                .unwrap_or("general")
                .to_string();
            let risk_level = step
                .get("risk_level")
                .and_then(Value::as_str)
                .unwrap_or("low")
                .to_string();
            let requires_human_review = step
                .get("requires_human_review")
                .and_then(Value::as_bool)
                .unwrap_or(false);
            let payload = step.get("payload").cloned().unwrap_or(json!({}));
            let depends_on: Vec<String> = step
                .get("depends_on")
                .and_then(Value::as_array)
                .map(|arr| {
                    arr.iter()
                        .filter_map(|v| v.as_str().map(str::to_string))
                        .collect()
                })
                .unwrap_or_default();

            tx.execute(
                "INSERT INTO tasks (id, goal_id, step_order, title, description, target_server, suggested_tool, category, status, risk_level, requires_human_review, payload, depends_on, created_at, updated_at)
                 VALUES (?1, ?2, ?3, ?4, ?5, ?6, ?7, ?8, ?9, ?10, ?11, ?12, ?13, ?14, ?15)",
                params![
                    &id, goal_id, step_order, &title, &description, &target_server, &suggested_tool, &category,
                    TaskStatus::Pending.as_str(), &risk_level, requires_human_review as i64, &payload.to_string(),
                    &serde_json::to_string(&depends_on).unwrap_or_default(), &now, &now,
                ],
            ).map_err(|e| e.to_string())?;

            tasks.push(TaskRecord {
                id,
                goal_id: goal_id.to_string(),
                step_order,
                title,
                description,
                target_server,
                suggested_tool,
                category,
                status: TaskStatus::Pending,
                risk_level,
                requires_human_review,
                payload,
                depends_on,
                resume_trigger: None,
                result: None,
                created_at: Self::now(),
                updated_at: Self::now(),
            });
        }
        tx.commit().map_err(|e| e.to_string())?;
        Ok(tasks)
    }

    /// List tasks with optional filters.
    pub fn list_tasks(
        &self,
        goal_id: Option<&str>,
        status: Option<TaskStatus>,
        limit: usize,
    ) -> Result<Vec<TaskRecord>, String> {
        let conn = self.conn.lock().map_err(|e| e.to_string())?;
        let mut query = "SELECT id, goal_id, step_order, title, description, target_server, suggested_tool, category, status, risk_level, requires_human_review, payload, depends_on, resume_trigger, result, created_at, updated_at FROM tasks WHERE 1=1".to_string();
        let mut params_vec: Vec<Box<dyn rusqlite::ToSql>> = Vec::new();
        if let Some(g) = goal_id {
            query.push_str(" AND goal_id = ?");
            params_vec.push(Box::new(g.to_string()));
        }
        if let Some(s) = status {
            query.push_str(" AND status = ?");
            params_vec.push(Box::new(s.as_str().to_string()));
        }
        query.push_str(" ORDER BY step_order ASC LIMIT ?");
        params_vec.push(Box::new(limit as i64));

        let mut stmt = conn.prepare(&query).map_err(|e| e.to_string())?;
        let param_refs: Vec<&dyn rusqlite::ToSql> = params_vec.iter().map(|b| b.as_ref()).collect();
        let rows = stmt
            .query_map(param_refs.as_slice(), Self::row_to_task)
            .map_err(|e| e.to_string())?;
        let mut tasks = Vec::new();
        for row in rows {
            tasks.push(row.map_err(|e| e.to_string())?);
        }
        Ok(tasks)
    }

    /// Update task status.
    pub fn update_task_status(&self, task_id: &str, status: TaskStatus) -> Result<(), String> {
        let conn = self.conn.lock().map_err(|e| e.to_string())?;
        let now = Self::now().to_rfc3339();
        conn.execute(
            "UPDATE tasks SET status = ?1, updated_at = ?2 WHERE id = ?3",
            params![status.as_str(), &now, task_id],
        )
        .map_err(|e| e.to_string())?;
        Ok(())
    }

    /// Update task state (status + resume_trigger + result).
    pub fn update_task_state(
        &self,
        task_id: &str,
        status: TaskStatus,
        resume_trigger: Option<&Value>,
        result: Option<&Value>,
    ) -> Result<(), String> {
        let conn = self.conn.lock().map_err(|e| e.to_string())?;
        let now = Self::now().to_rfc3339();
        conn.execute(
            "UPDATE tasks SET status = ?1, resume_trigger = ?2, result = ?3, updated_at = ?4 WHERE id = ?5",
            params![
                status.as_str(),
                resume_trigger.map(|v| v.to_string()),
                result.map(|v| v.to_string()),
                &now,
                task_id,
            ],
        ).map_err(|e| e.to_string())?;
        Ok(())
    }

    /// Create an approval request.
    pub fn create_approval_request(
        &self,
        goal_id: &str,
        reason: &str,
        requested_by: &str,
    ) -> Result<ApprovalRequestRecord, String> {
        let id = Self::new_id();
        let now = Self::now();
        let conn = self.conn.lock().map_err(|e| e.to_string())?;
        conn.execute(
            "INSERT INTO approval_requests (id, goal_id, requested_by, reason, created_at)
             VALUES (?1, ?2, ?3, ?4, ?5)",
            params![&id, goal_id, requested_by, reason, now.to_rfc3339()],
        )
        .map_err(|e| e.to_string())?;
        Ok(ApprovalRequestRecord {
            id,
            goal_id: goal_id.to_string(),
            task_id: None,
            requested_by: requested_by.to_string(),
            reason: reason.to_string(),
            decision: None,
            decided_by: None,
            notes: None,
            created_at: now,
            decided_at: None,
        })
    }

    /// Decide the latest approval request for a goal.
    pub fn decide_latest_approval(
        &self,
        goal_id: &str,
        decision: ApprovalDecision,
        decided_by: &str,
        notes: Option<&str>,
    ) -> Result<ApprovalRequestRecord, String> {
        let conn = self.conn.lock().map_err(|e| e.to_string())?;
        let now = Self::now().to_rfc3339();
        conn.execute(
            "UPDATE approval_requests SET decision = ?1, decided_by = ?2, notes = ?3, decided_at = ?4
             WHERE id = (SELECT id FROM approval_requests WHERE goal_id = ?5 ORDER BY created_at DESC LIMIT 1)",
            params![decision.as_str(), decided_by, notes, &now, goal_id],
        ).map_err(|e| e.to_string())?;

        // Fetch the updated approval
        let mut stmt = conn.prepare(
            "SELECT id, goal_id, task_id, requested_by, reason, decision, decided_by, notes, created_at, decided_at
             FROM approval_requests WHERE goal_id = ?1 ORDER BY created_at DESC LIMIT 1"
        ).map_err(|e| e.to_string())?;
        let approval = stmt
            .query_row(params![goal_id], Self::row_to_approval)
            .map_err(|e| e.to_string())?;
        Ok(approval)
    }

    /// Record an event.
    pub fn record_event(
        &self,
        goal_id: &str,
        event_type: &str,
        actor: &str,
        detail: &Value,
        task_id: Option<&str>,
    ) -> Result<(), String> {
        let id = Self::new_id();
        let now = Self::now();
        let conn = self.conn.lock().map_err(|e| e.to_string())?;
        conn.execute(
            "INSERT INTO task_events (id, goal_id, task_id, event_type, actor, detail, created_at)
             VALUES (?1, ?2, ?3, ?4, ?5, ?6, ?7)",
            params![
                &id,
                goal_id,
                task_id,
                event_type,
                actor,
                &detail.to_string(),
                now.to_rfc3339()
            ],
        )
        .map_err(|e| e.to_string())?;
        Ok(())
    }

    /// List events for a goal.
    pub fn list_events(&self, goal_id: &str) -> Result<Vec<TaskEventRecord>, String> {
        let conn = self.conn.lock().map_err(|e| e.to_string())?;
        let mut stmt = conn.prepare(
            "SELECT id, goal_id, task_id, event_type, actor, detail, created_at FROM task_events WHERE goal_id = ?1 ORDER BY created_at ASC"
        ).map_err(|e| e.to_string())?;
        let rows = stmt
            .query_map(params![goal_id], Self::row_to_event)
            .map_err(|e| e.to_string())?;
        let mut events = Vec::new();
        for row in rows {
            events.push(row.map_err(|e| e.to_string())?);
        }
        Ok(events)
    }
}
