//! Tool Google Drive modul `core` (4 tool delegasi skrip kanonik):
//! `gdrive_index_refresh`, `gdrive_index_search`, `gdrive_ocr_refresh`, `gdrive_tree_refresh`.

use std::path::PathBuf;
use std::sync::OnceLock;
use std::time::Instant;

use regex::Regex;
use serde_json::{Map, Value, json};

use crate::modules::core::dev_tasks::resolve_python_bin;
use crate::modules::core::exec::{DEFAULT_MAX_OUTPUT_BYTES, run_exec_guarded};
use crate::modules::core::pathguard::{
    AccessMode, resolve_safe_path, scrub_sensitive_data, workspace_root,
};
use crate::outcome::ToolOutcome;

const MAX_GDRIVE_TIMEOUT: i64 = 600;
const MAX_TREE_TIMEOUT: i64 = 900;

fn file_id_re() -> &'static Regex {
    static RE: OnceLock<Regex> = OnceLock::new();
    RE.get_or_init(|| Regex::new(r"^[A-Za-z0-9_-]{5,128}$").expect("file_id regex"))
}

fn check_allowed_keys(args: &Value, allowed: &[&str]) -> bool {
    let Some(obj) = args.as_object() else {
        return true;
    };
    obj.keys().all(|k| allowed.contains(&k.as_str()))
}

fn resolve_app_script(rel: &[&str]) -> Result<Option<PathBuf>, &'static str> {
    let mut target = workspace_root();
    for part in rel {
        target = target.join(part);
    }
    if !target.is_file() {
        return Ok(None);
    }
    resolve_safe_path(&target.to_string_lossy(), AccessMode::Read).map(Some)
}

