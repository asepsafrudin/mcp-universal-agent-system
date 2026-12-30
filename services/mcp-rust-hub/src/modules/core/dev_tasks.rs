//! Perkakas siklus koding terproteksi modul `core`:
//! `run_tests`, `run_lint`, `apply_patch`, `git_status`, `git_commit`.
//! Paritas `servers/core/tools/dev_tasks.py`.

use std::fs::{self, OpenOptions};
use std::io::Write;
use std::path::{Component, Path, PathBuf};
use std::sync::OnceLock;
use std::time::{SystemTime, UNIX_EPOCH};

use chrono::Utc;
use regex::Regex;
use serde_json::{Value, json};

use crate::modules::core::exec::{DEFAULT_MAX_OUTPUT_BYTES, run_exec_guarded};
use crate::modules::core::pathguard::{
    AccessMode, coerce_bool, resolve_safe_path, scrub_sensitive_data, workspace_root,
};
use crate::modules::core::shell_tools::find_in_path;
use crate::outcome::ToolOutcome;

const MAX_DEV_TIMEOUT: i64 = 300;
const MAX_TARGETS: usize = 50;
const MAX_PATCH_BYTES: usize = 262_144;
const MAX_PATCH_FILES: usize = 20;
const MAX_COMMIT_PATHS: usize = 50;

fn keyword_re() -> &'static Regex {
    static RE: OnceLock<Regex> = OnceLock::new();
    RE.get_or_init(|| Regex::new(r"^[A-Za-z0-9_ ()\[\].-]{1,120}$").expect("keyword regex"))
}

fn nodeid_rest_re() -> &'static Regex {
    static RE: OnceLock<Regex> = OnceLock::new();
    RE.get_or_init(|| Regex::new(r"^[A-Za-z0-9_:\[\].-]{1,200}$").expect("nodeid regex"))
}

fn hunk_re() -> &'static Regex {
    static RE: OnceLock<Regex> = OnceLock::new();
    RE.get_or_init(|| {
        Regex::new(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@").expect("hunk regex")
    })
}

fn commit_msg_re() -> &'static Regex {
    static RE: OnceLock<Regex> = OnceLock::new();
    RE.get_or_init(|| {
        Regex::new(
            r"^(feat|fix|docs|test|refactor|chore|perf|ci|build|security)\([a-z0-9._/-]+\): .{5,120}$",
        )
        .expect("commit msg regex")
    })
}

fn ahead_re() -> &'static Regex {
    static RE: OnceLock<Regex> = OnceLock::new();
    RE.get_or_init(|| Regex::new(r"\bahead (\d+)\b").expect("ahead regex"))
}

fn behind_re() -> &'static Regex {
    static RE: OnceLock<Regex> = OnceLock::new();
    RE.get_or_init(|| Regex::new(r"\bbehind (\d+)\b").expect("behind regex"))
}

pub fn resolve_python_bin() -> Option<String> {
    if let Ok(custom) = std::env::var("MCP_PYTHON_BIN") {
        let p = custom.trim();
        if !p.is_empty() && Path::new(p).is_file() {
            return Some(p.to_string());
        }
    }
    let venv_py = workspace_root().join(".venv").join("bin").join("python");
    if venv_py.is_file() {
        return Some(venv_py.to_string_lossy().into_owned());
    }
    find_in_path("python3").or_else(|| find_in_path("python"))
}

fn audit_file() -> PathBuf {
    workspace_root().join("logs").join("devtools-audit.log")
}

#[allow(clippy::too_many_arguments)]
fn record_audit(
    tool: &str,
    cwd: &str,
    targets_count: usize,
    success: bool,
    returncode: Option<i32>,
    error_code: Option<&str>,
    elapsed_ms: u64,
    dry_run: Option<bool>,
) {
    let rec = json!({
        "ts": Utc::now().to_rfc3339(),
        "request_id": Value::Null,
        "tool": tool,
        "caller": "local",
        "cwd": cwd,
        "targets_count": targets_count,
        "dry_run": dry_run,
        "returncode": returncode,
        "success": success,
        "error_code": error_code,
        "elapsed_ms": elapsed_ms,
    });
    let line = scrub_sensitive_data(&rec.to_string());
    let path = audit_file();
    if let Some(parent) = path.parent() {
        let _ = fs::create_dir_all(parent);
    }
    if let Ok(mut fh) = OpenOptions::new().create(true).append(true).open(&path) {
        let _ = writeln!(fh, "{line}");
    }
}

fn fail_audited(
    tool: &str,
    cwd: &str,
    count: usize,
    code: &str,
    detail: &str,
    elapsed_ms: u64,
    dry_run: Option<bool>,
) -> ToolOutcome {
    record_audit(
        tool,
        cwd,
        count,
        false,
        None,
        Some(code),
        elapsed_ms,
        dry_run,
    );
    ToolOutcome::failure(format!("{code}: {detail}"), code)
}

fn map_path_err(code: &str) -> &'static str {
    if code == "SECRET_PATH" {
        "SECRET_PATH"
    } else {
        "PATH_NOT_ALLOWED"
    }
}

