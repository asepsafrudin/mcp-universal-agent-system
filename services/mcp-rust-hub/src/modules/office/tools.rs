//! Definisi & dispatch tool modul `office` (34 tool).
//! Kontrak baseline beku `servers/tests/baselines/office.json`.

use serde_json::Value;

use crate::modules::office::{primitives, py_bridge};
use crate::outcome::ToolOutcome;

const OFFICE_BASELINE: &str = include_str!("../../../../../servers/tests/baselines/office.json");

pub fn list_tools() -> Result<Vec<Value>, String> {
    let doc: Value = serde_json::from_str(OFFICE_BASELINE).map_err(|e| e.to_string())?;
    let tools = doc
        .get("tools")
        .and_then(Value::as_array)
        .cloned()
        .ok_or_else(|| "baseline office tidak memuat tools".to_string())?;
    Ok(tools)
}

pub fn returns_text(_name: &str) -> &'static str {
    ""
}

pub fn dispatch(name: &str, args: &Value) -> ToolOutcome {
    match name {
        "read_docx" => primitives::read_docx(args),
        "read_xlsx" => primitives::read_xlsx(args),
        "extract_text_pdf" => primitives::extract_text_pdf(args),
        "pdf_geometry" => primitives::pdf_geometry(args),
        "convert_to_pdf" => primitives::convert_to_pdf(args),
        "compress_pdf" => primitives::compress_pdf(args),
        "display_interactive_form" => primitives::display_interactive_form(args),
        "allocate_nomor_puu"
        | "audit_fraud_risk_workbook"
        | "audit_mr_consistency"
        | "compile_deck_outline"
        | "compose_briefing_canvas"
        | "compose_naskah_dinas_skeleton"
        | "docx_diff"
        | "docx_inspect"
        | "draft_naskah_canvas"
        | "generate_nota_dinas"
        | "generate_surat_dinas"
        | "lookup_kode_klasifikasi_surat"
        | "lookup_struktur_bangda"
        | "lookup_taksonomi_nota_dinas"
        | "mutate_visual_canvas"
        | "preview_nota_dinas_markdown"
        | "query_preseden_naskah_dinas"
        | "query_register_puu"
        | "read_slide_catalog_resource"
        | "render_docx_template"
        | "render_visual_block"
        | "search_slide_assets"
        | "validate_lkjip_document"
        | "validate_naskah_dinas_text"
        | "validate_slide_density"
        | "verify_slide_numbers"
        | "write_docx" => py_bridge::invoke_office_tool(name, args),
        _ => ToolOutcome::failure(format!("Unknown tool: {name}"), "UNKNOWN_TOOL"),
    }
}
