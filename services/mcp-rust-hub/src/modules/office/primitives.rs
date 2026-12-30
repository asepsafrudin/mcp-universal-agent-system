//! Primitif Office murni Rust (`zip` + `roxmltree`, `lopdf`/`pdf-extract`,
//! `soffice`, `gs`, dan `display_interactive_form`) untuk modul `office`.

use std::fs;
use std::io::{Cursor, Read};
use std::path::Path;

use roxmltree::Document;
use serde_json::{Map, Value, json};
use zip::ZipArchive;

use crate::modules::core::exec::{DEFAULT_MAX_OUTPUT_BYTES, run_exec_guarded};
use crate::modules::core::pathguard::{AccessMode, resolve_safe_path, scrub_sensitive_data};
use crate::modules::core::shell_tools::find_in_path;
use crate::modules::document::pdftext::extract_pdf_text;
use crate::modules::office::path_scope;
use crate::outcome::ToolOutcome;

fn check_path_ext(
    raw: &str,
    mode: AccessMode,
    exts: &[&str],
) -> Result<std::path::PathBuf, ToolOutcome> {
    let trimmed = raw.trim();
    if trimmed.is_empty() {
        return Err(ToolOutcome::failure(
            "Parameter file_path wajib diisi.",
            "invalid_argument",
        ));
    }
    let resolved = resolve_safe_path(trimmed, mode).map_err(|code| {
        ToolOutcome::failure(
            format!("Jalur berkas ditolak oleh path_guard ({code}): {trimmed}"),
            "unsafe_path",
        )
    })?;
    path_scope::check_scope(&resolved).map_err(|code| {
        ToolOutcome::failure(
            format!("Jalur berkas ditolak oleh path_scope ({code}): {trimmed}"),
            code,
        )
    })?;
    if !exts.is_empty() {
        let ext = resolved
            .extension()
            .and_then(|s| s.to_str())
            .map(|s| format!(".{}", s.to_ascii_lowercase()))
            .unwrap_or_default();
        if !exts.contains(&ext.as_str()) {
            return Err(ToolOutcome::failure(
                format!("Ekstensi berkas tidak didukung (harus {exts:?}): {trimmed}"),
                "invalid_extension",
            ));
        }
    }
    Ok(resolved)
}

fn read_zip_text(archive: &mut ZipArchive<Cursor<&[u8]>>, name: &str) -> Option<String> {
    let mut f = archive.by_name(name).ok()?;
    let mut buf = String::new();
    f.read_to_string(&mut buf).ok()?;
    Some(buf)
}

// --- 1. read_docx -----------------------------------------------------------

pub fn read_docx(args: &Value) -> ToolOutcome {
    let raw = args.get("file_path").and_then(Value::as_str).unwrap_or("");
    let path = match check_path_ext(raw, AccessMode::Read, &[".docx"]) {
        Ok(p) => p,
        Err(e) => return e,
    };
    if !path.is_file() {
        return ToolOutcome::failure(format!("Berkas tidak ditemukan: {raw}"), "not_found");
    }
    let bytes = match fs::read(&path) {
        Ok(b) => b,
        Err(e) => return ToolOutcome::failure(scrub_sensitive_data(&e.to_string()), "read_error"),
    };
    let mut archive = match ZipArchive::new(Cursor::new(bytes.as_slice())) {
        Ok(a) => a,
        Err(e) => {
            return ToolOutcome::failure(format!("DOCX tidak valid: {e}"), "invalid_document");
        }
    };
    let Some(doc_xml) = read_zip_text(&mut archive, "word/document.xml") else {
        return ToolOutcome::failure("word/document.xml tidak ditemukan", "invalid_document");
    };
    let Ok(doc) = Document::parse(&doc_xml) else {
        return ToolOutcome::failure("XML DOCX rusak", "invalid_document");
    };

    let mut paragraphs = Vec::new();
    let mut tables = Vec::new();

    if let Some(body) = doc
        .descendants()
        .find(|n| n.is_element() && n.tag_name().name() == "body")
    {
        for child in body.children().filter(|n| n.is_element()) {
            match child.tag_name().name() {
                "p" => {
                    let mut txt = String::new();
                    for d in child.descendants().filter(|n| n.is_element()) {
                        match d.tag_name().name() {
                            "t" => {
                                if let Some(t) = d.text() {
                                    txt.push_str(t);
                                }
                            }
                            "tab" => txt.push('\t'),
                            "br" => txt.push('\n'),
                            _ => {}
                        }
                    }
                    if !txt.trim().is_empty() {
                        paragraphs.push(txt);
                    }
                }
                "tbl" => {
                    let mut rows = Vec::new();
                    for tr in child
                        .children()
                        .filter(|n| n.is_element() && n.tag_name().name() == "tr")
                    {
                        let mut row = Vec::new();
                        for tc in tr
                            .children()
                            .filter(|n| n.is_element() && n.tag_name().name() == "tc")
                        {
                            let mut cell_parts = Vec::new();
                            for p in tc
                                .children()
                                .filter(|n| n.is_element() && n.tag_name().name() == "p")
                            {
                                let mut pt = String::new();
                                for d in p.descendants().filter(|n| n.is_element()) {
                                    if d.tag_name().name() == "t"
                                        && let Some(t) = d.text()
                                    {
                                        pt.push_str(t);
                                    }
                                }
                                cell_parts.push(pt);
                            }
                            row.push(cell_parts.join("\n"));
                        }
                        rows.push(row);
                    }
                    tables.push(rows);
                }
                _ => {}
            }
        }
    }

    ToolOutcome::success(json!({
        "file_path": path.to_string_lossy(),
        "paragraphs": paragraphs,
        "tables": tables,
        "paragraph_count": paragraphs.len(),
        "table_count": tables.len(),
    }))
}

