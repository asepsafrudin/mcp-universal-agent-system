//! Task Manager Service — manages Goal lifecycle, grounding, decomposition,
//! HITL approval gate, Closed-Loop Controller (`goal_dispatch`, `task_resume`),
//! artifact chaining, retry/backoff, budget guard, and anti-bloat notification.

use std::collections::{HashMap, HashSet};
use std::time::Duration;

use chrono::{DateTime, Duration as ChronoDuration, Utc};
use reqwest::blocking::Client;
use serde_json::{Map, Value, json};

use crate::modules::orchestrator::store::{
    ApprovalDecision, GoalRecord, GoalStatus, TaskRecord, TaskStatus, TaskStore,
};
use crate::modules::orchestrator::{client, config, executor};

const REGULATION_HINTS: &[&str] = &[
    "regulasi",
    "peraturan",
    "uu ",
    "undang-undang",
    "pp ",
    "permendagri",
    "naskah dinas",
    "nota dinas",
    "surat dinas",
    "telaahan",
    "dim ",
    "hukum",
];

const CODING_HINTS: &[&str] = &[
    "kode",
    "coding",
    "refactor",
    "bug",
    "fitur",
    "endpoint",
    "unit test",
    "pytest",
    "cargo",
    "patch",
    "git ",
    "rust",
    "python",
    "typescript",
];

const WEB_HINTS: &[&str] = &[
    "http://",
    "https://",
    "website",
    "situs",
    "scrape",
    "crawl",
    "pantau web",
];

const EXTERNAL_UNTRUSTED_SERVERS: &[&str] = &["legal", "bridge", "document"];

const TRANSIENT_ERROR_MARKERS: &[&str] = &[
    "timeout",
    "timed out",
    "network_error",
    "connection",
    "unreachable",
    "http 5",
    "service unavailable",
    "temporarily",
];

fn truncate_chars(text: &str, max_chars: usize) -> String {
    text.chars().take(max_chars).collect()
}

fn priority_rank(band: &str) -> u8 {
    match band {
        "critical" => 0,
        "high" => 1,
        "medium" => 2,
        "low" => 3,
        _ => 99,
    }
}

fn is_transient_error(err: &str) -> bool {
    let lowered = err.to_lowercase();
    TRANSIENT_ERROR_MARKERS
        .iter()
        .any(|marker| lowered.contains(marker))
}

fn truncate_json_for_chain(value: &Value, max_chars: usize) -> Value {
    let serialized = value.to_string();
    if serialized.chars().count() <= max_chars {
        value.clone()
    } else {
        json!({
            "truncated": true,
            "preview": truncate_chars(&serialized, max_chars),
        })
    }
}

fn extract_keywords(text: &str) -> HashSet<String> {
    text.to_lowercase()
        .split(|c: char| !c.is_ascii_alphanumeric())
        .filter(|tok| {
            tok.len() >= 4
                && !matches!(
                    *tok,
                    "yang" | "untuk" | "dengan" | "dari" | "pada" | "dalam" | "atau" | "akan"
                )
        })
        .map(str::to_string)
        .collect()
}

fn extract_first_url(text: &str) -> Option<String> {
    for token in text.split_whitespace() {
        let cleaned = token
            .trim_matches(|c: char| matches!(c, '"' | '\'' | '(' | ')' | '<' | '>' | ',' | ';'));
        if cleaned.starts_with("http://") || cleaned.starts_with("https://") {
            return Some(cleaned.to_string());
        }
    }
    None
}

/// Task Manager Service.
pub struct TaskManagerService {
    store: TaskStore,
}

impl TaskManagerService {
    /// Create a new service with the default store.
    pub fn new() -> Result<Self, String> {
        Ok(Self {
            store: TaskStore::new()?,
        })
    }

    /// Create a service backed by a custom store (for tests).
    pub fn with_store(store: TaskStore) -> Self {
        Self { store }
    }

    /// Capture a raw idea (Stage 0) without executing anything.
    pub fn capture_idea(
        &self,
        title: &str,
        raw_idea: &str,
        owner_id: &str,
        namespace: Option<&str>,
        source_channel: Option<&str>,
        metadata: Option<&Value>,
    ) -> Result<GoalRecord, String> {
        if title.trim().is_empty() {
            return Err("title tidak boleh kosong".to_string());
        }
        if raw_idea.trim().is_empty() {
            return Err("raw_idea tidak boleh kosong".to_string());
        }
        let resolved_ns = match namespace {
            Some(ns) if !ns.trim().is_empty() => ns.trim().to_string(),
            _ => config::default_namespace(),
        };
        let channel = source_channel
            .map(str::trim)
            .filter(|s| !s.is_empty())
            .unwrap_or("ide");
        let goal =
            self.store
                .create_goal(title, raw_idea, owner_id, &resolved_ns, channel, metadata)?;
        self.store.record_event(
            &goal.id,
            "idea_captured",
            owner_id,
            &json!({"source_channel": channel, "namespace": resolved_ns}),
            None,
        )?;
        Ok(goal)
    }