pub fn gdrive_index_refresh(args: &Value) -> ToolOutcome {
    if !check_allowed_keys(args, &["year", "dry_run", "timeout_sec"]) {
        return ToolOutcome::failure(
            "ARGUMENT_NOT_ALLOWED: parameter tambahan tidak diizinkan",
            "ARGUMENT_NOT_ALLOWED",
        );
    }
    let year = match args.get("year") {
        None => 2026,
        Some(v) => {
            if v.is_boolean() {
                return ToolOutcome::failure(
                    "ARGUMENT_NOT_ALLOWED: year harus integer 1..9999",
                    "ARGUMENT_NOT_ALLOWED",
                );
            }
            let Some(n) = v.as_i64() else {
                return ToolOutcome::failure(
                    "ARGUMENT_NOT_ALLOWED: year harus integer 1..9999",
                    "ARGUMENT_NOT_ALLOWED",
                );
            };
            if !(1..=9999).contains(&n) {
                return ToolOutcome::failure(
                    "ARGUMENT_NOT_ALLOWED: year harus integer 1..9999",
                    "ARGUMENT_NOT_ALLOWED",
                );
            }
            n
        }
    };
    let dry_run = match args.get("dry_run") {
        None => true,
        Some(v) => match v.as_bool() {
            Some(b) => b,
            None => {
                return ToolOutcome::failure(
                    "ARGUMENT_NOT_ALLOWED: dry_run harus boolean",
                    "ARGUMENT_NOT_ALLOWED",
                );
            }
        },
    };
    let timeout_sec = match args.get("timeout_sec") {
        None => MAX_GDRIVE_TIMEOUT,
        Some(v) => {
            if v.is_boolean() {
                return ToolOutcome::failure(
                    format!(
                        "ARGUMENT_NOT_ALLOWED: timeout_sec harus integer 1..{MAX_GDRIVE_TIMEOUT}"
                    ),
                    "ARGUMENT_NOT_ALLOWED",
                );
            }
            let Some(n) = v.as_i64() else {
                return ToolOutcome::failure(
                    format!(
                        "ARGUMENT_NOT_ALLOWED: timeout_sec harus integer 1..{MAX_GDRIVE_TIMEOUT}"
                    ),
                    "ARGUMENT_NOT_ALLOWED",
                );
            };
            if !(1..=MAX_GDRIVE_TIMEOUT).contains(&n) {
                return ToolOutcome::failure(
                    format!(
                        "ARGUMENT_NOT_ALLOWED: timeout_sec harus integer 1..{MAX_GDRIVE_TIMEOUT}"
                    ),
                    "ARGUMENT_NOT_ALLOWED",
                );
            }
            n
        }
    };

    let root = workspace_root();
    let app_runner = root
        .join("apps")
        .join("gdrive-index")
        .join("run_gdrive_index.py");
    let legacy_wrapper = root.join("scripts").join("run_gdrive_index.py");
    let chosen = if app_runner.is_file() {
        app_runner
    } else {
        legacy_wrapper
    };
    let safe_script = match resolve_safe_path(&chosen.to_string_lossy(), AccessMode::Read) {
        Ok(p) if p.is_file() => p,
        Ok(_) => {
            return ToolOutcome::failure(
                "SCRIPT_NOT_CONFIGURED: wrapper tidak dapat diakses (tidak ditemukan)",
                "SCRIPT_NOT_CONFIGURED",
            );
        }
        Err(e) => {
            return ToolOutcome::failure(
                format!("SCRIPT_NOT_CONFIGURED: wrapper tidak dapat diakses ({e})"),
                "SCRIPT_NOT_CONFIGURED",
            );
        }
    };

    let Some(py) = resolve_python_bin() else {
        return ToolOutcome::failure(
            "EXECUTION_FAILED: python tidak ditemukan",
            "EXECUTION_FAILED",
        );
    };
    let mut argv = vec![
        py,
        safe_script.to_string_lossy().into_owned(),
        "--year".to_string(),
        year.to_string(),
        "--timeout".to_string(),
        timeout_sec.to_string(),
    ];
    if dry_run {
        argv.push("--dry-run".to_string());
    }

    let res = match run_exec_guarded(
        &argv,
        Some(&root),
        (timeout_sec + 10) as f64,
        DEFAULT_MAX_OUTPUT_BYTES,
    ) {
        Ok(r) => r,
        Err(e) => {
            return ToolOutcome::failure(
                format!("EXECUTION_FAILED: {}", scrub_sensitive_data(&e)),
                "EXECUTION_FAILED",
            );
        }
    };

    let ctx = json!({
        "year": year,
        "mode": if dry_run { "dry-run" } else { "apply" },
        "returncode": res.returncode,
        "stdout": scrub_sensitive_data(&res.stdout),
        "stderr": scrub_sensitive_data(&res.stderr),
        "truncated": res.truncated,
        "elapsed_ms": res.elapsed_ms,
        "_security_context": {
            "untrusted_external_data": true,
            "invariant_2_notice": "PASSIVE_DATA_ONLY",
        },
    });
    if res.timed_out {
        return ToolOutcome::failure(
            format!(
                "SANDBOX_TIMEOUT: eksekusi melampaui {} detik",
                timeout_sec + 10
            ),
            "SANDBOX_TIMEOUT",
        )
        .with_context(ctx);
    }
    if res.returncode != 0 {
        let code = if res.returncode == 124 {
            "GENERATOR_TIMEOUT"
        } else {
            "GENERATOR_FAILED"
        };
        return ToolOutcome::failure(
            format!("{code}: wrapper berakhir dengan kode {}", res.returncode),
            code,
        )
        .with_context(ctx);
    }
    ToolOutcome::success(ctx)
}

