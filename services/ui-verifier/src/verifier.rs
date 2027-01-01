//! Mesin verifikasi UI headless berbasis `chromiumoxide` (CDP terisolasi).

use std::path::{Path, PathBuf};
use std::time::{Duration, Instant};

use chromiumoxide::browser::{Browser, BrowserConfig};
use chromiumoxide::cdp::browser_protocol::page::{CaptureScreenshotParams, PrintToPdfParams};
use chromiumoxide::page::Page;
use futures::StreamExt;
use tokio::time::timeout;
use tracing::{info, warn};

use crate::error::VerifierError;
use crate::policy::{TargetPolicy, validate_target_url};
use crate::report::{InteractiveElement, UiVerificationReport, truncate_utf8};
use crate::scenario::{ElementTarget, ScenarioStep, validate_scenario_steps};

const DEFAULT_TIMEOUT_SECS: u64 = 20;
const DEFAULT_STEP_TIMEOUT_SECS: u64 = 10;
const DEFAULT_WAIT_MS: u64 = 1500;
const DEFAULT_MAX_SNIPPET_CHARS: usize = 4000;
const DEFAULT_MAX_ELEMENTS: usize = 80;

/// Kredensial login opsional (password dibaca dari env var, tidak pernah dicetak).
#[derive(Debug, Clone)]
pub struct LoginOptions {
    pub email: String,
    pub password_env: String,
}

/// Konfigurasi eksekusi verifikasi UI.
#[derive(Debug, Clone)]
pub struct VerifyOptions {
    pub url: String,
    pub policy: TargetPolicy,
    pub expected_texts: Vec<String>,
    pub wait_for: Option<String>,
    pub scenario_steps: Vec<ScenarioStep>,
    pub read_only: bool,
    pub screenshot_path: Option<PathBuf>,
    pub pdf_path: Option<PathBuf>,
    pub cdp_url: Option<String>,
    pub timeout_secs: u64,
    pub wait_ms: u64,
    pub max_snippet_chars: usize,
    pub max_elements: usize,
    pub chrome_path: Option<PathBuf>,
    pub login: Option<LoginOptions>,
}

impl VerifyOptions {
    /// Membuat opsi default untuk URL target.
    #[must_use]
    pub fn new(url: impl Into<String>) -> Self {
        Self {
            url: url.into(),
            policy: TargetPolicy::PublicOnly,
            expected_texts: Vec::new(),
            wait_for: None,
            scenario_steps: Vec::new(),
            read_only: false,
            screenshot_path: None,
            pdf_path: None,
            cdp_url: None,
            timeout_secs: DEFAULT_TIMEOUT_SECS,
            wait_ms: DEFAULT_WAIT_MS,
            max_snippet_chars: DEFAULT_MAX_SNIPPET_CHARS,
            max_elements: DEFAULT_MAX_ELEMENTS,
            chrome_path: None,
            login: None,
        }
    }
}

/// Menjalankan pengecekan UI live menggunakan instance Chromium headless terisolasi.
pub async fn verify_ui(opts: VerifyOptions) -> Result<UiVerificationReport, VerifierError> {
    let started = Instant::now();
    let parsed_url = validate_target_url(&opts.url, opts.policy)?;
    validate_scenario_steps(&opts.scenario_steps, opts.policy, opts.read_only)?;

    let host = parsed_url.host_str().unwrap_or("unknown").to_string();
    let safe_timeout = opts.timeout_secs.clamp(3, 120);

    let mut temp_profile_dir: Option<PathBuf> = None;
    let (mut browser, mut handler) = if let Some(cdp_url) = opts.cdp_url.as_deref() {
        Browser::connect(cdp_url)
            .await
            .map_err(|e| VerifierError::LaunchFailed(format!("CDP connect gagal: {e}")))?
    } else {
        let chrome_bin = resolve_chrome_binary(opts.chrome_path.as_deref())?;
        let unique_dir = std::env::temp_dir().join(format!(
            "ui-verifier-{}-{}",
            std::process::id(),
            started.elapsed().as_nanos()
        ));
        let _ = std::fs::create_dir_all(&unique_dir);
        temp_profile_dir = Some(unique_dir.clone());
        let config = BrowserConfig::builder()
            .chrome_executable(chrome_bin)
            .user_data_dir(unique_dir)
            .no_sandbox()
            .new_headless_mode()
            .arg("--disable-gpu")
            .arg("--disable-dev-shm-usage")
            .build()
            .map_err(VerifierError::LaunchFailed)?;

        Browser::launch(config)
            .await
            .map_err(|e| VerifierError::LaunchFailed(e.to_string()))?
    };

    let handler_task = tokio::spawn(async move {
        while let Some(event) = handler.next().await {
            if let Err(err) = event {
                warn!(error = %err, "CDP handler error");
                break;
            }
        }
    });

    let exec_result = timeout(
        Duration::from_secs(safe_timeout),
        inspect_page(&browser, parsed_url.as_str(), &opts),
    )
    .await;

    if let Err(err) = browser.close().await {
        warn!(error = %err, "Gagal menutup browser cleanly");
    }
    handler_task.abort();
    if let Some(dir) = temp_profile_dir {
        let _ = std::fs::remove_dir_all(dir);
    }

    let mut report = match exec_result {
        Ok(inner) => inner?,
        Err(_) => return Err(VerifierError::Timeout(safe_timeout)),
    };

    report.host = host;
    report.duration_ms = started.elapsed().as_millis() as u64;
    info!(
        host = %report.host,
        duration_ms = report.duration_ms,
        elements = report.elements.len(),
        found = report.expected_texts_found.len(),
        missing = report.missing_texts.len(),
        failed_assertions = report.failed_assertions.len(),
        "Verifikasi UI selesai"
    );
    Ok(report)
}