    /// Ground context, detect overlapping active goals, decompose into sub-tasks,
    /// and create HITL approval request.
    pub fn ground_and_plan(&self, goal_id: &str, actor: &str) -> Result<Value, String> {
        let goal = self
            .store
            .get_goal(goal_id)?
            .ok_or_else(|| format!("Goal tidak ditemukan: {goal_id}"))?;

        self.store
            .update_goal(goal_id, Some(GoalStatus::Grounding), None, None, None)?;

        let existing = self.store.list_goals(None, None, 50).unwrap_or_default();
        let related =
            self.find_related_active_goals(&goal.raw_idea, &goal.title, &existing, goal_id);
        let grounding = self.gather_grounding_context(&goal.raw_idea, &goal.namespace, &related);
        let plan = self.decompose_goal(&goal.title, &goal.raw_idea, &grounding);

        let steps = plan
            .get("steps")
            .and_then(Value::as_array)
            .cloned()
            .unwrap_or_default();
        let tasks = self.store.replace_goal_tasks(goal_id, steps)?;

        let risk_level = plan
            .get("risk_level")
            .and_then(Value::as_str)
            .unwrap_or("medium");
        let priority_band = plan
            .get("priority_band")
            .and_then(Value::as_str)
            .unwrap_or("medium");

        let reason = format!(
            "Persetujuan rencana kerja ({} langkah, risk={}, priority={})",
            tasks.len(),
            risk_level,
            priority_band
        );
        let approval = self
            .store
            .create_approval_request(goal_id, &reason, actor)?;

        let updated_goal = self.store.update_goal(
            goal_id,
            Some(GoalStatus::AwaitingApproval),
            Some(priority_band),
            Some(risk_level),
            Some(&grounding),
        )?;

        self.store.record_event(
            goal_id,
            "goal_planned_awaiting_approval",
            actor,
            &json!({
                "task_count": tasks.len(),
                "approval_id": approval.id,
                "fully_grounded": grounding.get("fully_grounded"),
                "degraded_sources": grounding.get("degraded_sources"),
                "related_active_goals": related,
            }),
            None,
        )?;

        self.notify_critical_event("approval_needed", goal_id, &updated_goal.title, &reason);

        Ok(json!({
            "goal": serde_json::to_value(&updated_goal).map_err(|e| e.to_string())?,
            "tasks": serde_json::to_value(&tasks).map_err(|e| e.to_string())?,
            "approval": serde_json::to_value(&approval).map_err(|e| e.to_string())?,
        }))
    }

    /// Process HITL Go/No-Go Gate decision.
    pub fn decide_goal(
        &self,
        goal_id: &str,
        decision: &str,
        decided_by: &str,
        notes: Option<&str>,
    ) -> Result<Value, String> {
        let _goal = self
            .store
            .get_goal(goal_id)?
            .ok_or_else(|| format!("Goal tidak ditemukan: {goal_id}"))?;

        let decision_enum = decision
            .trim()
            .to_lowercase()
            .parse::<ApprovalDecision>()
            .map_err(|_| {
                format!("Keputusan tidak valid: {decision}. Gunakan approve/revise/park/reject")
            })?;

        let approval =
            self.store
                .decide_latest_approval(goal_id, decision_enum, decided_by, notes)?;
        let tasks = self.store.list_tasks(Some(goal_id), None, 200)?;

        let next_goal_status = match decision_enum {
            ApprovalDecision::Approve => GoalStatus::Running,
            ApprovalDecision::Revise => GoalStatus::Planned,
            ApprovalDecision::Park => GoalStatus::Parked,
            ApprovalDecision::Reject => GoalStatus::Cancelled,
        };

        if decision_enum == ApprovalDecision::Approve {
            for task in &tasks {
                let next_task_status = if task.depends_on.is_empty() {
                    TaskStatus::Ready
                } else {
                    TaskStatus::Blocked
                };
                self.store.update_task_status(&task.id, next_task_status)?;
            }
        } else if decision_enum == ApprovalDecision::Reject {
            for task in &tasks {
                self.store
                    .update_task_status(&task.id, TaskStatus::Cancelled)?;
            }
        }

        let updated_goal =
            self.store
                .update_goal(goal_id, Some(next_goal_status), None, None, None)?;
        let updated_tasks = self.store.list_tasks(Some(goal_id), None, 200)?;

        self.store.record_event(
            goal_id,
            &format!("approval_{}", decision_enum.as_str()),
            decided_by,
            &json!({"notes": notes.unwrap_or("")}),
            None,
        )?;

        Ok(json!({
            "goal": serde_json::to_value(&updated_goal).map_err(|e| e.to_string())?,
            "tasks": serde_json::to_value(&updated_tasks).map_err(|e| e.to_string())?,
            "approval": match approval {
                Some(a) => serde_json::to_value(&a).map_err(|e| e.to_string())?,
                None => Value::Null,
            },
        }))
    }

    /// List goals or sub-tasks.
    pub fn list_items(
        &self,
        goal_id: Option<&str>,
        status: Option<&str>,
        owner_id: Option<&str>,
        kind: Option<&str>,
        limit: usize,
    ) -> Result<Value, String> {
        let kind = kind.unwrap_or(if goal_id.is_some() { "tasks" } else { "goals" });
        let limit = limit.clamp(1, 200);

        if kind == "tasks" {
            let task_status = match status {
                Some(s) if !s.trim().is_empty() => Some(s.parse::<TaskStatus>()?),
                _ => None,
            };
            let tasks = self.store.list_tasks(goal_id, task_status, limit)?;
            Ok(json!({
                "kind": "tasks",
                "count": tasks.len(),
                "items": serde_json::to_value(&tasks).map_err(|e| e.to_string())?,
            }))
        } else {
            let goal_status = match status {
                Some(s) if !s.trim().is_empty() => Some(s.parse::<GoalStatus>()?),
                _ => None,
            };
            let goals = self.store.list_goals(goal_status, owner_id, limit)?;
            Ok(json!({
                "kind": "goals",
                "count": goals.len(),
                "items": serde_json::to_value(&goals).map_err(|e| e.to_string())?,
            }))
        }
    }

    /// Recover tasks left in `running` state after crash/restart.
    pub fn recover_interrupted(&self, actor: &str) -> Result<Vec<TaskRecord>, String> {
        let recovered = self.store.recover_interrupted_tasks()?;
        for task in &recovered {
            self.store.record_event(
                &task.goal_id,
                "task_recovered_from_running",
                actor,
                &json!({}),
                Some(&task.id),
            )?;
        }
        Ok(recovered)
    }

