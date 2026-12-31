//! Delegasi D3 terkontrol untuk generator/auditor `servers/office/tools`
//! (python-docx, docxtpl, openpyxl, slide_engine, diagram-worker, PUU PG).

use serde_json::Value;

use crate::modules::core::dev_tasks::resolve_python_bin;
use crate::modules::core::exec::{DEFAULT_MAX_OUTPUT_BYTES, run_exec_guarded};
use crate::modules::core::pathguard::{scrub_sensitive_data, workspace_root};
use crate::outcome::ToolOutcome;

pub fn invoke_office_tool(tool_name: &str, args: &Value) -> ToolOutcome {
    let Some(py) = resolve_python_bin() else {
        return ToolOutcome::failure("Python runtime tidak ditemukan", "OFFICE_UNAVAILABLE");
    };
    let ws = workspace_root();
    let script = r#"
import asyncio, json, sys
from servers.base import discover_tools, tool_registry
from servers.office.main import TOOL_MODULES

name = sys.argv[1]
payload = json.loads(sys.argv[2])

async def _run():
    await discover_tools(TOOL_MODULES)
    tool = tool_registry.get_tool(name)
    if tool is None:
        return {"success": False, "error": f"Unknown tool: {name}", "error_code": "UNKNOWN_TOOL"}
    res = await tool.execute(payload)
    return {
        "success": bool(res.success),
        "data": res.data,
        "error": res.error,
        "error_code": res.error_code,
        "context": res.context,
    }

print(json.dumps(asyncio.run(_run()), default=str))
"#;
    let payload_str = args.to_string();
    let argv = vec![
        py,
        "-c".to_string(),
        script.to_string(),
        tool_name.to_string(),
        payload_str,
    ];
    let exec_res = match run_exec_guarded(&argv, Some(&ws), 120.0, DEFAULT_MAX_OUTPUT_BYTES) {
        Ok(r) => r,
        Err(e) => return ToolOutcome::failure(scrub_sensitive_data(&e), "OFFICE_EXEC_ERROR"),
    };
    if exec_res.timed_out {
        return ToolOutcome::failure("Timeout menjalankan tool office", "SANDBOX_TIMEOUT");
    }
    if exec_res.returncode != 0 {
        let msg = if !exec_res.stderr.trim().is_empty() {
            &exec_res.stderr
        } else {
            &exec_res.stdout
        };
        return ToolOutcome::failure(scrub_sensitive_data(msg), "OFFICE_EXEC_ERROR");
    }
    let last_line = exec_res.stdout.trim().lines().last().unwrap_or("{}");
    let Ok(val) = serde_json::from_str::<Value>(last_line) else {
        return ToolOutcome::failure("Output office tidak valid JSON", "OFFICE_OUTPUT_ERROR");
    };
    if val.get("success").and_then(Value::as_bool).unwrap_or(false) {
        let mut out = ToolOutcome::success(val.get("data").cloned().unwrap_or(Value::Null));
        if let Some(ctx) = val.get("context").filter(|v| !v.is_null()) {
            out = out.with_context(ctx.clone());
        }
        out
    } else {
        let err = val
            .get("error")
            .and_then(Value::as_str)
            .unwrap_or("Office tool failed");
        let code = val
            .get("error_code")
            .and_then(Value::as_str)
            .unwrap_or("OFFICE_ERROR");
        ToolOutcome::failure(scrub_sensitive_data(err), code)
    }
}
