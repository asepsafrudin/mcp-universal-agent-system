//! Taksonomi Tag Akses Situs (`env:*`, `resp:*`, `block:*`, `data:*`, `alt:*`, `risk:*`).
//!
//! Memisahkan fakta teramati (`observed`) dari dugaan (`hypothesis`) serta mencatat
//! strategi yang ditolak (`solver CAPTCHA`, `proxy publik gratis`, `nodriver AGPL-3.0`)
//! agar keputusan eskalasi crawler tetap transparan dan aman.

use serde::{Deserialize, Serialize};

/// Status bukti klasifikasi agar dugaan tidak diperlakukan sebagai fakta.
#[derive(Debug, Clone, Copy, Serialize, Deserialize, PartialEq, Eq)]
#[serde(rename_all = "snake_case")]
pub enum EvidenceStatus {
    Observed,
    Reported,
    Hypothesis,
    Unverified,
}

/// Rekomendasi sumber alternatif resmi ketika situs target terblokir atau SPA kosong.
#[derive(Debug, Clone, Serialize, Deserialize, PartialEq, Eq)]
pub struct AltSourceHint {
    pub tag: String,
    pub domain: String,
    pub reason: String,
}

/// Catatan tertulis untuk strategi taksonomi yang sengaja tidak diimplementasikan.
pub const REJECTED_STRATEGIES_NOTE: &str = "Strategi yang ditolak/tidak diimplementasikan: (1) solver CAPTCHA otomatis (melanggar batas anti-bot & tidak andal — fallback ke alt:* atau manual); \
(2) proxy gratis publik (tidak stabil & berisiko keamanan); \
(3) nodriver (risiko lisensi AGPL-3.0), camoufox, & patchright (tidak dipakai di reader HTTP Rust; eskalasi aman ke alt:*).";

/// Hasil klasifikasi terstruktur atas respons akses situs.
#[derive(Debug, Clone, Serialize, Deserialize, PartialEq, Eq)]
pub struct AccessDiagnostics {
    pub env_tag: String,
    pub resp_tag: String,
    pub block_tag: String,
    pub data_tag: String,
    pub tags: Vec<String>,
    pub is_fallback: bool,
    pub evidence_status: EvidenceStatus,
    pub strategy_used: String,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub cf_mitigated: Option<String>,
    #[serde(default, skip_serializing_if = "Vec::is_empty")]
    pub alt_sources: Vec<AltSourceHint>,
    pub notes: String,
}

/// Mengambil tag lingkungan asal (`CRAWLER_ENV_TAG`), default `env:local-residential`.
#[must_use]
pub fn current_env_tag() -> String {
    match std::env::var("CRAWLER_ENV_TAG") {
        Ok(val) if !val.trim().is_empty() => val.trim().to_string(),
        _ => "env:local-residential".to_string(),
    }
}

/// Klasifikasi Cloudflare/HTTP level header sebelum rendering DOM.
#[must_use]
pub fn classify_cloudflare(
    status: u16,
    cf_mitigated: Option<&str>,
    server: Option<&str>,
) -> (&'static str, Vec<String>) {
    let server_is_cf = server
        .map(|s| s.eq_ignore_ascii_case("cloudflare"))
        .unwrap_or(false);
    let mitigated_norm = cf_mitigated
        .map(|v| v.trim().to_ascii_lowercase())
        .filter(|v| !v.is_empty());

    match (status, mitigated_norm) {
        (403, Some(ref v)) if v == "challenge" => (
            "challenge",
            vec!["block:js-challenge".into(), "resp:403-challenge".into()],
        ),
        (200, Some(ref v)) if v == "challenge" => (
            "challenge",
            vec!["block:js-challenge".into(), "resp:200-challenge".into()],
        ),
        (code, Some(_)) => (
            "mitigated",
            vec![
                "block:cf-mitigated".into(),
                format!("resp:{code}-mitigated"),
            ],
        ),
        (429, None) => (
            "rate_limit",
            vec!["block:cf-throttled".into(), "resp:429-cf".into()],
        ),
        (503, None) if server_is_cf => (
            "service_unavailable",
            vec!["block:cf-throttled".into(), "resp:503-cf".into()],
        ),
        (502 | 504, None) => (
            "gateway_error",
            vec!["err:gateway".into(), format!("resp:{status}-gateway")],
        ),
        (200, None) => ("ok", vec!["access:direct".into()]),
        (code, None) => ("http_error", vec![format!("resp:{code}")]),
    }
}

