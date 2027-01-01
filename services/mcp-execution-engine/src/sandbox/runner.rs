//! Interpreter discovery, process spawning, timeout and output capture.
//!
//! Nothing in this module knows about MCP — it turns a
//! "run this file with this language" request into a bounded child process
//! and a [`RawRun`] result.

use std::path::{Path, PathBuf};
use std::process::Stdio;
use std::time::{Duration, Instant};

use tokio::io::{AsyncRead, AsyncReadExt, AsyncWriteExt};
use tokio::process::Command;

use super::{Language, SandboxError};

/// A resolved interpreter invocation for one source file.
#[derive(Debug)]
pub struct LaunchSpec {
    pub program: PathBuf,
    pub args: Vec<String>,
}

/// Everything needed to perform one bounded run.
#[derive(Debug)]
pub struct RunRequest {
    pub program: PathBuf,
    pub args: Vec<String>,
    /// Working directory for the child — the per-run temp workspace.
    pub cwd: PathBuf,
    pub stdin: Option<String>,
    pub timeout: Duration,
    pub max_output_bytes: usize,
}

/// Raw outcome of one child process, before it is shaped into
/// [`super::ExecutionOutput`].
#[derive(Debug)]
pub struct RawRun {
    pub exit_code: Option<i32>,
    pub stdout: String,
    pub stderr: String,
    pub duration_ms: u64,
    pub timed_out: bool,
    pub output_truncated: bool,
}

/// Resolve how to execute `language` for the given source file.
///
/// - **Python:** `python3`, falling back to `python`.
/// - **JavaScript:** `node`.
/// - **TypeScript:** Node with native type stripping
///   (`--experimental-strip-types`, Node >= 22.6) when available, otherwise
///   `tsx` or `ts-node` from PATH, otherwise a clear, actionable error.
pub async fn resolve_launch(language: Language, source: &Path) -> Result<LaunchSpec, SandboxError> {
    let source_arg = source.display().to_string();

    match language {
        Language::Python => {
            let program = find_program("python3")
                .or_else(|| find_program("python"))
                .ok_or_else(|| SandboxError::RuntimeNotFound {
                    language,
                    tried: "python3, python".to_string(),
                })?;
            Ok(LaunchSpec {
                program,
                args: vec![source_arg],
            })
        }
        Language::JavaScript => {
            let program = require_node(language)?;
            Ok(LaunchSpec {
                program,
                args: vec![source_arg],
            })
        }
        Language::TypeScript => {
            let node = require_node(language)?;
            if node_supports_type_stripping(&node).await {
                return Ok(LaunchSpec {
                    program: node,
                    args: vec!["--experimental-strip-types".to_string(), source_arg],
                });
            }
            if let Some(tsx) = find_program("tsx") {
                return Ok(LaunchSpec {
                    program: tsx,
                    args: vec![source_arg],
                });
            }
            if let Some(ts_node) = find_program("ts-node") {
                return Ok(LaunchSpec {
                    program: ts_node,
                    args: vec!["--transpile-only".to_string(), source_arg],
                });
            }
            Err(SandboxError::TypeScriptUnsupported(
                "TypeScript needs Node.js >= 22.6 (native --experimental-strip-types), \
                 or `tsx` / `ts-node` available on PATH"
                    .to_string(),
            ))
        }
    }
}

fn require_node(language: Language) -> Result<PathBuf, SandboxError> {
    find_program("node").ok_or_else(|| SandboxError::RuntimeNotFound {
        language,
        tried: "node".to_string(),
    })
}

/// Locate an executable on `PATH`.
pub fn find_program(name: &str) -> Option<PathBuf> {
    let path_var = std::env::var_os("PATH")?;
    for dir in std::env::split_paths(&path_var) {
        let candidate = dir.join(name);
        if is_executable(&candidate) {
            return Some(candidate);
        }
        #[cfg(windows)]
        {
            let with_exe = dir.join(format!("{name}.exe"));
            if is_executable(&with_exe) {
                return Some(with_exe);
            }
        }
    }
    None
}

fn is_executable(path: &Path) -> bool {
    #[cfg(unix)]
    {
        use std::os::unix::fs::PermissionsExt;
        path.metadata()
            .map(|meta| meta.is_file() && meta.permissions().mode() & 0o111 != 0)
            .unwrap_or(false)
    }
    #[cfg(not(unix))]
    {
        path.is_file()
    }
}

/// Probe once whether this Node build understands the type-stripping flag.
/// `node --experimental-strip-types -e "0"` exits 0 only when supported.
async fn node_supports_type_stripping(node: &Path) -> bool {
    Command::new(node)
        .arg("--experimental-strip-types")
        .arg("--eval")
        .arg("0")
        .stdin(Stdio::null())
        .stdout(Stdio::null())
        .stderr(Stdio::null())
        .status()
        .await
        .map(|status| status.success())
        .unwrap_or(false)
}

