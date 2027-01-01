//! Anti-AI slop quality gate for orchestrator step outputs.
//! Paritas deterministik dengan `servers/office/tools/slop_guard.py`.

use std::sync::OnceLock;

use regex::Regex;
use serde_json::{Value, json};

/// Server names exempt from slop gate (infrastructure servers).
const INFRA_SERVERS_EXEMPT: &[&str] = &["core", "document", "memory", "knowledge"];

/// Text candidate keys to extract narrative text from tool output.
const TEXT_CANDIDATE_KEYS: &[&str] = &[
    "text",
    "content",
    "draft",
    "summary",
    "markdown",
    "body",
    "narrative",
];

fn compile_cached(cell: &'static OnceLock<Option<Regex>>, pattern: &str) -> Option<&'static Regex> {
    cell.get_or_init(|| Regex::new(pattern).ok()).as_ref()
}

fn meta_ai_patterns() -> Vec<(&'static str, &'static Regex, &'static str)> {
    static R1: OnceLock<Option<Regex>> = OnceLock::new();
    static R2: OnceLock<Option<Regex>> = OnceLock::new();
    static R3: OnceLock<Option<Regex>> = OnceLock::new();
    static R4: OnceLock<Option<Regex>> = OnceLock::new();
    static R5: OnceLock<Option<Regex>> = OnceLock::new();
    let specs: &[(&OnceLock<Option<Regex>>, &str, &str)] = &[
        (
            &R1,
            r"(?i)\bsebagai\s+(?:model\s+bahasa|asisten\s+ai|ai)\b",
            "Kebocoran persona AI",
        ),
        (
            &R2,
            r"(?i)\bas\s+an\s+ai(?:\s+language\s+model)?\b",
            "Kebocoran persona AI (EN)",
        ),
        (
            &R3,
            r"(?im)^\s*(?:tentu|baik),?\s+berikut\s+(?:adalah|ini)\b",
            "Pembuka percakapan asisten",
        ),
        (
            &R4,
            r"(?i)\bsemoga\s+(?:informasi|penjelasan)\s+ini\s+(?:bermanfaat|membantu)\b",
            "Penutup percakapan asisten",
        ),
        (
            &R5,
            r"(?i)\bjangan\s+ragu\s+untuk\s+(?:bertanya|menghubungi)\b",
            "Penutup percakapan asisten",
        ),
    ];
    specs
        .iter()
        .filter_map(|(cell, pat, desc)| compile_cached(cell, pat).map(|re| (*pat, re, *desc)))
        .collect()
}

fn cliche_patterns() -> Vec<(&'static str, &'static Regex, &'static str)> {
    static C1: OnceLock<Option<Regex>> = OnceLock::new();
    static C2: OnceLock<Option<Regex>> = OnceLock::new();
    static C3: OnceLock<Option<Regex>> = OnceLock::new();
    static C4: OnceLock<Option<Regex>> = OnceLock::new();
    static C5: OnceLock<Option<Regex>> = OnceLock::new();
    static C6: OnceLock<Option<Regex>> = OnceLock::new();
    static C7: OnceLock<Option<Regex>> = OnceLock::new();
    static C8: OnceLock<Option<Regex>> = OnceLock::new();
    let specs: &[(&OnceLock<Option<Regex>>, &str, &str)] = &[
        (
            &C1,
            r"(?i)\bdi\s+era\s+digital\s+yang\s+terus\s+berkembang\b",
            "Frasa klise pembuka generik",
        ),
        (
            &C2,
            r"(?i)\bdalam\s+lanskap\s+yang\s+terus\s+berubah\b",
            "Frasa klise generik",
        ),
        (
            &C3,
            r"(?i)\btidak\s+dapat\s+dipungkiri\s+bahwa\b",
            "Frasa pengisi normatif",
        ),
        (
            &C4,
            r"(?i)\bpenting\s+untuk\s+dicatat\s+bahwa\b",
            "Frasa pengisi terjemahan literal",
        ),
        (
            &C5,
            r"(?i)\bperlu\s+digarisbawahi\s+bahwa\b",
            "Frasa pengisi generik",
        ),
        (
            &C6,
            r"(?i)\bmari\s+kita\s+(?:selami|bahas)\s+lebih\s+dalam\b",
            "Gaya bahasa blog/populer",
        ),
        (
            &C7,
            r"(?i)\bin\s+today'?s\s+fast-paced\s+world\b",
            "Frasa klise generik (EN)",
        ),
        (&C8, r"(?i)\bdelve\s+into\b", "Frasa klise generik (EN)"),
    ];
    specs
        .iter()
        .filter_map(|(cell, pat, desc)| compile_cached(cell, pat).map(|re| (*pat, re, *desc)))
        .collect()
}

fn generic_legal_claim_re() -> Option<&'static Regex> {
    static RE: OnceLock<Option<Regex>> = OnceLock::new();
    compile_cached(
        &RE,
        r"(?i)\b(?:sesuai|berdasarkan|menurut)\s+(?:peraturan\s+(?:yang\s+berlaku|perundang-undangan)|ketentuan\s+(?:yang\s+berlaku|hukum\s+yang\s+berlaku)|undang-undang\s+yang\s+berlaku)\b",
    )
}