    fn resume_due_timers(
        &self,
        now: DateTime<Utc>,
        actor: &str,
    ) -> Result<Vec<TaskRecord>, String> {
        let suspended = self
            .store
            .list_tasks(None, Some(TaskStatus::Suspended), 200)?;
        let mut resumed = Vec::new();
        for task in suspended {
            let Some(trigger) = task.resume_trigger.as_ref() else {
                continue;
            };
            if trigger.get("type").and_then(Value::as_str) != Some("timer") {
                continue;
            }
            let Some(resume_at_raw) = trigger.get("resume_at").and_then(Value::as_str) else {
                continue;
            };
            let Ok(due) = DateTime::parse_from_rfc3339(resume_at_raw) else {
                continue;
            };
            let due_utc = due.with_timezone(&Utc);
            if due_utc <= now {
                let updated = self.store.update_task_state_full(
                    &task.id,
                    Some(TaskStatus::Ready),
                    None,
                    None,
                    true,
                )?;
                self.store.record_event(
                    &updated.goal_id,
                    "task_resumed_by_timer",
                    actor,
                    &json!({"due": due_utc.to_rfc3339()}),
                    Some(&updated.id),
                )?;
                let _ = self.store.sync_goal_status(&updated.goal_id)?;
                resumed.push(updated);
            }
        }
        Ok(resumed)
    }

    fn resolve_dependencies(&self, goal_id: Option<&str>) -> Result<Vec<TaskRecord>, String> {
        let mut unlocked = Vec::new();
        let active_goals = match goal_id {
            Some(gid) => self
                .store
                .get_goal(gid)?
                .into_iter()
                .collect::<Vec<GoalRecord>>(),
            None => self
                .store
                .list_goals(Some(GoalStatus::Running), None, 100)?,
        };
        for goal in active_goals {
            if goal.status != GoalStatus::Running {
                continue;
            }
            let all_tasks = self.store.list_tasks(Some(&goal.id), None, 200)?;
            let status_by_id: HashMap<&str, TaskStatus> = all_tasks
                .iter()
                .map(|t| (t.id.as_str(), t.status))
                .collect();
            for task in &all_tasks {
                if task.status != TaskStatus::Blocked {
                    continue;
                }
                let deps_done = task
                    .depends_on
                    .iter()
                    .all(|dep| status_by_id.get(dep.as_str()) == Some(&TaskStatus::Done));
                if deps_done {
                    let updated = self.store.update_task_status(&task.id, TaskStatus::Ready)?;
                    unlocked.push(updated);
                }
            }
        }
        Ok(unlocked)
    }

    fn select_next_tasks(
        &self,
        max_dispatches: Option<usize>,
    ) -> Result<(HashMap<String, GoalRecord>, Vec<TaskRecord>), String> {
        let running_goals: HashMap<String, GoalRecord> = self
            .store
            .list_goals(Some(GoalStatus::Running), None, 100)?
            .into_iter()
            .map(|g| (g.id.clone(), g))
            .collect();
        if running_goals.is_empty() {
            return Ok((running_goals, vec![]));
        }

        let already_running = self
            .store
            .list_tasks(None, Some(TaskStatus::Running), 200)?;
        let mut slots_left = config::max_concurrent_total().saturating_sub(already_running.len());
        if let Some(limit) = max_dispatches {
            slots_left = slots_left.min(limit);
        }
        if slots_left == 0 {
            return Ok((running_goals, vec![]));
        }

        let mut cat_counts: HashMap<String, usize> = HashMap::new();
        for t in &already_running {
            *cat_counts.entry(t.category.clone()).or_insert(0) += 1;
        }

        let mut ready_tasks: Vec<TaskRecord> = self
            .store
            .list_tasks(None, Some(TaskStatus::Ready), 200)?
            .into_iter()
            .filter(|t| running_goals.contains_key(&t.goal_id))
            .collect();

        ready_tasks.sort_by(|a, b| {
            let pa = running_goals
                .get(&a.goal_id)
                .map(|g| priority_rank(&g.priority_band))
                .unwrap_or(99);
            let pb = running_goals
                .get(&b.goal_id)
                .map(|g| priority_rank(&g.priority_band))
                .unwrap_or(99);
            pa.cmp(&pb)
                .then_with(|| a.step_order.cmp(&b.step_order))
                .then_with(|| a.created_at.cmp(&b.created_at))
        });

        let mut selected = Vec::new();
        for task in ready_tasks {
            if selected.len() >= slots_left {
                break;
            }
            let limit = config::category_limit(&task.category);
            let current = cat_counts.get(&task.category).copied().unwrap_or(0);
            if current >= limit {
                continue;
            }
            *cat_counts.entry(task.category.clone()).or_insert(0) += 1;
            selected.push(task);
        }
        Ok((running_goals, selected))
    }

    fn build_enriched_payload(&self, goal: &GoalRecord, task: &TaskRecord) -> Value {
        if task.depends_on.is_empty() {
            return task.payload.clone();
        }
        let Ok(all_tasks) = self.store.list_tasks(Some(&goal.id), None, 200) else {
            return task.payload.clone();
        };
        let by_id: HashMap<&str, &TaskRecord> =
            all_tasks.iter().map(|t| (t.id.as_str(), t)).collect();
        let mut upstream = Map::new();
        for dep_id in &task.depends_on {
            let Some(dep_task) = by_id.get(dep_id.as_str()) else {
                continue;
            };
            let Some(dep_res) = dep_task.result.as_ref() else {
                continue;
            };
            let trust = if EXTERNAL_UNTRUSTED_SERVERS.contains(&dep_task.target_server.as_str()) {
                "untrusted_external"
            } else {
                "internal_tool"
            };
            upstream.insert(
                dep_id.clone(),
                json!({
                    "step_order": dep_task.step_order,
                    "title": dep_task.title,
                    "target_server": dep_task.target_server,
                    "trust": trust,
                    "data": truncate_json_for_chain(dep_res, 4000),
                }),
            );
        }
        if upstream.is_empty() {
            return task.payload.clone();
        }
        let mut payload_map = task.payload.as_object().cloned().unwrap_or_default();
        payload_map.insert("_upstream_results".to_string(), Value::Object(upstream));
        Value::Object(payload_map)
    }

