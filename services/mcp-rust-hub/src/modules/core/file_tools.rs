//! Tool file & direktori modul `core` (7 tool: `read_file`, `write_file`,
//! `list_dir`, `copy_file`, `move_file`, `delete_file`, `grep_files`).

use std::fs::{self, OpenOptions};
use std::io::Write;
use std::os::unix::fs::OpenOptionsExt;
use std::path::Path;
use std::time::{Duration, Instant};

use regex::RegexBuilder;
use serde_json::{Value, json};

use crate::modules::core::pathguard::{
    AccessMode, coerce_bool, coerce_int, is_recursive_delete_allowed, resolve_safe_path,
    scrub_sensitive_data, workspace_root,
};
use crate::outcome::ToolOutcome;

const MAX_READ_BYTES: u64 = 5 * 1024 * 1024;
const MAX_WRITE_BYTES: usize = 5 * 1024 * 1024;
const MAX_COPY_BYTES: u64 = 200 * 1024 * 1024;
const MAX_COPY_FILES: usize = 10_000;
const MAX_GREP_FILE_BYTES: u64 = 2 * 1024 * 1024;
const MAX_GREP_LINE: usize = 10_000;
const GREP_DEADLINE_SECS: u64 = 10;
const GREP_SKIP_DIRS: [&str; 4] = [".git", ".venv", "node_modules", "__pycache__"];

fn fail_scrubbed(err: impl std::fmt::Display, code: &str) -> ToolOutcome {
    let msg = scrub_sensitive_data(&err.to_string());
    let truncated: String = msg.chars().take(300).collect();
    ToolOutcome::failure(truncated, code)
}

pub fn read_file(args: &Value) -> ToolOutcome {
    let Some(path) = args
        .get("path")
        .and_then(Value::as_str)
        .filter(|s| !s.is_empty())
    else {
        return ToolOutcome::failure("Missing required parameter: path", "MISSING_PARAMETERS");
    };
    let resolved = match resolve_safe_path(path, AccessMode::Read) {
        Ok(p) => p,
        Err(code) => {
            return ToolOutcome::failure(format!("Path not allowed ({code})"), "READ_FILE_ERROR");
        }
    };
    if !resolved.exists() {
        return ToolOutcome::failure("File not found", "READ_FILE_ERROR");
    }
    if !resolved.is_file() {
        return ToolOutcome::failure("Path is not a file", "READ_FILE_ERROR");
    }
    let meta = match fs::metadata(&resolved) {
        Ok(m) => m,
        Err(e) => return fail_scrubbed(e, "READ_FILE_ERROR"),
    };
    if meta.len() > MAX_READ_BYTES {
        return ToolOutcome::failure("File too large (max 5 MiB)", "READ_FILE_ERROR");
    }
    match fs::read_to_string(&resolved) {
        Ok(content) => {
            let size = content.chars().count();
            ToolOutcome::success(json!({
                "success": true,
                "content": content,
                "path": resolved.to_string_lossy(),
                "size": size,
            }))
        }
        Err(e) => fail_scrubbed(e, "READ_FILE_ERROR"),
    }
}