// --- 2. read_xlsx -----------------------------------------------------------

fn col_letters_to_idx(cell_ref: &str) -> Option<usize> {
    let letters: String = cell_ref
        .chars()
        .take_while(|c| c.is_ascii_alphabetic())
        .collect();
    if letters.is_empty() {
        return None;
    }
    let mut idx = 0usize;
    for ch in letters.chars() {
        let v = (ch.to_ascii_uppercase() as usize).saturating_sub('A' as usize) + 1;
        idx = idx * 26 + v;
    }
    Some(idx.saturating_sub(1))
}

pub fn read_xlsx(args: &Value) -> ToolOutcome {
    let raw = args.get("file_path").and_then(Value::as_str).unwrap_or("");
    let path = match check_path_ext(raw, AccessMode::Read, &[".xlsx", ".xlsm"]) {
        Ok(p) => p,
        Err(e) => return e,
    };
    if !path.is_file() {
        return ToolOutcome::failure(format!("Berkas tidak ditemukan: {raw}"), "not_found");
    }
    let bytes = match fs::read(&path) {
        Ok(b) => b,
        Err(e) => return ToolOutcome::failure(scrub_sensitive_data(&e.to_string()), "read_error"),
    };
    let mut archive = match ZipArchive::new(Cursor::new(bytes.as_slice())) {
        Ok(a) => a,
        Err(e) => {
            return ToolOutcome::failure(format!("XLSX tidak valid: {e}"), "invalid_document");
        }
    };

    // Shared strings
    let mut shared_strings = Vec::new();
    if let Some(ss_xml) = read_zip_text(&mut archive, "xl/sharedStrings.xml")
        && let Ok(doc) = Document::parse(&ss_xml)
    {
        for si in doc
            .descendants()
            .filter(|n| n.is_element() && n.tag_name().name() == "si")
        {
            let mut s = String::new();
            for t in si
                .descendants()
                .filter(|n| n.is_element() && n.tag_name().name() == "t")
            {
                if let Some(txt) = t.text() {
                    s.push_str(txt);
                }
            }
            shared_strings.push(s);
        }
    }

    // Sheet names from workbook.xml
    let mut sheet_names = Vec::new();
    if let Some(wb_xml) = read_zip_text(&mut archive, "xl/workbook.xml")
        && let Ok(doc) = Document::parse(&wb_xml)
    {
        for sh in doc
            .descendants()
            .filter(|n| n.is_element() && n.tag_name().name() == "sheet")
        {
            if let Some(name) = sh.attribute("name") {
                sheet_names.push(name.to_string());
            }
        }
    }

    let req_sheet = args.get("sheet_name").and_then(Value::as_str);
    let max_rows = args
        .get("max_rows")
        .and_then(Value::as_i64)
        .unwrap_or(500)
        .clamp(1, 5000) as usize;

    let mut sheets_out = Map::new();
    for idx in 0..sheet_names.len().max(1) {
        let sheet_name = sheet_names
            .get(idx)
            .cloned()
            .unwrap_or_else(|| format!("Sheet{}", idx + 1));
        if let Some(target) = req_sheet
            && target != sheet_name
        {
            continue;
        }
        let xml_path = format!("xl/worksheets/sheet{}.xml", idx + 1);
        let Some(ws_xml) = read_zip_text(&mut archive, &xml_path) else {
            continue;
        };
        let Ok(doc) = Document::parse(&ws_xml) else {
            continue;
        };
        let mut rows_out = Vec::new();
        for row_node in doc
            .descendants()
            .filter(|n| n.is_element() && n.tag_name().name() == "row")
        {
            if rows_out.len() >= max_rows {
                break;
            }
            let mut row_vals: Vec<Value> = Vec::new();
            for c in row_node
                .children()
                .filter(|n| n.is_element() && n.tag_name().name() == "c")
            {
                let col_idx = c
                    .attribute("r")
                    .and_then(col_letters_to_idx)
                    .unwrap_or(row_vals.len());
                while row_vals.len() <= col_idx {
                    row_vals.push(Value::Null);
                }
                let cell_type = c.attribute("t").unwrap_or("");
                let raw_val = c
                    .children()
                    .find(|n| n.is_element() && n.tag_name().name() == "v")
                    .and_then(|v| v.text())
                    .unwrap_or("");
                let val = if cell_type == "s" {
                    raw_val
                        .parse::<usize>()
                        .ok()
                        .and_then(|i| shared_strings.get(i))
                        .map(|s| Value::String(s.clone()))
                        .unwrap_or(Value::Null)
                } else if cell_type == "inlineStr" {
                    let t = c
                        .descendants()
                        .find(|n| n.is_element() && n.tag_name().name() == "t")
                        .and_then(|n| n.text())
                        .unwrap_or("");
                    Value::String(t.to_string())
                } else if raw_val.is_empty() {
                    Value::Null
                } else if let Ok(i) = raw_val.parse::<i64>() {
                    json!(i)
                } else if let Ok(f) = raw_val.parse::<f64>() {
                    json!(f)
                } else {
                    Value::String(raw_val.to_string())
                };
                row_vals[col_idx] = val;
            }
            rows_out.push(Value::Array(row_vals));
        }
        sheets_out.insert(sheet_name, Value::Array(rows_out));
    }

    ToolOutcome::success(json!({
        "file_path": path.to_string_lossy(),
        "sheet_names": sheet_names,
        "sheets": Value::Object(sheets_out),
    }))
}

