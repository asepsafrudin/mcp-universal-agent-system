//! Sandboxed execution engine (Phase 2 — implemented).
//!
//! Pipeline for every [`CodeSandbox::execute`] call:
//!
//! 1. enforce input limits (source bytes, stdin bytes);
//! 2. create a unique run directory `workspace_root/<uuid>/` — see
//!    [`workspace::TempWorkspace`], whose `Drop` removes it on **every** exit
//!    path (success, error, timeout, task cancellation);
//! 3. write the snippet as `main.<ext>` inside that directory;
//! 4. resolve the runtime (`node` / `python3` / `python`, with a TypeScript
//!    capability probe) — see [`runner::resolve_launch`];
//! 5. spawn the interpreter with piped stdio, a scrubbed environment, the run
//!    directory as cwd, and a hard wall-clock timeout;
//! 6. capture `stdout`/`stderr` with per-stream byte caps, killing the child
//!    on timeout;
//! 7. return [`ExecutionOutput`] and let the guard clean the directory up.
//!
//! ## Isolation layers in this phase
//!
//! - **Filesystem:** the process starts in a throwaway directory, `HOME` and
//!   `TMPDIR` point into it, and the directory is deleted afterwards. The rest
//!   of the host filesystem is still readable — OS-level confinement
//!   (namespaces / chroot / rlimits) is Phase 4 work.
//! - **Environment:** `env_clear()` plus an explicit allow-list, so API keys
//!   and other host secrets never leak into executed code.
//! - **Time:** every run is bounded by `timeout` (default 10 s, max 60 s);
//!   `kill_on_drop` also covers cancellation of the executor task.
//! - **Output:** each stream is capped at [`SandboxConfig::max_output_bytes`]
//!   and flagged via `output_truncated` instead of exhausting server memory.
//!
//! Executing untrusted code is inherently dangerous; treat this as
//! defence-in-depth, not as a hard security boundary, until Phase 4.

mod runner;
mod workspace;

use std::path::PathBuf;
use std::str::FromStr;
use std::time::Duration;

use serde::Serialize;
use thiserror::Error;

use workspace::TempWorkspace;

/// Languages the engine can execute.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize)]
#[serde(rename_all = "lowercase")]
pub enum Language {
    JavaScript,
    TypeScript,
    Python,
}

impl Language {
    pub const fn as_str(self) -> &'static str {
        match self {
            Self::JavaScript => "javascript",
            Self::TypeScript => "typescript",
            Self::Python => "python",
        }
    }
}

impl FromStr for Language {
    type Err = SandboxError;

    fn from_str(raw: &str) -> Result<Self, Self::Err> {
        match raw.trim().to_ascii_lowercase().as_str() {
            "javascript" | "js" => Ok(Self::JavaScript),
            "typescript" | "ts" => Ok(Self::TypeScript),
            "python" | "python3" => Ok(Self::Python),
            _ => Err(SandboxError::UnsupportedLanguage(raw.to_string())),
        }
    }
}

impl std::fmt::Display for Language {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        f.write_str(self.as_str())
    }
}

/// Runtime configuration for the sandbox.
#[derive(Debug, Clone)]
pub struct SandboxConfig {
    /// Root directory; every execution gets a unique temporary subdirectory
    /// inside it. Relative paths are resolved against the current working
    /// directory when the config is created.
    pub workspace_root: PathBuf,
    /// Timeout applied when the caller does not specify one.
    pub default_timeout: Duration,
    /// Upper bound for caller-provided timeouts.
    pub max_timeout: Duration,
    /// Maximum accepted source size for one execution.
    pub max_code_bytes: usize,
    /// Maximum accepted stdin payload for one execution.
    pub max_stdin_bytes: usize,
    /// Maximum bytes kept for each of stdout/stderr.
    pub max_output_bytes: usize,
}

impl SandboxConfig {
    pub const DEFAULT_TIMEOUT_SECS: u64 = 10;
    pub const MAX_TIMEOUT_SECS: u64 = 60;
    pub const MAX_CODE_BYTES: usize = 256 * 1024;
    pub const MAX_STDIN_BYTES: usize = 64 * 1024;
    pub const MAX_OUTPUT_BYTES: usize = 1024 * 1024;

    pub fn new(workspace_root: impl Into<PathBuf>) -> Self {
        let root = workspace_root.into();
        let root = if root.is_absolute() {
            root
        } else {
            std::env::current_dir()
                .map(|cwd| cwd.join(&root))
                .unwrap_or(root)
        };
        Self {
            workspace_root: root,
            default_timeout: Duration::from_secs(Self::DEFAULT_TIMEOUT_SECS),
            max_timeout: Duration::from_secs(Self::MAX_TIMEOUT_SECS),
            max_code_bytes: Self::MAX_CODE_BYTES,
            max_stdin_bytes: Self::MAX_STDIN_BYTES,
            max_output_bytes: Self::MAX_OUTPUT_BYTES,
        }
    }

    /// Clamp a caller-supplied timeout into the configured range.
    pub fn clamp_timeout(&self, requested: Option<Duration>) -> Duration {
        match requested {
            Some(timeout) if timeout <= self.max_timeout => timeout.max(Duration::from_millis(1)),
            Some(_) => self.max_timeout,
            None => self.default_timeout,
        }
    }
}

/// Structured result of one sandboxed run.
///
/// A non-zero `exit_code` is *data*, not an error: the program ran fine, it
/// just reported failure. Only infrastructure problems (missing runtime,
/// cannot write the workspace, ...) produce [`SandboxError`].
#[derive(Debug, Clone, Serialize)]
pub struct ExecutionOutput {
    pub language: Language,
    /// `None` when the process was terminated by a signal (e.g. timeout kill).
    pub exit_code: Option<i32>,
    pub stdout: String,
    pub stderr: String,
    pub duration_ms: u64,
    /// `true` when the run was killed because it exceeded its timeout.
    pub timed_out: bool,
    /// `true` when stdout or stderr hit `max_output_bytes` and was capped.
    pub output_truncated: bool,
}

