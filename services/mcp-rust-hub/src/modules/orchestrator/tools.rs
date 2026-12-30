//! Definisi & handler 11 tool `orchestrator` (kontrak dari `baselines/orchestrator.json`).

use serde_json::{Map, Value, json};

use crate::modules::orchestrator::{executor, service};
use crate::outcome::ToolOutcome;

const ORCHESTRATOR_BASELINE: &str =
    include_str!("../../../../../servers/tests/baselines/orchestrator.json");

pub fn list_tools() -> Result<Vec<Value>, String> {
    let document: Value =
        serde_json::from_str(ORCHESTRATOR_BASELINE).map_err(|err| err.to_string())?;
    document
        .get("tools")
        .and_then(Value::as_array)
        .cloned()
        .ok_or_else(|| "baseline orchestrator tidak memuat tools".to_string())
}

pub fn returns_text(name: &str) -> &'static str {
    match name {
        "goal_capture" => "Dict berisi record Goal yang tersimpan",
        "goal_dispatch" => {
            "Dict berisi ringkasan task yang di-resume, di-dispatch, dibuka, dan status goal"
        }
        "goal_plan" => "Dict berisi goal, daftar tasks, dan approval request",
        "orchestrator_delegate" => "Dict with plan, decision summary and execution result",
        "orchestrator_execute" => "Dict with per-step results, attempts and aggregate success",
        "orchestrator_plan" => "Dict with steps, decision summary and planning provenance",
        "orchestrator_preflight" => "Dict with ok, hard_dependency, reachable/unreachable servers",
        "orchestrator_status" => "Dict with reachable/unreachable lists and per-server detail",
        "task_approve" => "Dict berisi goal, tasks yang diperbarui, dan record approval",
        "task_list" => "Dict berisi daftar goals atau tasks",
        "task_resume" => "Dict berisi daftar task yang berhasil dibangunkan",
        _ => "",
    }
}

fn provider_result(
    result: Value,
    success_field: &str,
    default_error: &str,
    default_code: &str,
) -> ToolOutcome {
    let success = result
        .get(success_field)
        .and_then(Value::as_bool)
        .unwrap_or(false);
    if success {
        return ToolOutcome::success(result);
    }
    let error = match result.get("error") {
        Some(Value::String(text)) => Some(text.clone()),
        Some(Value::Null) => None,
        Some(other) => Some(other.to_string()),
        None => Some(default_error.to_string()),
    };
    let error_code = match result.get("error_code") {
        Some(Value::String(code)) => Some(code.clone()),
        Some(_) => None,
        None => Some(default_code.to_string()),
    };
    ToolOutcome {
        success: false,
        data: None,
        error,
        error_code,
        context: None,
    }
}