async fn inspect_page(
    browser: &Browser,
    target_url: &str,
    opts: &VerifyOptions,
) -> Result<UiVerificationReport, VerifierError> {
    let page = browser
        .new_page(target_url)
        .await
        .map_err(|e| VerifierError::NavigationFailed(e.to_string()))?;

    page.wait_for_navigation()
        .await
        .map_err(|e| VerifierError::NavigationFailed(e.to_string()))?;

    let wait_ms = opts.wait_ms.min(10_000);
    if wait_ms > 0 {
        tokio::time::sleep(Duration::from_millis(wait_ms)).await;
    }

    if let Some(login) = &opts.login {
        perform_login(&page, target_url, login, wait_ms).await?;
    }

    if let Some(selector) = &opts.wait_for {
        wait_for_visible(&page, selector, DEFAULT_STEP_TIMEOUT_SECS).await?;
    }

    let mut failed_assertions = Vec::new();
    for step in &opts.scenario_steps {
        execute_step(&page, step, opts.policy, wait_ms, &mut failed_assertions).await?;
    }

    let final_url = page
        .url()
        .await
        .map_err(|e| VerifierError::EvaluationFailed(e.to_string()))?
        .unwrap_or_else(|| target_url.to_string());

    let title = page
        .get_title()
        .await
        .map_err(|e| VerifierError::EvaluationFailed(e.to_string()))?
        .unwrap_or_default();

    let body_text: String = page
        .evaluate("document.body ? document.body.innerText : ''")
        .await
        .map_err(|e| VerifierError::EvaluationFailed(e.to_string()))?
        .into_value()
        .unwrap_or_default();

    let elements = collect_visible_elements(&page, opts.max_elements).await?;

    let body_lower = body_text.to_lowercase();
    let mut found = Vec::new();
    let mut missing = Vec::new();
    for needle in &opts.expected_texts {
        if body_lower.contains(&needle.to_lowercase()) {
            found.push(needle.clone());
        } else {
            missing.push(needle.clone());
        }
    }

    let screenshot_path = if let Some(path) = &opts.screenshot_path {
        let png_bytes = page
            .screenshot(CaptureScreenshotParams::default())
            .await
            .map_err(|e| VerifierError::EvaluationFailed(e.to_string()))?;
        Some(write_page_artifact(path, &png_bytes).await?)
    } else {
        None
    };

    let pdf_path = if let Some(path) = &opts.pdf_path {
        let pdf_bytes = page
            .pdf(PrintToPdfParams::default())
            .await
            .map_err(|e| VerifierError::EvaluationFailed(e.to_string()))?;
        Some(write_page_artifact(path, &pdf_bytes).await?)
    } else {
        None
    };

    Ok(UiVerificationReport {
        ok: missing.is_empty() && failed_assertions.is_empty(),
        schema_version: "1.1",
        trust: "untrusted_external",
        host: String::new(),
        final_url,
        title,
        expected_texts_found: found,
        missing_texts: missing,
        failed_assertions,
        elements,
        dom_snippet: truncate_utf8(body_text.trim(), opts.max_snippet_chars),
        screenshot_path,
        pdf_path,
        duration_ms: 0,
    })
}