fn resolve_cwd(raw_cwd: Option<&Value>, mode: AccessMode) -> Result<PathBuf, &'static str> {
    let ws = workspace_root();
    let cand = match raw_cwd {
        None => ws.to_string_lossy().into_owned(),
        Some(v) if v.is_null() => ws.to_string_lossy().into_owned(),
        Some(v) => {
            let Some(s) = v.as_str() else {
                return Err("ARGUMENT_NOT_ALLOWED");
            };
            if s.trim().is_empty() {
                ws.to_string_lossy().into_owned()
            } else if s.starts_with('/') {
                s.to_string()
            } else {
                ws.join(s).to_string_lossy().into_owned()
            }
        }
    };
    let resolved = resolve_safe_path(&cand, mode).map_err(map_path_err)?;
    if resolved.is_dir() {
        Ok(resolved)
    } else {
        Err("PATH_NOT_ALLOWED")
    }
}

fn parse_timeout(raw: Option<&Value>, default: i64) -> Result<i64, &'static str> {
    let Some(v) = raw else {
        return Ok(default);
    };
    if v.is_null() {
        return Ok(default);
    }
    if v.is_boolean() {
        return Err("ARGUMENT_NOT_ALLOWED");
    }
    let Some(n) = v.as_i64() else {
        return Err("ARGUMENT_NOT_ALLOWED");
    };
    if (1..=MAX_DEV_TIMEOUT).contains(&n) {
        Ok(n)
    } else {
        Err("ARGUMENT_NOT_ALLOWED")
    }
}

fn resolve_targets(
    raw_targets: Option<&Value>,
    default_targets: &[&str],
    cwd: &Path,
    allow_nodeid: bool,
    allow_empty: bool,
) -> Result<Vec<String>, &'static str> {
    let items: Vec<String> = match raw_targets {
        None => default_targets.iter().map(|s| (*s).to_string()).collect(),
        Some(v) if v.is_null() => default_targets.iter().map(|s| (*s).to_string()).collect(),
        Some(v) => {
            let Some(arr) = v.as_array() else {
                return Err("ARGUMENT_NOT_ALLOWED");
            };
            let mut out = Vec::with_capacity(arr.len());
            for item in arr {
                let Some(s) = item.as_str() else {
                    return Err("ARGUMENT_NOT_ALLOWED");
                };
                out.push(s.to_string());
            }
            out
        }
    };
    if items.len() > MAX_TARGETS {
        return Err("ARGUMENT_NOT_ALLOWED");
    }
    if items.is_empty() {
        return if allow_empty {
            Ok(Vec::new())
        } else {
            Err("ARGUMENT_NOT_ALLOWED")
        };
    }

    let mut out = Vec::with_capacity(items.len());
    for item in items {
        let trimmed = item.trim();
        if trimmed.is_empty() || trimmed.starts_with('-') {
            return Err("ARGUMENT_NOT_ALLOWED");
        }
        let (path_part, node_rest) = match trimmed.split_once("::") {
            Some((p, r)) => (p, Some(r)),
            None => (trimmed, None),
        };
        if let Some(rest) = node_rest
            && (!allow_nodeid || !nodeid_rest_re().is_match(rest))
        {
            return Err("ARGUMENT_NOT_ALLOWED");
        }
        let cand = if path_part.starts_with('/') {
            path_part.to_string()
        } else {
            cwd.join(path_part).to_string_lossy().into_owned()
        };
        let resolved = resolve_safe_path(&cand, AccessMode::Read).map_err(map_path_err)?;
        if !resolved.exists() {
            return Err("PATH_NOT_ALLOWED");
        }
        if let Some(rest) = node_rest {
            out.push(format!("{}::{rest}", resolved.display()));
        } else {
            out.push(resolved.to_string_lossy().into_owned());
        }
    }
    Ok(out)
}

#[allow(clippy::too_many_arguments)]
fn run_and_report(
    tool: &str,
    label_key: &str,
    label_val: &str,
    ok_key: &str,
    argv: &[String],
    cwd: &Path,
    count: usize,
    timeout_sec: i64,
) -> ToolOutcome {
    let cwd_str = cwd.to_string_lossy().into_owned();
    let res = match run_exec_guarded(
        argv,
        Some(cwd),
        timeout_sec as f64,
        DEFAULT_MAX_OUTPUT_BYTES,
    ) {
        Ok(r) => r,
        Err(e) => {
            return fail_audited(tool, &cwd_str, count, "EXECUTION_FAILED", &e, 0, None);
        }
    };
    if res.timed_out {
        return fail_audited(
            tool,
            &cwd_str,
            count,
            "SANDBOX_TIMEOUT",
            &format!("melebihi {timeout_sec} detik"),
            res.elapsed_ms,
            None,
        );
    }
    record_audit(
        tool,
        &cwd_str,
        count,
        true,
        Some(res.returncode),
        None,
        res.elapsed_ms,
        None,
    );
    ToolOutcome::success(json!({
        label_key: label_val,
        "argv": argv,
        "cwd": cwd_str,
        "returncode": res.returncode,
        ok_key: res.returncode == 0,
        "stdout": scrub_sensitive_data(&res.stdout),
        "stderr": scrub_sensitive_data(&res.stderr),
        "truncated": res.truncated,
        "elapsed_ms": res.elapsed_ms,
    }))
}

