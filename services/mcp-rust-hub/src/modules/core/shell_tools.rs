//! Eksekusi perintah read-only tanpa shell (`run_shell`) + validasi kebijakan per-binary.
//! Paritas `servers/core/tools/shell.py`.

use std::path::Path;
use std::sync::OnceLock;

use regex::Regex;
use serde_json::{Value, json};

use crate::modules::core::exec::{DEFAULT_MAX_OUTPUT_BYTES, run_exec_guarded};
use crate::modules::core::pathguard::{
    AccessMode, resolve_safe_path, scrub_sensitive_data, workspace_root,
};
use crate::outcome::ToolOutcome;

const MAX_COMMAND_LEN: usize = 1024;
const COMMAND_TIMEOUT: f64 = 10.0;
const FORBIDDEN_CHARS: &str = "\n\r\x00;&|`$<>(){}*?[]~!#\\";

pub const ALLOWED_COMMANDS: [&str; 17] = [
    "ls", "pwd", "whoami", "date", "cat", "grep", "find", "echo", "df", "free", "uname", "ps",
    "top", "python3", "python", "pip", "git",
];

const LS_FLAGS: [&str; 8] = ["-l", "-a", "-h", "-la", "-al", "-lah", "-lh", "-1"];
const GREP_FLAGS: [&str; 9] = ["-r", "-i", "-n", "-l", "-c", "-E", "-F", "-w", "-v"];
const FIND_PREDICATES: [&str; 11] = [
    "-name",
    "-iname",
    "-type",
    "-maxdepth",
    "-mindepth",
    "-path",
    "-ipath",
    "-size",
    "-mtime",
    "-newer",
    "-print",
];
const GIT_SUBCOMMANDS: [&str; 9] = [
    "status",
    "log",
    "diff",
    "show",
    "branch",
    "remote",
    "rev-parse",
    "ls-files",
    "blame",
];
const GIT_BAD_ARG_PREFIXES: [&str; 13] = [
    "--output",
    "--ext-diff",
    "--textconv",
    "--upload-pack",
    "--exec",
    "--receive-pack",
    "--no-index",
    "--git-dir",
    "--work-tree",
    "--exec-path",
    "--config-env",
    "-O",
    "--open-files-in-pager",
];
const GIT_BRANCH_FLAGS: [&str; 6] = ["-a", "-r", "-v", "-vv", "--list", "--show-current"];

fn name_re() -> &'static Regex {
    static RE: OnceLock<Regex> = OnceLock::new();
    RE.get_or_init(|| Regex::new(r"^[A-Za-z0-9._-]{1,100}$").expect("name regex"))
}

fn git_env_re() -> &'static Regex {
    static RE: OnceLock<Regex> = OnceLock::new();
    RE.get_or_init(|| Regex::new(r"(^|[/:])\.env").expect("git env regex"))
}

fn err_msg(code: &str, msg: &str) -> Result<Vec<String>, String> {
    if msg.is_empty() {
        Err(code.to_string())
    } else {
        Err(format!("{code}: {msg}"))
    }
}

/// Tokenisasi mirip `shlex.split(..., posix=True)`.
fn shlex_split(input: &str) -> Result<Vec<String>, ()> {
    let mut tokens = Vec::new();
    let mut current = String::new();
    let mut in_token = false;
    let mut quote: Option<char> = None;

    for ch in input.chars() {
        match quote {
            Some(q) => {
                if ch == q {
                    quote = None;
                } else {
                    current.push(ch);
                }
            }
            None => {
                if ch == '\'' || ch == '"' {
                    quote = Some(ch);
                    in_token = true;
                } else if ch.is_whitespace() {
                    if in_token {
                        tokens.push(std::mem::take(&mut current));
                        in_token = false;
                    }
                } else {
                    current.push(ch);
                    in_token = true;
                }
            }
        }
    }
    if quote.is_some() {
        return Err(());
    }
    if in_token {
        tokens.push(current);
    }
    Ok(tokens)
}