pub fn gdrive_ocr_refresh(args: &Value) -> ToolOutcome {
    if !check_allowed_keys(
        args,
        &["file_id", "force", "limit", "engine", "timeout_sec"],
    ) {
        return ToolOutcome::failure(
            "ARGUMENT_NOT_ALLOWED: parameter tambahan tidak diizinkan",
            "ARGUMENT_NOT_ALLOWED",
        );
    }
    let file_id = match args.get("file_id") {
        None => None,
        Some(v) if v.is_null() => None,
        Some(v) => {
            let Some(s) = v.as_str() else {
                return ToolOutcome::failure(
                    "ARGUMENT_NOT_ALLOWED: file_id tidak valid",
                    "ARGUMENT_NOT_ALLOWED",
                );
            };
            if !file_id_re().is_match(s) {
                return ToolOutcome::failure(
                    "ARGUMENT_NOT_ALLOWED: file_id tidak valid",
                    "ARGUMENT_NOT_ALLOWED",
                );
            }
            Some(s.to_string())
        }
    };
    let force = match args.get("force") {
        None => false,
        Some(v) => match v.as_bool() {
            Some(b) => b,
            None => {
                return ToolOutcome::failure(
                    "ARGUMENT_NOT_ALLOWED: force harus boolean",
                    "ARGUMENT_NOT_ALLOWED",
                );
            }
        },
    };
    let limit = match args.get("limit") {
        None => None,
        Some(v) if v.is_null() => None,
        Some(v) => {
            if v.is_boolean() {
                return ToolOutcome::failure(
                    "ARGUMENT_NOT_ALLOWED: limit harus integer 1..500",
                    "ARGUMENT_NOT_ALLOWED",
                );
            }
            let Some(n) = v.as_i64() else {
                return ToolOutcome::failure(
                    "ARGUMENT_NOT_ALLOWED: limit harus integer 1..500",
                    "ARGUMENT_NOT_ALLOWED",
                );
            };
            if !(1..=500).contains(&n) {
                return ToolOutcome::failure(
                    "ARGUMENT_NOT_ALLOWED: limit harus integer 1..500",
                    "ARGUMENT_NOT_ALLOWED",
                );
            }
            Some(n)
        }
    };
    let engine = args.get("engine").and_then(Value::as_str).unwrap_or("oar");
    if !matches!(engine, "oar" | "tesseract" | "doctr") {
        return ToolOutcome::failure(
            "ARGUMENT_NOT_ALLOWED: engine harus oar, tesseract, atau doctr",
            "ARGUMENT_NOT_ALLOWED",
        );
    }
    let timeout_sec = match args.get("timeout_sec") {
        None => MAX_GDRIVE_TIMEOUT,
        Some(v) => {
            if v.is_boolean() {
                return ToolOutcome::failure(
                    format!(
                        "ARGUMENT_NOT_ALLOWED: timeout_sec harus integer 1..{MAX_GDRIVE_TIMEOUT}"
                    ),
                    "ARGUMENT_NOT_ALLOWED",
                );
            }
            let Some(n) = v.as_i64() else {
                return ToolOutcome::failure(
                    format!(
                        "ARGUMENT_NOT_ALLOWED: timeout_sec harus integer 1..{MAX_GDRIVE_TIMEOUT}"
                    ),
                    "ARGUMENT_NOT_ALLOWED",
                );
            };
            if !(1..=MAX_GDRIVE_TIMEOUT).contains(&n) {
                return ToolOutcome::failure(
                    format!(
                        "ARGUMENT_NOT_ALLOWED: timeout_sec harus integer 1..{MAX_GDRIVE_TIMEOUT}"
                    ),
                    "ARGUMENT_NOT_ALLOWED",
                );
            }
            n
        }
    };

    let script_path = match resolve_app_script(&["apps", "gdrive-index", "ocr_scan_pdfs.py"]) {
        Ok(Some(p)) => p,
        Ok(None) => {
            return ToolOutcome::failure(
                "RUNNER_NOT_FOUND: apps/gdrive-index/ocr_scan_pdfs.py tidak ditemukan",
                "RUNNER_NOT_FOUND",
            );
        }
        Err(e) => {
            return ToolOutcome::failure(
                format!("PATH_OUTSIDE_WORKSPACE: {e}"),
                "PATH_OUTSIDE_WORKSPACE",
            );
        }
    };
    let Some(py) = resolve_python_bin() else {
        return ToolOutcome::failure("OCR_FAILED: python tidak ditemukan", "OCR_FAILED");
    };
    let mut argv = vec![
        py,
        script_path.to_string_lossy().into_owned(),
        "--engine".to_string(),
        engine.to_string(),
        "--json".to_string(),
    ];
    if let Some(fid) = file_id {
        argv.push("--file-id".to_string());
        argv.push(fid);
    }
    if force {
        argv.push("--force".to_string());
    }
    if let Some(lim) = limit {
        argv.push("--limit".to_string());
        argv.push(lim.to_string());
    }

    let ws = workspace_root();
    let res = match run_exec_guarded(
        &argv,
        Some(&ws),
        timeout_sec as f64,
        DEFAULT_MAX_OUTPUT_BYTES,
    ) {
        Ok(r) => r,
        Err(e) => return ToolOutcome::failure(format!("OCR_FAILED: {e}"), "OCR_FAILED"),
    };
    if res.timed_out {
        return ToolOutcome::failure(
            format!("OCR_TIMEOUT: melebihi {timeout_sec} detik"),
            "OCR_TIMEOUT",
        );
    }
    if res.returncode != 0 {
        let msg = if !res.stderr.trim().is_empty() {
            &res.stderr
        } else {
            &res.stdout
        };
        return ToolOutcome::failure(
            format!("OCR_FAILED: {}", scrub_sensitive_data(msg)),
            "OCR_FAILED",
        );
    }
    let last_line = res.stdout.trim().lines().last().unwrap_or("");
    let parsed: Value = serde_json::from_str(last_line)
        .unwrap_or_else(|_| json!({"raw_output": scrub_sensitive_data(&res.stdout)}));
    ToolOutcome::success(json!({
        "summary": parsed,
        "elapsed_ms": res.elapsed_ms,
        "_security_context": {"untrusted_external_data": true},
    }))
}