fn concrete_citation_re() -> Option<&'static Regex> {
    static RE: OnceLock<Option<Regex>> = OnceLock::new();
    compile_cached(
        &RE,
        r"(?i)\b(?:(?:UU|PP|Perpres|Permendagri|Permen|Kepmendagri|Perda|Perkada|SE|Surat\s+Edaran|Peraturan\s+Pemerintah)\s*(?:No\.?|Nomor)?\s*\d+|Pasal\s+\d+|Tahun\s+(?:19|20)\d{2})\b",
    )
}

/// Extract narrative text from tool output safely.
fn extract_narrative_text(data: &Value) -> String {
    if let Some(text) = data.as_str() {
        return text.trim().to_string();
    }
    if !data.is_object() {
        return String::new();
    }
    let mut parts = Vec::new();
    for key in TEXT_CANDIDATE_KEYS {
        if let Some(val) = data.get(*key)
            && let Some(text) = val.as_str()
        {
            let trimmed = text.trim();
            if !trimmed.is_empty() {
                parts.push(trimmed.to_string());
            }
        }
    }
    parts.join("\n")
}

/// Quality gate report.
#[derive(Debug, Clone, serde::Serialize, serde::Deserialize)]
pub struct QualityReport {
    pub checked: bool,
    pub passed: bool,
    pub quality_score: Option<i64>,
    pub skipped_reason: Option<String>,
    pub issues: Option<Vec<String>>,
}

/// Evaluate step quality (anti-AI slop).
pub fn evaluate_step_quality(
    server: &str,
    tool: Option<&str>,
    data: &Value,
    min_score: i64,
    strict_grounding: bool,
) -> QualityReport {
    if INFRA_SERVERS_EXEMPT.contains(&server) {
        return QualityReport {
            checked: false,
            passed: true,
            quality_score: None,
            skipped_reason: Some(format!("server '{server}' dikecualikan dari slop gate")),
            issues: None,
        };
    }

    let text = extract_narrative_text(data);
    if text.is_empty() {
        return QualityReport {
            checked: false,
            passed: true,
            quality_score: None,
            skipped_reason: Some(format!(
                "tidak ada teks naratif pada keluaran tool '{}'",
                tool.unwrap_or("unknown")
            )),
            issues: None,
        };
    }

    let mut score = 100i64;
    let mut issues = Vec::new();

    for (_, re, desc) in meta_ai_patterns() {
        if let Some(m) = re.find(&text) {
            score -= 30;
            issues.push(format!("{desc}: '{}'", m.as_str().trim()));
        }
    }

    for (_, re, desc) in cliche_patterns() {
        if let Some(m) = re.find(&text) {
            score -= 12;
            issues.push(format!("{desc}: '{}'", m.as_str().trim()));
        }
    }

    // English buzzwords (light penalty)
    let lower = text.to_lowercase();
    for (pattern, desc) in [
        ("i cannot", "Refusal pattern"),
        ("tapestry", "Overused metaphor"),
        ("game-changer", "Buzzword"),
        ("paradigm shift", "Buzzword"),
        ("synergy", "Buzzword"),
    ] {
        if lower.contains(pattern) {
            score -= 6;
            issues.push(format!("Slop pattern: '{pattern}' ({desc})"));
        }
    }

    // Generic legal/policy claim without concrete citation
    if let Some(generic_re) = generic_legal_claim_re()
        && let Some(m) = generic_re.find(&text)
    {
        let has_concrete = concrete_citation_re().is_some_and(|re| re.is_match(&text));
        if !has_concrete {
            score -= 12;
            issues.push(format!(
                "Klaim regulasi generik tanpa nomor/pasal: '{}'",
                m.as_str().trim()
            ));
        }
    }

    // Check for repetitive sentence structures
    let sentences: Vec<&str> = text
        .split(['.', '!', '?'])
        .map(|s| s.trim())
        .filter(|s| !s.is_empty())
        .collect();
    if sentences.len() > 3 {
        let first_words: Vec<&str> = sentences
            .iter()
            .map(|s| s.split_whitespace().next().unwrap_or(""))
            .collect();
        let mut unique_first = std::collections::HashSet::new();
        for w in &first_words {
            unique_first.insert(w.to_lowercase());
        }
        if unique_first.len() < first_words.len() / 2 {
            score -= 10;
            issues.push("Awalan kalimat berulang".to_string());
        }
    }

    // Strict grounding check when no numbers/citations/references appear at all
    let has_numbers = text.chars().any(|c| c.is_ascii_digit());
    let has_citations = (text.contains('[') && text.contains(']'))
        || concrete_citation_re().is_some_and(|re| re.is_match(&text));
    let has_specifics =
        has_numbers || has_citations || text.contains("http") || text.contains("www.");

    if strict_grounding && !has_specifics {
        score -= 12;
        issues.push(
            "Kurang rujukan konkret (angka, nomor regulasi, atau sitasi eksplisit)".to_string(),
        );
    }

    score = score.clamp(0, 100);
    let passed = score >= min_score;

    QualityReport {
        checked: true,
        passed,
        quality_score: Some(score),
        skipped_reason: None,
        issues: if issues.is_empty() {
            None
        } else {
            Some(issues)
        },
    }
}

