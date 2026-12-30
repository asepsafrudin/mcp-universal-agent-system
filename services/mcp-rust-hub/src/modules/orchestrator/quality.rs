//! Anti-AI slop quality gate for orchestrator step outputs.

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

    // Simple heuristic scoring (in Python this uses a more sophisticated analyzer)
    let mut score = 100i64;
    let mut issues = Vec::new();

    // Check for common AI slop patterns
    let lower = text.to_lowercase();
    let slop_patterns = [
        ("as an ai language model", "AI self-reference"),
        ("i cannot", "Refusal pattern"),
        ("i don't have", "Refusal pattern"),
        ("it is important to note", "Filler phrase"),
        ("in conclusion", "Filler phrase"),
        ("furthermore", "Filler phrase"),
        ("moreover", "Filler phrase"),
        ("additionally", "Filler phrase"),
        ("delve", "Overused transition"),
        ("tapestry", "Overused metaphor"),
        ("landscape", "Overused metaphor"),
        ("realm", "Overused metaphor"),
        ("unlock", "Overused verb"),
        ("unleash", "Overused verb"),
        ("revolutionize", "Overused verb"),
        ("game-changer", "Buzzword"),
        ("paradigm shift", "Buzzword"),
        ("synergy", "Buzzword"),
        ("holistic", "Buzzword"),
        ("leverage", "Buzzword"),
    ];

    for (pattern, desc) in slop_patterns {
        if lower.contains(pattern) {
            score -= 5;
            issues.push(format!("Slop pattern: '{}' ({})", pattern, desc));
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
            issues.push("Repetitive sentence starters".to_string());
        }
    }

    // Check for grounding (specific facts, numbers, citations)
    let has_numbers = text.chars().any(|c| c.is_ascii_digit());
    let has_citations = text.contains('[') && text.contains(']');
    let has_specifics =
        has_numbers || has_citations || text.contains("http") || text.contains("www.");

    if strict_grounding && !has_specifics {
        score -= 15;
        issues
            .push("Missing grounding (no numbers, citations, or specific references)".to_string());
    }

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
    let gate_cfg = step.get("quality_gate");
    if gate_cfg.is_none() {
        return step_result;
    }

    let cfg = gate_cfg.unwrap().as_object().cloned().unwrap_or_default();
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