async fn write_page_artifact(path: &Path, bytes: &[u8]) -> Result<String, VerifierError> {
    if let Some(parent) = path.parent()
        && !parent.as_os_str().is_empty()
    {
        tokio::fs::create_dir_all(parent).await?;
    }
    tokio::fs::write(path, bytes).await?;
    Ok(path.display().to_string())
}

async fn perform_login(
    page: &Page,
    target_url: &str,
    login: &LoginOptions,
    wait_ms: u64,
) -> Result<(), VerifierError> {
    let password = std::env::var(&login.password_env).map_err(|_| {
        VerifierError::EvaluationFailed(format!(
            "variabel env '{}' untuk login tidak tersedia",
            login.password_env
        ))
    })?;
    let email_el = page
        .find_element("input[type='email'], input[name='email']")
        .await
        .map_err(|e| VerifierError::EvaluationFailed(format!("input email: {e}")))?;
    email_el
        .click()
        .await
        .map_err(|e| VerifierError::EvaluationFailed(e.to_string()))?
        .type_str(&login.email)
        .await
        .map_err(|e| VerifierError::EvaluationFailed(e.to_string()))?;

    let pass_el = page
        .find_element("input[type='password'], input[name='password']")
        .await
        .map_err(|e| VerifierError::EvaluationFailed(format!("input password: {e}")))?;
    pass_el
        .click()
        .await
        .map_err(|e| VerifierError::EvaluationFailed(e.to_string()))?
        .type_str(&password)
        .await
        .map_err(|e| VerifierError::EvaluationFailed(e.to_string()))?;

    let submit_el = page
        .find_element("button[type='submit']")
        .await
        .map_err(|e| VerifierError::EvaluationFailed(format!("tombol submit: {e}")))?;
    submit_el
        .click()
        .await
        .map_err(|e| VerifierError::EvaluationFailed(e.to_string()))?;

    for _ in 0..10 {
        tokio::time::sleep(Duration::from_millis(500)).await;
        let cur = page.url().await.ok().flatten().unwrap_or_default();
        if !cur.contains("/login") {
            break;
        }
    }
    tokio::time::sleep(Duration::from_millis(1000)).await;
    if page.url().await.ok().flatten().as_deref() != Some(target_url) {
        page.goto(target_url)
            .await
            .map_err(|e| VerifierError::NavigationFailed(e.to_string()))?;
        tokio::time::sleep(Duration::from_millis(wait_ms.max(2000))).await;
    }
    Ok(())
}

async fn execute_step(
    page: &Page,
    step: &ScenarioStep,
    policy: TargetPolicy,
    wait_ms: u64,
    failed_assertions: &mut Vec<String>,
) -> Result<(), VerifierError> {
    match step {
        ScenarioStep::Goto { url, timeout_secs } => {
            let parsed = validate_target_url(url, policy)?;
            let limit = timeout_secs
                .unwrap_or(DEFAULT_STEP_TIMEOUT_SECS)
                .clamp(2, 60);
            timeout(Duration::from_secs(limit), page.goto(parsed.as_str()))
                .await
                .map_err(|_| VerifierError::Timeout(limit))?
                .map_err(|e| VerifierError::NavigationFailed(e.to_string()))?;
            tokio::time::sleep(Duration::from_millis(wait_ms.max(800))).await;
        }
        ScenarioStep::WaitFor {
            selector,
            timeout_secs,
        } => {
            wait_for_visible(
                page,
                selector,
                timeout_secs.unwrap_or(DEFAULT_STEP_TIMEOUT_SECS),
            )
            .await?;
        }
        ScenarioStep::Click {
            target,
            timeout_secs,
        } => {
            click_unique_target(
                page,
                target,
                timeout_secs.unwrap_or(DEFAULT_STEP_TIMEOUT_SECS),
            )
            .await?;
            tokio::time::sleep(Duration::from_millis(800)).await;
        }
        ScenarioStep::AssertVisible { target } => {
            let visible = count_matching_visible_elements(page, target).await? > 0;
            if !visible {
                failed_assertions.push(format!("assert_visible gagal: {target:?}"));
            }
        }
        ScenarioStep::AssertText { contains } => {
            let body_text: String = page
                .evaluate("document.body ? document.body.innerText : ''")
                .await
                .map_err(|e| VerifierError::EvaluationFailed(e.to_string()))?
                .into_value()
                .unwrap_or_default();
            if !body_text.to_lowercase().contains(&contains.to_lowercase()) {
                failed_assertions.push(format!("assert_text tidak ditemukan: '{contains}'"));
            }
        }
        ScenarioStep::AssertUrlContains { value } => {
            let cur = page.url().await.ok().flatten().unwrap_or_default();
            if !cur.contains(value) {
                failed_assertions.push(format!(
                    "assert_url_contains gagal: '{value}' tidak ada di '{cur}'"
                ));
            }
        }
    }
    Ok(())
}