// --- 3. extract_text_pdf ----------------------------------------------------

pub fn extract_text_pdf(args: &Value) -> ToolOutcome {
    let raw = args.get("file_path").and_then(Value::as_str).unwrap_or("");
    let path = match check_path_ext(raw, AccessMode::Read, &[".pdf"]) {
        Ok(p) => p,
        Err(e) => return e,
    };
    if !path.is_file() {
        return ToolOutcome::failure(format!("Berkas tidak ditemukan: {raw}"), "not_found");
    }
    match extract_pdf_text(&path) {
        Ok(text) => ToolOutcome::success(json!({
            "file_path": path.to_string_lossy(),
            "text": text,
            "char_count": text.chars().count(),
        })),
        Err(e) => ToolOutcome::failure(scrub_sensitive_data(&e), "pdf_extract_error"),
    }
}

// --- 4. pdf_geometry --------------------------------------------------------

pub fn pdf_geometry(args: &Value) -> ToolOutcome {
    let raw = args.get("file_path").and_then(Value::as_str).unwrap_or("");
    let path = match check_path_ext(raw, AccessMode::Read, &[".pdf"]) {
        Ok(p) => p,
        Err(e) => return e,
    };
    if !path.is_file() {
        return ToolOutcome::failure(format!("Berkas tidak ditemukan: {raw}"), "not_found");
    }
    let doc = match lopdf::Document::load(&path) {
        Ok(d) => d,
        Err(e) => return ToolOutcome::failure(format!("PDF tidak valid: {e}"), "invalid_document"),
    };
    let pages = doc.get_pages();
    let page_count = pages.len();
    let mut page_dims = Vec::new();
    for (num, page_id) in pages.iter().take(20) {
        let mut w = 595.0_f64;
        let mut h = 842.0_f64;
        if let Ok(dict) = doc.get_dictionary(*page_id)
            && let Ok(mb) = dict.get(b"MediaBox").and_then(|o| o.as_array())
            && mb.len() == 4
        {
            let obj_f64 = |o: &lopdf::Object, def: f64| -> f64 {
                o.as_float()
                    .map(f64::from)
                    .or_else(|_| o.as_i64().map(|v| v as f64))
                    .unwrap_or(def)
            };
            let x0 = obj_f64(&mb[0], 0.0);
            let y0 = obj_f64(&mb[1], 0.0);
            let x1 = obj_f64(&mb[2], 595.0);
            let y1 = obj_f64(&mb[3], 842.0);
            w = (x1 - x0).abs();
            h = (y1 - y0).abs();
        }
        page_dims.push(json!({
            "page": num,
            "width_pt": w,
            "height_pt": h,
            "orientation": if w > h { "landscape" } else { "portrait" },
        }));
    }
    ToolOutcome::success(json!({
        "file_path": path.to_string_lossy(),
        "page_count": page_count,
        "pages": page_dims,
    }))
}

