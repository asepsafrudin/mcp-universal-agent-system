//! Modul `document` — pilot Gelombang 2 PRD 41 (TASK-370).
//!
//! Kontrak tool dibaca dari baseline beku `servers/tests/baselines/document.json`
//! (2 tool). Implementasi 370-B (GATE 1 E1–E4 disetujui 2026-12-30):
//! - OCR lokal didelegasikan ke `oar-worker` (`gambar` subprocess; `PDF` via
//!   `shared.ocr_worker.extract_with_oar` subprocess Python — GATE 1 E3).
//! - Mode `vision`/`handwriting` memakai Ollama VLM (`/api/generate`).
//! - Fallback teks PDF digital memakai `pdf-extract 0.12.1` + `lopdf 0.42`.

pub mod config;
pub mod doctr;
pub mod ocr_client;
pub mod ocr_worker;
pub mod pathguard;
pub mod pdftext;
pub mod pyutil;
pub mod tempfile;
pub mod tools;

pub fn init() -> Result<(), String> {
    Ok(())
}

#[cfg(test)]
mod tests {
    use crate::modules::Module;

    #[test]
    fn module_identity_matches_manifest() {
        let module = Module::parse("document").expect("document harus terdaftar");
        assert_eq!(module, Module::Document);
        assert_eq!(module.id(), "document");
        assert_eq!(module.server_info_name(), "mcp-document-server");
    }
}