pub fn run_tests(args: &Value) -> ToolOutcome {
    let runner = args
        .get("runner")
        .and_then(Value::as_str)
        .unwrap_or("pytest");
    if runner != "pytest" && runner != "npm_test" {
        return fail_audited(
            "run_tests",
            "",
            0,
            "TESTS_NOT_CONFIGURED",
            &format!("runner tidak didukung: {runner:?}"),
            0,
            None,
        );
    }
    let cwd = match resolve_cwd(args.get("cwd"), AccessMode::Read) {
        Ok(p) => p,
        Err(e) => {
            let raw = args.get("cwd").and_then(Value::as_str).unwrap_or("");
            return fail_audited("run_tests", raw, 0, e, "cwd tidak diizinkan", 0, None);
        }
    };
    let cwd_str = cwd.to_string_lossy().into_owned();
    let timeout_sec = match parse_timeout(args.get("timeout_sec"), 120) {
        Ok(t) => t,
        Err(e) => {
            return fail_audited(
                "run_tests",
                &cwd_str,
                0,
                e,
                &format!("timeout_sec wajib integer 1..{MAX_DEV_TIMEOUT}"),
                0,
                None,
            );
        }
    };
    let keyword = match args.get("keyword") {
        None => String::new(),
        Some(v) if v.is_null() => String::new(),
        Some(v) => {
            let Some(s) = v.as_str() else {
                return fail_audited(
                    "run_tests",
                    &cwd_str,
                    0,
                    "ARGUMENT_NOT_ALLOWED",
                    "keyword harus string",
                    0,
                    None,
                );
            };
            s.trim().to_string()
        }
    };
    if !keyword.is_empty()
        && (keyword.starts_with('-') || !keyword_re().is_match(&keyword) || runner != "pytest")
    {
        return fail_audited(
            "run_tests",
            &cwd_str,
            0,
            "ARGUMENT_NOT_ALLOWED",
            "keyword tidak diizinkan",
            0,
            None,
        );
    }

    let is_npm = runner == "npm_test";
    if is_npm
        && let Some(t) = args.get("targets")
        && !t.is_null()
        && t.as_array().is_none_or(|a| !a.is_empty())
    {
        return fail_audited(
            "run_tests",
            &cwd_str,
            0,
            "ARGUMENT_NOT_ALLOWED",
            "npm_test tidak menerima targets",
            0,
            None,
        );
    }

    let defaults: &[&str] = if is_npm {
        &[]
    } else {
        &["shared/tests", "servers"]
    };
    let targets = match resolve_targets(args.get("targets"), defaults, &cwd, !is_npm, is_npm) {
        Ok(t) => t,
        Err(e) => return fail_audited("run_tests", &cwd_str, 0, e, "target uji ditolak", 0, None),
    };

    let argv = if is_npm {
        let Some(npm_bin) = find_in_path("npm") else {
            return fail_audited(
                "run_tests",
                &cwd_str,
                0,
                "TESTS_NOT_CONFIGURED",
                "runner npm_test belum terkonfigurasi",
                0,
                None,
            );
        };
        let pkg_path = cwd.join("package.json");
        let valid_pkg = fs::read_to_string(&pkg_path)
            .ok()
            .and_then(|s| serde_json::from_str::<Value>(&s).ok())
            .and_then(|v| {
                v.get("scripts")
                    .and_then(|sc| sc.get("test"))
                    .and_then(Value::as_str)
                    .map(|t| !t.trim().is_empty())
            })
            .unwrap_or(false);
        if !valid_pkg {
            return fail_audited(
                "run_tests",
                &cwd_str,
                0,
                "TESTS_NOT_CONFIGURED",
                "runner npm_test belum terkonfigurasi",
                0,
                None,
            );
        }
        vec![npm_bin, "test".to_string(), "--silent".to_string()]
    } else {
        let Some(py) = resolve_python_bin() else {
            return fail_audited(
                "run_tests",
                &cwd_str,
                targets.len(),
                "TESTS_NOT_CONFIGURED",
                "runner pytest belum terkonfigurasi",
                0,
                None,
            );
        };
        let mut v = vec![
            py,
            "-m".to_string(),
            "pytest".to_string(),
            "-q".to_string(),
            "--no-header".to_string(),
        ];
        if !keyword.is_empty() {
            v.push("-k".to_string());
            v.push(keyword);
        }
        v.push("--".to_string());
        v.extend(targets.iter().cloned());
        v
    };

    run_and_report(
        "run_tests",
        "runner",
        runner,
        "passed_run",
        &argv,
        &cwd,
        targets.len(),
        timeout_sec,
    )
}