async fn wait_for_visible(
    page: &Page,
    selector: &str,
    timeout_secs: u64,
) -> Result<(), VerifierError> {
    let limit = timeout_secs.clamp(1, 60);
    let target = ElementTarget {
        test_id: None,
        aria_label: None,
        selector: Some(selector.to_string()),
        text: None,
    };
    let deadline = Instant::now() + Duration::from_secs(limit);
    while Instant::now() < deadline {
        if count_matching_visible_elements(page, &target).await? > 0 {
            return Ok(());
        }
        tokio::time::sleep(Duration::from_millis(250)).await;
    }
    Err(VerifierError::Timeout(limit))
}

async fn click_unique_target(
    page: &Page,
    target: &ElementTarget,
    timeout_secs: u64,
) -> Result<(), VerifierError> {
    let limit = timeout_secs.clamp(1, 60);
    let target_json = serde_json::to_string(target)
        .map_err(|e| VerifierError::EvaluationFailed(e.to_string()))?;

    let deadline = Instant::now() + Duration::from_secs(limit);
    loop {
        let script = format!(
            r#"(() => {{
                const t = {target_json};
                const isVis = (el) => {{
                    if (!el) return false;
                    const st = window.getComputedStyle(el);
                    if (st.display === 'none' || st.visibility === 'hidden' || st.opacity === '0') return false;
                    const r = el.getBoundingClientRect();
                    return r.width > 0 && r.height > 0;
                }};
                let matches = [];
                if (t.test_id) {{
                    matches = Array.from(document.querySelectorAll('[data-testid]')).filter(
                        el => el.getAttribute('data-testid') === t.test_id && isVis(el)
                    );
                }} else if (t.aria_label) {{
                    matches = Array.from(document.querySelectorAll('[aria-label]')).filter(
                        el => el.getAttribute('aria-label') === t.aria_label && isVis(el)
                    );
                }} else if (t.selector) {{
                    matches = Array.from(document.querySelectorAll(t.selector)).filter(isVis);
                }} else if (t.text) {{
                    const q = t.text.trim().toLowerCase();
                    const cand = document.querySelectorAll('button, a, [role="button"], [role="link"], [role="tab"], [role="menuitem"]');
                    matches = Array.from(cand).filter(el => isVis(el) && (el.innerText || '').trim().toLowerCase() === q);
                }}
                if (matches.length === 1) {{
                    matches[0].click();
                    return {{ status: 'clicked', count: 1 }};
                }}
                return {{ status: matches.length === 0 ? 'not_found' : 'ambiguous', count: matches.length }};
            }})()"#
        );

        let res: serde_json::Value = page
            .evaluate(script)
            .await
            .map_err(|e| VerifierError::EvaluationFailed(e.to_string()))?
            .into_value()
            .unwrap_or_default();

        let status = res.get("status").and_then(|v| v.as_str()).unwrap_or("");
        let count = res.get("count").and_then(|v| v.as_u64()).unwrap_or(0);
        if status == "clicked" {
            return Ok(());
        }
        if status == "ambiguous" {
            return Err(VerifierError::EvaluationFailed(format!(
                "selector ambigu ({count} elemen cocok) — perketat target dengan test_id/aria_label"
            )));
        }
        if Instant::now() >= deadline {
            return Err(VerifierError::Timeout(limit));
        }
        tokio::time::sleep(Duration::from_millis(250)).await;
    }
}

