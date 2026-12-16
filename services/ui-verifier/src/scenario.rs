//! Skema skenario JSON terstruktur, target selector prioritas, dan validasi keamanan langkah.

use serde::{Deserialize, Serialize};

use crate::error::VerifierError;
use crate::policy::{TargetPolicy, validate_target_url};

/// Target elemen dengan prioritas deterministik: `test_id` > `aria_label` > `selector` > `text`.
#[derive(Debug, Clone, Serialize, Deserialize, PartialEq, Eq)]
pub struct ElementTarget {
    #[serde(default)]
    pub test_id: Option<String>,
    #[serde(default)]
    pub aria_label: Option<String>,
    #[serde(default)]
    pub selector: Option<String>,
    #[serde(default)]
    pub text: Option<String>,
}

impl ElementTarget {
    /// Memastikan setidaknya satu strategi selector diisi.
    pub fn validate(&self) -> Result<(), VerifierError> {
        let has_any = [
            self.test_id.as_deref(),
            self.aria_label.as_deref(),
            self.selector.as_deref(),
            self.text.as_deref(),
        ]
        .into_iter()
        .flatten()
        .any(|s| !s.trim().is_empty());

        if !has_any {
            return Err(VerifierError::InvalidUrl(
                "target elemen kosong (isi test_id, aria_label, selector, atau text)".to_string(),
            ));
        }
        Ok(())
    }
}

/// Langkah skenario verifikasi UI yang terketik.
#[derive(Debug, Clone, Serialize, Deserialize, PartialEq, Eq)]
#[serde(tag = "action", rename_all = "snake_case")]
pub enum ScenarioStep {
    /// Navigasi ke URL lain (divalidasi ulang oleh `validate_target_url`).
    Goto {
        url: String,
        #[serde(default)]
        timeout_secs: Option<u64>,
    },
    /// Menunggu elemen menjadi ada dan terlihat.
    WaitFor {
        selector: String,
        #[serde(default)]
        timeout_secs: Option<u64>,
    },
    /// Klik elemen tunggal (gagal jika match > 1 atau jika mode `read_only` aktif).
    Click {
        #[serde(flatten)]
        target: ElementTarget,
        #[serde(default)]
        timeout_secs: Option<u64>,
    },
    /// Assertion bahwa elemen target terlihat di halaman.
    AssertVisible {
        #[serde(flatten)]
        target: ElementTarget,
    },
    /// Assertion bahwa teks tertentu muncul di konten terlihat halaman.
    AssertText { contains: String },
    /// Assertion bahwa URL aktif mengandung substring tertentu.
    AssertUrlContains { value: String },
}

/// Struktur berkas skenario JSON.
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct ScenarioFile {
    pub steps: Vec<ScenarioStep>,
}

/// Memvalidasi seluruh langkah skenario sebelum browser diluncurkan.
pub fn validate_scenario_steps(
    steps: &[ScenarioStep],
    policy: TargetPolicy,
    read_only: bool,
) -> Result<(), VerifierError> {
    for step in steps {
        match step {
            ScenarioStep::Goto { url, .. } => {
                validate_target_url(url, policy)?;
            }
            ScenarioStep::WaitFor { selector, .. } => {
                if selector.trim().is_empty() {
                    return Err(VerifierError::InvalidUrl(
                        "selector pada wait_for tidak boleh kosong".to_string(),
                    ));
                }
            }
            ScenarioStep::Click { target, .. } => {
                if read_only {
                    return Err(VerifierError::EvaluationFailed(
                        "aksi 'click' ditolak pada mode --read-only".to_string(),
                    ));
                }
                target.validate()?;
            }
            ScenarioStep::AssertVisible { target } => {
                target.validate()?;
            }
            ScenarioStep::AssertText { contains } => {
                if contains.trim().is_empty() {
                    return Err(VerifierError::InvalidUrl(
                        "nilai 'contains' pada assert_text tidak boleh kosong".to_string(),
                    ));
                }
            }
            ScenarioStep::AssertUrlContains { value } => {
                if value.trim().is_empty() {
                    return Err(VerifierError::InvalidUrl(
                        "nilai 'value' pada assert_url_contains tidak boleh kosong".to_string(),
                    ));
                }
            }
        }
    }
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn parses_scenario_json_and_blocks_ssrf_in_goto() {
        let raw = r#"{
            "steps": [
                { "action": "goto", "url": "http://169.254.169.254/latest/meta-data" },
                { "action": "assert_text", "contains": "Satria" }
            ]
        }"#;
        let parsed: ScenarioFile = serde_json::from_str(raw).expect("valid scenario json");
        let res = validate_scenario_steps(&parsed.steps, TargetPolicy::PublicOnly, false);
        assert!(matches!(res, Err(VerifierError::SsrfBlocked(_))));
    }

    #[test]
    fn read_only_mode_rejects_click_action() {
        let raw = r#"{
            "steps": [
                { "action": "click", "aria_label": "Agents" }
            ]
        }"#;
        let parsed: ScenarioFile = serde_json::from_str(raw).expect("valid scenario json");
        let res = validate_scenario_steps(&parsed.steps, TargetPolicy::AllowLoopbackUi, true);
        assert!(matches!(res, Err(VerifierError::EvaluationFailed(_))));
    }

    #[test]
    fn allows_css_selector_with_colons_in_json() {
        let raw = r#"{
            "steps": [
                { "action": "wait_for", "selector": "nav a:nth-child(2)" },
                { "action": "click", "selector": "nav a:nth-child(2)" }
            ]
        }"#;
        let parsed: ScenarioFile = serde_json::from_str(raw).expect("valid scenario json");
        let res = validate_scenario_steps(&parsed.steps, TargetPolicy::AllowLoopbackUi, false);
        assert!(res.is_ok());
    }
}