/// Mengklasifikasikan respons HTTP + HTML ke dalam tag taksonomi `observed`.
#[must_use]
pub fn classify_access(
    url: &str,
    status_code: u16,
    cf_mitigated: Option<&str>,
    server_header: Option<&str>,
    raw_html: &str,
    markdown: &str,
    likely_js_rendered: bool,
) -> AccessDiagnostics {
    let lower = raw_html.to_ascii_lowercase();
    let (cf_kind, mut tags) = classify_cloudflare(status_code, cf_mitigated, server_header);
    let is_cf_challenge = cf_kind == "challenge"
        || cf_kind == "mitigated"
        || lower.contains("cf-browser-verification")
        || lower.contains("checking your browser")
        || lower.contains("just a moment...")
        || lower.contains("enable javascript and cookies to continue")
        || lower.contains("cf_chl_opt")
        || lower.contains("::im_under_attack_box::");

    let has_captcha = lower.contains("g-recaptcha")
        || lower.contains("hcaptcha")
        || lower.contains("cf-turnstile")
        || lower.contains("captcha");

    let has_static_nav = lower.contains("<nav") || lower.contains("<select");

    let (resp_tag, block_tag, data_tag) = if cf_kind == "challenge" || cf_kind == "mitigated" {
        (
            tags.get(1)
                .cloned()
                .unwrap_or_else(|| format!("resp:{status_code}-challenge")),
            tags.first()
                .cloned()
                .unwrap_or_else(|| "block:js-challenge".to_string()),
            "data:js-render".to_string(),
        )
    } else if is_cf_challenge {
        (
            format!("resp:{status_code}-challenge"),
            if lower.contains("::im_under_attack_box::") {
                "block:waf-under-attack".to_string()
            } else {
                "block:js-challenge".to_string()
            },
            "data:js-render".to_string(),
        )
    } else if has_captcha && matches!(status_code, 403 | 429 | 503) {
        (
            "resp:captcha".to_string(),
            "block:captcha".to_string(),
            "data:js-render".to_string(),
        )
    } else if cf_kind == "rate_limit" || cf_kind == "service_unavailable" {
        (
            tags.get(1)
                .cloned()
                .unwrap_or_else(|| format!("resp:{status_code}-cf")),
            "block:cf-throttled".to_string(),
            "data:unknown".to_string(),
        )
    } else if cf_kind == "gateway_error" {
        (
            format!("resp:{status_code}-gateway"),
            "err:gateway".to_string(),
            "data:unknown".to_string(),
        )
    } else if status_code == 403 {
        (
            "resp:403".to_string(),
            "block:ua_or_ip".to_string(),
            "data:unknown".to_string(),
        )
    } else if status_code == 200 && (likely_js_rendered || markdown.trim().is_empty()) {
        (
            "resp:200-empty".to_string(),
            "block:none".to_string(),
            if has_static_nav {
                "data:static-nav+js-render".to_string()
            } else {
                "data:js-render".to_string()
            },
        )
    } else {
        (
            format!("resp:{status_code}"),
            "block:none".to_string(),
            if has_static_nav {
                "data:ssr+static-nav".to_string()
            } else {
                "data:ssr".to_string()
            },
        )
    };

    if !tags.contains(&resp_tag) {
        tags.push(resp_tag.clone());
    }
    if block_tag != "block:none" && !tags.contains(&block_tag) {
        tags.push(block_tag.clone());
    }
    if !tags.contains(&data_tag) {
        tags.push(data_tag.clone());
    }

    let need_alt = is_cf_challenge
        || matches!(status_code, 403 | 429 | 502 | 503 | 504)
        || resp_tag == "resp:200-empty";
    let alt_sources = if need_alt && is_gov_legal_portal(url) {
        vec![
            AltSourceHint {
                tag: "alt:bpk".to_string(),
                domain: "peraturan.bpk.go.id".to_string(),
                reason:
                    "Portal regulasi nasional terbuka (HTTP 200) untuk pencocokan jenis, nomor, dan tahun."
                        .to_string(),
            },
            AltSourceHint {
                tag: "alt:jdih-pusat".to_string(),
                domain: "jdihn.go.id".to_string(),
                reason: "Agregator JDIHN BPHN pusat untuk metadata produk hukum daerah."
                    .to_string(),
            },
        ]
    } else {
        Vec::new()
    };

    AccessDiagnostics {
        env_tag: current_env_tag(),
        resp_tag,
        block_tag,
        data_tag,
        tags,
        is_fallback: false,
        evidence_status: EvidenceStatus::Observed,
        strategy_used: "strategy:header-complete+local-ip".to_string(),
        cf_mitigated: cf_mitigated.map(str::to_string),
        alt_sources,
        notes: REJECTED_STRATEGIES_NOTE.to_string(),
    }
}