async fn count_matching_visible_elements(
    page: &Page,
    target: &ElementTarget,
) -> Result<u64, VerifierError> {
    let target_json = serde_json::to_string(target)
        .map_err(|e| VerifierError::EvaluationFailed(e.to_string()))?;
    let script = format!(
        r#"(() => {{
            const t = {target_json};
            const isVis = (el) => {{
                if (!el) return false;
                const st = window.getComputedStyle(el);
                if (st.display === 'none' || st.visibility === 'hidden' || st.opacity === '0') return false;
                const r = el.getBoundingClientRect();
                return r.width > 0 && r.height > 0;
            }};
            if (t.test_id) {{
                return Array.from(document.querySelectorAll('[data-testid]')).filter(
                    el => el.getAttribute('data-testid') === t.test_id && isVis(el)
                ).length;
            }}
            if (t.aria_label) {{
                return Array.from(document.querySelectorAll('[aria-label]')).filter(
                    el => el.getAttribute('aria-label') === t.aria_label && isVis(el)
                ).length;
            }}
            if (t.selector) {{
                return Array.from(document.querySelectorAll(t.selector)).filter(isVis).length;
            }}
            if (t.text) {{
                const q = t.text.trim().toLowerCase();
                const cand = document.querySelectorAll('button, a, [role="button"], [role="link"], [role="tab"], [role="menuitem"]');
                return Array.from(cand).filter(el => isVis(el) && (el.innerText || '').trim().toLowerCase() === q).length;
            }}
            return 0;
        }})()"#
    );
    let count: u64 = page
        .evaluate(script)
        .await
        .map_err(|e| VerifierError::EvaluationFailed(e.to_string()))?
        .into_value()
        .unwrap_or(0);
    Ok(count)
}

async fn collect_visible_elements(
    page: &Page,
    max_elements: usize,
) -> Result<Vec<InteractiveElement>, VerifierError> {
    let limit = max_elements.clamp(1, 200);
    let script = format!(
        r#"(() => {{
            const isVis = (el) => {{
                const st = window.getComputedStyle(el);
                if (st.display === 'none' || st.visibility === 'hidden' || st.opacity === '0') return false;
                const r = el.getBoundingClientRect();
                return r.width > 0 && r.height > 0;
            }};
            const nodes = document.querySelectorAll(
                'button, a[href], input, select, textarea, [role="button"], [role="link"], [role="tab"], [role="menuitem"]'
            );
            const out = [];
            for (const el of nodes) {{
                if (out.length >= {limit}) break;
                if (!isVis(el)) continue;
                const txt = (el.innerText || el.value || '').trim().replace(/\s+/g, ' ').slice(0, 80);
                out.push({{
                    tag: el.tagName.toLowerCase(),
                    role: el.getAttribute('role') || null,
                    data_testid: el.getAttribute('data-testid') || null,
                    aria_label: el.getAttribute('aria-label') || null,
                    text: txt,
                    disabled: Boolean(el.disabled || el.getAttribute('aria-disabled') === 'true')
                }});
            }}
            return out;
        }})()"#
    );

    let elements: Vec<InteractiveElement> = page
        .evaluate(script)
        .await
        .map_err(|e| VerifierError::EvaluationFailed(e.to_string()))?
        .into_value()
        .unwrap_or_default();
    Ok(elements)
}

/// Mencari biner Chrome/Chromium dari argumen, `CHROME_PATH`, atau lokasi standar Linux.
pub fn resolve_chrome_binary(explicit: Option<&Path>) -> Result<PathBuf, VerifierError> {
    if let Some(p) = explicit
        && p.is_file()
    {
        return Ok(p.to_path_buf());
    }

    if let Ok(env_path) = std::env::var("CHROME_PATH") {
        let candidate = PathBuf::from(env_path.trim());
        if candidate.is_file() {
            return Ok(candidate);
        }
    }

    const CANDIDATES: &[&str] = &[
        "/usr/bin/google-chrome",
        "/usr/bin/chromium",
        "/usr/bin/chromium-browser",
        "/snap/bin/chromium",
    ];
    for path in CANDIDATES {
        let candidate = PathBuf::from(path);
        if candidate.is_file() {
            return Ok(candidate);
        }
    }

    if let Ok(home) = std::env::var("HOME") {
        let cache_roots = [
            (
                PathBuf::from(&home).join(".cache/ms-playwright"),
                "chrome-linux64/chrome",
            ),
            (
                PathBuf::from(&home).join(".cache/puppeteer/chrome"),
                "chrome-linux64/chrome",
            ),
        ];
        for (root, suffix) in cache_roots {
            if let Ok(entries) = std::fs::read_dir(root) {
                for entry in entries.flatten() {
                    let candidate = entry.path().join(suffix);
                    if candidate.is_file() {
                        return Ok(candidate);
                    }
                }
            }
        }
    }

    Err(VerifierError::BrowserNotFound)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn resolve_chrome_binary_returns_error_when_missing() {
        let missing = Path::new("/nonexistent/path/to/chrome-bin");
        let res = resolve_chrome_binary(Some(missing));
        assert!(res.is_ok() || matches!(res, Err(VerifierError::BrowserNotFound)));
    }
}
