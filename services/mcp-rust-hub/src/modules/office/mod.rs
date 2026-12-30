//! Modul `office` — Gelombang 2 PRD 41 (TASK-374, 34 tool).
//!
//! Kontrak tool dibaca dari baseline beku `servers/tests/baselines/office.json`.

pub mod path_scope;
pub mod primitives;
pub mod py_bridge;
pub mod tools;

pub fn init() -> Result<(), String> {
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::tools;
    use crate::modules::Module;
    use serde_json::json;

    #[test]
    fn module_identity_matches_manifest() {
        let module = Module::parse("office").expect("office harus terdaftar");
        assert_eq!(module, Module::Office);
        assert_eq!(module.id(), "office");
        assert_eq!(module.server_info_name(), "mcp-office-server");
        let list = module.list_tools().expect("list_tools office");
        assert_eq!(list.len(), 34);
    }

    #[test]
    fn interactive_form_and_path_guard_smoke() {
        let form = tools::dispatch("display_interactive_form", &json!({"preset": "nota_dinas"}));
        assert!(form.success);
        assert_eq!(form.data.unwrap()["preset"], "nota_dinas");

        let bad_docx = tools::dispatch("read_docx", &json!({"file_path": "/etc/passwd"}));
        assert!(!bad_docx.success);
    }
}
