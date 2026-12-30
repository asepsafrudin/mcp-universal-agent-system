//! Eksekusi proses tanpa shell dengan env minimal, batas output, dan killpg timeout.
//! Paritas `servers/security_primitives.py` (`run_exec_guarded`).

use std::collections::HashMap;
use std::io::Read;
use std::os::unix::process::CommandExt;
use std::path::Path;
use std::process::{Command, Stdio};
use std::thread;
use std::time::{Duration, Instant};

use crate::modules::core::pathguard::scrub_sensitive_data;

pub const DEFAULT_MAX_OUTPUT_BYTES: usize = 1_048_576;

#[derive(Debug, Clone)]
pub struct ExecResult {
    pub returncode: i32,
    pub stdout: String,
    pub stderr: String,
    pub timed_out: bool,
    pub elapsed_ms: u64,
    pub truncated: bool,
}

pub fn minimal_env() -> HashMap<String, String> {
    let mut env = HashMap::new();
    let path_val = std::env::var("PATH").unwrap_or_else(|_| "/usr/bin:/bin".to_string());
    let home_val = std::env::var("HOME").unwrap_or_else(|_| "/tmp".to_string());
    env.insert("PATH".to_string(), path_val);
    env.insert("HOME".to_string(), home_val);
    env.insert("LANG".to_string(), "C.UTF-8".to_string());
    env.insert("LC_ALL".to_string(), "C.UTF-8".to_string());
    env.insert("PAGER".to_string(), "cat".to_string());
    env.insert("GIT_PAGER".to_string(), "cat".to_string());
    env.insert("GIT_TERMINAL_PROMPT".to_string(), "0".to_string());
    env.insert("GIT_CONFIG_NOSYSTEM".to_string(), "1".to_string());
    env.insert("TERM".to_string(), "dumb".to_string());
    env
}

fn read_capped<R: Read>(mut reader: R, cap: usize) -> (Vec<u8>, bool) {
    let mut out = Vec::new();
    let mut buf = [0u8; 8192];
    let mut truncated = false;
    loop {
        match reader.read(&mut buf) {
            Ok(0) => break,
            Ok(n) => {
                if out.len() < cap {
                    let take = (cap - out.len()).min(n);
                    out.extend_from_slice(&buf[..take]);
                    if take < n {
                        truncated = true;
                    }
                } else {
                    truncated = true;
                }
            }
            Err(_) => break,
        }
    }
    (out, truncated)
}

fn kill_process_group(pid: u32) {
    let pgid_arg = format!("-{pid}");
    let _ = Command::new("/bin/kill")
        .args(["-KILL", &pgid_arg])
        .stdin(Stdio::null())
        .stdout(Stdio::null())
        .stderr(Stdio::null())
        .status();
}

pub fn run_exec_guarded(
    argv: &[String],
    cwd: Option<&Path>,
    timeout_secs: f64,
    max_output_bytes: usize,
) -> Result<ExecResult, String> {
    if argv.is_empty() {
        return Err("empty argv".to_string());
    }
    let started = Instant::now();
    let mut cmd = Command::new(&argv[0]);
    if argv.len() > 1 {
        cmd.args(&argv[1..]);
    }
    if let Some(dir) = cwd {
        cmd.current_dir(dir);
    }
    cmd.env_clear()
        .envs(minimal_env())
        .stdin(Stdio::null())
        .stdout(Stdio::piped())
        .stderr(Stdio::piped())
        .process_group(0);

    let mut child = cmd
        .spawn()
        .map_err(|e| scrub_sensitive_data(&e.to_string()))?;
    let pid = child.id();

    let stdout_pipe = child.stdout.take();
    let stderr_pipe = child.stderr.take();
    let cap = max_output_bytes.max(1024);

    let out_handle = thread::spawn(move || match stdout_pipe {
        Some(r) => read_capped(r, cap),
        None => (Vec::new(), false),
    });
    let err_handle = thread::spawn(move || match stderr_pipe {
        Some(r) => read_capped(r, cap),
        None => (Vec::new(), false),
    });

    let deadline = Duration::from_secs_f64(timeout_secs.max(0.1));
    let mut timed_out = false;
    let status = loop {
        match child.try_wait() {
            Ok(Some(st)) => break Some(st),
            Ok(None) => {
                if started.elapsed() >= deadline {
                    timed_out = true;
                    kill_process_group(pid);
                    let _ = child.kill();
                    break child.wait().ok();
                }
                thread::sleep(Duration::from_millis(15));
            }
            Err(_) => break None,
        }
    };

    let (stdout_bytes, out_trunc) = out_handle.join().unwrap_or_default();
    let (stderr_bytes, err_trunc) = err_handle.join().unwrap_or_default();

    let returncode = if timed_out {
        -9
    } else {
        status.and_then(|s| s.code()).unwrap_or(-1)
    };

    let stdout = scrub_sensitive_data(&String::from_utf8_lossy(&stdout_bytes));
    let stderr = scrub_sensitive_data(&String::from_utf8_lossy(&stderr_bytes));

    Ok(ExecResult {
        returncode,
        stdout,
        stderr,
        timed_out,
        elapsed_ms: started.elapsed().as_millis() as u64,
        truncated: out_trunc || err_trunc,
    })
}