#[derive(Debug, Error)]
pub enum SandboxError {
    #[error("unsupported language '{0}' (expected: javascript, typescript, python)")]
    UnsupportedLanguage(String),

    #[error("source code of {size} bytes exceeds the limit of {limit} bytes")]
    CodeTooLarge { size: usize, limit: usize },

    #[error("stdin of {size} bytes exceeds the limit of {limit} bytes")]
    StdinTooLarge { size: usize, limit: usize },

    #[error("sandbox workspace error: {0}")]
    Workspace(String),

    #[error("no runtime found for {language} — tried: {tried}")]
    RuntimeNotFound { language: Language, tried: String },

    #[error("{0}")]
    TypeScriptUnsupported(String),

    #[error("failed to spawn {interpreter}: {source}")]
    Spawn {
        interpreter: String,
        #[source]
        source: std::io::Error,
    },

    #[error("sandbox I/O error: {0}")]
    Io(String),

    #[error("internal sandbox error: {0}")]
    Internal(String),
}

/// The sandbox executor. Cheap to clone (it only owns configuration).
#[derive(Debug, Clone)]
pub struct CodeSandbox {
    config: SandboxConfig,
}

impl CodeSandbox {
    pub fn new(config: SandboxConfig) -> Self {
        Self { config }
    }

    pub fn config(&self) -> &SandboxConfig {
        &self.config
    }

    pub fn workspace_root(&self) -> &std::path::Path {
        &self.config.workspace_root
    }

    /// Execute `code` in `language` inside a throwaway workspace.
    pub async fn execute(
        &self,
        language: Language,
        code: &str,
        stdin: Option<&str>,
        timeout: Option<Duration>,
    ) -> Result<ExecutionOutput, SandboxError> {
        // 1. Input limits.
        if code.len() > self.config.max_code_bytes {
            return Err(SandboxError::CodeTooLarge {
                size: code.len(),
                limit: self.config.max_code_bytes,
            });
        }
        if let Some(input) = stdin {
            if input.len() > self.config.max_stdin_bytes {
                return Err(SandboxError::StdinTooLarge {
                    size: input.len(),
                    limit: self.config.max_stdin_bytes,
                });
            }
        }
        let effective_timeout = self.config.clamp_timeout(timeout);

        // 2. Unique per-run workspace; the guard removes it on every exit path.
        let workspace = TempWorkspace::create(&self.config.workspace_root)
            .await
            .map_err(|err| {
                SandboxError::Workspace(format!("cannot create run directory: {err}"))
            })?;

        // 3. Source file. JavaScript/TypeScript snippets that use ESM syntax
        //    run as `.mjs`/`.mts` so `import`/`export` work out of the box.
        let file_name = source_file_name(language, code);
        let source_path = workspace
            .write_source(file_name, code)
            .await
            .map_err(|err| SandboxError::Workspace(format!("cannot write source file: {err}")))?;

        // 4. Runtime resolution (Node/Python plus TypeScript capability probe).
        let launch = runner::resolve_launch(language, &source_path).await?;

        // 5. Bounded run: piped stdio, scrubbed env, cwd = run directory.
        let raw = runner::run(runner::RunRequest {
            program: launch.program,
            args: launch.args,
            cwd: workspace.path().to_path_buf(),
            stdin: stdin.map(str::to_owned),
            timeout: effective_timeout,
            max_output_bytes: self.config.max_output_bytes,
        })
        .await?;

        // 6. `workspace` drops here → directory removed.
        Ok(ExecutionOutput {
            language,
            exit_code: raw.exit_code,
            stdout: raw.stdout,
            stderr: raw.stderr,
            duration_ms: raw.duration_ms,
            timed_out: raw.timed_out,
            output_truncated: raw.output_truncated,
        })
    }
}

/// File name for the run, choosing the ESM variant when the snippet uses
/// `import`/`export` at the start of a line (CommonJS `require` otherwise).
fn source_file_name(language: Language, code: &str) -> &'static str {
    let esm = uses_esm_syntax(code);
    match language {
        Language::JavaScript if esm => "main.mjs",
        Language::JavaScript => "main.js",
        Language::TypeScript if esm => "main.mts",
        Language::TypeScript => "main.ts",
        Language::Python => "main.py",
    }
}

fn uses_esm_syntax(code: &str) -> bool {
    code.lines().any(|line| {
        let trimmed = line.trim_start();
        trimmed.starts_with("import ") || trimmed.starts_with("export ")
    })
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn detects_esm_syntax() {
        assert!(uses_esm_syntax("import os from 'node:os';\n"));
        assert!(uses_esm_syntax("  export const answer = 42;\n"));
        assert!(!uses_esm_syntax("const os = require('node:os');\n"));
        assert!(!uses_esm_syntax("const p = import('node:path');\n"));
        assert!(!uses_esm_syntax("// import x from 'y'\n"));
    }

    #[test]
    fn picks_file_names_by_language_and_module_style() {
        assert_eq!(
            source_file_name(Language::JavaScript, "console.log(1)"),
            "main.js"
        );
        assert_eq!(
            source_file_name(Language::JavaScript, "import fs from 'node:fs'"),
            "main.mjs"
        );
        assert_eq!(
            source_file_name(Language::TypeScript, "const a = 1"),
            "main.ts"
        );
        assert_eq!(
            source_file_name(Language::TypeScript, "export const a = 1"),
            "main.mts"
        );
        assert_eq!(source_file_name(Language::Python, "print(1)"), "main.py");
    }
}