    fn check_budget_guard(&self, goal: &GoalRecord, task: &TaskRecord) -> Option<String> {
        let budget = goal.metadata.get("budget")?.as_object()?;
        let max_dispatches = budget
            .get("max_dispatches")
            .and_then(Value::as_u64)
            .unwrap_or(20) as usize;
        let max_llm_tasks = budget
            .get("max_llm_tasks")
            .and_then(Value::as_u64)
            .unwrap_or(5) as usize;
        let events = self.store.list_events(&goal.id).ok()?;
        let dispatch_count = events
            .iter()
            .filter(|e| e.event_type == "task_dispatched")
            .count();
        if dispatch_count >= max_dispatches {
            return Some(format!(
                "Batas dispatch goal tercapai ({dispatch_count}/{max_dispatches})"
            ));
        }
        if task.category == "llm" {
            let llm_count = events
                .iter()
                .filter(|e| {
                    e.event_type == "task_dispatched"
                        && e.detail.get("category").and_then(Value::as_str) == Some("llm")
                })
                .count();
            if llm_count >= max_llm_tasks {
                return Some(format!(
                    "Batas task LLM tercapai ({llm_count}/{max_llm_tasks})"
                ));
            }
        }
        None
    }

    fn execute_one(&self, goal: &GoalRecord, task: &TaskRecord) -> Result<Value, String> {
        if let Some(budget_reason) = self.check_budget_guard(goal, task) {
            let trigger = json!({
                "type": "human_approval",
                "reason": "budget_exceeded",
                "task_id": task.id,
            });
            let data = json!({"reason": budget_reason, "budget_exceeded": true});
            let updated = self.store.update_task_state_full(
                &task.id,
                Some(TaskStatus::WaitingHuman),
                Some(&data),
                Some(&trigger),
                false,
            )?;
            self.store.record_event(
                &goal.id,
                "task_budget_exceeded",
                "controller",
                &json!({"reason": budget_reason}),
                Some(&task.id),
            )?;
            return Ok(json!({
                "task_id": updated.id,
                "goal_id": goal.id,
                "status": updated.status.as_str(),
            }));
        }

        self.store
            .update_task_status(&task.id, TaskStatus::Running)?;
        self.store.record_event(
            &goal.id,
            "task_dispatched",
            "controller",
            &json!({"category": task.category}),
            Some(&task.id),
        )?;

        let approved_already = task
            .resume_trigger
            .as_ref()
            .and_then(|v| v.get("approved"))
            .and_then(Value::as_bool)
            .unwrap_or(false);

        if task.category == "hitl" || (task.requires_human_review && !approved_already) {
            let trigger = json!({"type": "human_approval", "task_id": task.id});
            let data = json!({"reason": "Membutuhkan persetujuan/tinjauan manusia sebelum lanjut"});
            let updated = self.store.update_task_state_full(
                &task.id,
                Some(TaskStatus::WaitingHuman),
                Some(&data),
                Some(&trigger),
                false,
            )?;
            self.store.record_event(
                &goal.id,
                "task_waiting_human",
                "controller",
                &json!({}),
                Some(&task.id),
            )?;
            return Ok(json!({
                "task_id": updated.id,
                "goal_id": goal.id,
                "status": updated.status.as_str(),
            }));
        }

        let effective_payload = self.build_enriched_payload(goal, task);

        let exec_result = if let Some(tool_name) = task.suggested_tool.as_deref()
            && !tool_name.trim().is_empty()
        {
            let step = json!({
                "id": task.id,
                "server": task.target_server,
                "tool": tool_name,
                "payload": effective_payload,
                "fallback_chain": [task.target_server],
            });
            let step_res = executor::execute_step(&step);
            let ok = step_res.get("ok").and_then(Value::as_bool).unwrap_or(false);
            if ok {
                Ok(step_res)
            } else {
                Err(step_res
                    .get("error")
                    .and_then(Value::as_str)
                    .unwrap_or("orchestrator step failed")
                    .to_string())
            }
        } else {
            let task_prompt = format!("{}: {}", task.title, task.description);
            let res = executor::run_task(&task_prompt, None, Some(&effective_payload));
            let ok = res.get("success").and_then(Value::as_bool).unwrap_or(false);
            if ok {
                Ok(res)
            } else {
                Err(res
                    .get("error")
                    .and_then(Value::as_str)
                    .unwrap_or("orchestrator_execute gagal")
                    .to_string())
            }
        };

        let updated = match exec_result {
            Ok(data) => {
                let rec = self.store.update_task_state_full(
                    &task.id,
                    Some(TaskStatus::Done),
                    Some(&data),
                    None,
                    true,
                )?;
                self.store.record_event(
                    &goal.id,
                    "task_completed",
                    "controller",
                    &json!({}),
                    Some(&task.id),
                )?;
                rec
            }
            Err(err_msg) => {
                let max_retries = task
                    .payload
                    .get("_meta")
                    .and_then(|m| m.get("max_retries"))
                    .and_then(Value::as_u64)
                    .unwrap_or(2);
                let prev_retries = task
                    .result
                    .as_ref()
                    .and_then(|r| r.get("retry_count"))
                    .and_then(Value::as_u64)
                    .unwrap_or(0);

                if is_transient_error(&err_msg) && prev_retries < max_retries {
                    let shift = prev_retries.min(5) as u32;
                    let backoff_secs = 30i64 * (1i64 << shift);
                    let resume_at =
                        (Utc::now() + ChronoDuration::seconds(backoff_secs)).to_rfc3339();
                    let retry_val = json!({
                        "retrying": true,
                        "retry_count": prev_retries + 1,
                        "last_error": err_msg,
                    });
                    let trigger_val = json!({
                        "type": "timer",
                        "resume_at": resume_at,
                        "reason": "transient_retry",
                    });
                    let rec = self.store.update_task_state_full(
                        &task.id,
                        Some(TaskStatus::Suspended),
                        Some(&retry_val),
                        Some(&trigger_val),
                        false,
                    )?;
                    self.store.record_event(
                        &goal.id,
                        "task_retry_scheduled",
                        "controller",
                        &json!({
                            "retry_count": prev_retries + 1,
                            "backoff_seconds": backoff_secs,
                            "error": err_msg,
                        }),
                        Some(&task.id),
                    )?;
                    rec
                } else {
                    let err_val = json!({"error": err_msg, "retry_count": prev_retries});
                    let rec = self.store.update_task_state_full(
                        &task.id,
                        Some(TaskStatus::Failed),
                        Some(&err_val),
                        None,
                        false,
                    )?;
                    self.store.record_event(
                        &goal.id,
                        "task_failed",
                        "controller",
                        &json!({"error": err_msg}),
                        Some(&task.id),
                    )?;
                    self.notify_critical_event("goal_failed", &goal.id, &goal.title, &err_msg);
                    rec
                }
            }
        };

        Ok(json!({
            "task_id": updated.id,
            "goal_id": goal.id,
            "status": updated.status.as_str(),
        }))
    }