pub fn run_lint(args: &Value) -> ToolOutcome {
    let linter = args.get("linter").and_then(Value::as_str).unwrap_or("ruff");
    if linter != "ruff" {
        return fail_audited(
            "run_lint",
            "",
            0,
            "TESTS_NOT_CONFIGURED",
            &format!("linter tidak didukung: {linter:?}"),
            0,
            None,
        );
    }
    let cwd = match resolve_cwd(args.get("cwd"), AccessMode::Read) {
        Ok(p) => p,
        Err(e) => {
            let raw = args.get("cwd").and_then(Value::as_str).unwrap_or("");
            return fail_audited("run_lint", raw, 0, e, "cwd tidak diizinkan", 0, None);
        }
    };
    let cwd_str = cwd.to_string_lossy().into_owned();
    let timeout_sec = match parse_timeout(args.get("timeout_sec"), 60) {
        Ok(t) => t,
        Err(e) => {
            return fail_audited(
                "run_lint",
                &cwd_str,
                0,
                e,
                &format!("timeout_sec wajib integer 1..{MAX_DEV_TIMEOUT}"),
                0,
                None,
            );
        }
    };
    let targets = match resolve_targets(
        args.get("targets"),
        &["shared", "servers"],
        &cwd,
        false,
        false,
    ) {
        Ok(t) => t,
        Err(e) => return fail_audited("run_lint", &cwd_str, 0, e, "target lint ditolak", 0, None),
    };

    let ruff_bin = workspace_root().join(".venv").join("bin").join("ruff");
    let mut argv = if ruff_bin.is_file() {
        vec![ruff_bin.to_string_lossy().into_owned()]
    } else if let Some(r) = find_in_path("ruff") {
        vec![r]
    } else {
        return fail_audited(
            "run_lint",
            &cwd_str,
            targets.len(),
            "TESTS_NOT_CONFIGURED",
            "linter ruff belum terkonfigurasi",
            0,
            None,
        );
    };
    argv.extend([
        "check".to_string(),
        "--output-format".to_string(),
        "concise".to_string(),
        "--".to_string(),
    ]);
    argv.extend(targets.iter().cloned());

    run_and_report(
        "run_lint",
        "linter",
        linter,
        "clean",
        &argv,
        &cwd,
        targets.len(),
        timeout_sec,
    )
}

fn validate_patch_relpath(rel: &str, cwd: &Path) -> Result<String, &'static str> {
    if rel.is_empty()
        || rel.starts_with('/')
        || rel.starts_with('"')
        || rel.starts_with('\'')
        || rel.contains('\\')
        || rel.chars().any(|c| (c as u32) < 32)
    {
        return Err("PATH_NOT_ALLOWED");
    }
    let path = Path::new(rel);
    let mut parts_clean = Vec::new();
    let mut cur = cwd.to_path_buf();
    for comp in path.components() {
        match comp {
            Component::Normal(seg) => {
                cur = cur.join(seg);
                if fs::symlink_metadata(&cur)
                    .map(|m| m.file_type().is_symlink())
                    .unwrap_or(false)
                {
                    return Err("PATH_NOT_ALLOWED");
                }
                parts_clean.push(seg.to_string_lossy().into_owned());
            }
            _ => return Err("PATH_NOT_ALLOWED"),
        }
    }
    if parts_clean.is_empty() {
        return Err("PATH_NOT_ALLOWED");
    }
    let joined = cwd.join(rel);
    let resolved =
        resolve_safe_path(&joined.to_string_lossy(), AccessMode::Write).map_err(map_path_err)?;
    if !resolved.starts_with(cwd) {
        return Err("PATH_NOT_ALLOWED");
    }
    Ok(parts_clean.join("/"))
}

fn parse_patch(patch_text: &str, cwd: &Path) -> Result<(Vec<String>, usize, usize), &'static str> {
    if patch_text.trim().is_empty() || patch_text.contains('\0') {
        return Err("PATCH_CONTEXT_MISMATCH");
    }
    if patch_text.len() > MAX_PATCH_BYTES {
        return Err("ARGUMENT_NOT_ALLOWED");
    }
    let mut srcs = Vec::new();
    let mut dsts = Vec::new();
    let mut extra_rels = Vec::new();
    let mut hunks = 0usize;
    let mut rem_old = 0usize;
    let mut rem_new = 0usize;

    for line in patch_text.lines() {
        if rem_old > 0 || rem_new > 0 {
            if line.starts_with(' ') && rem_old > 0 && rem_new > 0 {
                rem_old -= 1;
                rem_new -= 1;
            } else if line.starts_with('-') && rem_old > 0 {
                rem_old -= 1;
            } else if line.starts_with('+') && rem_new > 0 {
                rem_new -= 1;
            } else if line.starts_with('\\') {
                continue;
            } else {
                return Err("PATCH_CONTEXT_MISMATCH");
            }
            continue;
        }

        if line.starts_with("GIT binary patch") || line.starts_with("Binary files ") {
            return Err("PATCH_CONTEXT_MISMATCH");
        }
        if line.starts_with("new mode 120000")
            || line.starts_with("old mode 120000")
            || line.starts_with("new file mode 120000")
            || line.starts_with("deleted file mode 120000")
        {
            return Err("PATH_NOT_ALLOWED");
        }
        for prefix in ["rename from ", "rename to ", "copy from ", "copy to "] {
            if let Some(rest) = line.strip_prefix(prefix) {
                extra_rels.push(rest.trim().to_string());
            }
        }
        if let Some(rest) = line.strip_prefix("--- ") {
            let p = rest.split('\t').next().unwrap_or("").trim();
            srcs.push(p.to_string());
        } else if let Some(rest) = line.strip_prefix("+++ ") {
            let p = rest.split('\t').next().unwrap_or("").trim();
            dsts.push(p.to_string());
        } else if line.starts_with("@@ ") {
            let Some(caps) = hunk_re().captures(line) else {
                return Err("PATCH_CONTEXT_MISMATCH");
            };
            rem_old = caps
                .get(2)
                .and_then(|m| m.as_str().parse::<usize>().ok())
                .unwrap_or(1);
            rem_new = caps
                .get(4)
                .and_then(|m| m.as_str().parse::<usize>().ok())
                .unwrap_or(1);
            hunks += 1;
        }
    }

    if rem_old != 0
        || rem_new != 0
        || srcs.len() != dsts.len()
        || (srcs.is_empty() && extra_rels.is_empty())
        || hunks == 0
    {
        return Err("PATCH_CONTEXT_MISMATCH");
    }

    let non_null_s: Vec<&str> = srcs
        .iter()
        .map(String::as_str)
        .filter(|&p| p != "/dev/null")
        .collect();
    let non_null_d: Vec<&str> = dsts
        .iter()
        .map(String::as_str)
        .filter(|&p| p != "/dev/null")
        .collect();
    if non_null_s.is_empty() && non_null_d.is_empty() && extra_rels.is_empty() {
        return Err("PATCH_CONTEXT_MISMATCH");
    }

    let ab_prefixed = non_null_s.iter().all(|p| p.starts_with("a/"))
        && non_null_d.iter().all(|p| p.starts_with("b/"));
    let strip_level = if ab_prefixed { 1 } else { 0 };
    let mut raw_rels: Vec<String> = non_null_s
        .iter()
        .chain(non_null_d.iter())
        .map(|p| {
            if strip_level == 1 {
                p[2..].to_string()
            } else {
                (*p).to_string()
            }
        })
        .collect();
    raw_rels.extend(extra_rels);

    let mut seen = Vec::new();
    for rel in raw_rels {
        let clean = validate_patch_relpath(&rel, cwd)?;
        if !seen.contains(&clean) {
            seen.push(clean);
        }
    }
    if seen.len() > MAX_PATCH_FILES {
        return Err("ARGUMENT_NOT_ALLOWED");
    }
    Ok((seen, hunks, strip_level))
}

