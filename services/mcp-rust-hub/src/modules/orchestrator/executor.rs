//! Task executor for the Orchestrator.

use std::collections::HashMap;
use std::time::Instant;

use serde_json::{Value, json};

use crate::modules::orchestrator::client;
use crate::modules::orchestrator::config;

/// Produce an execution plan for a task.
pub fn build_plan(
    task: &str,
    tool: Option<&str>,
    payload: Option<&Value>,
) -> Result<Value, String> {
    let started = Instant::now();
    let decision = client::route_task(task, None).map_err(|e| e.to_string())?;

    let routing = decision
        .get("routing")
        .and_then(Value::as_object)
        .cloned()
        .unwrap_or_default();
    let target = routing
        .get("target_server")
        .and_then(Value::as_str)
        .unwrap_or("core")
        .to_string();
    let suggested = decision
        .get("suggested_tools")
        .and_then(Value::as_array)
        .cloned()
        .unwrap_or_default();
    let chosen_tool = tool.map(str::to_string).or_else(|| {
        suggested
            .first()
            .and_then(Value::as_str)
            .map(str::to_string)
    });
    let chain: Vec<String> = decision
        .get("fallback_chain")
        .and_then(Value::as_array)
        .map(|arr| {
            arr.iter()
                .filter_map(|c| c.get("server").and_then(Value::as_str).map(str::to_string))
                .collect()
        })
        .unwrap_or_else(|| vec![target.clone()]);

    let step = json!({
        "id": "step-1",
        "server": target,
        "tool": chosen_tool,
        "payload": payload.unwrap_or(&json!({})),
        "depends_on": [],
        "fallback_chain": chain,
        "risk_level": decision.get("risk_level"),
        "requires_human_review": decision.get("requires_human_review"),
    });

    Ok(json!({
        "success": true,
        "task": task,
        "steps": if chosen_tool.is_some() { vec![step] } else { vec![] },
        "planning_ms": started.elapsed().as_millis(),
        "planning_source": "decision_server:decision_classify",
        "decision": {
            "target_server": target,
            "confidence": routing.get("confidence"),
            "low_confidence": routing.get("low_confidence"),
            "engine": routing.get("engine"),
            "degraded": routing.get("degraded"),
            "risk_level": decision.get("risk_level"),
            "priority_band": decision.get("priority_band"),
            "requires_human_review": decision.get("requires_human_review"),
            "review_reasons": decision.get("review_reasons"),
        },
        "notes": if chosen_tool.is_none() {
            vec!["no tool suggested by the decision server; supply `tool` explicitly"]
        } else {
            vec![]
        },
    }))
}

/// Execute a single plan step with retries and server fallback.
fn execute_step(step: &Value) -> Value {
    let server = step
        .get("server")
        .and_then(Value::as_str)
        .unwrap_or("core")
        .to_string();
    let tool = match step.get("tool").and_then(Value::as_str) {
        Some(t) => t.to_string(),
        None => {
            return json!({
                "step_id": step.get("id"),
                "ok": false,
                "error": "step has no tool to execute",
                "error_code": "missing_tool",
                "attempts": [],
            });
        }
    };
    let payload = step.get("payload").cloned().unwrap_or(json!({}));
    let chain: Vec<String> = step
        .get("fallback_chain")
        .and_then(Value::as_array)
        .map(|arr| {
            arr.iter()
                .filter_map(|c| c.as_str().map(str::to_string))
                .collect()
        })
        .unwrap_or_else(|| vec![server.clone()]);

    let primary_idempotent = client::is_idempotent(&server, &tool, None);
    let max_attempts = if primary_idempotent {
        config::max_retries()
    } else {
        1
    };

    let mut attempts = Vec::new();
    let started = Instant::now();

    // 1) Retry the primary only when its tool definition guarantees idempotency.
    for attempt in 1..=max_attempts {
        let _attempt_started = Instant::now();
        let result = match client::call_tool(&server, &tool, Some(&payload), None) {
            Ok(r) => r,
            Err(e) => {
                attempts.push(json!({
                    "server": server, "tool": tool, "attempt": attempt,
                    "ok": false, "error_code": "network_error", "error": e.to_string(),
                }));
                continue;
            }
        };
        attempts.push(json!({
            "server": server, "tool": tool, "attempt": attempt,
            "ok": result.ok, "error_code": result.error_code, "error": result.error,
        }));
        if result.ok {
            let step_out = json!({
                "step_id": step.get("id"),
                "ok": true,
                "server": server,
                "tool": tool,
                "data": result.data,
                "used_fallback": false,
                "attempts": attempts,
                "elapsed_ms": started.elapsed().as_millis(),
            });
            return step_out;
        }
        if matches!(
            result.error_code.as_deref(),
            Some("TOOL_NOT_FOUND" | "MISSING_PARAMETERS" | "UNKNOWN_TOOL")
        ) {
            break;
        }
    }

    // 2) Fallback is allowed only when both definitions explicitly permit replay.
    if primary_idempotent {
        for fallback in &chain {
            if fallback == &server || !client::is_idempotent(fallback, &tool, None) {
                continue;
            }
            let _attempt_started = Instant::now();
            let result = match client::call_tool(fallback, &tool, Some(&payload), None) {
                Ok(r) => r,
                Err(e) => {
                    attempts.push(json!({
                        "server": fallback, "tool": tool, "attempt": "fallback",
                        "ok": false, "error_code": "network_error", "error": e.to_string(),
                    }));
                    continue;
                }
            };
            attempts.push(json!({
                "server": fallback, "tool": tool, "attempt": "fallback",
                "ok": result.ok, "error_code": result.error_code, "error": result.error,
            }));
            if result.ok {
                let step_out = json!({
                    "step_id": step.get("id"),
                    "ok": true,
                    "server": fallback,
                    "tool": tool,
                    "data": result.data,
                    "used_fallback": true,
                    "attempts": attempts,
                    "elapsed_ms": started.elapsed().as_millis(),
                });
                return step_out;
            }
        }
    }

    json!({
        "step_id": step.get("id"),
        "ok": false,
        "server": server,
        "tool": tool,
        "error": "all attempts failed (primary + fallback chain)",
        "error_code": "EXECUTION_FAILED",
        "attempts": attempts,
        "elapsed_ms": started.elapsed().as_millis(),
    })
}

