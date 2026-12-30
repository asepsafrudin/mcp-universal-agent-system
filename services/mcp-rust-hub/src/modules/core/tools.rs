//! Definisi & dispatch tool modul `core` (paritas `servers/core/tools/`).
//! Kontrak baseline beku `servers/tests/baselines/core.json` (22 tool).

use serde_json::Value;

use crate::modules::core::{
    dev_tasks, file_tools, gdrive_tools, security_tools, shell_tools, web_tools,
};
use crate::outcome::ToolOutcome;

const CORE_BASELINE: &str = include_str!("../../../../../servers/tests/baselines/core.json");

pub fn list_tools() -> Result<Vec<Value>, String> {
    let doc: Value = serde_json::from_str(CORE_BASELINE).map_err(|e| e.to_string())?;
    let tools = doc
        .get("tools")
        .and_then(Value::as_array)
        .cloned()
        .ok_or_else(|| "baseline core tidak memuat tools".to_string())?;
    Ok(tools)
}

pub fn returns_text(name: &str) -> &'static str {
    match name {
        "apply_patch" => "Dict dengan dry_run, applied, files_changed, hunks",
        "check_rate_limit" => "Dict with allowed boolean and remaining requests",
        "copy_file" => "Dict with success status and paths",
        "delete_file" => "Dict with success status",
        "gdrive_index_refresh" => {
            "JSON berisi mode, status proses, ringkasan stdout/stderr, dan durasi"
        }
        "gdrive_index_search" => {
            "JSON daftar dokumen, nomor halaman, tipe kecocokan, skor, tautan Drive, dan cuplikan"
        }
        "gdrive_ocr_refresh" => {
            "JSON ringkasan jumlah berkas diproses, dilewati, gagal, dan halaman OCR"
        }
        "gdrive_tree_refresh" => {
            "JSON berisi mode, status tiap tahap, output, dan perubahan parsial bila gagal"
        }
        "git_commit" => "Dict dengan commit_sha, branch, message, files_committed",
        "git_status" => "Dict dengan branch, ahead, behind, staged, modified, untracked, clean",
        "grep_files" => "Dict with matching files and line contents",
        "http_request" => "Dict with status, headers, content",
        "list_dir" => "Dict with directories, files, and total_items",
        "move_file" => "Dict with success status and paths",
        "read_file" => "Dict with content, path, and size",
        "run_lint" => "Dict dengan returncode, clean, stdout, stderr, truncated, elapsed_ms",
        "run_shell" => "Dict with stdout, stderr, returncode",
        "run_tests" => "Dict dengan returncode, passed_run, stdout, stderr, truncated, elapsed_ms",
        "rust_scrape_url" => {
            "Dict with title, untrusted_external markdown, status_code, and request_id"
        }
        "validate_command" => "Dict with is_valid boolean and allowed commands list",
        "validate_path" => "Dict with is_safe boolean and allowed/rejected prefixes",
        "write_file" => "Dict with success status and file info",
        _ => "",
    }
}

pub fn dispatch(name: &str, args: &Value) -> ToolOutcome {
    match name {
        "read_file" => file_tools::read_file(args),
        "write_file" => file_tools::write_file(args),
        "list_dir" => file_tools::list_dir(args),
        "copy_file" => file_tools::copy_file(args),
        "move_file" => file_tools::move_file(args),
        "delete_file" => file_tools::delete_file(args),
        "grep_files" => file_tools::grep_files(args),
        "validate_path" => security_tools::validate_path(args),
        "validate_command" => security_tools::validate_command(args),
        "check_rate_limit" => security_tools::check_rate_limit(args),
        "run_shell" => shell_tools::run_shell(args),
        "http_request" => web_tools::http_request(args),
        "rust_scrape_url" => web_tools::rust_scrape_url(args),
        "run_tests" => dev_tasks::run_tests(args),
        "run_lint" => dev_tasks::run_lint(args),
        "apply_patch" => dev_tasks::apply_patch(args),
        "git_status" => dev_tasks::git_status(args),
        "git_commit" => dev_tasks::git_commit(args),
        "gdrive_index_refresh" => gdrive_tools::gdrive_index_refresh(args),
        "gdrive_ocr_refresh" => gdrive_tools::gdrive_ocr_refresh(args),
        "gdrive_index_search" => gdrive_tools::gdrive_index_search(args),
        "gdrive_tree_refresh" => gdrive_tools::gdrive_tree_refresh(args),
        _ => ToolOutcome::failure(format!("Unknown tool: {name}"), "UNKNOWN_TOOL"),
    }
}
