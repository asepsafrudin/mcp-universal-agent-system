//! Skema laporan terstruktur untuk hasil verifikasi UI live.

use serde::{Deserialize, Serialize};

/// Ringkasan elemen interaktif yang terlihat di halaman.
#[derive(Debug, Clone, Serialize, Deserialize, PartialEq, Eq)]
pub struct InteractiveElement {
    pub tag: String,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub role: Option<String>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub data_testid: Option<String>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub aria_label: Option<String>,
    pub text: String,
    pub disabled: bool,
}

/// Laporan hasil inspeksi halaman web live oleh `ui-verifier`.
#[derive(Debug, Clone, Serialize)]
pub struct UiVerificationReport {
    pub ok: bool,
    pub schema_version: &'static str,
    pub trust: &'static str,
    pub host: String,
    pub final_url: String,
    pub title: String,
    pub expected_texts_found: Vec<String>,
    pub missing_texts: Vec<String>,
    pub failed_assertions: Vec<String>,
    pub elements: Vec<InteractiveElement>,
    pub dom_snippet: String,
    pub screenshot_path: Option<String>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub pdf_path: Option<String>,
    pub duration_ms: u64,
}

/// Memotong teks dengan aman pada batas karakter UTF-8.
#[must_use]
pub fn truncate_utf8(input: &str, max_chars: usize) -> String {
    if input.chars().count() <= max_chars {
        return input.to_string();
    }
    let truncated: String = input.chars().take(max_chars).collect();
    format!("{truncated}...")
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn truncate_utf8_respects_multibyte_boundaries() {
        let text = "Halo dunia 🚀 pengujian UTF-8";
        let out = truncate_utf8(text, 12);
        assert!(out.starts_with("Halo dunia 🚀"));
        assert!(out.ends_with("..."));
    }
}