pub fn find_in_path(bin: &str) -> Option<String> {
    let path_var = std::env::var("PATH").unwrap_or_else(|_| "/usr/bin:/bin".to_string());
    for dir in std::env::split_paths(&path_var) {
        let candidate = dir.join(bin);
        if candidate.is_file() {
            return Some(candidate.to_string_lossy().into_owned());
        }
    }
    None
}

fn validate_paths(args: &[String], lo: usize, hi: usize) -> Result<Vec<String>, String> {
    if args.len() < lo || args.len() > hi {
        return err_msg("ARGUMENT_NOT_ALLOWED", &format!("butuh {lo}..{hi} path"));
    }
    let ws = workspace_root();
    let mut out = Vec::with_capacity(args.len());
    for a in args {
        let cand = if a.starts_with('/') {
            a.clone()
        } else {
            ws.join(a).to_string_lossy().into_owned()
        };
        match resolve_safe_path(&cand, AccessMode::Read) {
            Ok(p) => out.push(p.to_string_lossy().into_owned()),
            Err(code) => return err_msg("PATH_NOT_ALLOWED", code),
        }
    }
    Ok(out)
}

fn split_flags(args: &[String], allowed: &[&str]) -> Result<(Vec<String>, Vec<String>), String> {
    let mut flags = Vec::new();
    let mut rest = Vec::new();
    for a in args {
        if a.starts_with('-') && a.len() > 1 && rest.is_empty() {
            if !allowed.contains(&a.as_str()) {
                return Err(format!("ARGUMENT_NOT_ALLOWED: {a}"));
            }
            flags.push(a.clone());
        } else {
            rest.push(a.clone());
        }
    }
    Ok((flags, rest))
}

fn expand_short(args: &[String], allowed: &[&str]) -> Vec<String> {
    let mut out = Vec::new();
    let mut done = false;
    for a in args {
        if !done
            && a.starts_with('-')
            && !a.starts_with("--")
            && a.len() > 2
            && !allowed.contains(&a.as_str())
            && a[1..].chars().all(|ch| {
                let flag = format!("-{ch}");
                allowed.contains(&flag.as_str())
            })
        {
            for ch in a[1..].chars() {
                out.push(format!("-{ch}"));
            }
        } else {
            if !a.starts_with('-') {
                done = true;
            }
            out.push(a.clone());
        }
    }
    out
}

fn policy_ls(args: &[String]) -> Result<Vec<String>, String> {
    let (mut flags, rest) = split_flags(args, &LS_FLAGS)?;
    if rest.is_empty() {
        return Ok(flags);
    }
    let paths = validate_paths(&rest, 1, 20)?;
    flags.extend(paths);
    Ok(flags)
}

fn policy_cat(args: &[String]) -> Result<Vec<String>, String> {
    let (mut flags, rest) = split_flags(args, &["-n"])?;
    let paths = validate_paths(&rest, 1, 5)?;
    flags.extend(paths);
    Ok(flags)
}

fn policy_grep(args: &[String]) -> Result<Vec<String>, String> {
    let expanded = expand_short(args, &GREP_FLAGS);
    let (mut flags, rest) = split_flags(&expanded, &GREP_FLAGS)?;
    if rest.len() < 2 {
        return err_msg("ARGUMENT_NOT_ALLOWED", "butuh pola dan >=1 path");
    }
    let pattern = &rest[0];
    let paths = validate_paths(&rest[1..], 1, 20)?;
    if flags.iter().any(|f| f == "-r") {
        flags.extend([
            "--exclude=.env*".to_string(),
            "--exclude=*.pem".to_string(),
            "--exclude=*.key".to_string(),
            "--exclude-dir=.git".to_string(),
            "--exclude-dir=.venv".to_string(),
            "--exclude-dir=env".to_string(),
        ]);
    }
    flags.push("--".to_string());
    flags.push(pattern.clone());
    flags.extend(paths);
    Ok(flags)
}