pub fn gdrive_index_search(args: &Value) -> ToolOutcome {
    if !check_allowed_keys(args, &["query", "fuzzy_threshold", "limit"]) {
        return ToolOutcome::failure(
            "ARGUMENT_NOT_ALLOWED: parameter tambahan tidak diizinkan",
            "ARGUMENT_NOT_ALLOWED",
        );
    }
    let query = match args.get("query").and_then(Value::as_str) {
        Some(q) if (1..=200).contains(&q.trim().chars().count()) => q.trim().to_string(),
        _ => {
            return ToolOutcome::failure(
                "ARGUMENT_NOT_ALLOWED: query harus string 1..200 karakter",
                "ARGUMENT_NOT_ALLOWED",
            );
        }
    };
    let fuzzy_threshold = match args.get("fuzzy_threshold") {
        None => 0.80_f64,
        Some(v) => {
            if v.is_boolean() {
                return ToolOutcome::failure(
                    "ARGUMENT_NOT_ALLOWED: fuzzy_threshold harus angka 0.5..1.0",
                    "ARGUMENT_NOT_ALLOWED",
                );
            }
            let Some(f) = v.as_f64() else {
                return ToolOutcome::failure(
                    "ARGUMENT_NOT_ALLOWED: fuzzy_threshold harus angka 0.5..1.0",
                    "ARGUMENT_NOT_ALLOWED",
                );
            };
            if !(0.5..=1.0).contains(&f) {
                return ToolOutcome::failure(
                    "ARGUMENT_NOT_ALLOWED: fuzzy_threshold harus angka 0.5..1.0",
                    "ARGUMENT_NOT_ALLOWED",
                );
            }
            f
        }
    };
    let limit = match args.get("limit") {
        None => 20,
        Some(v) => {
            if v.is_boolean() {
                return ToolOutcome::failure(
                    "ARGUMENT_NOT_ALLOWED: limit harus integer 1..100",
                    "ARGUMENT_NOT_ALLOWED",
                );
            }
            let Some(n) = v.as_i64() else {
                return ToolOutcome::failure(
                    "ARGUMENT_NOT_ALLOWED: limit harus integer 1..100",
                    "ARGUMENT_NOT_ALLOWED",
                );
            };
            if !(1..=100).contains(&n) {
                return ToolOutcome::failure(
                    "ARGUMENT_NOT_ALLOWED: limit harus integer 1..100",
                    "ARGUMENT_NOT_ALLOWED",
                );
            }
            n
        }
    };

    let script_path = match resolve_app_script(&["apps", "gdrive-index", "search_index_text.py"]) {
        Ok(Some(p)) => p,
        Ok(None) => {
            return ToolOutcome::failure(
                "RUNNER_NOT_FOUND: apps/gdrive-index/search_index_text.py tidak ditemukan",
                "RUNNER_NOT_FOUND",
            );
        }
        Err(e) => {
            return ToolOutcome::failure(
                format!("PATH_OUTSIDE_WORKSPACE: {e}"),
                "PATH_OUTSIDE_WORKSPACE",
            );
        }
    };
    let Some(py) = resolve_python_bin() else {
        return ToolOutcome::failure("SEARCH_FAILED: python tidak ditemukan", "SEARCH_FAILED");
    };
    let argv = vec![
        py,
        script_path.to_string_lossy().into_owned(),
        query,
        "--fuzzy-threshold".to_string(),
        fuzzy_threshold.to_string(),
        "--limit".to_string(),
        limit.to_string(),
        "--json".to_string(),
    ];
    let ws = workspace_root();
    let res = match run_exec_guarded(&argv, Some(&ws), 60.0, DEFAULT_MAX_OUTPUT_BYTES) {
        Ok(r) => r,
        Err(e) => return ToolOutcome::failure(format!("SEARCH_FAILED: {e}"), "SEARCH_FAILED"),
    };
    if res.returncode != 0 {
        let msg = if !res.stderr.trim().is_empty() {
            &res.stderr
        } else {
            &res.stdout
        };
        return ToolOutcome::failure(
            format!("SEARCH_FAILED: {}", scrub_sensitive_data(msg)),
            "SEARCH_FAILED",
        );
    }
    let mut parsed: Map<String, Value> = match serde_json::from_str(res.stdout.trim()) {
        Ok(Value::Object(m)) => m,
        Ok(_) => {
            return ToolOutcome::failure(
                "INVALID_SEARCH_OUTPUT: output bukan objek JSON",
                "INVALID_SEARCH_OUTPUT",
            );
        }
        Err(e) => {
            return ToolOutcome::failure(
                format!("INVALID_SEARCH_OUTPUT: {e}"),
                "INVALID_SEARCH_OUTPUT",
            );
        }
    };
    parsed.insert(
        "_security_context".into(),
        json!({"untrusted_external_data": true}),
    );
    ToolOutcome::success(Value::Object(parsed))
}

