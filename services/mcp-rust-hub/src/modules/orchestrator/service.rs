//! Task Manager Service — manages Goal lifecycle from idea to approval gate.

use serde_json::{Value, json};

use crate::modules::orchestrator::store::{
    ApprovalDecision, GoalRecord, GoalStatus, TaskStatus, TaskStore,
};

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
        let resolved_ns = namespace.unwrap_or("orchestrator_default");
        let goal = self.store.create_goal(
            title,
            raw_idea,
            owner_id,
            resolved_ns,
            source_channel.unwrap_or("ide"),
            metadata,
        )?;
        Ok(goal)
    }

    /// Ground context, decompose into sub-tasks, and create HITL approval request.
    pub fn ground_and_plan(&self, goal_id: &str, actor: &str) -> Result<Value, String> {
        let goal = self
            .store
            .get_goal(goal_id)?
            .ok_or_else(|| format!("Goal tidak ditemukan: {goal_id}"))?;

        self.store
            .update_goal(goal_id, Some(GoalStatus::Grounding), None, None, None)?;

        // Grounding context (simplified - in Python this calls external servers)
        let grounding = self.gather_grounding_context(&goal.raw_idea, &goal.namespace)?;
        let plan = self.decompose_goal(&goal.title, &goal.raw_idea, &grounding)?;

        let tasks = self.store.replace_goal_tasks(
            goal_id,
            plan["steps"].as_array().cloned().unwrap_or_default(),
        )?;

        let approval = self.store.create_approval_request(
            goal_id,
            &format!(
                "Persetujuan rencana kerja ({} langkah, risk={}, priority={})",
                tasks.len(),
                plan["risk_level"],
                plan["priority_band"]
            ),
            actor,
        )?;

        let updated_goal = self.store.update_goal(
            goal_id,
            Some(GoalStatus::AwaitingApproval),
            plan["priority_band"].as_str(),
            plan["risk_level"].as_str(),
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
            }),
            None,
        )?;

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
            .ok()
            .ok_or_else(|| {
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
            "approval": serde_json::to_value(&approval).map_err(|e| e.to_string())?,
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
        let limit = limit.min(200);

        if kind == "tasks" {
            let task_status = status.and_then(|s| s.parse::<TaskStatus>().ok());
            let tasks = self.store.list_tasks(goal_id, task_status, limit)?;
            Ok(json!({
                "kind": "tasks",
                "count": tasks.len(),
                "items": serde_json::to_value(&tasks).map_err(|e| e.to_string())?,
            }))
        } else {
            let goal_status = status.and_then(|s| s.parse::<GoalStatus>().ok());
            let goals = self.store.list_goals(goal_status, owner_id, limit)?;
            Ok(json!({
                "kind": "goals",
                "count": goals.len(),
                "items": serde_json::to_value(&goals).map_err(|e| e.to_string())?,
            }))
        }
    }

    /// Run one Closed-Loop Controller cycle across goals.
    pub fn run_dispatch_cycle(&self, max_dispatches: Option<usize>) -> Result<Value, String> {
        // Simplified: just return a summary
        // In Python this runs the full controller with concurrency limits
        let goals = self
            .store
            .list_goals(Some(GoalStatus::Running), None, 100)?;
        let mut dispatched = 0;
        let resumed = 0;
        let unblocked = 0;

        for goal in &goals {
            let tasks = self
                .store
                .list_tasks(Some(&goal.id), Some(TaskStatus::Ready), 10)?;
            for _task in tasks {
                if dispatched >= max_dispatches.unwrap_or(10) {
                    break;
                }
                // In real implementation, this would execute the task
                dispatched += 1;
            }
        }

        Ok(json!({
            "dispatched": dispatched,
            "resumed": resumed,
            "unblocked": unblocked,
            "goal_states": {},
        }))
    }

    /// Resume suspended/waiting_human tasks from external event.
    pub fn resume_event(
        &self,
        event_type: &str,
        _goal_id: Option<&str>,
        _task_id: Option<&str>,
        _event_payload: Option<&Value>,
        _actor: &str,
    ) -> Result<Value, String> {
        if event_type.trim().is_empty() {
            return Err("Missing required parameter: event_type".to_string());
        }
        // Simplified: in Python this uses ClosedLoopController.resume_by_event
        let resumed: Vec<String> = vec![]; // Would filter tasks by event_type and resume them
        Ok(json!({"count": resumed.len(), "resumed": resumed}))
    }

    /// Gather grounding context from downstream servers (simplified).
    fn gather_grounding_context(&self, _raw_idea: &str, _namespace: &str) -> Result<Value, String> {
        // In Python this calls knowledge, memory, skills, decision servers
        // Here we return a minimal structure
        Ok(json!({
            "fully_grounded": false,
            "degraded_sources": [],
            "knowledge": [],
            "memory": [],
            "skills": [],
            "decision": {},
        }))
    }

    /// Decompose goal into executable steps (simplified).
    fn decompose_goal(
        &self,
        title: &str,
        raw_idea: &str,
        _grounding: &Value,
    ) -> Result<Value, String> {
        // In Python this uses LLM-based decomposition
        // Here we return a single step as placeholder
        Ok(json!({
            "steps": [{
                "id": "step-1",
                "title": format!("Execute: {title}"),
                "description": raw_idea.to_string(),
                "target_server": "core",
                "suggested_tool": "read_file",
                "category": "general",
                "risk_level": "low",
                "requires_human_review": false,
                "payload": {},
                "depends_on": [],
            }],
            "risk_level": "low",
            "priority_band": "medium",
        }))
    }
}