fn policy_find(args: &[String]) -> Result<Vec<String>, String> {
    let mut i = 0;
    while i < args.len() && !args[i].starts_with('-') {
        i += 1;
    }
    let mut out = validate_paths(&args[..i], 1, 10)?;
    for tok in &args[i..] {
        if tok.starts_with('-') && !FIND_PREDICATES.contains(&tok.as_str()) {
            return err_msg("ARGUMENT_NOT_ALLOWED", tok);
        }
        out.push(tok.clone());
    }
    Ok(out)
}

fn policy_git(args: &[String]) -> Result<Vec<String>, String> {
    let Some(sub) = args.first() else {
        return err_msg("ARGUMENT_NOT_ALLOWED", "subcommand git tidak diizinkan");
    };
    if !GIT_SUBCOMMANDS.contains(&sub.as_str()) {
        return err_msg("ARGUMENT_NOT_ALLOWED", "subcommand git tidak diizinkan");
    }
    let rest = &args[1..];
    for a in rest {
        if GIT_BAD_ARG_PREFIXES.iter().any(|p| a.starts_with(p))
            || a.starts_with("-c")
            || a.starts_with("-C")
        {
            return err_msg("ARGUMENT_NOT_ALLOWED", a);
        }
        if a.contains("config/env") || git_env_re().is_match(a) {
            return err_msg("PATH_NOT_ALLOWED", "SECRET_PATH");
        }
    }
    if sub == "branch" && !rest.iter().all(|a| GIT_BRANCH_FLAGS.contains(&a.as_str())) {
        return err_msg("ARGUMENT_NOT_ALLOWED", "git branch");
    }
    if sub == "remote" && !rest.is_empty() && rest != ["-v"] {
        return err_msg("ARGUMENT_NOT_ALLOWED", "git remote");
    }
    let mut out = vec![sub.clone()];
    if matches!(sub.as_str(), "diff" | "show" | "log") {
        out.push("--no-ext-diff".to_string());
        out.push("--no-textconv".to_string());
    }
    out.extend(rest.iter().cloned());
    Ok(out)
}