// --- 5. convert_to_pdf ------------------------------------------------------

pub fn convert_to_pdf(args: &Value) -> ToolOutcome {
    let raw = args.get("file_path").and_then(Value::as_str).unwrap_or("");
    let path = match check_path_ext(
        raw,
        AccessMode::Read,
        &[".docx", ".doc", ".odt", ".xlsx", ".pptx", ".md", ".txt"],
    ) {
        Ok(p) => p,
        Err(e) => return e,
    };
    if !path.is_file() {
        return ToolOutcome::failure(format!("Berkas tidak ditemukan: {raw}"), "not_found");
    }
    let out_dir = if let Some(od) = args.get("output_dir").and_then(Value::as_str)
        && !od.trim().is_empty()
    {
        match resolve_safe_path(od.trim(), AccessMode::Write) {
            Ok(p) => p,
            Err(c) => {
                return ToolOutcome::failure(format!("output_dir ditolak ({c})"), "unsafe_path");
            }
        }
    } else {
        path.parent()
            .unwrap_or_else(|| Path::new("/tmp"))
            .to_path_buf()
    };
    let _ = fs::create_dir_all(&out_dir);
    let Some(soffice) = find_in_path("soffice").or_else(|| find_in_path("libreoffice")) else {
        return ToolOutcome::failure(
            "LibreOffice (soffice) tidak ditemukan",
            "SOFFICE_UNAVAILABLE",
        );
    };
    let argv = vec![
        soffice,
        "--headless".to_string(),
        "--convert-to".to_string(),
        "pdf".to_string(),
        "--outdir".to_string(),
        out_dir.to_string_lossy().into_owned(),
        path.to_string_lossy().into_owned(),
    ];
    let res = match run_exec_guarded(&argv, Some(&out_dir), 120.0, DEFAULT_MAX_OUTPUT_BYTES) {
        Ok(r) => r,
        Err(e) => return ToolOutcome::failure(e, "CONVERT_ERROR"),
    };
    if res.returncode != 0 {
        return ToolOutcome::failure(
            scrub_sensitive_data(&format!("{} {}", res.stderr, res.stdout)),
            "CONVERT_ERROR",
        );
    }
    let stem = path.file_stem().and_then(|s| s.to_str()).unwrap_or("out");
    let pdf_out = out_dir.join(format!("{stem}.pdf"));
    ToolOutcome::success(json!({
        "success": true,
        "input_path": path.to_string_lossy(),
        "output_path": pdf_out.to_string_lossy(),
        "exists": pdf_out.is_file(),
    }))
}

// --- 6. compress_pdf --------------------------------------------------------