/// Spawn, bound and observe one child process.
pub async fn run(req: RunRequest) -> Result<RawRun, SandboxError> {
    let mut command = Command::new(&req.program);
    command
        .args(&req.args)
        .current_dir(&req.cwd)
        // Scrub the host environment: only an explicit allow-list survives,
        // so API keys and other secrets never reach executed code.
        .env_clear()
        .env("PATH", "/usr/local/bin:/usr/bin:/bin")
        .env("HOME", &req.cwd)
        .env("TMPDIR", &req.cwd)
        .env("LANG", "C.UTF-8")
        .env("LC_ALL", "C.UTF-8")
        // Unbuffered output: nothing is lost when a timeout kills the process.
        .env("PYTHONUNBUFFERED", "1")
        .env("PYTHONIOENCODING", "utf-8")
        .stdin(Stdio::piped())
        .stdout(Stdio::piped())
        .stderr(Stdio::piped())
        .kill_on_drop(true);

    #[cfg(unix)]
    configure_unix_isolation(&mut command, req.timeout);

    let started = Instant::now();
    let mut child = command.spawn().map_err(|source| SandboxError::Spawn {
        interpreter: req.program.display().to_string(),
        source,
    })?;

    #[cfg(unix)]
    let mut pg_guard = ProcessGroupGuard::new(child.id());

    // Drain both pipes concurrently with waiting, so a chatty program can
    // never dead-lock on a full pipe buffer.
    let stdout_reader = child
        .stdout
        .take()
        .ok_or_else(|| SandboxError::Internal("stdout pipe unavailable".to_string()))?;
    let stderr_reader = child
        .stderr
        .take()
        .ok_or_else(|| SandboxError::Internal("stderr pipe unavailable".to_string()))?;
    let stdout_task = tokio::spawn(read_capped(stdout_reader, req.max_output_bytes));
    let stderr_task = tokio::spawn(read_capped(stderr_reader, req.max_output_bytes));

    // Feed stdin (if any), then always close it so the program sees EOF.
    let stdin_task = match (child.stdin.take(), req.stdin) {
        (Some(mut pipe), Some(input)) => Some(tokio::spawn(async move {
            let _ = pipe.write_all(input.as_bytes()).await;
            let _ = pipe.shutdown().await;
        })),
        (Some(pipe), None) => {
            drop(pipe);
            None
        }
        (None, _) => None,
    };

    // Hard wall-clock timeout. `Child::wait` itself is cancel-safe, and on
    // expiry we SIGKILL the entire process group before reaping.
    let mut timed_out = false;
    let status = match tokio::time::timeout(req.timeout, child.wait()).await {
        Ok(result) => {
            result.map_err(|err| SandboxError::Io(format!("waiting for child: {err}")))?
        }
        Err(_) => {
            timed_out = true;
            #[cfg(unix)]
            pg_guard.kill_group();
            child.start_kill().ok();
            child
                .wait()
                .await
                .map_err(|err| SandboxError::Io(format!("reaping child after kill: {err}")))?
        }
    };
    let duration_ms = u64::try_from(started.elapsed().as_millis()).unwrap_or(u64::MAX);
    // The leader is gone (exit, signal or timeout): sweep any descendants left
    // in its process group, otherwise they keep the stdout/stderr pipes open
    // and the readers below would block until they exit on their own.
    #[cfg(unix)]
    {
        pg_guard.kill_group();
        pg_guard.disarm();
    }

    if let Some(task) = stdin_task {
        let _ = task.await;
    }
    let (stdout_joined, stderr_joined) = tokio::join!(
        join_reader(stdout_task, "stdout"),
        join_reader(stderr_task, "stderr")
    );
    let (stdout_bytes, stdout_truncated) = stdout_joined?;
    let (stderr_bytes, stderr_truncated) = stderr_joined?;

    Ok(RawRun {
        exit_code: status.code(),
        stdout: String::from_utf8_lossy(&stdout_bytes).into_owned(),
        stderr: String::from_utf8_lossy(&stderr_bytes).into_owned(),
        duration_ms,
        timed_out,
        output_truncated: stdout_truncated || stderr_truncated,
    })
}

/// Upper bound on how long we wait for a pipe reader after the child is gone.
/// A descendant that escaped the process group (e.g. via `setsid`) could hold
/// the pipe open indefinitely; we give up and report truncated output instead.
const READER_DRAIN_DEADLINE: Duration = Duration::from_secs(2);

type ReaderTask = tokio::task::JoinHandle<std::io::Result<(Vec<u8>, bool)>>;

async fn join_reader(mut task: ReaderTask, stream: &str) -> Result<(Vec<u8>, bool), SandboxError> {
    match tokio::time::timeout(READER_DRAIN_DEADLINE, &mut task).await {
        Ok(joined) => joined
            .map_err(|err| SandboxError::Internal(format!("{stream} reader task failed: {err}")))?
            .map_err(|err| SandboxError::Io(format!("reading {stream}: {err}"))),
        Err(_) => {
            task.abort();
            Ok((Vec::new(), true))
        }
    }
}