pub fn write_file(args: &Value) -> ToolOutcome {
    let path = args.get("path").and_then(Value::as_str).unwrap_or("");
    let content_val = args.get("content");
    if path.is_empty() || content_val.is_none() || content_val.is_some_and(Value::is_null) {
        return ToolOutcome::failure(
            "Missing required parameters: path and content",
            "MISSING_PARAMETERS",
        );
    }
    let Some(content) = content_val.and_then(Value::as_str) else {
        return ToolOutcome::failure("content must be a string", "INVALID_PARAMETER");
    };
    if content.len() > MAX_WRITE_BYTES {
        return ToolOutcome::failure("Content too large (max 5 MiB)", "FILE_TOO_LARGE");
    }
    let resolved = match resolve_safe_path(path, AccessMode::Write) {
        Ok(p) => p,
        Err(code) => return ToolOutcome::failure(format!("Path not allowed ({code})"), code),
    };
    if let Some(parent) = resolved.parent()
        && let Err(pcode) = resolve_safe_path(&parent.to_string_lossy(), AccessMode::Write)
    {
        return ToolOutcome::failure(format!("Parent path not allowed ({pcode})"), pcode);
    }
    if let Some(parent) = resolved.parent()
        && let Err(e) = fs::create_dir_all(parent)
    {
        return fail_scrubbed(e, "WRITE_FILE_ERROR");
    }
    let mut opts = OpenOptions::new();
    opts.write(true)
        .create(true)
        .truncate(true)
        .mode(0o644)
        .custom_flags(libc_o_nofollow());
    match opts
        .open(&resolved)
        .and_then(|mut f| f.write_all(content.as_bytes()))
    {
        Ok(()) => {
            let size = content.chars().count();
            let path_str = resolved.to_string_lossy();
            ToolOutcome::success(json!({
                "success": true,
                "message": format!("File written to {path_str}"),
                "path": path_str,
                "size": size,
            }))
        }
        Err(e) => fail_scrubbed(e, "WRITE_FILE_ERROR"),
    }
}

#[cfg(target_os = "linux")]
const fn libc_o_nofollow() -> i32 {
    0o400000
}

#[cfg(not(target_os = "linux"))]
const fn libc_o_nofollow() -> i32 {
    0
}

pub fn list_dir(args: &Value) -> ToolOutcome {
    let raw_path = args.get("path").and_then(Value::as_str).unwrap_or("");
    let target = if raw_path.is_empty() || raw_path == "." {
        workspace_root().to_string_lossy().into_owned()
    } else {
        raw_path.to_string()
    };
    let resolved = match resolve_safe_path(&target, AccessMode::Read) {
        Ok(p) => p,
        Err(code) => return ToolOutcome::failure(format!("Path not allowed ({code})"), code),
    };
    if !resolved.exists() {
        return ToolOutcome::failure("Directory not found", "NOT_FOUND");
    }
    if !resolved.is_dir() {
        return ToolOutcome::failure("Path is not a directory", "NOT_A_DIRECTORY");
    }
    let entries = match fs::read_dir(&resolved) {
        Ok(rd) => rd,
        Err(e) => return fail_scrubbed(e, "LIST_DIR_ERROR"),
    };
    let mut items: Vec<String> = entries
        .filter_map(Result::ok)
        .filter_map(|e| e.file_name().into_string().ok())
        .collect();
    items.sort();
    let mut dirs = Vec::new();
    let mut files = Vec::new();
    for name in &items {
        let child = resolved.join(name);
        if child.is_dir() {
            dirs.push(name.clone());
        } else if child.is_file() {
            files.push(name.clone());
        }
    }
    ToolOutcome::success(json!({
        "success": true,
        "path": resolved.to_string_lossy(),
        "directories": dirs,
        "files": files,
        "total_items": items.len(),
    }))
}

fn tree_stats(src: &Path, total: &mut u64, files: &mut usize) {
    let Ok(entries) = fs::read_dir(src) else {
        return;
    };
    for entry in entries.filter_map(Result::ok) {
        if *total > MAX_COPY_BYTES || *files > MAX_COPY_FILES {
            return;
        }
        let path = entry.path();
        let Ok(meta) = fs::symlink_metadata(&path) else {
            continue;
        };
        if meta.file_type().is_dir() {
            tree_stats(&path, total, files);
        } else {
            *files += 1;
            *total = total.saturating_add(meta.len());
        }
    }
}