fn build_argv(command: &str) -> Result<Vec<String>, String> {
    if command.trim().is_empty() {
        return err_msg("COMMAND_NOT_ALLOWED", "perintah kosong");
    }
    if command.len() > MAX_COMMAND_LEN {
        return err_msg("FORBIDDEN_METACHARACTER", "perintah terlalu panjang");
    }
    if command.chars().any(|c| FORBIDDEN_CHARS.contains(c)) {
        return err_msg("FORBIDDEN_METACHARACTER", "");
    }
    let parts = shlex_split(command).map_err(|()| "PARSE_ERROR".to_string())?;
    if parts.is_empty() {
        return err_msg("COMMAND_NOT_ALLOWED", "perintah kosong");
    }
    let base = parts[0].as_str();
    let args = &parts[1..];
    let built = match base {
        "ls" => policy_ls(args)?,
        "pwd" | "whoami" => {
            if args.is_empty() {
                Vec::new()
            } else {
                return err_msg("ARGUMENT_NOT_ALLOWED", "");
            }
        }
        "date" => {
            if args.is_empty() || (args.len() == 1 && args[0].starts_with('+')) {
                args.to_vec()
            } else {
                return err_msg("ARGUMENT_NOT_ALLOWED", "");
            }
        }
        "cat" => policy_cat(args)?,
        "grep" => policy_grep(args)?,
        "find" => policy_find(args)?,
        "echo" => args.to_vec(),
        "df" | "free" => {
            if args.iter().all(|a| a == "-h") {
                args.to_vec()
            } else {
                return err_msg("ARGUMENT_NOT_ALLOWED", "");
            }
        }
        "uname" => {
            if args
                .iter()
                .all(|a| matches!(a.as_str(), "-a" | "-r" | "-m" | "-s"))
            {
                args.to_vec()
            } else {
                return err_msg("ARGUMENT_NOT_ALLOWED", "");
            }
        }
        "ps" => {
            if args.is_empty() || args == ["aux"] {
                args.to_vec()
            } else {
                return err_msg("ARGUMENT_NOT_ALLOWED", "");
            }
        }
        "top" => {
            if args == ["-b", "-n", "1"] {
                args.to_vec()
            } else {
                return err_msg("ARGUMENT_NOT_ALLOWED", "");
            }
        }
        "python3" | "python" => {
            if args == ["--version"] {
                args.to_vec()
            } else {
                return err_msg("ARGUMENT_NOT_ALLOWED", "");
            }
        }
        "pip" => {
            if args == ["list"]
                || args == ["freeze"]
                || (args.len() == 2 && args[0] == "show" && name_re().is_match(&args[1]))
            {
                args.to_vec()
            } else {
                return err_msg("ARGUMENT_NOT_ALLOWED", "");
            }
        }
        "git" => policy_git(args)?,
        _ => return err_msg("COMMAND_NOT_ALLOWED", base),
    };

    let Some(exe) = find_in_path(base) else {
        return err_msg("COMMAND_NOT_ALLOWED", &format!("{base} tidak ditemukan"));
    };
    let mut argv = vec![exe];
    if base == "git" {
        argv.extend([
            "--no-pager".to_string(),
            "-c".to_string(),
            "core.fsmonitor=".to_string(),
            "-c".to_string(),
            "core.hooksPath=/dev/null".to_string(),
            "-c".to_string(),
            "core.pager=cat".to_string(),
            "-c".to_string(),
            "diff.external=".to_string(),
            "-c".to_string(),
            "protocol.ext.allow=never".to_string(),
        ]);
    }
    argv.extend(built);
    Ok(argv)
}

pub fn validate_command_str(command: &str) -> (bool, String) {
    match build_argv(command) {
        Ok(_) => (true, String::new()),
        Err(msg) => (false, msg),
    }
}

pub fn run_shell(args: &Value) -> ToolOutcome {
    let Some(command) = args
        .get("command")
        .and_then(Value::as_str)
        .filter(|s| !s.is_empty())
    else {
        return ToolOutcome::failure("Missing required parameter: command", "MISSING_PARAMETERS");
    };
    let argv = match build_argv(command) {
        Ok(v) => v,
        Err(msg) => {
            let code = msg.split(':').next().unwrap_or("COMMAND_NOT_ALLOWED");
            return ToolOutcome::failure(msg.clone(), code);
        }
    };
    let ws = workspace_root();
    let cwd = Path::new(&ws);
    let res = match run_exec_guarded(&argv, Some(cwd), COMMAND_TIMEOUT, DEFAULT_MAX_OUTPUT_BYTES) {
        Ok(r) => r,
        Err(e) => return ToolOutcome::failure(scrub_sensitive_data(&e), "SHELL_COMMAND_ERROR"),
    };
    if res.timed_out {
        return ToolOutcome::failure(
            "COMMAND_TIMEOUT: Command timed out after 10 seconds",
            "COMMAND_TIMEOUT",
        );
    }
    let stdout = scrub_sensitive_data(res.stdout.trim());
    let stderr = scrub_sensitive_data(res.stderr.trim());
    if res.returncode == 0 {
        ToolOutcome::success(json!({
            "success": true,
            "stdout": stdout,
            "stderr": stderr,
            "returncode": res.returncode,
            "truncated": res.truncated,
        }))
    } else {
        let msg = if !stderr.is_empty() {
            stderr
        } else {
            "Error".to_string()
        };
        ToolOutcome::failure(msg, "SHELL_COMMAND_ERROR")
    }
}
