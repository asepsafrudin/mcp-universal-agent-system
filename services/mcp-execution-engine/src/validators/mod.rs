//! Tree-sitter based syntax validation (Phase 3 — implemented).
//!
//! Grammar per language:
//! - **JavaScript** → `tree-sitter-javascript`
//! - **TypeScript** → `tree-sitter-typescript` (a superset of JS; the JS
//!   grammar would reject every type annotation, so a separate grammar is
//!   required for accurate TS diagnostics)
//! - **Python** → `tree-sitter-python`
//!
//! The check is purely syntactic: it answers "would this parse?", not
//! "would this run?" or "is this correct?". It is cheap (tree-sitter is an
//! incremental GLR parser with error recovery) and runs before any process is
//! spawned.
//!
//! Contract: [`validate_syntax`] returns `Ok(())` for a clean parse and
//! `Err(ValidationError::Syntax { issues })` otherwise. The boolean form
//! requested in the original spec is [`is_valid`].

use thiserror::Error;
use tree_sitter::{Node, Parser};

use crate::sandbox::Language;

/// Upper bound on reported issues — tree-sitter's error recovery can produce
/// long cascades, and the first few are the actionable ones.
const MAX_ISSUES: usize = 20;

/// A single syntax problem located in the source.
#[derive(Debug, Clone, PartialEq, Eq, serde::Serialize)]
pub struct SyntaxIssue {
    /// Zero-based row of the offending node.
    pub row: usize,
    /// Zero-based column of the offending node.
    pub column: usize,
    pub message: String,
}

#[derive(Debug, Error)]
pub enum ValidationError {
    #[error("syntax error in {language} ({} issue(s))", .issues.len())]
    Syntax {
        language: Language,
        issues: Vec<SyntaxIssue>,
    },

    #[error("parser setup failed for {language}: {message}")]
    Parser { language: Language, message: String },
}

impl ValidationError {
    /// The collected syntax issues, when this is a `Syntax` failure.
    pub fn issues(&self) -> Option<&[SyntaxIssue]> {
        match self {
            Self::Syntax { issues, .. } => Some(issues),
            Self::Parser { .. } => None,
        }
    }
}

/// Validate `code` for `language` without executing it.
///
/// `Ok(())` = the snippet parses cleanly. `Err` = either real syntax problems
/// ([`ValidationError::Syntax`], with row/column diagnostics) or an internal
/// parser problem ([`ValidationError::Parser`]).
pub fn validate_syntax(language: Language, code: &str) -> Result<(), ValidationError> {
    let mut parser = Parser::new();
    parser
        .set_language(&grammar(language))
        .map_err(|err| ValidationError::Parser {
            language,
            message: err.to_string(),
        })?;

    let tree = parser
        .parse(code, None)
        .ok_or_else(|| ValidationError::Parser {
            language,
            message: "tree-sitter produced no syntax tree".to_string(),
        })?;

    let root = tree.root_node();
    if !root.has_error() {
        return Ok(());
    }

    let mut issues = Vec::new();
    collect_issues(root, code, false, &mut issues);

    // Defensive: `has_error()` promised an issue, but never fail open.
    if issues.is_empty() {
        issues.push(SyntaxIssue {
            row: root.start_position().row,
            column: root.start_position().column,
            message: "syntax error".to_string(),
        });
    }

    Err(ValidationError::Syntax { language, issues })
}

/// Boolean form of [`validate_syntax`], as requested in the original spec.
pub fn is_valid(language: Language, code: &str) -> bool {
    validate_syntax(language, code).is_ok()
}

fn grammar(language: Language) -> tree_sitter::Language {
    match language {
        Language::JavaScript => tree_sitter_javascript::LANGUAGE.into(),
        Language::TypeScript => tree_sitter_typescript::LANGUAGE_TYPESCRIPT.into(),
        Language::Python => tree_sitter_python::LANGUAGE.into(),
    }
}