fn dispatch_inner(name: &str, map: &Map<String, Value>) -> Result<ToolOutcome, ToolOutcome> {
    match name {
        "goal_capture" => {
            let title = map
                .get("title")
                .and_then(Value::as_str)
                .filter(|v| !v.trim().is_empty());
            let raw_idea = map
                .get("raw_idea")
                .and_then(Value::as_str)
                .filter(|v| !v.trim().is_empty());
            let owner_id = map
                .get("owner_id")
                .and_then(Value::as_str)
                .filter(|v| !v.trim().is_empty());
            let (Some(title), Some(raw_idea), Some(owner_id)) = (title, raw_idea, owner_id) else {
                return Ok(ToolOutcome::failure(
                    "Parameter wajib tidak lengkap: title, raw_idea, owner_id",
                    "MISSING_PARAMETERS",
                ));
            };
            let namespace = map.get("namespace").and_then(Value::as_str);
            let source_channel = map.get("source_channel").and_then(Value::as_str);
            let metadata = map.get("metadata");
            let svc = service::TaskManagerService::new()
                .map_err(|e| ToolOutcome::failure(e, "SERVICE_ERROR"))?;
            let result = svc.capture_idea(
                title,
                raw_idea,
                owner_id,
                namespace,
                source_channel,
                metadata,
            );
            Ok(provider_result(
                serde_json::to_value(result).unwrap_or(json!({"error": "serialization failed"})),
                "id",
                "Goal capture failed",
                "GOAL_CAPTURE_ERROR",
            ))
        }
        "goal_plan" => {
            let goal_id = map
                .get("goal_id")
                .and_then(Value::as_str)
                .filter(|v| !v.trim().is_empty());
            let Some(goal_id) = goal_id else {
                return Ok(ToolOutcome::failure(
                    "Missing required parameter: goal_id",
                    "MISSING_PARAMETERS",
                ));
            };
            let actor = map
                .get("actor")
                .and_then(Value::as_str)
                .unwrap_or("task-manager");
            let svc = service::TaskManagerService::new()
                .map_err(|e| ToolOutcome::failure(e, "SERVICE_ERROR"))?;
            let result = svc.ground_and_plan(goal_id, actor);
            Ok(provider_result(
                result.unwrap_or_else(|e| json!({"error": e})),
                "goal",
                "Goal planning failed",
                "GOAL_PLAN_ERROR",
            ))
        }
        "task_list" => {
            let goal_id = map.get("goal_id").and_then(Value::as_str);
            let status = map.get("status").and_then(Value::as_str);
            let owner_id = map.get("owner_id").and_then(Value::as_str);
            let kind = map.get("kind").and_then(Value::as_str);
            let limit = map.get("limit").and_then(Value::as_u64).unwrap_or(50) as usize;
            let svc = service::TaskManagerService::new()
                .map_err(|e| ToolOutcome::failure(e, "SERVICE_ERROR"))?;
            let result = svc.list_items(goal_id, status, owner_id, kind, limit);
            Ok(provider_result(
                result.unwrap_or_else(|e| json!({"error": e})),
                "items",
                "Task list failed",
                "TASK_LIST_ERROR",
            ))
        }
        "task_approve" => {
            let goal_id = map
                .get("goal_id")
                .and_then(Value::as_str)
                .filter(|v| !v.trim().is_empty());
            let decision = map
                .get("decision")
                .and_then(Value::as_str)
                .filter(|v| !v.trim().is_empty());
            let decided_by = map
                .get("decided_by")
                .and_then(Value::as_str)
                .filter(|v| !v.trim().is_empty());
            let (Some(goal_id), Some(decision), Some(decided_by)) = (goal_id, decision, decided_by)
            else {
                return Ok(ToolOutcome::failure(
                    "Parameter wajib tidak lengkap: goal_id, decision, decided_by",
                    "MISSING_PARAMETERS",
                ));
            };
            let notes = map.get("notes").and_then(Value::as_str);
            let svc = service::TaskManagerService::new()
                .map_err(|e| ToolOutcome::failure(e, "SERVICE_ERROR"))?;
            let result = svc.decide_goal(goal_id, decision, decided_by, notes);
            Ok(provider_result(
                result.unwrap_or_else(|e| json!({"error": e})),
                "goal",
                "Task approval failed",
                "TASK_APPROVE_ERROR",
            ))
        }
        "goal_dispatch" => {
            let max_dispatches = map
                .get("max_dispatches")
                .and_then(Value::as_u64)
                .map(|v| v as usize);
            let svc = service::TaskManagerService::new()
                .map_err(|e| ToolOutcome::failure(e, "SERVICE_ERROR"))?;
            let result = svc.run_dispatch_cycle(max_dispatches);
            Ok(provider_result(
                result.unwrap_or_else(|e| json!({"error": e})),
                "dispatched",
                "Goal dispatch failed",
                "GOAL_DISPATCH_ERROR",
            ))
        }
        "task_resume" => {
            let event_type = map
                .get("event_type")
                .and_then(Value::as_str)
                .filter(|v| !v.trim().is_empty());
            let Some(event_type) = event_type else {
                return Ok(ToolOutcome::failure(
                    "Missing required parameter: event_type",
                    "MISSING_PARAMETERS",
                ));
            };
            let goal_id = map.get("goal_id").and_then(Value::as_str);
            let task_id = map.get("task_id").and_then(Value::as_str);
            let actor = map
                .get("actor")
                .and_then(Value::as_str)
                .unwrap_or("webhook");
            let event_payload = map.get("event_payload");
            let svc = service::TaskManagerService::new()
                .map_err(|e| ToolOutcome::failure(e, "SERVICE_ERROR"))?;
            let result = svc.resume_event(event_type, goal_id, task_id, event_payload, actor);
            Ok(provider_result(
                result.unwrap_or_else(|e| json!({"error": e})),
                "resumed",
                "Task resume failed",
                "TASK_RESUME_ERROR",
            ))
        }
        "orchestrator_status" => {
            let result = executor::preflight(); // preflight includes status
            Ok(provider_result(
                result,
                "ok",
                "Orchestrator status failed",
                "ORCHESTRATOR_STATUS_ERROR",
            ))
        }
        "orchestrator_preflight" => {
            let result = executor::preflight();
            Ok(provider_result(
                result,
                "ok",
                "Preflight failed",
                "PREFLIGHT_FAILED",
            ))
        }
        "orchestrator_plan" => {
            let task = map
                .get("task")
                .and_then(Value::as_str)
                .filter(|v| !v.trim().is_empty());
            let Some(task) = task else {
                return Ok(ToolOutcome::failure(
                    "Missing required parameter: task",
                    "MISSING_PARAMETERS",
                ));
            };
            let tool = map.get("tool").and_then(Value::as_str);
            let payload = map.get("payload");
            let result = executor::build_plan(task, tool, payload);
            Ok(provider_result(
                result.unwrap_or_else(
                    |e| json!({"success": false, "error": e, "error_code": "PLANNING_FAILED"}),
                ),
                "steps",
                "Orchestrator plan failed",
                "ORCHESTRATOR_PLAN_ERROR",
            ))
        }
        "orchestrator_execute" => {
            let steps = map
                .get("steps")
                .and_then(Value::as_array)
                .cloned()
                .unwrap_or_default();
            let task = map.get("task").and_then(Value::as_str);
            let stop_on_failure = map
                .get("stop_on_failure")
                .and_then(Value::as_bool)
                .unwrap_or(true);
            let result = if !steps.is_empty() {
                executor::execute_steps(&steps, stop_on_failure)
            } else if let Some(task) = task {
                executor::run_task(task, None, None)
            } else {
                json!({"success": false, "error": "Provide either `steps` or `task`", "error_code": "MISSING_PARAMETERS"})
            };
            Ok(provider_result(
                result,
                "success",
                "Orchestrator execute failed",
                "ORCHESTRATOR_EXECUTE_ERROR",
            ))
        }
        "orchestrator_delegate" => {
            let task = map
                .get("task")
                .and_then(Value::as_str)
                .filter(|v| !v.trim().is_empty());
            let Some(task) = task else {
                return Ok(ToolOutcome::failure(
                    "Missing required parameter: task",
                    "MISSING_PARAMETERS",
                ));
            };
            let tool = map.get("tool").and_then(Value::as_str);
            let payload = map.get("payload");
            let result = executor::run_task(task, tool, payload);
            Ok(provider_result(
                result,
                "success",
                "Orchestrator delegate failed",
                "ORCHESTRATOR_DELEGATE_ERROR",
            ))
        }
        other => Ok(ToolOutcome::failure(
            format!("Tool '{other}' not found"),
            "TOOL_NOT_FOUND",
        )),
    }
}

pub fn orchestrator_stats(namespace: Option<&str>) -> Result<Value, String> {
    let _ = namespace; // orchestrator tidak punya namespace seperti memory/knowledge
    let result = executor::preflight();
    let total = result
        .get("reachable_servers")
        .and_then(Value::as_array)
        .map(|a| a.len())
        .unwrap_or(0);
    Ok(json!({
        "success": true,
        "total": total,
        "by_server": result.get("details").cloned().unwrap_or(json!([])),
    }))
}

pub fn dispatch(name: &str, arguments: &Value) -> ToolOutcome {
    let empty = Map::new();
    let map = arguments.as_object().unwrap_or(&empty);
    match dispatch_inner(name, map) {
        Ok(outcome) => outcome,
        Err(outcome) => outcome,
    }
}