    /// Run one Closed-Loop Controller cycle across goals.
    pub fn run_dispatch_cycle(&self, max_dispatches: Option<usize>) -> Result<Value, String> {
        let resumed_timers = self.resume_due_timers(Utc::now(), "controller")?;
        let _ = self.resolve_dependencies(None)?;

        let (goals_by_id, selected) = self.select_next_tasks(max_dispatches)?;
        let mut dispatched = Vec::with_capacity(selected.len());
        let mut affected_goals: HashSet<String> =
            resumed_timers.iter().map(|t| t.goal_id.clone()).collect();

        for task in &selected {
            if let Some(goal) = goals_by_id.get(&task.goal_id) {
                let outcome = self.execute_one(goal, task)?;
                affected_goals.insert(goal.id.clone());
                dispatched.push(outcome);
            }
        }

        let unlocked_after = self.resolve_dependencies(None)?;
        let mut goal_states = serde_json::Map::new();
        for gid in affected_goals {
            let synced = self.store.sync_goal_status(&gid)?;
            let status_str = synced.status.as_str().to_string();
            if synced.status == GoalStatus::Completed {
                self.notify_critical_event("goal_completed", &gid, &synced.title, "");
            } else if synced.status == GoalStatus::WaitingHuman {
                self.notify_critical_event("approval_needed", &gid, &synced.title, "");
            }
            goal_states.insert(gid, Value::String(status_str));
        }

        Ok(json!({
            "resumed_by_timer": resumed_timers.iter().map(|t| t.id.clone()).collect::<Vec<_>>(),
            "dispatched": dispatched,
            "unlocked_after": unlocked_after.iter().map(|t| t.id.clone()).collect::<Vec<_>>(),
            "goal_states": Value::Object(goal_states),
        }))
    }

    /// Resume suspended/waiting_human tasks from external event.
    pub fn resume_event(
        &self,
        event_type: &str,
        goal_id: Option<&str>,
        task_id: Option<&str>,
        event_payload: Option<&Value>,
        actor: &str,
    ) -> Result<Vec<TaskRecord>, String> {
        if event_type.trim().is_empty() {
            return Err("Missing required parameter: event_type".to_string());
        }

        let mut candidates = self
            .store
            .list_tasks(goal_id, Some(TaskStatus::Suspended), 200)?;
        candidates.extend(
            self.store
                .list_tasks(goal_id, Some(TaskStatus::WaitingHuman), 200)?,
        );

        let payload_val = event_payload.cloned().unwrap_or_else(|| json!({}));
        let mut resumed = Vec::new();

        for task in candidates {
            if let Some(filter_tid) = task_id
                && task.id != filter_tid
            {
                continue;
            }
            let trigger_type = task
                .resume_trigger
                .as_ref()
                .and_then(|v| v.get("type"))
                .and_then(Value::as_str);
            if trigger_type != Some(event_type) {
                continue;
            }

            let updated = if event_type == "human_approval" && task.category == "hitl" {
                let result_val = json!({"approved_by": actor, "payload": payload_val});
                self.store.update_task_state_full(
                    &task.id,
                    Some(TaskStatus::Done),
                    Some(&result_val),
                    None,
                    true,
                )?
            } else {
                let result_val = json!({"resumed_event": event_type, "payload": payload_val});
                let next_trigger = if event_type == "human_approval" {
                    Some(json!({"type": event_type, "approved": true}))
                } else {
                    None
                };
                self.store.update_task_state_full(
                    &task.id,
                    Some(TaskStatus::Ready),
                    Some(&result_val),
                    next_trigger.as_ref(),
                    next_trigger.is_none(),
                )?
            };

            self.store.record_event(
                &updated.goal_id,
                "task_resumed_by_event",
                actor,
                &json!({"trigger_type": event_type}),
                Some(&updated.id),
            )?;
            let _ = self.store.sync_goal_status(&updated.goal_id)?;
            resumed.push(updated);
        }

        Ok(resumed)
    }

    fn find_related_active_goals(
        &self,
        raw_idea: &str,
        title: &str,
        existing: &[GoalRecord],
        exclude_goal_id: &str,
    ) -> Vec<Value> {
        let target_kw = extract_keywords(&format!("{title} {raw_idea}"));
        if target_kw.len() < 2 {
            return Vec::new();
        }
        let mut related = Vec::new();
        for g in existing {
            if g.id == exclude_goal_id
                || matches!(
                    g.status,
                    GoalStatus::Completed | GoalStatus::Cancelled | GoalStatus::Parked
                )
            {
                continue;
            }
            let g_kw = extract_keywords(&format!("{} {}", g.title, g.raw_idea));
            if target_kw.intersection(&g_kw).count() >= 2 {
                related.push(json!({
                    "id": g.id,
                    "title": g.title,
                    "status": g.status.as_str(),
                }));
            }
            if related.len() >= 5 {
                break;
            }
        }
        related
    }