fn is_gov_legal_portal(url: &str) -> bool {
    let lower = url.to_ascii_lowercase();
    lower.contains("jdih") || lower.contains(".go.id")
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn classifies_cf_mitigated_challenge_and_suggests_alt_bpk() {
        let diag = classify_access(
            "https://jdih.jabarprov.go.id/",
            403,
            Some("challenge"),
            Some("cloudflare"),
            "<html><body>checking your browser</body></html>",
            "",
            true,
        );
        assert_eq!(diag.resp_tag, "resp:403-challenge");
        assert_eq!(diag.block_tag, "block:js-challenge");
        assert!(!diag.is_fallback);
        assert!(diag.tags.contains(&"resp:403-challenge".to_string()));
        assert_eq!(diag.evidence_status, EvidenceStatus::Observed);
        assert_eq!(diag.cf_mitigated.as_deref(), Some("challenge"));
        assert!(diag.alt_sources.iter().any(|a| a.tag == "alt:bpk"));
        assert!(diag.notes.contains("AGPL-3.0"));
    }

    #[test]
    fn classifies_200_challenge_and_503_cf_and_502_gateway() {
        let (k200, t200) = classify_cloudflare(200, Some("challenge"), Some("cloudflare"));
        assert_eq!(k200, "challenge");
        assert!(t200.contains(&"resp:200-challenge".to_string()));

        let (kman, tman) = classify_cloudflare(403, Some("managed"), Some("cloudflare"));
        assert_eq!(kman, "mitigated");
        assert!(tman.contains(&"block:cf-mitigated".to_string()));
        assert!(tman.contains(&"resp:403-mitigated".to_string()));

        let (k503, t503) = classify_cloudflare(503, None, Some("cloudflare"));
        assert_eq!(k503, "service_unavailable");
        assert!(t503.contains(&"resp:503-cf".to_string()));

        let (k502, t502) = classify_cloudflare(502, None, None);
        assert_eq!(k502, "gateway_error");
        assert!(t502.contains(&"resp:502-gateway".to_string()));
    }

    #[test]
    fn classifies_200_empty_spa_with_static_nav() {
        let diag = classify_access(
            "https://jdih.jabarprov.go.id/page/produk_hukum/12/2026",
            200,
            None,
            None,
            "<html><nav>Menu</nav><div id=\"root\"></div></html>",
            "",
            true,
        );
        assert_eq!(diag.resp_tag, "resp:200-empty");
        assert_eq!(diag.data_tag, "data:static-nav+js-render");
        assert!(diag.alt_sources.iter().any(|a| a.tag == "alt:jdih-pusat"));
    }
}
