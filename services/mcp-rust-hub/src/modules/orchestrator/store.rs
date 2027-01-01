//! SQLite-backed task store for the Orchestrator.
//! Skema `tm_*` kompatibel langsung dengan `apps/task_manager/store.py` (Web Task Board :8112).

use std::collections::HashMap;
use std::path::PathBuf;
use std::sync::{Arc, Mutex};

use chrono::{DateTime, Utc};
use rusqlite::{Connection, OptionalExtension, params};
use serde_json::{Value, json};
use uuid::Uuid;

use crate::paths::repo_root;

/// Goal status enum.
#[derive(Debug, Clone, Copy, PartialEq, Eq, serde::Serialize, serde::Deserialize)]
#[serde(rename_all = "snake_case")]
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
            _ => Err(format!("{s} is not a valid GoalStatus")),
        }
    }
}

/// Task status enum.
#[derive(Debug, Clone, Copy, PartialEq, Eq, serde::Serialize, serde::Deserialize)]
#[serde(rename_all = "snake_case")]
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
            _ => Err(format!("{s} is not a valid TaskStatus")),
        }
    }
}

/// Approval decision enum.
#[derive(Debug, Clone, Copy, PartialEq, Eq, serde::Serialize, serde::Deserialize)]
#[serde(rename_all = "snake_case")]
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
            _ => Err(format!("{s} is not a valid ApprovalDecision")),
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

/// SQLite-backed task store (berbagi tabel `tm_*` dengan `apps/task_manager`).
pub struct TaskStore {
    conn: Arc<Mutex<Connection>>,
}

impl TaskStore {
    /// Create a new task store with the configured database path.
    pub fn new() -> Result<Self, String> {
        Self::with_path(Self::db_path())
    }

    /// Create a task store at an explicit SQLite path (dipakai juga di test).
    pub fn with_path(db_path: PathBuf) -> Result<Self, String> {
        if let Some(parent) = db_path.parent()
            && !parent.as_os_str().is_empty()
        {
            std::fs::create_dir_all(parent).map_err(|e| e.to_string())?;
        }
        let conn = Connection::open(&db_path).map_err(|e| e.to_string())?;
        Self::configure_conn(&conn)?;
        let store = Self {
            conn: Arc::new(Mutex::new(conn)),
        };
        store.init_schema()?;
        Ok(store)
    }

    fn configure_conn(conn: &Connection) -> Result<(), String> {
        conn.execute_batch(
            "PRAGMA foreign_keys = ON;\n\
             PRAGMA synchronous=NORMAL;\n\
             PRAGMA busy_timeout=5000;\n\
             PRAGMA cache_size=-32768;\n\
             PRAGMA temp_store=MEMORY;",
        )
        .map_err(|e| e.to_string())
    }

    pub fn db_path() -> PathBuf {
        for key in ["ORCH_TASK_DB_PATH", "TASK_MANAGER_SQLITE_PATH"] {
            if let Ok(raw) = std::env::var(key) {
                let trimmed = raw.trim();
                if !trimmed.is_empty() {
                    return PathBuf::from(trimmed);
                }
            }
        }
        repo_root().join("storage/admin_data/task_manager.db")
    }

