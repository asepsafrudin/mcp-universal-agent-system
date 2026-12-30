//! Modul `ula` — Gelombang 2 PRD 41 (TASK-373, 18 tool).
//!
//! Kontrak tool dibaca dari baseline beku `servers/tests/baselines/ula.json`.

pub mod archive_pg;
pub mod db;
pub mod srikandi_form;
pub mod tools;

pub fn init() -> Result<(), String> {
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::db::normalize_directorate_name;
    use super::tools;
    use crate::modules::Module;
    use serde_json::json;

    #[test]
    fn module_identity_matches_manifest() {
        let module = Module::parse("ula").expect("ula harus terdaftar");
        assert_eq!(module, Module::Ula);
        assert_eq!(module.id(), "ula");
        assert_eq!(module.server_info_name(), "mcp-ula-server");
        let list = module.list_tools().expect("list_tools ula");
        assert_eq!(list.len(), 18);
    }

    #[test]
    fn normalizes_directorate_and_validates_klasifikasi() {
        assert_eq!(normalize_directorate_name(Some("supd 2")), "SUPD II");
        assert_eq!(normalize_directorate_name(Some("Setditjen")), "Sekretariat");

        let ok = tools::dispatch(
            "ula_check_klasifikasi_dan_pra_kirim",
            &json!({"jenis_naskah": "SURAT_DINAS", "kode_klasifikasi": "100.4.3", "unit_pengolah": "SUBDIT_PUU"}),
        );
        assert!(ok.success);
        assert_eq!(ok.data.unwrap()["checklist_lolos"], true);

        let form = tools::dispatch("display_interactive_form", &json!({"preset": "ula_intake"}));
        assert!(form.success);
        assert_eq!(form.data.unwrap()["preset"], "ula_intake");
    }
}