/// Execute plan steps in order, aggregating results.
pub fn execute_steps(steps: &[Value], stop_on_failure: bool) -> Value {
    let started = Instant::now();
    let mut results = Vec::new();

    for step in steps {
        let result = execute_step(step);
        let ok = result.get("ok").and_then(Value::as_bool).unwrap_or(false);
        results.push(result);
        if !ok && stop_on_failure {
            break;
        }
    }

    let succeeded = results
        .iter()
        .filter(|r| r.get("ok").and_then(Value::as_bool).unwrap_or(false))
        .count();
    let failed = results.len() - succeeded;

    json!({
        "success": failed == 0 && results.len() == steps.len(),
        "steps_total": steps.len(),
        "steps_executed": results.len(),
        "steps_succeeded": succeeded,
        "steps_failed": failed,
        "results": results,
        "elapsed_ms": started.elapsed().as_millis(),
    })
}

/// One-shot: classify the task, then execute the chosen tool.
pub fn run_task(task: &str, tool: Option<&str>, payload: Option<&Value>) -> Value {
    let plan = match build_plan(task, tool, payload) {
        Ok(p) => p,
        Err(e) => {
            return json!({
                "success": false,
                "task": task,
                "plan": Value::Null,
                "error": e,
                "error_code": "PLANNING_FAILED",
            });
        }
    };

    let steps = plan
        .get("steps")
        .and_then(Value::as_array)
        .cloned()
        .unwrap_or_default();
    if steps.is_empty() {
        return json!({
            "success": false,
            "task": task,
            "plan": plan,
            "error": "no executable step could be planned; specify `tool` explicitly",
            "error_code": "NO_STEP",
        });
    }

    let execution = execute_steps(&steps, true);
    json!({
        "success": execution.get("success"),
        "task": task,
        "plan": plan,
        "execution": execution,
    })
}

/// Startup dependency check (fail-fast reporting).
pub fn preflight() -> Value {
    let statuses = client::all_status(None);
    let by_name: HashMap<String, Value> = statuses
        .into_iter()
        .filter_map(|s| {
            s.get("server")
                .and_then(Value::as_str)
                .map(str::to_string)
                .map(|n| (n, s))
        })
        .collect();

    let dependency = config::PLANNING_DEPENDENCY;
    let planning_ok = by_name
        .get(dependency)
        .and_then(|s| s.get("reachable").and_then(Value::as_bool))
        .unwrap_or(false);

    let reachable: Vec<String> = by_name
        .iter()
        .filter_map(|(name, s)| {
            s.get("reachable")
                .and_then(Value::as_bool)
                .filter(|&b| b)
                .map(|_| name.clone())
        })
        .collect();
    let unreachable: Vec<String> = by_name
        .iter()
        .filter_map(|(name, s)| {
            s.get("reachable")
                .and_then(Value::as_bool)
                .filter(|&b| !b)
                .map(|_| name.clone())
        })
        .collect();

    json!({
        "ok": planning_ok,
        "hard_dependency": dependency,
        "hard_dependency_reachable": planning_ok,
        "reachable_servers": reachable,
        "unreachable_servers": unreachable,
        "details": by_name.values().cloned().collect::<Vec<_>>(),
        "note": "Planning requires the Decision Server. Without it, build_plan raises rather than inventing a route.",
    })
}