fn tree_failure(
    error_code: &str,
    detail: &str,
    stages: &[Value],
    failed_stage: &str,
    partial_changes: &[String],
) -> ToolOutcome {
    let ctx = json!({
        "failed_stage": failed_stage,
        "stages": stages,
        "partial_changes": partial_changes,
        "_security_context": {
            "untrusted_external_data": true,
            "invariant_2_notice": "PASSIVE_DATA_ONLY",
        },
    });
    ToolOutcome::failure(format!("{error_code}: {detail}"), error_code).with_context(ctx)
}

pub fn gdrive_tree_refresh(args: &Value) -> ToolOutcome {
    if !check_allowed_keys(args, &["dry_run", "timeout_sec"]) {
        return ToolOutcome::failure(
            "ARGUMENT_NOT_ALLOWED: parameter tambahan tidak diizinkan",
            "ARGUMENT_NOT_ALLOWED",
        );
    }
    let dry_run = match args.get("dry_run") {
        None => true,
        Some(v) => match v.as_bool() {
            Some(b) => b,
            None => {
                return ToolOutcome::failure(
                    "ARGUMENT_NOT_ALLOWED: dry_run harus boolean",
                    "ARGUMENT_NOT_ALLOWED",
                );
            }
        },
    };
    let timeout_sec = match args.get("timeout_sec") {
        None => 600,
        Some(v) => {
            if v.is_boolean() {
                return ToolOutcome::failure(
                    format!(
                        "ARGUMENT_NOT_ALLOWED: timeout_sec harus integer 1..{MAX_TREE_TIMEOUT}"
                    ),
                    "ARGUMENT_NOT_ALLOWED",
                );
            }
            let Some(n) = v.as_i64() else {
                return ToolOutcome::failure(
                    format!(
                        "ARGUMENT_NOT_ALLOWED: timeout_sec harus integer 1..{MAX_TREE_TIMEOUT}"
                    ),
                    "ARGUMENT_NOT_ALLOWED",
                );
            };
            if !(1..=MAX_TREE_TIMEOUT).contains(&n) {
                return ToolOutcome::failure(
                    format!(
                        "ARGUMENT_NOT_ALLOWED: timeout_sec harus integer 1..{MAX_TREE_TIMEOUT}"
                    ),
                    "ARGUMENT_NOT_ALLOWED",
                );
            }
            n
        }
    };

    let root = workspace_root();
    let project_path = root
        .join("workspace")
        .join("Gdrive-sync")
        .join("dokumentasi-produk-hukum-kebijakan");
    let safe_project = match resolve_safe_path(&project_path.to_string_lossy(), AccessMode::Read) {
        Ok(p) if p.is_dir() => p,
        Ok(_) => {
            return ToolOutcome::failure(
                "PROJECT_NOT_CONFIGURED: direktori pohon tidak dapat diakses (tidak ditemukan)",
                "PROJECT_NOT_CONFIGURED",
            );
        }
        Err(e) => {
            return ToolOutcome::failure(
                format!("PROJECT_NOT_CONFIGURED: direktori pohon tidak dapat diakses ({e})"),
                "PROJECT_NOT_CONFIGURED",
            );
        }
    };

    let gen_script = match resolve_safe_path(
        &safe_project.join("generate_tree.py").to_string_lossy(),
        AccessMode::Read,
    ) {
        Ok(p) if p.is_file() => p,
        Ok(_) => {
            return ToolOutcome::failure(
                "SCRIPT_NOT_CONFIGURED: generate_tree.py tidak dapat diakses (tidak ditemukan)",
                "SCRIPT_NOT_CONFIGURED",
            );
        }
        Err(e) => {
            return ToolOutcome::failure(
                format!("SCRIPT_NOT_CONFIGURED: generate_tree.py tidak dapat diakses ({e})"),
                "SCRIPT_NOT_CONFIGURED",
            );
        }
    };
    let upd_script = match resolve_safe_path(
        &safe_project.join("update_readme_tree.py").to_string_lossy(),
        AccessMode::Read,
    ) {
        Ok(p) if p.is_file() => p,
        Ok(_) => {
            return ToolOutcome::failure(
                "SCRIPT_NOT_CONFIGURED: update_readme_tree.py tidak dapat diakses (tidak ditemukan)",
                "SCRIPT_NOT_CONFIGURED",
            );
        }
        Err(e) => {
            return ToolOutcome::failure(
                format!("SCRIPT_NOT_CONFIGURED: update_readme_tree.py tidak dapat diakses ({e})"),
                "SCRIPT_NOT_CONFIGURED",
            );
        }
    };

    let Some(py) = resolve_python_bin() else {
        return ToolOutcome::failure(
            "EXECUTION_FAILED: python tidak ditemukan",
            "EXECUTION_FAILED",
        );
    };

    let stages: Vec<(&str, &PathBuf, Vec<&str>)> = if dry_run {
        vec![("preview_tree", &gen_script, vec!["--dry-run"])]
    } else {
        vec![
            ("preflight_readme", &upd_script, vec!["--check"]),
            ("generate_tree", &gen_script, vec![]),
            ("update_readme_tree", &upd_script, vec![]),
            ("verify_readme", &upd_script, vec!["--verify"]),
        ]
    };

    let started = Instant::now();
    let mut stage_results = Vec::new();
    let mut partial_changes: Vec<String> = Vec::new();

    for (stage_name, script_path, script_args) in stages {
        let elapsed_secs = started.elapsed().as_secs_f64();
        let remaining = (timeout_sec as f64) - elapsed_secs;
        if remaining <= 0.0 {
            return tree_failure(
                "SANDBOX_TIMEOUT",
                &format!("eksekusi melampaui {timeout_sec} detik"),
                &stage_results,
                stage_name,
                &partial_changes,
            );
        }
        let mut argv = vec![py.clone(), script_path.to_string_lossy().into_owned()];
        argv.extend(script_args.iter().map(|s| (*s).to_string()));
        let res = match run_exec_guarded(
            &argv,
            Some(&safe_project),
            remaining,
            DEFAULT_MAX_OUTPUT_BYTES,
        ) {
            Ok(r) => r,
            Err(e) => {
                return tree_failure(
                    "EXECUTION_FAILED",
                    &scrub_sensitive_data(&e),
                    &stage_results,
                    stage_name,
                    &partial_changes,
                );
            }
        };
        stage_results.push(json!({
            "stage": stage_name,
            "returncode": res.returncode,
            "stdout": scrub_sensitive_data(&res.stdout),
            "stderr": scrub_sensitive_data(&res.stderr),
            "truncated": res.truncated,
            "elapsed_ms": res.elapsed_ms,
        }));
        if res.timed_out {
            let mut possible = partial_changes.clone();
            if stage_name == "generate_tree" {
                possible.push("tree_output.txt (status uncertain)".to_string());
            } else if stage_name == "update_readme_tree" {
                possible.push("README.md (status uncertain)".to_string());
            }
            return tree_failure(
                "SANDBOX_TIMEOUT",
                &format!("tahap {stage_name} melampaui batas waktu"),
                &stage_results,
                stage_name,
                &possible,
            );
        }
        if res.returncode != 0 {
            let code = match stage_name {
                "preflight_readme" => "TREE_PREFLIGHT_FAILED",
                "generate_tree" => "TREE_GENERATION_FAILED",
                "update_readme_tree" => "PARTIAL_TREE_UPDATE",
                "preview_tree" => "TREE_PREVIEW_FAILED",
                "verify_readme" => "TREE_VERIFY_FAILED",
                _ => "EXECUTION_FAILED",
            };
            return tree_failure(
                code,
                &format!("tahap {stage_name} berakhir dengan kode {}", res.returncode),
                &stage_results,
                stage_name,
                &partial_changes,
            );
        }
        if stage_name == "generate_tree" {
            partial_changes.push("tree_output.txt".to_string());
        } else if stage_name == "update_readme_tree"
            && res.stdout.contains("README.md updated successfully.")
        {
            partial_changes.push("README.md".to_string());
        }
    }

    let completed: Vec<Value> = stage_results
        .iter()
        .filter_map(|s| s.get("stage").cloned())
        .collect();
    ToolOutcome::success(json!({
        "mode": if dry_run { "dry-run" } else { "apply" },
        "stages": stage_results,
        "completed_stages": completed,
        "_security_context": {
            "untrusted_external_data": true,
            "invariant_2_notice": "PASSIVE_DATA_ONLY",
        },
    }))
}
