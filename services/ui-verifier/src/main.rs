//! CLI `ui-verifier` untuk inspeksi UI live terisolasi dengan output JSON terstruktur.

use std::path::PathBuf;
use std::process::ExitCode;

use tracing_subscriber::EnvFilter;
use ui_verifier::{
    ErrorResponse, LoginOptions, ScenarioFile, TargetPolicy, VerifyOptions, verify_ui,
};

fn parse_args() -> Result<VerifyOptions, String> {
    let mut args = std::env::args().skip(1);
    let mut url: Option<String> = None;
    let mut policy = TargetPolicy::PublicOnly;
    let mut expected_texts = Vec::new();
    let mut wait_for: Option<String> = None;
    let mut scenario_path: Option<PathBuf> = None;
    let mut read_only = false;
    let mut screenshot_path: Option<PathBuf> = None;
    let mut pdf_path: Option<PathBuf> = None;
    let mut cdp_url: Option<String> = None;
    let mut timeout_secs: u64 = 20;
    let mut max_elements: usize = 80;
    let mut chrome_path: Option<PathBuf> = None;
    let mut login_email: Option<String> = None;
    let mut login_password_env: Option<String> = None;

    while let Some(flag) = args.next() {
        match flag.as_str() {
            "--url" => {
                url = Some(args.next().ok_or("--url membutuhkan nilai")?);
            }
            "--expect" => {
                expected_texts.push(args.next().ok_or("--expect membutuhkan nilai")?);
            }
            "--wait-for" => {
                wait_for = Some(args.next().ok_or("--wait-for membutuhkan selector")?);
            }
            "--scenario" => {
                scenario_path = Some(PathBuf::from(
                    args.next().ok_or("--scenario membutuhkan path JSON")?,
                ));
            }
            "--read-only" => {
                read_only = true;
            }
            "--screenshot" => {
                screenshot_path = Some(PathBuf::from(
                    args.next().ok_or("--screenshot membutuhkan path")?,
                ));
            }
            "--pdf" => {
                pdf_path = Some(PathBuf::from(args.next().ok_or("--pdf membutuhkan path")?));
            }
            "--cdp-url" => {
                cdp_url = Some(
                    args.next()
                        .ok_or("--cdp-url membutuhkan WebSocket/HTTP URL")?,
                );
            }
            "--timeout-secs" => {
                let raw = args.next().ok_or("--timeout-secs membutuhkan angka")?;
                timeout_secs = raw
                    .parse::<u64>()
                    .map_err(|_| "--timeout-secs harus bilangan bulat positif".to_string())?;
            }
            "--max-elements" => {
                let raw = args.next().ok_or("--max-elements membutuhkan angka")?;
                max_elements = raw
                    .parse::<usize>()
                    .map_err(|_| "--max-elements harus bilangan bulat positif".to_string())?;
            }
            "--chrome-path" => {
                chrome_path = Some(PathBuf::from(
                    args.next().ok_or("--chrome-path membutuhkan path")?,
                ));
            }
            "--login-email" => {
                login_email = Some(args.next().ok_or("--login-email membutuhkan nilai")?);
            }
            "--login-password-env" => {
                login_password_env = Some(
                    args.next()
                        .ok_or("--login-password-env membutuhkan nama env var")?,
                );
            }
            "--allow-local" => {
                policy = TargetPolicy::AllowLoopbackUi;
            }
            "--help" | "-h" => {
                return Err(
                    "Pemakaian: ui-verifier --url <URL> [--scenario <JSON>] [--wait-for <SEL>] [--read-only] [--expect <TEKS>] [--screenshot <PATH>] [--pdf <PATH>] [--cdp-url <URL>] [--allow-local] [--timeout-secs <N>] [--max-elements <N>] [--chrome-path <PATH>] [--login-email <EMAIL> --login-password-env <VAR>]"
                        .to_string(),
                );
            }
            other => return Err(format!("Argumen tidak dikenal: {other}")),
        }
    }

    let target = url.ok_or("Argumen wajib --url belum diberikan")?;
    let mut opts = VerifyOptions::new(target);
    opts.policy = policy;
    opts.expected_texts = expected_texts;
    opts.wait_for = wait_for;
    opts.read_only = read_only;
    opts.screenshot_path = screenshot_path;
    opts.pdf_path = pdf_path;
    opts.cdp_url = cdp_url;
    opts.timeout_secs = timeout_secs;
    opts.max_elements = max_elements;
    opts.chrome_path = chrome_path;
    if let Some(path) = scenario_path {
        let raw = std::fs::read_to_string(&path)
            .map_err(|e| format!("gagal membaca skenario '{}': {e}", path.display()))?;
        let parsed: ScenarioFile =
            serde_json::from_str(&raw).map_err(|e| format!("skenario JSON tidak valid: {e}"))?;
        opts.scenario_steps = parsed.steps;
    }
    if let Some(email) = login_email {
        let password_env =
            login_password_env.unwrap_or_else(|| "SATRIA_AUDIT_PASSWORD".to_string());
        opts.login = Some(LoginOptions {
            email,
            password_env,
        });
    }
    Ok(opts)
}

#[tokio::main]
async fn main() -> ExitCode {
    tracing_subscriber::fmt()
        .with_env_filter(EnvFilter::from_default_env())
        .json()
        .with_writer(std::io::stderr)
        .init();

    let opts = match parse_args() {
        Ok(o) => o,
        Err(msg) => {
            let payload = serde_json::json!({
                "ok": false,
                "code": "INVALID_ARGS",
                "error": msg,
                "retryable": false,
            });
            println!("{payload}");
            return ExitCode::from(2);
        }
    };

    match verify_ui(opts).await {
        Ok(report) => {
            match serde_json::to_string_pretty(&report) {
                Ok(json) => println!("{json}"),
                Err(err) => {
                    eprintln!("Gagal serialisasi laporan: {err}");
                    return ExitCode::from(1);
                }
            }
            if report.ok {
                ExitCode::SUCCESS
            } else {
                ExitCode::from(3)
            }
        }
        Err(err) => {
            let resp = ErrorResponse::from(&err);
            if let Ok(json) = serde_json::to_string_pretty(&resp) {
                println!("{json}");
            }
            ExitCode::from(1)
        }
    }
}