    /// Anti-bloat WhatsApp notification for critical goal events with persistent dedup.
    fn notify_critical_event(&self, event_kind: &str, goal_id: &str, title: &str, detail: &str) {
        if !matches!(
            event_kind,
            "approval_needed" | "goal_completed" | "goal_failed"
        ) {
            return;
        }
        let enabled = std::env::var("TASK_MANAGER_NOTIFY_ENABLED")
            .map(|v| matches!(v.trim(), "1" | "true" | "TRUE"))
            .unwrap_or(false);
        let recipient = std::env::var("TASK_MANAGER_WA_RECIPIENT")
            .unwrap_or_default()
            .trim()
            .to_string();
        if !enabled || recipient.is_empty() {
            return;
        }

        let marker_event = format!("notified_{event_kind}");
        if let Ok(events) = self.store.list_events(goal_id)
            && events.iter().any(|e| e.event_type == marker_event)
        {
            return;
        }

        let prefix = match event_kind {
            "approval_needed" => "[Task Manager — Butuh Persetujuan]",
            "goal_completed" => "[Task Manager — Selesai]",
            "goal_failed" => "[Task Manager — Perlu Perhatian]",
            _ => "[Task Manager]",
        };
        let mut msg = format!("{prefix} {title} ({goal_id})");
        if !detail.is_empty() {
            msg.push('\n');
            msg.push_str(&truncate_chars(detail, 240));
        }

        let gateway = std::env::var("WA_GATEWAY_URL")
            .unwrap_or_else(|_| "http://127.0.0.1:3001".to_string())
            .trim_end_matches('/')
            .to_string();
        let Ok(http_client) = Client::builder().timeout(Duration::from_secs(3)).build() else {
            return;
        };
        if let Ok(resp) = http_client
            .post(format!("{gateway}/send-message"))
            .json(&json!({"number": recipient, "message": msg}))
            .send()
            && resp.status().is_success()
        {
            let _ = self.store.record_event(
                goal_id,
                &marker_event,
                "notifier",
                &json!({"channel": "whatsapp"}),
                None,
            );
        }
    }

    /// Gather grounding context from downstream knowledge, memory, skills, and decision servers.
    fn gather_grounding_context(
        &self,
        raw_idea: &str,
        namespace: &str,
        related_active_goals: &[Value],
    ) -> Value {
        let mut degraded_sources: Vec<Value> = Vec::new();
        let query_300 = truncate_chars(raw_idea, 300);
        let task_500 = truncate_chars(raw_idea, 500);

        let call_safe =
            |server: &str, tool: &str, payload: Value| -> (Option<Value>, Option<String>) {
                match client::call_tool(server, tool, Some(&payload), None) {
                    Ok(res) if res.ok => (res.data, None),
                    Ok(res) => (
                        None,
                        Some(
                            res.error
                                .unwrap_or_else(|| "tool call unsuccessful".to_string()),
                        ),
                    ),
                    Err(err) => (None, Some(err.to_string())),
                }
            };

        let (knowledge_hits, k_err) = call_safe(
            "knowledge",
            "knowledge_search",
            json!({"query": query_300, "limit": 5}),
        );
        if let Some(reason) = k_err {
            degraded_sources.push(json!({"server": "knowledge", "reason": reason}));
        }

        let (memory_hits, m_err) = call_safe(
            "memory",
            "ltm_search",
            json!({"query": query_300, "namespace": namespace, "limit": 5}),
        );
        if let Some(reason) = m_err {
            degraded_sources.push(json!({"server": "memory", "reason": reason}));
        }

        let (skill_hits, s_err) = call_safe(
            "skills",
            "skill_recall",
            json!({"query": query_300, "limit": 3}),
        );
        if let Some(reason) = s_err {
            degraded_sources.push(json!({"server": "skills", "reason": reason}));
        }

        let (decision_data, d_err) =
            call_safe("decision", "decision_classify", json!({"task": task_500}));
        if let Some(reason) = d_err {
            degraded_sources.push(json!({"server": "decision", "reason": reason}));
        }

        let decision_triage = decision_data
            .filter(|v| v.is_object())
            .unwrap_or_else(|| json!({}));

        json!({
            "knowledge_hits": knowledge_hits,
            "memory_hits": memory_hits,
            "skill_hits": skill_hits,
            "decision_triage": decision_triage,
            "related_active_goals": related_active_goals,
            "degraded_sources": degraded_sources,
            "fully_grounded": degraded_sources.is_empty(),
        })
    }

