//! Phase 2 integration tests: real child processes.
//!
//! `node` and `python3` (or `python`) must be on PATH; tests skip quietly when
//! a runtime is missing so the suite stays usable on minimal machines.

use std::path::{Path, PathBuf};
use std::time::{Duration, Instant};

use mcp_execution_engine::sandbox::{CodeSandbox, Language, SandboxConfig, SandboxError};

fn has_program(name: &str) -> bool {
    std::env::var_os("PATH")
        .map(|paths| std::env::split_paths(&paths).any(|dir| dir.join(name).is_file()))
        .unwrap_or(false)
}

fn has_python() -> bool {
    has_program("python3") || has_program("python")
}

fn has_node() -> bool {
    has_program("node")
}

/// A sandbox rooted in a unique temp directory, plus that root for cleanup.
fn new_sandbox() -> (CodeSandbox, PathBuf) {
    let root =
        std::env::temp_dir().join(format!("mcp-exec-test-{}", uuid::Uuid::new_v4().simple()));
    (CodeSandbox::new(SandboxConfig::new(&root)), root)
}

fn cleanup(root: &Path) {
    let _ = std::fs::remove_dir_all(root);
}

#[tokio::test]
async fn python_executes_and_captures_stdout() {
    if !has_python() {
        return;
    }
    let (sandbox, root) = new_sandbox();

    let output = sandbox
        .execute(Language::Python, "print('halo dari sandbox')", None, None)
        .await
        .expect("python run must succeed");

    assert_eq!(output.exit_code, Some(0));
    assert_eq!(output.stdout, "halo dari sandbox\n");
    assert!(output.stderr.is_empty());
    assert!(!output.timed_out);
    assert!(!output.output_truncated);

    cleanup(&root);
}

#[tokio::test]
async fn non_zero_exit_is_data_not_an_error() {
    if !has_python() {
        return;
    }
    let (sandbox, root) = new_sandbox();

    let output = sandbox
        .execute(
            Language::Python,
            "import sys\nsys.stderr.write('boom\\n')\nsys.exit(3)",
            None,
            None,
        )
        .await
        .expect("the program ran; a non-zero exit is a result, not a sandbox error");

    assert_eq!(output.exit_code, Some(3));
    assert_eq!(output.stdout, "");
    assert!(output.stderr.contains("boom"));

    cleanup(&root);
}

#[tokio::test]
async fn javascript_runs_commonjs() {
    if !has_node() {
        return;
    }
    let (sandbox, root) = new_sandbox();

    let output = sandbox
        .execute(
            Language::JavaScript,
            "console.log('halo dari Node', 40 + 2);",
            None,
            None,
        )
        .await
        .expect("javascript run must succeed");

    assert_eq!(output.exit_code, Some(0));
    assert_eq!(output.stdout, "halo dari Node 42\n");

    cleanup(&root);
}

#[tokio::test]
async fn javascript_esm_import_works() {
    if !has_node() {
        return;
    }
    let (sandbox, root) = new_sandbox();

    let output = sandbox
        .execute(
            Language::JavaScript,
            "import { EOL } from 'node:os';\nconsole.log(EOL.length > 0);",
            None,
            None,
        )
        .await
        .expect("ESM run must succeed (snippet is written as .mjs)");

    assert_eq!(output.exit_code, Some(0), "stderr: {}", output.stderr);
    assert_eq!(output.stdout, "true\n");

    cleanup(&root);
}

#[tokio::test]
async fn stdin_is_piped_to_the_program() {
    if !has_python() {
        return;
    }
    let (sandbox, root) = new_sandbox();

    let output = sandbox
        .execute(
            Language::Python,
            "import sys\nprint(sys.stdin.read().strip().upper())",
            Some("halo stdin"),
            None,
        )
        .await
        .expect("python run with stdin must succeed");

    assert_eq!(output.exit_code, Some(0));
    assert_eq!(output.stdout, "HALO STDIN\n");

    cleanup(&root);
}

#[tokio::test]
async fn timeout_kills_long_running_code() {
    if !has_python() {
        return;
    }
    let (sandbox, root) = new_sandbox();

    let started = Instant::now();
    let output = sandbox
        .execute(
            Language::Python,
            "import time\ntime.sleep(30)",
            None,
            Some(Duration::from_millis(250)),
        )
        .await
        .expect("timeout is a normal outcome, not an error");

    assert!(output.timed_out, "run should be flagged as timed out");
    assert_eq!(output.exit_code, None, "killed by signal → no exit code");
    assert!(
        started.elapsed() < Duration::from_secs(5),
        "timeout must fire promptly, took {:?}",
        started.elapsed()
    );

    cleanup(&root);
}

#[tokio::test]
async fn workspace_directory_is_removed_after_run() {
    if !has_python() {
        return;
    }
    let (sandbox, root) = new_sandbox();

    sandbox
        .execute(Language::Python, "print(1)", None, None)
        .await
        .expect("python run must succeed");

    let leftovers = std::fs::read_dir(&root)
        .expect("workspace root exists")
        .count();
    assert_eq!(leftovers, 0, "the per-run directory must be deleted");

    cleanup(&root);
}

#[tokio::test]
async fn output_is_truncated_at_the_cap() {
    if !has_python() {
        return;
    }
    let mut config = SandboxConfig::new(
        std::env::temp_dir().join(format!("mcp-exec-test-{}", uuid::Uuid::new_v4().simple())),
    );
    config.max_output_bytes = 64;
    let root = config.workspace_root.clone();
    let sandbox = CodeSandbox::new(config);

    let output = sandbox
        .execute(Language::Python, "print('x' * 5000)", None, None)
        .await
        .expect("python run must succeed");

    assert!(output.output_truncated);
    assert!(output.stdout.len() <= 64, "stdout must be capped");

    cleanup(&root);
}

