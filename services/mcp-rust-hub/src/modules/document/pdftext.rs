//! Ekstraksi teks PDF digital (fallback lokal).
//!
//! Primer `pdf-extract 0.12.1` (MIT) — kualitas teks paling dekat dengan
//! golden Python `pdfplumber`; dibungkus `catch_unwind` karena dapat panic pada
//! PDF dengan referensi objek rusak. Fallback `lopdf 0.42` (MIT, versi yang
//! sudah ditarik `pdf-extract`) menangani kasus panic/error.

use std::path::Path;

fn lopdf_extract(bytes: &[u8]) -> Result<String, String> {
    let doc = lopdf::Document::load_mem(bytes).map_err(|err| format!("lopdf load: {err}"))?;
    let pages = doc.get_pages();
    let mut nums: Vec<u32> = pages.keys().copied().collect();
    nums.sort_unstable();
    doc.extract_text(&nums)
        .map_err(|err| format!("lopdf extract: {err}"))
}

pub fn extract_pdf_text(path: &Path) -> Result<String, String> {
    let bytes = std::fs::read(path).map_err(|err| err.to_string())?;
    let primary = std::panic::catch_unwind(std::panic::AssertUnwindSafe(|| {
        pdf_extract::extract_text_from_mem(&bytes)
    }));
    match primary {
        Ok(Ok(text)) => Ok(text),
        Ok(Err(err)) => lopdf_extract(&bytes).map_err(|e| format!("pdf-extract: {err}; {e}")),
        Err(_) => lopdf_extract(&bytes).map_err(|e| format!("pdf-extract panicked; {e}")),
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn lopdf_fallback_handles_malformed_reference_pdf() {
        let path =
            crate::paths::repo_root().join("storage/documents/pedoman_analisis_evaluasi.pdf");
        if !path.is_file() {
            return; // fixture lokal (gitignored) tidak tersedia di runner bersih
        }
        let text = extract_pdf_text(&path).expect("ekstraksi harus berhasil");
        assert!(
            text.chars().count() > 10_000,
            "chars={}",
            text.chars().count()
        );
    }
}