pub fn compress_pdf(args: &Value) -> ToolOutcome {
    let raw_in = args.get("file_path").and_then(Value::as_str).unwrap_or("");
    let in_path = match check_path_ext(raw_in, AccessMode::Read, &[".pdf"]) {
        Ok(p) => p,
        Err(e) => return e,
    };
    if !in_path.is_file() {
        return ToolOutcome::failure(format!("Berkas tidak ditemukan: {raw_in}"), "not_found");
    }
    let raw_out = args
        .get("output_path")
        .and_then(Value::as_str)
        .unwrap_or("");
    let out_path = if raw_out.trim().is_empty() {
        let stem = in_path
            .file_stem()
            .and_then(|s| s.to_str())
            .unwrap_or("out");
        in_path
            .parent()
            .unwrap_or_else(|| Path::new("/tmp"))
            .join(format!("{stem}_compressed.pdf"))
    } else {
        match check_path_ext(raw_out, AccessMode::Write, &[".pdf"]) {
            Ok(p) => p,
            Err(e) => return e,
        }
    };
    let Some(gs) = find_in_path("gs") else {
        return ToolOutcome::failure("Ghostscript (gs) tidak ditemukan", "GS_UNAVAILABLE");
    };
    let preset = args
        .get("quality")
        .and_then(Value::as_str)
        .unwrap_or("ebook");
    let pdf_setting = match preset {
        "screen" => "/screen",
        "printer" => "/printer",
        "prepress" => "/prepress",
        _ => "/ebook",
    };
    let argv = vec![
        gs,
        "-sDEVICE=pdfwrite".to_string(),
        "-dCompatibilityLevel=1.4".to_string(),
        format!("-dPDFSETTINGS={pdf_setting}"),
        "-dNOPAUSE".to_string(),
        "-dQUIET".to_string(),
        "-dBATCH".to_string(),
        format!("-sOutputFile={}", out_path.display()),
        in_path.to_string_lossy().into_owned(),
    ];
    let res = match run_exec_guarded(&argv, None, 120.0, DEFAULT_MAX_OUTPUT_BYTES) {
        Ok(r) => r,
        Err(e) => return ToolOutcome::failure(e, "COMPRESS_ERROR"),
    };
    if res.returncode != 0 {
        return ToolOutcome::failure(scrub_sensitive_data(&res.stderr), "COMPRESS_ERROR");
    }
    let orig_size = fs::metadata(&in_path).map(|m| m.len()).unwrap_or(0);
    let comp_size = fs::metadata(&out_path).map(|m| m.len()).unwrap_or(0);
    ToolOutcome::success(json!({
        "success": true,
        "input_path": in_path.to_string_lossy(),
        "output_path": out_path.to_string_lossy(),
        "original_bytes": orig_size,
        "compressed_bytes": comp_size,
    }))
}

// --- 7. display_interactive_form --------------------------------------------

pub fn display_interactive_form(args: &Value) -> ToolOutcome {
    let preset = args
        .get("preset")
        .and_then(Value::as_str)
        .unwrap_or("")
        .trim();
    let raw_contract = args.get("contract").filter(|v| !v.is_null());
    if preset == "nota_dinas" && raw_contract.is_none() {
        return ToolOutcome::success(json!({
            "contract_version": "1.0",
            "preset": "nota_dinas",
            "title": "Formulir Parameter Nota Dinas",
            "fields": [
                {"name": "kepada", "label": "Kepada", "type": "text", "required": true},
                {"name": "dari", "label": "Dari", "type": "text", "required": true},
                {"name": "hal", "label": "Hal", "type": "text", "required": true},
                {"name": "sifat", "label": "Sifat", "type": "select", "options": ["Biasa", "Penting", "Segera", "Rahasia"], "default": "Biasa"},
                {"name": "isi", "label": "Isi Nota Dinas", "type": "textarea", "required": true},
            ],
        }));
    }
    let Some(contract_val) = raw_contract else {
        return ToolOutcome::failure(
            "Harus menyertakan 'preset' yang dikenal atau 'contract' JSON.",
            "MISSING_PARAMETER",
        );
    };
    let parsed: Value = match contract_val {
        Value::String(s) => match serde_json::from_str(s) {
            Ok(v) => v,
            Err(e) => {
                return ToolOutcome::failure(
                    format!("Kontrak form tidak valid: {e}"),
                    "INVALID_CONTRACT",
                );
            }
        },
        v if v.is_object() => v.clone(),
        _ => return ToolOutcome::failure("Kontrak form tidak valid.", "INVALID_CONTRACT"),
    };
    if !parsed.is_object() || parsed.get("fields").and_then(Value::as_array).is_none() {
        return ToolOutcome::failure(
            "Kontrak form tidak valid: field 'fields' wajib array.",
            "INVALID_CONTRACT",
        );
    }
    ToolOutcome::success(parsed)
}