    /// Decompose goal into executable steps across multiple domains with dependencies & HITL gate.
    fn decompose_goal(&self, title: &str, raw_idea: &str, grounding: &Value) -> Value {
        let triage = grounding
            .get("decision_triage")
            .and_then(Value::as_object)
            .cloned()
            .unwrap_or_default();
        let risk_level = triage
            .get("risk_level")
            .and_then(Value::as_str)
            .unwrap_or("medium")
            .to_string();
        let priority_band = triage
            .get("priority_band")
            .and_then(Value::as_str)
            .unwrap_or("medium")
            .to_string();

        let lowered = raw_idea.to_lowercase();
        let is_legal_office = REGULATION_HINTS.iter().any(|hint| lowered.contains(hint));
        let is_coding = CODING_HINTS.iter().any(|hint| lowered.contains(hint));
        let is_web_research = WEB_HINTS.iter().any(|hint| lowered.contains(hint));
        let query_400 = truncate_chars(raw_idea, 400);
        let desc_500 = truncate_chars(raw_idea, 500);

        let steps = if is_legal_office {
            vec![
                json!({
                    "step_order": 1,
                    "title": "Riset & Inventarisasi Regulasi Terkait",
                    "description": format!("Telusuri regulasi, preseden, dan basis pengetahuan untuk: {title}"),
                    "target_server": "legal",
                    "suggested_tool": "vane_legal_search",
                    "category": "io",
                    "risk_level": "low",
                    "requires_human_review": false,
                    "depends_on_steps": [],
                    "payload": {"query": query_400},
                }),
                json!({
                    "step_order": 2,
                    "title": "Sintesis Konteks Internal & LTM",
                    "description": "Padukan hasil riset regulasi dengan catatan historis dan SOP internal.",
                    "target_server": "knowledge",
                    "suggested_tool": "knowledge_search",
                    "category": "io",
                    "risk_level": "low",
                    "requires_human_review": false,
                    "depends_on_steps": [1],
                    "payload": {"query": title},
                }),
                json!({
                    "step_order": 3,
                    "title": "Validasi Kerangka & Persetujuan Pimpinan/Pengguna",
                    "description": "Tinjau poin substansi sebelum menyusun naskah dinas final.",
                    "target_server": "orchestrator",
                    "suggested_tool": Value::Null,
                    "category": "hitl",
                    "risk_level": risk_level,
                    "requires_human_review": true,
                    "depends_on_steps": [2],
                    "resume_trigger": {"type": "human_approval"},
                    "payload": {"gate": "outline_review"},
                }),
                json!({
                    "step_order": 4,
                    "title": "Penyusunan Draf Naskah Dinas / Telaahan",
                    "description": format!("Susun draf dokumen resmi sesuai tata naskah dinas untuk: {title}"),
                    "target_server": "office",
                    "suggested_tool": "generate_nota_dinas",
                    "category": "llm",
                    "risk_level": "medium",
                    "requires_human_review": true,
                    "depends_on_steps": [3],
                    "payload": {"topic": title},
                }),
            ]
        } else if is_coding {
            vec![
                json!({
                    "step_order": 1,
                    "title": "Pemetaan Berkas & Struktur Kode (Octofs)",
                    "description": format!("Pindai pohon direktori dan kode terkait untuk: {title}"),
                    "target_server": "fs",
                    "suggested_tool": "octofs_tree",
                    "category": "io",
                    "risk_level": "low",
                    "requires_human_review": false,
                    "depends_on_steps": [],
                    "payload": {"path": ".", "max_depth": 2},
                }),
                json!({
                    "step_order": 2,
                    "title": "Implementasi & Verifikasi Lint/Test Awal",
                    "description": desc_500,
                    "target_server": "core",
                    "suggested_tool": "run_lint",
                    "category": "general",
                    "risk_level": risk_level,
                    "requires_human_review": false,
                    "depends_on_steps": [1],
                    "payload": {"goal_title": title},
                }),
                json!({
                    "step_order": 3,
                    "title": "Eksekusi Pengujian Otomatis",
                    "description": format!("Jalankan test suite relevan untuk memverifikasi perubahan: {title}"),
                    "target_server": "core",
                    "suggested_tool": "run_tests",
                    "category": "io",
                    "risk_level": "low",
                    "requires_human_review": false,
                    "depends_on_steps": [2],
                    "payload": {"targets": ["tests"]},
                }),
                json!({
                    "step_order": 4,
                    "title": "Tinjauan Manusia Sebelum Commit",
                    "description": "Konfirmasi diff dan hasil pengujian sebelum commit/finalisasi.",
                    "target_server": "orchestrator",
                    "suggested_tool": Value::Null,
                    "category": "hitl",
                    "risk_level": risk_level,
                    "requires_human_review": true,
                    "depends_on_steps": [3],
                    "resume_trigger": {"type": "human_approval"},
                    "payload": {"gate": "code_review"},
                }),
            ]
        } else if is_web_research {
            let target_url = extract_first_url(raw_idea);
            let (tool_name, payload) = match target_url {
                Some(u) => ("rust_scrape_url", json!({"url": u})),
                None => (
                    "http_request",
                    json!({"query": truncate_chars(raw_idea, 300)}),
                ),
            };
            vec![
                json!({
                    "step_order": 1,
                    "title": "Pengambilan Konten Web Terproteksi SSRF",
                    "description": format!("Ambil dan bersihkan konten halaman web untuk: {title}"),
                    "target_server": "core",
                    "suggested_tool": tool_name,
                    "category": "io",
                    "risk_level": "low",
                    "requires_human_review": false,
                    "depends_on_steps": [],
                    "payload": payload,
                }),
                json!({
                    "step_order": 2,
                    "title": "Validasi Silang Knowledge Base Internal",
                    "description": "Bandingkan temuan web pasif dengan knowledge proyek.",
                    "target_server": "knowledge",
                    "suggested_tool": "knowledge_search",
                    "category": "io",
                    "risk_level": "low",
                    "requires_human_review": false,
                    "depends_on_steps": [1],
                    "payload": {"query": title},
                }),
                json!({
                    "step_order": 3,
                    "title": "Simpan Ringkasan Riset ke LTM",
                    "description": format!("Catat ringkasan terverifikasi ke Long Term Memory: {title}"),
                    "target_server": "memory",
                    "suggested_tool": "ltm_save",
                    "category": "general",
                    "risk_level": "low",
                    "requires_human_review": false,
                    "depends_on_steps": [2],
                    "payload": {"summary_target": title},
                }),
            ]
        } else {
            let target_server = triage
                .get("routing")
                .and_then(|r| r.get("target_server"))
                .and_then(Value::as_str)
                .unwrap_or("core");
            let chosen_tool = triage
                .get("suggested_tools")
                .and_then(Value::as_array)
                .and_then(|arr| arr.first())
                .and_then(Value::as_str)
                .map(|s| Value::String(s.to_string()))
                .unwrap_or(Value::Null);
            let requires_review = triage
                .get("requires_human_review")
                .and_then(Value::as_bool)
                .unwrap_or(true);
            vec![
                json!({
                    "step_order": 1,
                    "title": "Klarifikasi & Pengumpulan Konteks",
                    "description": format!("Kumpulkan data pendukung dan prasyarat untuk gagasan: {title}"),
                    "target_server": "knowledge",
                    "suggested_tool": "knowledge_search",
                    "category": "io",
                    "risk_level": "low",
                    "requires_human_review": false,
                    "depends_on_steps": [],
                    "payload": {"query": query_400},
                }),
                json!({
                    "step_order": 2,
                    "title": "Eksekusi Rencana Utama",
                    "description": desc_500,
                    "target_server": target_server,
                    "suggested_tool": chosen_tool,
                    "category": "general",
                    "risk_level": risk_level,
                    "requires_human_review": requires_review,
                    "depends_on_steps": [1],
                    "payload": {"goal_title": title},
                }),
                json!({
                    "step_order": 3,
                    "title": "Verifikasi Hasil & Ringkasan",
                    "description": format!("Verifikasi keluaran dan laporkan ringkasan penyelesaian untuk: {title}"),
                    "target_server": "memory",
                    "suggested_tool": "ltm_save",
                    "category": "general",
                    "risk_level": "low",
                    "requires_human_review": false,
                    "depends_on_steps": [2],
                    "payload": {"summary_target": title},
                }),
            ]
        };

        json!({
            "steps": steps,
            "risk_level": risk_level,
            "priority_band": priority_band,
        })
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use uuid::Uuid;

    fn temp_svc(name: &str) -> TaskManagerService {
        let path = std::env::temp_dir().join(format!(
            "orch-svc-test-{}-{}.db",
            name,
            Uuid::new_v4().simple()
        ));
        let store = TaskStore::with_path(path).expect("temp store");
        TaskManagerService::with_store(store)
    }

    #[test]
    fn lifecycle_capture_plan_approve_dispatch_and_resume_hitl() {
        let svc = temp_svc("lifecycle");
        let goal = svc
            .capture_idea(
                "Nota Dinas Evaluasi UU 23",
                "Susun nota dinas hasil evaluasi peraturan perundang-undangan",
                "aseps",
                Some("shared_tech"),
                Some("ide"),
                None,
            )
            .expect("capture_idea");
        assert_eq!(goal.namespace, "shared_tech");

        let planned = svc
            .ground_and_plan(&goal.id, "tester")
            .expect("ground_and_plan");
        let tasks = planned["tasks"].as_array().expect("tasks array");
        assert_eq!(tasks.len(), 4);
        assert_eq!(tasks[2]["category"], "hitl");
        assert_eq!(tasks[2]["depends_on"][0], tasks[1]["id"]);

        let decided = svc
            .decide_goal(&goal.id, "approve", "admin", Some("gas"))
            .expect("decide_goal");
        assert_eq!(decided["goal"]["status"], "running");
        let approved_tasks = decided["tasks"].as_array().expect("approved tasks");
        assert_eq!(approved_tasks[0]["status"], "ready");
        assert_eq!(approved_tasks[1]["status"], "blocked");
        assert_eq!(approved_tasks[2]["status"], "blocked");

        svc.store
            .update_task_status(approved_tasks[0]["id"].as_str().unwrap(), TaskStatus::Done)
            .unwrap();
        svc.store
            .update_task_status(approved_tasks[1]["id"].as_str().unwrap(), TaskStatus::Done)
            .unwrap();

        let dispatch_res = svc.run_dispatch_cycle(Some(2)).expect("run_dispatch_cycle");
        let dispatched = dispatch_res["dispatched"].as_array().unwrap();
        assert_eq!(dispatched.len(), 1);
        assert_eq!(dispatched[0]["status"], "waiting_human");

        let resumed = svc
            .resume_event("human_approval", Some(&goal.id), None, None, "pimpinan")
            .expect("resume_event");
        assert_eq!(resumed.len(), 1);
        assert_eq!(resumed[0].status, TaskStatus::Done);
    }

    #[test]
    fn decompose_coding_and_web_and_budget_guard_and_chaining() {
        let svc = temp_svc("blueprints");
        let g_code = svc
            .capture_idea(
                "Refactor Endpoint Rust",
                "Perbaiki bug refactor pada modul rust dan tambahkan unit test",
                "aseps",
                Some("shared_tech"),
                Some("ide"),
                Some(&json!({"budget": {"max_dispatches": 1, "max_llm_tasks": 1}})),
            )
            .expect("capture coding");
        let p_code = svc.ground_and_plan(&g_code.id, "tester").unwrap();
        let code_tasks = p_code["tasks"].as_array().unwrap();
        assert_eq!(code_tasks.len(), 4);
        assert_eq!(code_tasks[0]["target_server"], "fs");
        assert_eq!(code_tasks[0]["suggested_tool"], "octofs_tree");
        assert_eq!(code_tasks[3]["category"], "hitl");

        // Overlap detection pada ide kedua dengan kata kunci serupa
        let g_code2 = svc
            .capture_idea(
                "Audit Refactor Modul Rust",
                "Refactor kode modul rust dan unit test lanjutan",
                "aseps",
                Some("shared_tech"),
                Some("ide"),
                None,
            )
            .unwrap();
        let p_code2 = svc.ground_and_plan(&g_code2.id, "tester").unwrap();
        let related = p_code2["goal"]["grounding_summary"]["related_active_goals"]
            .as_array()
            .unwrap();
        assert!(!related.is_empty());

        // Uji budget guard pada g_code (max_dispatches = 1)
        svc.decide_goal(&g_code.id, "approve", "admin", None)
            .unwrap();
        svc.store
            .record_event(
                &g_code.id,
                "task_dispatched",
                "controller",
                &json!({}),
                None,
            )
            .unwrap();
        let d_budget = svc.run_dispatch_cycle(Some(1)).unwrap();
        assert_eq!(d_budget["dispatched"][0]["status"], "waiting_human");

        // Uji artifact chaining
        let ready_tasks = svc.store.list_tasks(Some(&g_code.id), None, 10).unwrap();
        svc.store
            .update_task_state_full(
                &ready_tasks[0].id,
                Some(TaskStatus::Done),
                Some(&json!({"entries": ["src/main.rs"]})),
                None,
                true,
            )
            .unwrap();
        let enriched = svc.build_enriched_payload(&g_code, &ready_tasks[1]);
        assert!(enriched["_upstream_results"][&ready_tasks[0].id]["data"]["entries"].is_array());
    }
}