pub fn apply_patch(args: &Value) -> ToolOutcome {
    let dry_run = match coerce_bool(args.get("dry_run"), true) {
        Ok(b) => b,
        Err(_) => {
            return fail_audited(
                "apply_patch",
                "",
                0,
                "ARGUMENT_NOT_ALLOWED",
                "dry_run wajib boolean",
                0,
                None,
            );
        }
    };
    let cwd = match resolve_cwd(args.get("cwd"), AccessMode::Write) {
        Ok(p) => p,
        Err(e) => {
            let raw = args.get("cwd").and_then(Value::as_str).unwrap_or("");
            return fail_audited(
                "apply_patch",
                raw,
                0,
                e,
                "cwd tidak diizinkan",
                0,
                Some(dry_run),
            );
        }
    };
    let cwd_str = cwd.to_string_lossy().into_owned();
    let patch_text = args.get("patch").and_then(Value::as_str).unwrap_or("");
    let (files_changed, hunks, strip_level) = match parse_patch(patch_text, &cwd) {
        Ok(v) => v,
        Err(e) => {
            return fail_audited(
                "apply_patch",
                &cwd_str,
                0,
                e,
                "patch ditolak saat validasi header/hunk",
                0,
                Some(dry_run),
            );
        }
    };
    let Some(git_bin) = find_in_path("git") else {
        return fail_audited(
            "apply_patch",
            &cwd_str,
            files_changed.len(),
            "TESTS_NOT_CONFIGURED",
            "git tidak tersedia",
            0,
            Some(dry_run),
        );
    };

    let mut patch_str = patch_text.to_string();
    if !patch_str.ends_with('\n') {
        patch_str.push('\n');
    }
    let stamp = SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .map(|d| d.as_nanos())
        .unwrap_or(0);
    let tmp_path =
        std::env::temp_dir().join(format!("mcp_patch_{}_{stamp}.diff", std::process::id()));
    if let Err(e) = fs::write(&tmp_path, patch_str.as_bytes()) {
        return fail_audited(
            "apply_patch",
            &cwd_str,
            files_changed.len(),
            "EXECUTION_FAILED",
            &e.to_string(),
            0,
            Some(dry_run),
        );
    }

    let tmp_str = tmp_path.to_string_lossy().into_owned();
    let base_argv = vec![
        git_bin,
        "--no-pager".to_string(),
        "--git-dir=/dev/null".to_string(),
        "-c".to_string(),
        "core.hooksPath=/dev/null".to_string(),
        "apply".to_string(),
    ];
    let mut chk_argv = base_argv.clone();
    chk_argv.extend([
        "--check".to_string(),
        format!("-p{strip_level}"),
        "--".to_string(),
        tmp_str.clone(),
    ]);

    let chk = match run_exec_guarded(&chk_argv, Some(&cwd), 30.0, DEFAULT_MAX_OUTPUT_BYTES) {
        Ok(r) => r,
        Err(e) => {
            let _ = fs::remove_file(&tmp_path);
            return fail_audited(
                "apply_patch",
                &cwd_str,
                files_changed.len(),
                "PATCH_CONTEXT_MISMATCH",
                &e,
                0,
                Some(dry_run),
            );
        }
    };
    if chk.timed_out {
        let _ = fs::remove_file(&tmp_path);
        return fail_audited(
            "apply_patch",
            &cwd_str,
            files_changed.len(),
            "SANDBOX_TIMEOUT",
            "git apply --check timeout",
            chk.elapsed_ms,
            Some(dry_run),
        );
    }
    if chk.returncode != 0 {
        let _ = fs::remove_file(&tmp_path);
        let raw = if !chk.stderr.trim().is_empty() {
            chk.stderr.trim()
        } else {
            chk.stdout.trim()
        };
        let detail: String = scrub_sensitive_data(raw).chars().take(300).collect();
        let msg = if detail.is_empty() {
            "konteks tidak cocok".to_string()
        } else {
            detail
        };
        return fail_audited(
            "apply_patch",
            &cwd_str,
            files_changed.len(),
            "PATCH_CONTEXT_MISMATCH",
            &msg,
            chk.elapsed_ms,
            Some(dry_run),
        );
    }

    let mut elapsed = chk.elapsed_ms;
    if !dry_run {
        let mut app_argv = base_argv;
        app_argv.extend([format!("-p{strip_level}"), "--".to_string(), tmp_str]);
        let app_res = match run_exec_guarded(&app_argv, Some(&cwd), 30.0, DEFAULT_MAX_OUTPUT_BYTES)
        {
            Ok(r) => r,
            Err(e) => {
                let _ = fs::remove_file(&tmp_path);
                return fail_audited(
                    "apply_patch",
                    &cwd_str,
                    files_changed.len(),
                    "PATCH_CONTEXT_MISMATCH",
                    &e,
                    elapsed,
                    Some(dry_run),
                );
            }
        };
        elapsed += app_res.elapsed_ms;
        if app_res.timed_out {
            let _ = fs::remove_file(&tmp_path);
            return fail_audited(
                "apply_patch",
                &cwd_str,
                files_changed.len(),
                "SANDBOX_TIMEOUT",
                "git apply timeout",
                elapsed,
                Some(dry_run),
            );
        }
        if app_res.returncode != 0 {
            let _ = fs::remove_file(&tmp_path);
            let detail: String = scrub_sensitive_data(app_res.stderr.trim())
                .chars()
                .take(300)
                .collect();
            let msg = if detail.is_empty() {
                "gagal menerapkan patch".to_string()
            } else {
                detail
            };
            return fail_audited(
                "apply_patch",
                &cwd_str,
                files_changed.len(),
                "PATCH_CONTEXT_MISMATCH",
                &msg,
                elapsed,
                Some(dry_run),
            );
        }
    }
    let _ = fs::remove_file(&tmp_path);

    record_audit(
        "apply_patch",
        &cwd_str,
        files_changed.len(),
        true,
        Some(0),
        None,
        elapsed,
        Some(dry_run),
    );
    ToolOutcome::success(json!({
        "dry_run": dry_run,
        "applied": !dry_run,
        "files_changed": files_changed,
        "hunks": hunks,
    }))
}