fn copy_dir_recursive(src: &Path, dst: &Path, overwrite: bool) -> std::io::Result<()> {
    if !dst.exists() {
        fs::create_dir_all(dst)?;
    } else if !overwrite && dst.is_dir() {
        // dirs_exist_ok=false behavior
        return Err(std::io::Error::new(
            std::io::ErrorKind::AlreadyExists,
            "destination directory exists",
        ));
    }
    for entry in fs::read_dir(src)? {
        let entry = entry?;
        let s_path = entry.path();
        if resolve_safe_path(&s_path.to_string_lossy(), AccessMode::Read) == Err("SECRET_PATH") {
            continue;
        }
        let d_path = dst.join(entry.file_name());
        let meta = fs::symlink_metadata(&s_path)?;
        if meta.file_type().is_symlink() {
            let target = fs::read_link(&s_path)?;
            if d_path.exists() {
                let _ = fs::remove_file(&d_path);
            }
            std::os::unix::fs::symlink(target, &d_path)?;
        } else if meta.is_dir() {
            copy_dir_recursive(&s_path, &d_path, overwrite)?;
        } else {
            if let Some(p) = d_path.parent() {
                fs::create_dir_all(p)?;
            }
            fs::copy(&s_path, &d_path)?;
        }
    }
    Ok(())
}

pub fn copy_file(args: &Value) -> ToolOutcome {
    let source = args.get("source").and_then(Value::as_str).unwrap_or("");
    let destination = args
        .get("destination")
        .and_then(Value::as_str)
        .unwrap_or("");
    let overwrite = match coerce_bool(args.get("overwrite"), false) {
        Ok(b) => b,
        Err(_) => {
            return ToolOutcome::failure(
                "Parameter 'overwrite' must be a boolean",
                "INVALID_PARAMETER",
            );
        }
    };
    let src = match resolve_safe_path(source, AccessMode::Read) {
        Ok(p) => p,
        Err(c) => return ToolOutcome::failure(format!("Source not allowed ({c})"), c),
    };
    let dst = match resolve_safe_path(destination, AccessMode::Write) {
        Ok(p) => p,
        Err(c) => return ToolOutcome::failure(format!("Destination not allowed ({c})"), c),
    };
    if !src.exists() {
        return ToolOutcome::failure(format!("Source not found: {}", src.display()), "NOT_FOUND");
    }
    if dst == src || dst.starts_with(&src) {
        return ToolOutcome::failure("Destination inside source", "INVALID_PARAMETER");
    }
    if dst.exists() && !overwrite {
        return ToolOutcome::failure(
            format!(
                "Destination already exists: {} (set overwrite=True)",
                dst.display()
            ),
            "EXISTS",
        );
    }
    if src.is_dir() {
        let (mut total, mut files) = (0u64, 0usize);
        tree_stats(&src, &mut total, &mut files);
        if total > MAX_COPY_BYTES || files > MAX_COPY_FILES {
            return ToolOutcome::failure("Copy exceeds 200 MiB / 10000 files", "COPY_TOO_LARGE");
        }
        if let Err(e) = copy_dir_recursive(&src, &dst, overwrite) {
            return fail_scrubbed(e, "COPY_FILE_ERROR");
        }
    } else {
        if let Some(p) = dst.parent()
            && let Err(e) = fs::create_dir_all(p)
        {
            return fail_scrubbed(e, "COPY_FILE_ERROR");
        }
        if let Err(e) = fs::copy(&src, &dst) {
            return fail_scrubbed(e, "COPY_FILE_ERROR");
        }
    }
    ToolOutcome::success(json!({
        "success": true,
        "source": src.to_string_lossy(),
        "destination": dst.to_string_lossy(),
    }))
}