    fn init_schema(&self) -> Result<(), String> {
        let conn = self.conn.lock().map_err(|e| e.to_string())?;
        conn.execute_batch(
            "CREATE TABLE IF NOT EXISTS tm_goals (\n\
                id TEXT PRIMARY KEY,\n\
                title TEXT NOT NULL,\n\
                raw_idea TEXT NOT NULL,\n\
                source_channel TEXT NOT NULL DEFAULT 'ide',\n\
                owner_id TEXT NOT NULL,\n\
                namespace TEXT NOT NULL,\n\
                status TEXT NOT NULL,\n\
                priority_band TEXT NOT NULL DEFAULT 'medium',\n\
                risk_level TEXT NOT NULL DEFAULT 'low',\n\
                grounding_summary TEXT NOT NULL DEFAULT '{}',\n\
                metadata TEXT NOT NULL DEFAULT '{}',\n\
                created_at TEXT NOT NULL,\n\
                updated_at TEXT NOT NULL\n\
            );\n\
            CREATE INDEX IF NOT EXISTS idx_tm_goals_owner ON tm_goals(owner_id);\n\
            CREATE INDEX IF NOT EXISTS idx_tm_goals_status ON tm_goals(status);\n\
            CREATE INDEX IF NOT EXISTS idx_tm_goals_namespace ON tm_goals(namespace);\n\
            \n\
            CREATE TABLE IF NOT EXISTS tm_tasks (\n\
                id TEXT PRIMARY KEY,\n\
                goal_id TEXT NOT NULL REFERENCES tm_goals(id) ON DELETE CASCADE,\n\
                step_order INTEGER NOT NULL DEFAULT 1,\n\
                title TEXT NOT NULL,\n\
                description TEXT NOT NULL,\n\
                target_server TEXT NOT NULL DEFAULT 'core',\n\
                suggested_tool TEXT,\n\
                category TEXT NOT NULL DEFAULT 'general',\n\
                status TEXT NOT NULL,\n\
                risk_level TEXT NOT NULL DEFAULT 'low',\n\
                requires_human_review INTEGER NOT NULL DEFAULT 0,\n\
                payload TEXT NOT NULL DEFAULT '{}',\n\
                resume_trigger TEXT,\n\
                result TEXT,\n\
                created_at TEXT NOT NULL,\n\
                updated_at TEXT NOT NULL\n\
            );\n\
            CREATE INDEX IF NOT EXISTS idx_tm_tasks_goal ON tm_tasks(goal_id);\n\
            CREATE INDEX IF NOT EXISTS idx_tm_tasks_status ON tm_tasks(status);\n\
            \n\
            CREATE TABLE IF NOT EXISTS tm_task_dependencies (\n\
                task_id TEXT NOT NULL REFERENCES tm_tasks(id) ON DELETE CASCADE,\n\
                depends_on_task_id TEXT NOT NULL REFERENCES tm_tasks(id) ON DELETE CASCADE,\n\
                PRIMARY KEY (task_id, depends_on_task_id)\n\
            );\n\
            \n\
            CREATE TABLE IF NOT EXISTS tm_approval_requests (\n\
                id TEXT PRIMARY KEY,\n\
                goal_id TEXT NOT NULL REFERENCES tm_goals(id) ON DELETE CASCADE,\n\
                task_id TEXT REFERENCES tm_tasks(id) ON DELETE CASCADE,\n\
                requested_by TEXT NOT NULL DEFAULT 'task-manager',\n\
                reason TEXT NOT NULL,\n\
                decision TEXT,\n\
                decided_by TEXT,\n\
                notes TEXT,\n\
                created_at TEXT NOT NULL,\n\
                decided_at TEXT\n\
            );\n\
            CREATE INDEX IF NOT EXISTS idx_tm_approvals_goal ON tm_approval_requests(goal_id);\n\
            \n\
            CREATE TABLE IF NOT EXISTS tm_task_events (\n\
                id TEXT PRIMARY KEY,\n\
                goal_id TEXT NOT NULL REFERENCES tm_goals(id) ON DELETE CASCADE,\n\
                task_id TEXT REFERENCES tm_tasks(id) ON DELETE CASCADE,\n\
                event_type TEXT NOT NULL,\n\
                actor TEXT NOT NULL,\n\
                detail TEXT NOT NULL DEFAULT '{}',\n\
                created_at TEXT NOT NULL\n\
            );\n\
            CREATE INDEX IF NOT EXISTS idx_tm_events_goal ON tm_task_events(goal_id);\n",
        )
        .map_err(|e| e.to_string())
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

    fn new_id(prefix: &str) -> String {
        let hex = Uuid::new_v4().simple().to_string();
        let short: String = hex.chars().take(12).collect();
        format!("{prefix}_{short}")
    }

    fn row_to_goal(row: &rusqlite::Row) -> rusqlite::Result<GoalRecord> {
        let status_str: String = row.get(6)?;
        let created_at_str: String = row.get(11)?;
        let updated_at_str: String = row.get(12)?;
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
            created_at: Self::parse_rfc3339_utc(11, &created_at_str)?,
            updated_at: Self::parse_rfc3339_utc(12, &updated_at_str)?,
        })
    }

    fn fetch_task_deps(conn: &Connection, task_id: &str) -> Result<Vec<String>, String> {
        let mut stmt = conn
            .prepare("SELECT depends_on_task_id FROM tm_task_dependencies WHERE task_id = ?1")
            .map_err(|e| e.to_string())?;
        let rows = stmt
            .query_map(params![task_id], |r| r.get::<_, String>(0))
            .map_err(|e| e.to_string())?;
        let mut deps = Vec::new();
        for row in rows {
            deps.push(row.map_err(|e| e.to_string())?);
        }
        Ok(deps)
    }

    fn row_to_task(row: &rusqlite::Row, depends_on: Vec<String>) -> rusqlite::Result<TaskRecord> {
        let status_str: String = row.get(8)?;
        let created_at_str: String = row.get(14)?;
        let updated_at_str: String = row.get(15)?;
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
            depends_on,
            resume_trigger: row
                .get::<_, Option<String>>(12)?
                .and_then(|s| serde_json::from_str(&s).ok()),
            result: row
                .get::<_, Option<String>>(13)?
                .and_then(|s| serde_json::from_str(&s).ok()),
            created_at: Self::parse_rfc3339_utc(14, &created_at_str)?,
            updated_at: Self::parse_rfc3339_utc(15, &updated_at_str)?,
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

    fn get_goal_conn(conn: &Connection, goal_id: &str) -> Result<Option<GoalRecord>, String> {
        let mut stmt = conn
            .prepare(
                "SELECT id, title, raw_idea, source_channel, owner_id, namespace, status, \
                 priority_band, risk_level, grounding_summary, metadata, created_at, updated_at \
                 FROM tm_goals WHERE id = ?1",
            )
            .map_err(|e| e.to_string())?;
        stmt.query_row(params![goal_id], Self::row_to_goal)
            .optional()
            .map_err(|e| e.to_string())
    }

    fn get_task_conn(conn: &Connection, task_id: &str) -> Result<Option<TaskRecord>, String> {
        let mut stmt = conn
            .prepare(
                "SELECT id, goal_id, step_order, title, description, target_server, \
                 suggested_tool, category, status, risk_level, requires_human_review, \
                 payload, resume_trigger, result, created_at, updated_at \
                 FROM tm_tasks WHERE id = ?1",
            )
            .map_err(|e| e.to_string())?;
        let task_opt = stmt
            .query_row(params![task_id], |row| Self::row_to_task(row, vec![]))
            .optional()
            .map_err(|e| e.to_string())?;
        match task_opt {
            Some(mut t) => {
                t.depends_on = Self::fetch_task_deps(conn, &t.id)?;
                Ok(Some(t))
            }
            None => Ok(None),
        }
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
        if namespace.trim().eq_ignore_ascii_case("default") {
            return Err("Namespace 'default' dilarang oleh kebijakan isolasi LTM".to_string());
        }
        let id = Self::new_id("goal");
        let now = Self::now();
        let meta = metadata.cloned().unwrap_or_else(|| json!({}));
        let clean_title = title.trim().to_string();
        let clean_idea = raw_idea.trim().to_string();
        {
            let conn = self.conn.lock().map_err(|e| e.to_string())?;
            conn.execute(
                "INSERT INTO tm_goals (id, title, raw_idea, source_channel, owner_id, namespace, status, priority_band, risk_level, grounding_summary, metadata, created_at, updated_at)
                 VALUES (?1, ?2, ?3, ?4, ?5, ?6, ?7, ?8, ?9, ?10, ?11, ?12, ?13)",
                params![
                    &id,
                    &clean_title,
                    &clean_idea,
                    source_channel,
                    owner_id,
                    namespace,
                    GoalStatus::Idea.as_str(),
                    "medium",
                    "low",
                    "{}",
                    meta.to_string(),
                    now.to_rfc3339(),
                    now.to_rfc3339(),
                ],
            )
            .map_err(|e| e.to_string())?;
        }
        Ok(GoalRecord {
            id,
            title: clean_title,
            raw_idea: clean_idea,
            source_channel: source_channel.to_string(),
            owner_id: owner_id.to_string(),
            namespace: namespace.to_string(),
            status: GoalStatus::Idea,
            priority_band: "medium".to_string(),
            risk_level: "low".to_string(),
            grounding_summary: json!({}),
            metadata: meta,
            created_at: now,
            updated_at: now,
        })
    }

    /// Get a goal by ID.
    pub fn get_goal(&self, goal_id: &str) -> Result<Option<GoalRecord>, String> {
        let conn = self.conn.lock().map_err(|e| e.to_string())?;
        Self::get_goal_conn(&conn, goal_id)
    }

    /// List goals with optional filters.
    pub fn list_goals(
        &self,
        status: Option<GoalStatus>,
        owner_id: Option<&str>,
        limit: usize,
    ) -> Result<Vec<GoalRecord>, String> {
        let conn = self.conn.lock().map_err(|e| e.to_string())?;
        let mut query = "SELECT id, title, raw_idea, source_channel, owner_id, namespace, status, priority_band, risk_level, grounding_summary, metadata, created_at, updated_at FROM tm_goals WHERE 1=1".to_string();
        let mut params_vec: Vec<Box<dyn rusqlite::ToSql>> = Vec::new();
        if let Some(s) = status {
            query.push_str(" AND status = ?");
            params_vec.push(Box::new(s.as_str().to_string()));
        }
        if let Some(o) = owner_id {
            query.push_str(" AND owner_id = ?");
            params_vec.push(Box::new(o.to_string()));
        }
        query.push_str(" ORDER BY updated_at DESC LIMIT ?");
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

        let query = format!("UPDATE tm_goals SET {} WHERE id = ?", updates.join(", "));
        params_vec.push(Box::new(goal_id.to_string()));
        let param_refs: Vec<&dyn rusqlite::ToSql> = params_vec.iter().map(|b| b.as_ref()).collect();
        let changed = conn
            .execute(&query, param_refs.as_slice())
            .map_err(|e| e.to_string())?;
        if changed == 0 {
            return Err(format!("Goal tidak ditemukan: {goal_id}"));
        }
        Self::get_goal_conn(&conn, goal_id)?
            .ok_or_else(|| format!("Goal tidak ditemukan: {goal_id}"))
    }

    /// Replace all tasks for a goal, resolving `depends_on_steps` (1-based) and `depends_on` UUIDs.
    pub fn replace_goal_tasks(
        &self,
        goal_id: &str,
        steps: Vec<Value>,
    ) -> Result<Vec<TaskRecord>, String> {
        let mut conn = self.conn.lock().map_err(|e| e.to_string())?;
        let tx = conn.transaction().map_err(|e| e.to_string())?;

        tx.execute("DELETE FROM tm_tasks WHERE goal_id = ?1", params![goal_id])
            .map_err(|e| e.to_string())?;

        let now = Self::now();
        let now_str = now.to_rfc3339();

        // Pass 1: assign stable IDs & map step_order -> task_id
        let mut assigned_ids: Vec<(i64, String, Value)> = Vec::with_capacity(steps.len());
        let mut order_to_id: HashMap<i64, String> = HashMap::new();
        for (idx, step) in steps.into_iter().enumerate() {
            let step_order = step
                .get("step_order")
                .and_then(Value::as_i64)
                .unwrap_or((idx + 1) as i64);
            let id = step
                .get("id")
                .and_then(Value::as_str)
                .filter(|s| !s.is_empty() && !s.starts_with("step-"))
                .map(str::to_string)
                .unwrap_or_else(|| Self::new_id("task"));
            order_to_id.insert(step_order, id.clone());
            assigned_ids.push((step_order, id, step));
        }

        // Pass 2: insert tasks & dependency edges
        let mut tasks = Vec::with_capacity(assigned_ids.len());
        for (step_order, id, step) in assigned_ids {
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
            let status = step
                .get("status")
                .and_then(Value::as_str)
                .and_then(|s| s.parse::<TaskStatus>().ok())
                .unwrap_or(TaskStatus::Pending);
            let risk_level = step
                .get("risk_level")
                .and_then(Value::as_str)
                .unwrap_or("low")
                .to_string();
            let requires_human_review = step
                .get("requires_human_review")
                .and_then(Value::as_bool)
                .unwrap_or(false);
            let payload = step.get("payload").cloned().unwrap_or_else(|| json!({}));
            let resume_trigger = step.get("resume_trigger").filter(|v| !v.is_null()).cloned();

            let mut depends_on: Vec<String> = Vec::new();
            if let Some(arr) = step.get("depends_on_steps").and_then(Value::as_array) {
                for item in arr {
                    if let Some(dep_order) = item.as_i64()
                        && let Some(dep_id) = order_to_id.get(&dep_order)
                        && dep_id != &id
                        && !depends_on.contains(dep_id)
                    {
                        depends_on.push(dep_id.clone());
                    }
                }
            }
            if let Some(arr) = step.get("depends_on").and_then(Value::as_array) {
                for item in arr {
                    if let Some(dep_id) = item.as_str()
                        && dep_id != id
                        && !depends_on.iter().any(|d| d == dep_id)
                    {
                        depends_on.push(dep_id.to_string());
                    }
                }
            }

            tx.execute(
                "INSERT INTO tm_tasks (id, goal_id, step_order, title, description, target_server, suggested_tool, category, status, risk_level, requires_human_review, payload, resume_trigger, result, created_at, updated_at)
                 VALUES (?1, ?2, ?3, ?4, ?5, ?6, ?7, ?8, ?9, ?10, ?11, ?12, ?13, ?14, ?15, ?16)",
                params![
                    &id,
                    goal_id,
                    step_order,
                    &title,
                    &description,
                    &target_server,
                    &suggested_tool,
                    &category,
                    status.as_str(),
                    &risk_level,
                    requires_human_review as i64,
                    payload.to_string(),
                    resume_trigger.as_ref().map(|v| v.to_string()),
                    Option::<String>::None,
                    &now_str,
                    &now_str,
                ],
            )
            .map_err(|e| e.to_string())?;

            for dep_id in &depends_on {
                tx.execute(
                    "INSERT OR IGNORE INTO tm_task_dependencies (task_id, depends_on_task_id) VALUES (?1, ?2)",
                    params![&id, dep_id],
                )
                .map_err(|e| e.to_string())?;
            }

            tasks.push(TaskRecord {
                id,
                goal_id: goal_id.to_string(),
                step_order,
                title,
                description,
                target_server,
                suggested_tool,
                category,
                status,
                risk_level,
                requires_human_review,
                payload,
                depends_on,
                resume_trigger,
                result: None,
                created_at: now,
                updated_at: now,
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
        let mut query = "SELECT id, goal_id, step_order, title, description, target_server, suggested_tool, category, status, risk_level, requires_human_review, payload, resume_trigger, result, created_at, updated_at FROM tm_tasks WHERE 1=1".to_string();
        let mut params_vec: Vec<Box<dyn rusqlite::ToSql>> = Vec::new();
        if let Some(g) = goal_id {
            query.push_str(" AND goal_id = ?");
            params_vec.push(Box::new(g.to_string()));
        }
        if let Some(s) = status {
            query.push_str(" AND status = ?");
            params_vec.push(Box::new(s.as_str().to_string()));
        }
        query.push_str(" ORDER BY step_order ASC, created_at ASC LIMIT ?");
        params_vec.push(Box::new(limit as i64));

        let mut stmt = conn.prepare(&query).map_err(|e| e.to_string())?;
        let param_refs: Vec<&dyn rusqlite::ToSql> = params_vec.iter().map(|b| b.as_ref()).collect();
        let rows = stmt
            .query_map(param_refs.as_slice(), |row| Self::row_to_task(row, vec![]))
            .map_err(|e| e.to_string())?;
        let mut tasks = Vec::new();
        for row in rows {
            let mut task = row.map_err(|e| e.to_string())?;
            task.depends_on = Self::fetch_task_deps(&conn, &task.id)?;
            tasks.push(task);
        }
        Ok(tasks)
    }

    /// Update task status only.
    pub fn update_task_status(
        &self,
        task_id: &str,
        status: TaskStatus,
    ) -> Result<TaskRecord, String> {
        self.update_task_state_full(task_id, Some(status), None, None, false)
    }

    /// Update task state (status, result, resume_trigger, clear_resume_trigger).
    pub fn update_task_state_full(
        &self,
        task_id: &str,
        status: Option<TaskStatus>,
        result: Option<&Value>,
        resume_trigger: Option<&Value>,
        clear_resume_trigger: bool,
    ) -> Result<TaskRecord, String> {
        let conn = self.conn.lock().map_err(|e| e.to_string())?;
        let existing = Self::get_task_conn(&conn, task_id)?
            .ok_or_else(|| format!("Task tidak ditemukan: {task_id}"))?;

        let now = Self::now().to_rfc3339();
        let next_status = status.unwrap_or(existing.status);
        let next_result = match result {
            Some(v) => Some(v.to_string()),
            None => existing.result.as_ref().map(|v| v.to_string()),
        };
        let next_trigger = if clear_resume_trigger {
            None
        } else if let Some(v) = resume_trigger {
            Some(v.to_string())
        } else {
            existing.resume_trigger.as_ref().map(|v| v.to_string())
        };

        conn.execute(
            "UPDATE tm_tasks SET status = ?1, result = ?2, resume_trigger = ?3, updated_at = ?4 WHERE id = ?5",
            params![next_status.as_str(), next_result, next_trigger, &now, task_id],
        )
        .map_err(|e| e.to_string())?;

        Self::get_task_conn(&conn, task_id)?
            .ok_or_else(|| format!("Task tidak ditemukan: {task_id}"))
    }

    /// Recover tasks left in `running` state after crash/restart.
    pub fn recover_interrupted_tasks(&self) -> Result<Vec<TaskRecord>, String> {
        let running = self.list_tasks(None, Some(TaskStatus::Running), 500)?;
        let mut recovered = Vec::with_capacity(running.len());
        for task in running {
            recovered.push(self.update_task_status(&task.id, TaskStatus::Ready)?);
        }
        Ok(recovered)
    }

    /// Synchronize GoalStatus based on its tasks' statuses.
    pub fn sync_goal_status(&self, goal_id: &str) -> Result<GoalRecord, String> {
        let goal = self
            .get_goal(goal_id)?
            .ok_or_else(|| format!("Goal tidak ditemukan: {goal_id}"))?;
        if matches!(
            goal.status,
            GoalStatus::Idea | GoalStatus::Parked | GoalStatus::Cancelled
        ) {
            return Ok(goal);
        }
        let tasks = self.list_tasks(Some(goal_id), None, 200)?;
        if tasks.is_empty() {
            return Ok(goal);
        }

        let all_done = tasks.iter().all(|t| t.status == TaskStatus::Done);
        let any_running_or_ready = tasks
            .iter()
            .any(|t| matches!(t.status, TaskStatus::Running | TaskStatus::Ready));
        let any_waiting_human = tasks.iter().any(|t| t.status == TaskStatus::WaitingHuman);
        let any_suspended = tasks.iter().any(|t| t.status == TaskStatus::Suspended);
        let any_blocked_or_pending = tasks
            .iter()
            .any(|t| matches!(t.status, TaskStatus::Blocked | TaskStatus::Pending));

        let next_status = if all_done {
            GoalStatus::Completed
        } else if any_running_or_ready {
            GoalStatus::Running
        } else if any_waiting_human {
            GoalStatus::WaitingHuman
        } else if any_suspended {
            GoalStatus::Suspended
        } else if any_blocked_or_pending {
            GoalStatus::Running
        } else {
            goal.status
        };

        if next_status != goal.status {
            self.update_goal(goal_id, Some(next_status), None, None, None)
        } else {
            Ok(goal)
        }
    }

    /// Create an approval request.
    pub fn create_approval_request(
        &self,
        goal_id: &str,
        reason: &str,
        requested_by: &str,
    ) -> Result<ApprovalRequestRecord, String> {
        let id = Self::new_id("appr");
        let now = Self::now();
        let conn = self.conn.lock().map_err(|e| e.to_string())?;
        conn.execute(
            "INSERT INTO tm_approval_requests (id, goal_id, requested_by, reason, created_at)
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

    /// Decide the latest pending approval request for a goal.
    pub fn decide_latest_approval(
        &self,
        goal_id: &str,
        decision: ApprovalDecision,
        decided_by: &str,
        notes: Option<&str>,
    ) -> Result<Option<ApprovalRequestRecord>, String> {
        let conn = self.conn.lock().map_err(|e| e.to_string())?;
        let mut find_stmt = conn
            .prepare(
                "SELECT id, goal_id, task_id, requested_by, reason, decision, decided_by, notes, created_at, decided_at \
                 FROM tm_approval_requests WHERE goal_id = ?1 AND decision IS NULL \
                 ORDER BY created_at DESC LIMIT 1",
            )
            .map_err(|e| e.to_string())?;
        let pending = find_stmt
            .query_row(params![goal_id], Self::row_to_approval)
            .optional()
            .map_err(|e| e.to_string())?;
        let Some(mut record) = pending else {
            return Ok(None);
        };

        let now = Self::now();
        let now_str = now.to_rfc3339();
        conn.execute(
            "UPDATE tm_approval_requests SET decision = ?1, decided_by = ?2, notes = ?3, decided_at = ?4 WHERE id = ?5",
            params![decision.as_str(), decided_by, notes, &now_str, &record.id],
        )
        .map_err(|e| e.to_string())?;

        record.decision = Some(decision);
        record.decided_by = Some(decided_by.to_string());
        record.notes = notes.map(str::to_string);
        record.decided_at = Some(now);
        Ok(Some(record))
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
        let id = Self::new_id("evt");
        let now = Self::now();
        let conn = self.conn.lock().map_err(|e| e.to_string())?;
        conn.execute(
            "INSERT INTO tm_task_events (id, goal_id, task_id, event_type, actor, detail, created_at)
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
        let mut stmt = conn
            .prepare(
                "SELECT id, goal_id, task_id, event_type, actor, detail, created_at \
                 FROM tm_task_events WHERE goal_id = ?1 ORDER BY created_at DESC",
            )
            .map_err(|e| e.to_string())?;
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

#[cfg(test)]
mod tests {
    use super::*;

    fn temp_store(name: &str) -> TaskStore {
        let path = std::env::temp_dir().join(format!(
            "orch-store-test-{}-{}.db",
            name,
            Uuid::new_v4().simple()
        ));
        TaskStore::with_path(path).expect("temp task store")
    }

    #[test]
    fn create_update_and_resolve_step_dependencies() {
        let store = temp_store("deps");
        let goal = store
            .create_goal(
                "Audit Regulasi",
                "Riset peraturan daerah terbaru",
                "user-1",
                "shared_tech",
                "ide",
                None,
            )
            .expect("create_goal must not deadlock");
        assert!(goal.id.starts_with("goal_"));

        let updated = store
            .update_goal(&goal.id, Some(GoalStatus::Grounding), None, None, None)
            .expect("update_goal must not deadlock");
        assert_eq!(updated.status, GoalStatus::Grounding);

        let tasks = store
            .replace_goal_tasks(
                &goal.id,
                vec![
                    json!({
                        "step_order": 1,
                        "title": "Step 1",
                        "description": "Cari info",
                        "depends_on_steps": [],
                    }),
                    json!({
                        "step_order": 2,
                        "title": "Step 2",
                        "description": "Review HITL",
                        "category": "hitl",
                        "requires_human_review": true,
                        "depends_on_steps": [1],
                        "resume_trigger": {"type": "human_approval"},
                    }),
                ],
            )
            .expect("replace_goal_tasks");
        assert_eq!(tasks.len(), 2);
        assert_eq!(tasks[1].depends_on, vec![tasks[0].id.clone()]);
        assert_eq!(
            tasks[1]
                .resume_trigger
                .as_ref()
                .and_then(|v| v.get("type"))
                .and_then(Value::as_str),
            Some("human_approval")
        );
    }
}