fn parse_porcelain_status(output: &str) -> Value {
    let mut branch = "HEAD".to_string();
    let mut ahead: i64 = 0;
    let mut behind: i64 = 0;
    let mut staged = Vec::new();
    let mut modified = Vec::new();
    let mut untracked = Vec::new();

    for line in output.lines() {
        if let Some(rest) = line.strip_prefix("## ") {
            let head_info = rest.trim();
            if let Some(b) = head_info.strip_prefix("No commits yet on ") {
                branch = b.trim().to_string();
            } else {
                let b = head_info
                    .split("...")
                    .next()
                    .unwrap_or("")
                    .split(" [")
                    .next()
                    .unwrap_or("")
                    .trim();
                if !b.is_empty() {
                    branch = b.to_string();
                }
            }
            if let Some(caps) = ahead_re().captures(head_info) {
                ahead = caps[1].parse().unwrap_or(0);
            }
            if let Some(caps) = behind_re().captures(head_info) {
                behind = caps[1].parse().unwrap_or(0);
            }
            continue;
        }
        if line.len() < 4 {
            continue;
        }
        let bytes = line.as_bytes();
        let x = bytes[0] as char;
        let y = bytes[1] as char;
        let raw_path = &line[3..];
        let last_part = raw_path.rsplit(" -> ").next().unwrap_or(raw_path);
        let clean_path = scrub_sensitive_data(last_part);
        if x == '?' && y == '?' {
            untracked.push(clean_path);
        } else {
            if !matches!(x, ' ' | '?' | '!') {
                staged.push(clean_path.clone());
            }
            if !matches!(y, ' ' | '?' | '!') {
                modified.push(clean_path);
            }
        }
    }

    let clean = staged.is_empty() && modified.is_empty() && untracked.is_empty();
    json!({
        "branch": scrub_sensitive_data(&branch),
        "ahead": ahead,
        "behind": behind,
        "staged": staged,
        "modified": modified,
        "untracked": untracked,
        "clean": clean,
    })
}