pub fn move_file(args: &Value) -> ToolOutcome {
    let source = args.get("source").and_then(Value::as_str).unwrap_or("");
    let destination = args
        .get("destination")
        .and_then(Value::as_str)
        .unwrap_or("");
    let overwrite = match coerce_bool(args.get("overwrite"), false) {
        Ok(b) => b,
        Err(_) => {
            return ToolOutcome::failure(
                "Parameter 'overwrite' must be a boolean",
                "INVALID_PARAMETER",
            );
        }
    };
    let src = match resolve_safe_path(source, AccessMode::Delete) {
        Ok(p) => p,
        Err(c) => return ToolOutcome::failure(format!("Source not allowed ({c})"), c),
    };
    let dst = match resolve_safe_path(destination, AccessMode::Write) {
        Ok(p) => p,
        Err(c) => return ToolOutcome::failure(format!("Destination not allowed ({c})"), c),
    };
    if !src.exists() {
        return ToolOutcome::failure(format!("Source not found: {}", src.display()), "NOT_FOUND");
    }
    if dst == src || dst.starts_with(&src) {
        return ToolOutcome::failure("Destination inside source", "INVALID_PARAMETER");
    }
    if dst.exists() && !overwrite {
        return ToolOutcome::failure(
            format!(
                "Destination already exists: {} (set overwrite=True)",
                dst.display()
            ),
            "EXISTS",
        );
    }
    if let Some(p) = dst.parent()
        && let Err(e) = fs::create_dir_all(p)
    {
        return fail_scrubbed(e, "MOVE_FILE_ERROR");
    }
    if let Err(e) = fs::rename(&src, &dst) {
        // Cross-device fallback: copy + remove
        let cross_res = if src.is_dir() {
            copy_dir_recursive(&src, &dst, overwrite).and_then(|()| fs::remove_dir_all(&src))
        } else {
            fs::copy(&src, &dst).and_then(|_| fs::remove_file(&src))
        };
        if let Err(e2) = cross_res {
            return fail_scrubbed(format!("{e}; {e2}"), "MOVE_FILE_ERROR");
        }
    }
    ToolOutcome::success(json!({
        "success": true,
        "source": src.to_string_lossy(),
        "destination": dst.to_string_lossy(),
    }))
}

pub fn delete_file(args: &Value) -> ToolOutcome {
    let path = args.get("path").and_then(Value::as_str).unwrap_or("");
    let force = match coerce_bool(args.get("force"), false) {
        Ok(b) => b,
        Err(_) => {
            return ToolOutcome::failure(
                "Parameter 'force' must be a boolean",
                "INVALID_PARAMETER",
            );
        }
    };
    if path.starts_with('/')
        && let Ok(meta) = fs::symlink_metadata(path)
        && meta.file_type().is_symlink()
    {
        let parent_str = Path::new(path)
            .parent()
            .map(|p| p.to_string_lossy().into_owned())
            .unwrap_or_default();
        if let Err(pc) = resolve_safe_path(&parent_str, AccessMode::Write) {
            return ToolOutcome::failure(format!("Path not allowed ({pc})"), pc);
        }
        return match fs::remove_file(path) {
            Ok(()) => ToolOutcome::success(json!({"success": true, "path": path})),
            Err(e) => fail_scrubbed(e, "DELETE_FILE_ERROR"),
        };
    }

    let resolved = match resolve_safe_path(path, AccessMode::Delete) {
        Ok(p) => p,
        Err(code) => return ToolOutcome::failure(format!("Path not allowed ({code})"), code),
    };
    if !resolved.exists() {
        return ToolOutcome::failure(
            format!("Path not found: {}", resolved.display()),
            "NOT_FOUND",
        );
    }
    if resolved.is_dir() {
        if force {
            if !is_recursive_delete_allowed(&resolved) {
                return ToolOutcome::failure(
                    "Recursive delete only allowed for cache/tmp locations; operator must delete manually",
                    "DESTRUCTIVE_OP_REQUIRES_CONFIRMATION",
                );
            }
            if let Err(e) = fs::remove_dir_all(&resolved) {
                return fail_scrubbed(e, "DELETE_FILE_ERROR");
            }
        } else {
            let not_empty = fs::read_dir(&resolved)
                .map(|mut rd| rd.next().is_some())
                .unwrap_or(false);
            if not_empty {
                return ToolOutcome::failure(
                    "Directory not empty (use force=True)",
                    "DIRECTORY_NOT_EMPTY",
                );
            }
            if let Err(e) = fs::remove_dir(&resolved) {
                return fail_scrubbed(e, "DELETE_FILE_ERROR");
            }
        }
    } else if let Err(e) = fs::remove_file(&resolved) {
        return fail_scrubbed(e, "DELETE_FILE_ERROR");
    }
    ToolOutcome::success(json!({
        "success": true,
        "path": resolved.to_string_lossy(),
    }))
}

struct GrepState<'a> {
    regex: &'a regex::Regex,
    max_results: usize,
    deadline: Instant,
    matches: Vec<Value>,
    skipped: usize,
    timed_out: bool,
}