/// Read a pipe to EOF, keeping at most `limit` bytes but always draining the
/// stream (a blocked pipe would stall the child instead of truncating it).
async fn read_capped<R>(mut reader: R, limit: usize) -> std::io::Result<(Vec<u8>, bool)>
where
    R: AsyncRead + Unpin + Send + 'static,
{
    let mut collected = Vec::new();
    let mut truncated = false;
    let mut chunk = [0_u8; 8192];

    loop {
        let read = reader.read(&mut chunk).await?;
        if read == 0 {
            break;
        }
        let remaining = limit.saturating_sub(collected.len());
        if read <= remaining {
            collected.extend_from_slice(&chunk[..read]);
        } else {
            if remaining > 0 {
                collected.extend_from_slice(&chunk[..remaining]);
            }
            truncated = true;
        }
    }

    Ok((collected, truncated))
}

#[cfg(unix)]
const MAX_SANDBOX_FILE_BYTES: u64 = 16 * 1024 * 1024;
#[cfg(unix)]
const MAX_SANDBOX_OPEN_FILES: u64 = 256;
/// Virtual address space cap. V8 reserves a large virtual range up front, so
/// this is deliberately generous; it still stops runaway allocations.
#[cfg(unix)]
const MAX_SANDBOX_ADDRESS_SPACE: u64 = 4 * 1024 * 1024 * 1024;

/// glibc types `setrlimit` resources as an enum alias; other libcs use `c_int`.
#[cfg(all(unix, target_env = "gnu"))]
type RlimitResource = libc::__rlimit_resource_t;
#[cfg(all(unix, not(target_env = "gnu")))]
type RlimitResource = libc::c_int;

/// Place the child in its own process group and enforce deterministic resource
/// limits (`RLIMIT_CPU`, `RLIMIT_FSIZE`, `RLIMIT_NOFILE`) before `exec`.
#[cfg(unix)]
fn configure_unix_isolation(command: &mut Command, timeout: Duration) {
    let cpu_secs = timeout.as_secs().saturating_add(2);
    // Safety: `pre_exec` only calls async-signal-safe POSIX functions
    // (`setpgid`, `getrlimit`, `setrlimit`).
    unsafe {
        command.pre_exec(move || {
            if libc::setpgid(0, 0) != 0 {
                return Err(std::io::Error::last_os_error());
            }
            set_rlimit_capped(libc::RLIMIT_CPU, cpu_secs)?;
            set_rlimit_capped(libc::RLIMIT_FSIZE, MAX_SANDBOX_FILE_BYTES)?;
            set_rlimit_capped(libc::RLIMIT_NOFILE, MAX_SANDBOX_OPEN_FILES)?;
            set_rlimit_capped(libc::RLIMIT_AS, MAX_SANDBOX_ADDRESS_SPACE)?;
            Ok(())
        });
    }
}

#[cfg(unix)]
fn set_rlimit_capped(resource: RlimitResource, desired: u64) -> std::io::Result<()> {
    let desired = desired as libc::rlim_t;
    let mut current = libc::rlimit {
        rlim_cur: 0,
        rlim_max: 0,
    };
    if unsafe { libc::getrlimit(resource, &mut current) } != 0 {
        return Err(std::io::Error::last_os_error());
    }
    let target = desired.min(current.rlim_max);
    let updated = libc::rlimit {
        rlim_cur: target,
        rlim_max: target,
    };
    if unsafe { libc::setrlimit(resource, &updated) } != 0 {
        return Err(std::io::Error::last_os_error());
    }
    Ok(())
}

/// Ensures the entire child process group receives `SIGKILL` if the executor
/// future is cancelled or times out.
#[cfg(unix)]
struct ProcessGroupGuard {
    pgid: Option<libc::pid_t>,
}

#[cfg(unix)]
impl ProcessGroupGuard {
    fn new(pid: Option<u32>) -> Self {
        Self {
            pgid: pid.and_then(|id| libc::pid_t::try_from(id).ok()),
        }
    }

    fn kill_group(&mut self) {
        if let Some(pgid) = self.pgid {
            unsafe {
                libc::killpg(pgid, libc::SIGKILL);
            }
        }
    }

    fn disarm(&mut self) {
        self.pgid = None;
    }
}

#[cfg(unix)]
impl Drop for ProcessGroupGuard {
    fn drop(&mut self) {
        self.kill_group();
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[tokio::test]
    async fn read_capped_truncates_without_blocking() {
        let data = vec![b'x'; 10_000];
        let (collected, truncated) = read_capped(std::io::Cursor::new(data), 100)
            .await
            .expect("cursor reads never fail");
        assert_eq!(collected.len(), 100);
        assert!(truncated);
    }
}