pub fn git_status(args: &Value) -> ToolOutcome {
    let inc_untracked = match coerce_bool(args.get("include_untracked"), true) {
        Ok(b) => b,
        Err(_) => {
            return fail_audited(
                "git_status",
                "",
                0,
                "ARGUMENT_NOT_ALLOWED",
                "include_untracked wajib boolean",
                0,
                None,
            );
        }
    };
    let cwd = match resolve_cwd(args.get("cwd"), AccessMode::Read) {
        Ok(p) => p,
        Err(e) => {
            let raw = args.get("cwd").and_then(Value::as_str).unwrap_or("");
            return fail_audited("git_status", raw, 0, e, "cwd tidak diizinkan", 0, None);
        }
    };
    let cwd_str = cwd.to_string_lossy().into_owned();
    let Some(git_bin) = find_in_path("git") else {
        return fail_audited(
            "git_status",
            &cwd_str,
            0,
            "TESTS_NOT_CONFIGURED",
            "git tidak tersedia",
            0,
            None,
        );
    };
    let u_flag = if inc_untracked { "-uall" } else { "-uno" };
    let argv = [
        git_bin,
        "--no-pager".to_string(),
        "-c".to_string(),
        "core.fsmonitor=".to_string(),
        "-c".to_string(),
        "core.hooksPath=/dev/null".to_string(),
        "status".to_string(),
        "--porcelain=v1".to_string(),
        "-b".to_string(),
        u_flag.to_string(),
    ];
    let res = match run_exec_guarded(&argv, Some(&cwd), 30.0, DEFAULT_MAX_OUTPUT_BYTES) {
        Ok(r) => r,
        Err(e) => {
            return fail_audited(
                "git_status",
                &cwd_str,
                0,
                "TESTS_NOT_CONFIGURED",
                &e,
                0,
                None,
            );
        }
    };
    if res.timed_out {
        return fail_audited(
            "git_status",
            &cwd_str,
            0,
            "SANDBOX_TIMEOUT",
            "git status timeout",
            res.elapsed_ms,
            None,
        );
    }
    if res.returncode != 0 {
        let detail: String = scrub_sensitive_data(res.stderr.trim())
            .chars()
            .take(240)
            .collect();
        let msg = if detail.is_empty() {
            "bukan repositori git".to_string()
        } else {
            detail
        };
        return fail_audited(
            "git_status",
            &cwd_str,
            0,
            "TESTS_NOT_CONFIGURED",
            &msg,
            res.elapsed_ms,
            None,
        );
    }
    record_audit(
        "git_status",
        &cwd_str,
        0,
        true,
        Some(0),
        None,
        res.elapsed_ms,
        None,
    );
    ToolOutcome::success(parse_porcelain_status(&res.stdout))
}

fn validate_commit_paths(raw: Option<&Value>, cwd: &Path) -> Result<Vec<String>, &'static str> {
    let Some(arr) = raw.and_then(Value::as_array) else {
        return Err("ARGUMENT_NOT_ALLOWED");
    };
    if arr.is_empty() || arr.len() > MAX_COMMIT_PATHS {
        return Err("ARGUMENT_NOT_ALLOWED");
    }
    let mut rel_paths = Vec::new();
    for item in arr {
        let Some(s) = item.as_str() else {
            return Err("ARGUMENT_NOT_ALLOWED");
        };
        let tok = s.trim();
        if tok.is_empty()
            || matches!(tok, "." | "./" | "..")
            || tok.starts_with('-')
            || tok.contains('*')
            || tok.contains('?')
        {
            return Err("ARGUMENT_NOT_ALLOWED");
        }
        let cand = if tok.starts_with('/') {
            tok.to_string()
        } else {
            cwd.join(tok).to_string_lossy().into_owned()
        };
        let resolved = resolve_safe_path(&cand, AccessMode::Write).map_err(map_path_err)?;
        if resolved == cwd || !resolved.starts_with(cwd) {
            return Err("PATH_NOT_ALLOWED");
        }
        let Ok(rel_path) = resolved.strip_prefix(cwd) else {
            return Err("PATH_NOT_ALLOWED");
        };
        let mut cur = cwd.to_path_buf();
        for comp in rel_path.components() {
            cur = cur.join(comp);
            if fs::symlink_metadata(&cur)
                .map(|m| m.file_type().is_symlink())
                .unwrap_or(false)
            {
                return Err("PATH_NOT_ALLOWED");
            }
        }
        let rel = rel_path.to_string_lossy().into_owned();
        if !rel_paths.contains(&rel) {
            rel_paths.push(rel);
        }
    }
    Ok(rel_paths)
}