fn grep_walk(dir: &Path, state: &mut GrepState<'_>) {
    if Instant::now() > state.deadline {
        state.timed_out = true;
        return;
    }
    if state.matches.len() >= state.max_results {
        return;
    }
    let Ok(entries) = fs::read_dir(dir) else {
        return;
    };
    for entry in entries.filter_map(Result::ok) {
        if Instant::now() > state.deadline {
            state.timed_out = true;
            return;
        }
        if state.matches.len() >= state.max_results {
            return;
        }
        let path = entry.path();
        let Ok(meta) = fs::symlink_metadata(&path) else {
            continue;
        };
        if meta.file_type().is_symlink() {
            continue;
        }
        let name = entry.file_name();
        let name_str = name.to_string_lossy();
        if meta.is_dir() {
            if name_str.starts_with('.') || GREP_SKIP_DIRS.contains(&name_str.as_ref()) {
                continue;
            }
            grep_walk(&path, state);
        } else if meta.is_file() {
            let Ok(resolved) = resolve_safe_path(&path.to_string_lossy(), AccessMode::Read) else {
                state.skipped += 1;
                continue;
            };
            if meta.len() > MAX_GREP_FILE_BYTES {
                state.skipped += 1;
                continue;
            }
            let Ok(content) = fs::read_to_string(&resolved) else {
                continue;
            };
            for (idx, line) in content.lines().enumerate() {
                let slice: String = line.chars().take(MAX_GREP_LINE).collect();
                if state.regex.is_match(&slice) {
                    let trimmed: String = line.trim().chars().take(500).collect();
                    state.matches.push(json!({
                        "file": resolved.to_string_lossy(),
                        "line_number": idx + 1,
                        "line": scrub_sensitive_data(&trimmed),
                    }));
                    if state.matches.len() >= state.max_results {
                        return;
                    }
                }
            }
        }
    }
}

pub fn grep_files(args: &Value) -> ToolOutcome {
    let directory = args.get("directory").and_then(Value::as_str).unwrap_or(".");
    let pattern = args.get("pattern").and_then(Value::as_str).unwrap_or("");
    let case_sensitive = match coerce_bool(args.get("case_sensitive"), false) {
        Ok(b) => b,
        Err(_) => {
            return ToolOutcome::failure(
                "Parameter 'case_sensitive' must be a boolean",
                "INVALID_PARAMETER",
            );
        }
    };
    let max_results = match coerce_int(args.get("max_results"), 50, 1, 500) {
        Ok(n) => n as usize,
        Err(_) => {
            return ToolOutcome::failure(
                "Parameter 'max_results' must be an integer",
                "INVALID_PARAMETER",
            );
        }
    };
    let root = match resolve_safe_path(directory, AccessMode::Read) {
        Ok(p) => p,
        Err(c) => return ToolOutcome::failure(format!("Directory not allowed ({c})"), c),
    };
    if !root.is_dir() {
        return ToolOutcome::failure("Directory not found", "NOT_FOUND");
    }
    if pattern.is_empty() || pattern.len() > 512 {
        return ToolOutcome::failure("Invalid pattern (empty or > 512 chars)", "INVALID_PATTERN");
    }
    let regex = match RegexBuilder::new(pattern)
        .case_insensitive(!case_sensitive)
        .build()
    {
        Ok(r) => r,
        Err(e) => return ToolOutcome::failure(format!("Invalid regex: {e}"), "INVALID_PATTERN"),
    };

    let mut state = GrepState {
        regex: &regex,
        max_results,
        deadline: Instant::now() + Duration::from_secs(GREP_DEADLINE_SECS),
        matches: Vec::new(),
        skipped: 0,
        timed_out: false,
    };
    grep_walk(&root, &mut state);
    let total = state.matches.len();
    ToolOutcome::success(json!({
        "success": true,
        "matches": state.matches,
        "total_matches": total,
        "truncated": total >= max_results,
        "skipped_files": state.skipped,
        "timed_out": state.timed_out,
    }))
}