/// Depth-first walk collecting `ERROR` and `MISSING` nodes.
///
/// Once inside an `ERROR` node we stop recording nested `ERROR`s (they are
/// recovery noise) but keep looking for `MISSING` tokens, which pinpoint the
/// exact token the parser wanted.
fn collect_issues(node: Node<'_>, code: &str, inside_error: bool, issues: &mut Vec<SyntaxIssue>) {
    if issues.len() >= MAX_ISSUES {
        return;
    }

    if node.is_missing() {
        push_issue(
            issues,
            SyntaxIssue {
                row: node.start_position().row,
                column: node.start_position().column,
                message: format!("missing {}", node.kind()),
            },
        );
        return; // MISSING nodes are leaves
    }

    let mut child_inside_error = inside_error;
    if node.is_error() {
        if !inside_error {
            push_issue(
                issues,
                SyntaxIssue {
                    row: node.start_position().row,
                    column: node.start_position().column,
                    message: error_message(node, code),
                },
            );
        }
        child_inside_error = true;
    }

    let mut cursor = node.walk();
    if cursor.goto_first_child() {
        loop {
            collect_issues(cursor.node(), code, child_inside_error, issues);
            if issues.len() >= MAX_ISSUES || !cursor.goto_next_sibling() {
                break;
            }
        }
    }
}

fn push_issue(issues: &mut Vec<SyntaxIssue>, issue: SyntaxIssue) {
    let duplicate = issues.last().is_some_and(|last| {
        last.row == issue.row && last.column == issue.column && last.message == issue.message
    });
    if !duplicate && issues.len() < MAX_ISSUES {
        issues.push(issue);
    }
}

fn error_message(node: Node<'_>, code: &str) -> String {
    let text = node.utf8_text(code.as_bytes()).unwrap_or("").trim();
    if text.is_empty() {
        return "unexpected syntax".to_string();
    }

    let collapsed = text.split_whitespace().collect::<Vec<_>>().join(" ");
    let mut chars = collapsed.chars();
    let short: String = chars.by_ref().take(60).collect();
    if chars.next().is_some() {
        format!("unexpected syntax near `{short}…`")
    } else {
        format!("unexpected syntax near `{short}`")
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn issues_of(error: &ValidationError) -> &[SyntaxIssue] {
        error.issues().expect("expected syntax issues")
    }

    #[test]
    fn accepts_valid_javascript() {
        assert!(validate_syntax(Language::JavaScript, "const x = 1;\nconsole.log(x);").is_ok());
    }

    #[test]
    fn rejects_invalid_javascript_and_reports_position() {
        let error = validate_syntax(Language::JavaScript, "const ok = 1;\nconst bad = ;\n")
            .expect_err("invalid JS must be rejected");
        let issues = issues_of(&error);
        assert!(!issues.is_empty());
        assert!(
            issues.iter().any(|issue| issue.row == 1),
            "issue should point at the second line (0-based row 1): {issues:?}"
        );
    }

    #[test]
    fn accepts_valid_python() {
        assert!(is_valid(
            Language::Python,
            "def add(a, b):\n    return a + b\n"
        ));
    }

    #[test]
    fn rejects_invalid_python() {
        assert!(!is_valid(
            Language::Python,
            "def add(a, b:\n    return a + b\n"
        ));
    }

    #[test]
    fn accepts_valid_typescript() {
        let code = "interface User { name: string }\n\
                    const u: User = { name: 'x' };\n\
                    console.log(u.name);\n";
        assert!(is_valid(Language::TypeScript, code));
    }

    #[test]
    fn rejects_invalid_typescript() {
        assert!(!is_valid(Language::TypeScript, "const x: = 1;\n"));
    }

    #[test]
    fn reports_missing_token_for_unclosed_block() {
        let error = validate_syntax(Language::JavaScript, "function f() {\n  return 1;\n")
            .expect_err("unclosed block must be rejected");
        let issues = issues_of(&error);
        assert!(
            issues.iter().any(|issue| issue.message.contains("missing")),
            "expected a MISSING token diagnostic, got: {issues:?}"
        );
    }

    #[test]
    fn issue_cap_prevents_unbounded_cascades() {
        // A long garbage input produces a long recovery cascade; the report
        // must stay bounded.
        let code = ")".repeat(500);
        let error = validate_syntax(Language::Python, &code).expect_err("must be invalid");
        assert!(issues_of(&error).len() <= MAX_ISSUES);
    }
}