#[tokio::test]
async fn oversized_code_is_rejected_before_spawning() {
    let (sandbox, root) = new_sandbox();
    let code = "a".repeat(SandboxConfig::MAX_CODE_BYTES + 1);

    let error = sandbox
        .execute(Language::Python, &code, None, None)
        .await
        .expect_err("oversized source must be rejected");

    assert!(matches!(error, SandboxError::CodeTooLarge { .. }));
    assert!(
        !root.exists(),
        "no workspace should be created for rejected input"
    );
}

#[tokio::test]
async fn oversized_stdin_is_rejected_before_spawning() {
    let (sandbox, root) = new_sandbox();
    let stdin = "s".repeat(SandboxConfig::MAX_STDIN_BYTES + 1);

    let error = sandbox
        .execute(Language::Python, "print(1)", Some(&stdin), None)
        .await
        .expect_err("oversized stdin must be rejected");

    assert!(matches!(error, SandboxError::StdinTooLarge { .. }));
    assert!(!root.exists());
}

#[tokio::test]
async fn typescript_runs_or_reports_a_clear_error() {
    if !has_node() {
        return;
    }
    let (sandbox, root) = new_sandbox();

    let outcome = sandbox
        .execute(
            Language::TypeScript,
            "const n: number = 41;\nconsole.log(n + 1);",
            None,
            None,
        )
        .await;

    match outcome {
        Ok(output) => {
            assert_eq!(output.exit_code, Some(0), "stderr: {}", output.stderr);
            assert_eq!(output.stdout.trim(), "42");
        }
        Err(err) => {
            let message = err.to_string();
            assert!(
                message.contains("TypeScript"),
                "error must explain the TypeScript situation, got: {message}"
            );
        }
    }

    cleanup(&root);
}

#[cfg(unix)]
#[tokio::test]
async fn timeout_kills_entire_process_group() {
    if !has_python() {
        return;
    }
    let (sandbox, root) = new_sandbox();
    // Spawn a child that inherits stdout/stderr; without process-group kill,
    // the grandchild would keep the pipe open and stall after parent SIGKILL.
    let code = r#"
import subprocess, time
subprocess.Popen(["sleep", "30"])
time.sleep(30)
"#;

    let output = sandbox
        .execute(
            Language::Python,
            code,
            None,
            Some(std::time::Duration::from_secs(1)),
        )
        .await
        .expect("timed-out process group should still return ExecutionOutput");

    assert!(output.timed_out);
    assert_eq!(output.exit_code, None);
    assert!(
        output.duration_ms < 4000,
        "process group kill must not wait for grandchild sleep(30), took {}ms",
        output.duration_ms
    );

    cleanup(&root);
}

#[cfg(unix)]
#[tokio::test]
async fn file_size_limit_prevents_runaway_disk_write() {
    if !has_python() {
        return;
    }
    let (sandbox, root) = new_sandbox();
    let code = r#"
with open("big.bin", "wb") as f:
    f.write(b"x" * (32 * 1024 * 1024))
"#;

    let output = sandbox
        .execute(
            Language::Python,
            code,
            None,
            Some(std::time::Duration::from_secs(5)),
        )
        .await
        .expect("rlimit failure should surface as non-zero exit / signal");

    // Python ignores SIGXFSZ, so the write surfaces as EFBIG; other runtimes
    // may be killed by the signal instead (exit_code == None).
    assert!(
        output.exit_code.is_none() || output.stderr.contains("File too large"),
        "expected EFBIG or SIGXFSZ, got exit={:?} stderr={}",
        output.exit_code,
        output.stderr
    );
    assert_ne!(output.exit_code, Some(0));

    cleanup(&root);
}

#[cfg(unix)]
#[tokio::test]
async fn lingering_grandchild_does_not_block_a_finished_run() {
    if !has_python() {
        return;
    }
    let (sandbox, root) = new_sandbox();
    // The parent exits immediately but leaves a grandchild holding the
    // inherited stdout/stderr pipes; the run must still return promptly.
    let code = "import subprocess\nsubprocess.Popen(['sleep', '20'])\nprint('done')";

    let started = std::time::Instant::now();
    let output = sandbox
        .execute(
            Language::Python,
            code,
            None,
            Some(std::time::Duration::from_secs(5)),
        )
        .await
        .expect("run must succeed");

    assert_eq!(output.exit_code, Some(0));
    assert_eq!(output.stdout.trim(), "done");
    assert!(!output.timed_out);
    assert!(
        started.elapsed() < std::time::Duration::from_secs(5),
        "grandchild must be reaped with the group, took {:?}",
        started.elapsed()
    );

    cleanup(&root);
}

#[cfg(unix)]
#[tokio::test]
async fn address_space_limit_stops_runaway_allocation() {
    if !has_python() {
        return;
    }
    let (sandbox, root) = new_sandbox();
    let code = "buf = bytearray(8 * 1024 * 1024 * 1024)\nprint('allocated')";

    let output = sandbox
        .execute(
            Language::Python,
            code,
            None,
            Some(std::time::Duration::from_secs(5)),
        )
        .await
        .expect("allocation failure surfaces as a non-zero exit");

    assert_ne!(output.exit_code, Some(0));
    assert!(!output.stdout.contains("allocated"));
    assert!(
        output.stderr.contains("MemoryError"),
        "expected MemoryError, got: {}",
        output.stderr
    );

    cleanup(&root);
}