pub fn git_commit(args: &Value) -> ToolOutcome {
    let cwd = match resolve_cwd(args.get("cwd"), AccessMode::Write) {
        Ok(p) => p,
        Err(e) => {
            let raw = args.get("cwd").and_then(Value::as_str).unwrap_or("");
            return fail_audited("git_commit", raw, 0, e, "cwd tidak diizinkan", 0, None);
        }
    };
    let cwd_str = cwd.to_string_lossy().into_owned();
    let Some(raw_msg) = args.get("message").and_then(Value::as_str) else {
        return fail_audited(
            "git_commit",
            &cwd_str,
            0,
            "ARGUMENT_NOT_ALLOWED",
            "message wajib string",
            0,
            None,
        );
    };
    let msg = raw_msg.trim();
    if msg.contains('\0')
        || msg.contains('\n')
        || msg.contains('\r')
        || msg.contains("--no-verify")
        || msg.contains("--amend")
        || !commit_msg_re().is_match(msg)
    {
        return fail_audited(
            "git_commit",
            &cwd_str,
            0,
            "ARGUMENT_NOT_ALLOWED",
            "format pesan wajib tipe(area): ringkasan tanpa --no-verify",
            0,
            None,
        );
    }

    let rel_paths = match validate_commit_paths(args.get("paths"), &cwd) {
        Ok(v) => v,
        Err(e) => {
            return fail_audited(
                "git_commit",
                &cwd_str,
                0,
                e,
                "daftar paths ditolak",
                0,
                None,
            );
        }
    };
    let Some(git_bin) = find_in_path("git") else {
        return fail_audited(
            "git_commit",
            &cwd_str,
            rel_paths.len(),
            "TESTS_NOT_CONFIGURED",
            "git tidak tersedia",
            0,
            None,
        );
    };

    let mut add_argv = vec![
        git_bin.clone(),
        "--no-pager".to_string(),
        "add".to_string(),
        "--".to_string(),
    ];
    add_argv.extend(rel_paths.iter().cloned());
    let add_res = match run_exec_guarded(&add_argv, Some(&cwd), 30.0, DEFAULT_MAX_OUTPUT_BYTES) {
        Ok(r) => r,
        Err(e) => {
            return fail_audited(
                "git_commit",
                &cwd_str,
                rel_paths.len(),
                "ARGUMENT_NOT_ALLOWED",
                &e,
                0,
                None,
            );
        }
    };
    if add_res.timed_out {
        return fail_audited(
            "git_commit",
            &cwd_str,
            rel_paths.len(),
            "SANDBOX_TIMEOUT",
            "git add timeout",
            add_res.elapsed_ms,
            None,
        );
    }
    if add_res.returncode != 0 {
        let detail: String = scrub_sensitive_data(add_res.stderr.trim())
            .chars()
            .take(240)
            .collect();
        let code = if detail.to_ascii_lowercase().contains("did not match") {
            "PATH_NOT_ALLOWED"
        } else {
            "ARGUMENT_NOT_ALLOWED"
        };
        let d = if detail.is_empty() {
            "git add gagal".to_string()
        } else {
            detail
        };
        return fail_audited(
            "git_commit",
            &cwd_str,
            rel_paths.len(),
            code,
            &d,
            add_res.elapsed_ms,
            None,
        );
    }

    let mut commit_argv = vec![
        git_bin.clone(),
        "--no-pager".to_string(),
        "commit".to_string(),
        "-m".to_string(),
        msg.to_string(),
        "--".to_string(),
    ];
    commit_argv.extend(rel_paths.iter().cloned());
    let commit_res =
        match run_exec_guarded(&commit_argv, Some(&cwd), 60.0, DEFAULT_MAX_OUTPUT_BYTES) {
            Ok(r) => r,
            Err(e) => {
                return fail_audited(
                    "git_commit",
                    &cwd_str,
                    rel_paths.len(),
                    "ARGUMENT_NOT_ALLOWED",
                    &e,
                    add_res.elapsed_ms,
                    None,
                );
            }
        };
    let elapsed = add_res.elapsed_ms + commit_res.elapsed_ms;
    if commit_res.timed_out {
        return fail_audited(
            "git_commit",
            &cwd_str,
            rel_paths.len(),
            "SANDBOX_TIMEOUT",
            "git commit timeout",
            elapsed,
            None,
        );
    }
    if commit_res.returncode != 0 {
        let raw = if !commit_res.stderr.trim().is_empty() {
            commit_res.stderr.trim()
        } else {
            commit_res.stdout.trim()
        };
        let detail: String = scrub_sensitive_data(raw).chars().take(300).collect();
        let d = if detail.is_empty() {
            "git commit gagal".to_string()
        } else {
            detail
        };
        return fail_audited(
            "git_commit",
            &cwd_str,
            rel_paths.len(),
            "ARGUMENT_NOT_ALLOWED",
            &d,
            elapsed,
            None,
        );
    }

    let sha_res = run_exec_guarded(
        &[
            git_bin.clone(),
            "--no-pager".to_string(),
            "rev-parse".to_string(),
            "--short".to_string(),
            "HEAD".to_string(),
        ],
        Some(&cwd),
        10.0,
        DEFAULT_MAX_OUTPUT_BYTES,
    );
    let br_res = run_exec_guarded(
        &[
            git_bin,
            "--no-pager".to_string(),
            "rev-parse".to_string(),
            "--abbrev-ref".to_string(),
            "HEAD".to_string(),
        ],
        Some(&cwd),
        10.0,
        DEFAULT_MAX_OUTPUT_BYTES,
    );
    record_audit(
        "git_commit",
        &cwd_str,
        rel_paths.len(),
        true,
        Some(0),
        None,
        elapsed,
        None,
    );
    ToolOutcome::success(json!({
        "commit_sha": sha_res.map(|r| r.stdout.trim().to_string()).unwrap_or_default(),
        "branch": scrub_sensitive_data(br_res.map(|r| r.stdout.trim().to_string()).unwrap_or_default().as_str()),
        "message": scrub_sensitive_data(msg),
        "files_committed": rel_paths,
    }))
}