/// Apply quality gate to step result if configured.
pub fn apply_step_quality_gate(
    step: &Value,
    server: &str,
    tool: Option<&str>,
    mut step_result: Value,
) -> Value {
    let Some(gate_cfg) = step.get("quality_gate") else {
        return step_result;
    };
    if gate_cfg.is_null() {
        return step_result;
    }

    let cfg = gate_cfg.as_object().cloned().unwrap_or_default();
    let min_score = cfg.get("min_score").and_then(Value::as_i64).unwrap_or(70);
    let strict_grounding = cfg
        .get("strict_grounding")
        .and_then(Value::as_bool)
        .unwrap_or(true);
    let enforce = cfg.get("enforce").and_then(Value::as_bool).unwrap_or(false);

    let gate_report = evaluate_step_quality(
        server,
        tool,
        step_result.get("data").unwrap_or(&json!({})),
        min_score,
        strict_grounding,
    );

    step_result["quality_gate"] = json!({
        "checked": gate_report.checked,
        "passed": gate_report.passed,
        "quality_score": gate_report.quality_score,
        "skipped_reason": gate_report.skipped_reason,
        "issues": gate_report.issues,
    });

    if enforce && gate_report.checked && !gate_report.passed {
        step_result["ok"] = json!(false);
        step_result["error_code"] = json!("QUALITY_GATE_FAILED");
        step_result["error"] = json!(format!(
            "output failed anti-slop quality gate (score={}, min_score={})",
            gate_report.quality_score.unwrap_or(0),
            min_score
        ));
    }

    step_result
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn exempts_infra_servers() {
        for infra in ["core", "document", "memory", "knowledge"] {
            let report = evaluate_step_quality(
                infra,
                Some("read_file"),
                &json!({"content": "Sebagai model bahasa, tentu berikut adalah teks mentah."}),
                70,
                true,
            );
            assert!(!report.checked);
            assert!(report.passed);
        }
    }

    #[test]
    fn flags_indonesian_slop_and_passes_grounded_text() {
        let slop = evaluate_step_quality(
            "office",
            Some("preview_nota_dinas_markdown"),
            &json!({"draft": "Di era digital yang terus berkembang, langkah ini sesuai peraturan yang berlaku."}),
            80,
            true,
        );
        assert!(slop.checked);
        assert!(!slop.passed);
        assert!(slop.quality_score.unwrap_or(100) < 80);

        let grounded = evaluate_step_quality(
            "office",
            Some("preview_nota_dinas_markdown"),
            &json!({
                "markdown": "Berdasarkan Pasal 12 Peraturan Pemerintah Nomor 12 Tahun 2017, pemantauan posko terpadu dilaksanakan di 38 provinsi."
            }),
            70,
            true,
        );
        assert!(grounded.checked);
        assert!(grounded.passed);
        assert_eq!(grounded.quality_score, Some(100));
    }
}
