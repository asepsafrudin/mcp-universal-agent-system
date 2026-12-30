//! Definisi & dispatch tool modul `legal` (12 tool).
//! Kontrak baseline beku `servers/tests/baselines/legal.json`.

use serde_json::Value;

use crate::modules::legal::{docx_dim, vane, verification};
use crate::outcome::ToolOutcome;

const LEGAL_BASELINE: &str = include_str!("../../../../../servers/tests/baselines/legal.json");

pub fn list_tools() -> Result<Vec<Value>, String> {
    let doc: Value = serde_json::from_str(LEGAL_BASELINE).map_err(|e| e.to_string())?;
    let tools = doc
        .get("tools")
        .and_then(Value::as_array)
        .cloned()
        .ok_or_else(|| "baseline legal tidak memuat tools".to_string())?;
    Ok(tools)
}

pub fn returns_text(name: &str) -> &'static str {
    match name {
        "legal_audit_dim_docx" => {
            "Laporan audit JSON lengkap berisi statistik BAB, kontribusi Subdit, dan daftar anomali harmonisasi"
        }
        "legal_compare_dim_versions" => {
            "Hasil perbandingan forensik dua berkas .docx DIM beserta daftar sel yang berubah"
        }
        "legal_evaluate_bphn_6d" => {
            "Laporan evaluasi yuridis 6 dimensi lengkap dengan pra-analisis dan rekomendasi BPHN"
        }
        "legal_harmonization_matrix" => {
            "Matriks harmonisasi 5 kolom lengkap dengan catatan norma dan indeks kesiapan"
        }
        "legal_opinion_irac" => {
            "Dokumen telaah hukum terstruktur dengan deteksi risiko tata kelola dan keuangan"
        }
        "legal_verify_hierarchy" => {
            "Hasil audit kepatuhan hierarki dan deteksi potensi pelanggaran ultra vires"
        }
        "legal_verify_jurisdiction" => {
            "Hasil audit kewenangan portofolio K/L dan pemetaan urusan konkuren"
        }
        "vane_7pillars_analyze" => "Laporan analisis 7 Pilar DIM v2.0 dan Matriks Disposisi",
        "vane_deep_research" => "Laporan komprehensif beserta kumpulan sumber sitasi unik",
        "vane_legal_search" => "Objek JSON hasil riset hukum berbobot regulasi",
        "vane_scrape_url" => {
            "Objek JSON berisi markdown bersih, jumlah karakter, dan engine scraper"
        }
        "vane_search" => "Objek JSON berisi answer ter-sitasi dan sources",
        _ => "",
    }
}

pub fn dispatch(name: &str, args: &Value) -> ToolOutcome {
    match name {
        "legal_verify_jurisdiction" => verification::legal_verify_jurisdiction(args),
        "legal_verify_hierarchy" => verification::legal_verify_hierarchy(args),
        "legal_harmonization_matrix" => verification::legal_harmonization_matrix(args),
        "legal_opinion_irac" => verification::legal_opinion_irac(args),
        "legal_audit_dim_docx" => docx_dim::legal_audit_dim_docx(args),
        "legal_compare_dim_versions" => docx_dim::legal_compare_dim_versions(args),
        "legal_evaluate_bphn_6d" => vane::legal_evaluate_bphn_6d(args),
        "vane_search" => vane::vane_search(args),
        "vane_legal_search" => vane::vane_legal_search(args),
        "vane_deep_research" => vane::vane_deep_research(args),
        "vane_scrape_url" => vane::vane_scrape_url(args),
        "vane_7pillars_analyze" => vane::vane_7pillars_analyze(args),
        _ => ToolOutcome::failure(format!("Unknown tool: {name}"), "UNKNOWN_TOOL"),
    }
}
