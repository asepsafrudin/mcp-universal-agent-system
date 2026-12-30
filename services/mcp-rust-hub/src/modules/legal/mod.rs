//! Modul `legal` — Gelombang 2 PRD 41 (TASK-372, 12 tool).
//!
//! Kontrak tool dibaca dari baseline beku `servers/tests/baselines/legal.json`.

pub mod docx_dim;
pub mod pathguard;
pub mod tools;
pub mod vane;
pub mod verification;

pub fn init() -> Result<(), String> {
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::tools;
    use super::vane::normalize_research_namespace;
    use crate::modules::Module;
    use serde_json::json;

    #[test]
    fn module_identity_matches_manifest() {
        let module = Module::parse("legal").expect("legal harus terdaftar");
        assert_eq!(module, Module::Legal);
        assert_eq!(module.id(), "legal");
        assert_eq!(module.server_info_name(), "mcp-legal-server");
        let list = module.list_tools().expect("list_tools legal");
        assert_eq!(list.len(), 12);
    }

    #[test]
    fn verification_tools_smoke() {
        let jur = tools::dispatch(
            "legal_verify_jurisdiction",
            &json!({"text": "Pengaturan urusan kesehatan daerah", "primary_kl": "KEMENDAGRI"}),
        );
        assert!(jur.success);
        assert_eq!(jur.data.unwrap()["portfolio_analysis"]["has_overlap"], true);

        let hier = tools::dispatch(
            "legal_verify_hierarchy",
            &json!({"text": "Pasal 1 mengatur urusan pertahanan", "jenis_peraturan": "PERDA"}),
        );
        assert!(hier.success);
        assert_eq!(
            hier.data.unwrap()["hierarchy_audit"]["overall_valid"],
            false
        );

        let harm = tools::dispatch(
            "legal_harmonization_matrix",
            &json!({"rancangan_text": "Pasal 1 Pemerintah Daerah wajib melayani masyarakat."}),
        );
        assert!(harm.success);

        let irac = tools::dispatch(
            "legal_opinion_irac",
            &json!({"case_summary": "Penggunaan APBD untuk pengadaan layanan."}),
        );
        assert!(irac.success);
    }

    #[test]
    fn namespace_blocks_default() {
        assert_eq!(
            normalize_research_namespace(Some("default")),
            "puu:regulasi:pencari"
        );
    }
}
