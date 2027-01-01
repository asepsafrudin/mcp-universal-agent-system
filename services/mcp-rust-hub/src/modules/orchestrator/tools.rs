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
            match svc.capture_idea(
                title,
                raw_idea,
                owner_id,
                namespace,
                source_channel,
                metadata,
            ) {
                Ok(goal) => {
                    let val = serde_json::to_value(goal)
                        .map_err(|e| ToolOutcome::failure(e.to_string(), "SERIALIZATION_ERROR"))?;
                    Ok(ToolOutcome::success(val))
                }
                Err(err) => Ok(ToolOutcome::failure(err, "INVALID_PARAMETERS")),
            }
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
            match svc.ground_and_plan(goal_id, actor) {
                Ok(planned) => Ok(ToolOutcome::success(planned)),
                Err(err) if err.starts_with("Goal tidak ditemukan") => {
                    Ok(ToolOutcome::failure(err, "GOAL_NOT_FOUND"))
                }
                Err(err) => Ok(ToolOutcome::failure(err, "GOAL_PLAN_ERROR")),
            }
        }
        "task_list" => {
            let goal_id = map.get("goal_id").and_then(Value::as_str);
            let status = map.get("status").and_then(Value::as_str);
            let owner_id = map.get("owner_id").and_then(Value::as_str);
            let kind = map.get("kind").and_then(Value::as_str);
            let limit = map.get("limit").and_then(Value::as_u64).unwrap_or(50) as usize;
            let svc = service::TaskManagerService::new()
                .map_err(|e| ToolOutcome::failure(e, "SERVICE_ERROR"))?;
            match svc.list_items(goal_id, status, owner_id, kind, limit) {
                Ok(val) => Ok(ToolOutcome::success(val)),
                Err(err) => Ok(ToolOutcome::failure(err, "INVALID_PARAMETERS")),
            }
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
            match svc.decide_goal(goal_id, decision, decided_by, notes) {
                Ok(val) => Ok(ToolOutcome::success(val)),
                Err(err) if err.starts_with("Goal tidak ditemukan") => {
                    Ok(ToolOutcome::failure(err, "GOAL_NOT_FOUND"))
                }
                Err(err) if err.starts_with("Keputusan tidak valid") => {
                    Ok(ToolOutcome::failure(err, "INVALID_PARAMETERS"))
                }
                Err(err) => Ok(ToolOutcome::failure(err, "TASK_APPROVE_ERROR")),
            }
        }
        "goal_dispatch" => {
            let max_dispatches = map
                .get("max_dispatches")
                .and_then(Value::as_u64)
                .map(|v| v as usize);
            let svc = service::TaskManagerService::new()
                .map_err(|e| ToolOutcome::failure(e, "SERVICE_ERROR"))?;
            match svc.run_dispatch_cycle(max_dispatches) {
                Ok(val) => Ok(ToolOutcome::success(val)),
                Err(err) => Ok(ToolOutcome::failure(err, "GOAL_DISPATCH_ERROR")),
            }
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
            match svc.resume_event(event_type, goal_id, task_id, event_payload, actor) {
                Ok(resumed) => {
                    let count = resumed.len();
                    let items = serde_json::to_value(resumed)
                        .map_err(|e| ToolOutcome::failure(e.to_string(), "SERIALIZATION_ERROR"))?;
                    Ok(ToolOutcome::success(json!({
                        "count": count,
                        "resumed": items,
                    })))
                }
                Err(err) => Ok(ToolOutcome::failure(err, "TASK_RESUME_ERROR")),
            }
        }
        "orchestrator_status" => Ok(ToolOutcome::success(executor::status_report())),
        "orchestrator_preflight" => {
            let result = executor::preflight();
            if result.get("ok").and_then(Value::as_bool).unwrap_or(false) {
                Ok(ToolOutcome::success(result))
            } else {
                let dep = result
                    .get("hard_dependency")
                    .and_then(Value::as_str)
                    .unwrap_or("decision");
                Ok(ToolOutcome::failure(
                    format!("hard dependency unreachable: {dep}"),
                    "PREFLIGHT_FAILED",
                )
                .with_context(json!({"report": result})))
            }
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
            match executor::build_plan(task, tool, payload) {
                Ok(plan) => Ok(ToolOutcome::success(plan)),
                Err(err) => Ok(ToolOutcome::failure(
                    err.message,
                    if err.dependency_unavailable {
                        "PLANNING_DEPENDENCY_UNAVAILABLE"
                    } else {
                        "PLANNING_FAILED"
                    },
                )),
            }
        }
        "orchestrator_execute" => {
            let raw_steps = map
                .get("steps")
                .and_then(Value::as_array)
                .cloned()
                .unwrap_or_default();
            let task = map
                .get("task")
                .and_then(Value::as_str)
                .filter(|v| !v.trim().is_empty());
            let stop_on_failure = map
                .get("stop_on_failure")
                .and_then(Value::as_bool)
                .unwrap_or(true);

            if raw_steps.is_empty() && task.is_none() {
                return Ok(ToolOutcome::failure(
                    "Provide either `steps` or `task`",
                    "MISSING_PARAMETERS",
                ));
            }

            let steps = if !raw_steps.is_empty() {
                executor::normalize_steps(&raw_steps)
            } else {
                let task_str = task.unwrap_or_default();
                let plan = match executor::build_plan(task_str, None, None) {
                    Ok(p) => p,
                    Err(err) => {
                        return Ok(ToolOutcome::failure(
                            err.message,
                            if err.dependency_unavailable {
                                "PLANNING_DEPENDENCY_UNAVAILABLE"
                            } else {
                                "PLANNING_FAILED"
                            },
                        ));
                    }
                };
                let planned_steps = plan
                    .get("steps")
                    .and_then(Value::as_array)
                    .cloned()
                    .unwrap_or_default();
                if planned_steps.is_empty() {
                    return Ok(ToolOutcome::failure(
                        "planning produced no executable step",
                        "NO_STEP",
                    ));
                }
                planned_steps
            };

            let execution = executor::execute_steps(&steps, stop_on_failure);
            if execution
                .get("success")
                .and_then(Value::as_bool)
                .unwrap_or(false)
            {
                Ok(ToolOutcome::success(execution))
            } else {
                Ok(
                    ToolOutcome::failure("one or more steps failed", "EXECUTION_FAILED")
                        .with_context(json!({"execution": execution})),
                )
            }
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
            if result
                .get("success")
                .and_then(Value::as_bool)
                .unwrap_or(false)
            {
                Ok(ToolOutcome::success(result))
            } else {
                let err_msg = result
                    .get("error")
                    .and_then(Value::as_str)
                    .unwrap_or("delegated execution failed")
                    .to_string();
                let err_code = result
                    .get("error_code")
                    .and_then(Value::as_str)
                    .unwrap_or("EXECUTION_FAILED")
                    .to_string();
                Ok(ToolOutcome::failure(err_msg, err_code).with_context(json!({"result": result})))
            }
        }
        other => Ok(ToolOutcome::failure(
            format!("Tool '{other}' not found"),
            "TOOL_NOT_FOUND",
        )),
    }
}

pub fn orchestrator_stats(namespace: Option<&str>) -> Result<Value, String> {
    let _ = namespace;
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
