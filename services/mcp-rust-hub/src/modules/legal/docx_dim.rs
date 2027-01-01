//! Parser DOCX murni Rust (`zip` + `roxmltree` + `sha2`) untuk:
//! - `legal_audit_dim_docx`
//! - `legal_compare_dim_versions`
//! - `extract_docx_text` (dipakai `legal_evaluate_bphn_6d`)

use std::collections::{BTreeMap, BTreeSet, HashMap};
use std::fs;
use std::io::{Cursor, Read};
use std::path::Path;
use std::sync::OnceLock;

use regex::Regex;
use roxmltree::{Document, Node};
use serde_json::{Map, Value, json};
use sha2::{Digest, Sha256};
use zip::ZipArchive;

use crate::modules::core::pathguard::tag_untrusted;
use crate::modules::legal::pathguard::{resolve_legal_read_path, scrub};
use crate::outcome::ToolOutcome;

fn subdit_re() -> &'static Regex {
    static RE: OnceLock<Regex> = OnceLock::new();
    RE.get_or_init(|| {
        Regex::new(r"(?m)(?:^|\n)\s*(KP|KKP|PERKIM|Perkim|PERHUBUNGAN|Perhubungan|Perhubugan|PUU|Puu|PU)\s*:\s*")
            .expect("subdit regex")
    })
}

fn bab_re() -> &'static Regex {
    static RE: OnceLock<Regex> = OnceLock::new();
    RE.get_or_init(|| Regex::new(r"(?i)^BAB\s+[IVXLCDM]+").expect("bab regex"))
}

fn pasal_re() -> &'static Regex {
    static RE: OnceLock<Regex> = OnceLock::new();
    RE.get_or_init(|| Regex::new(r"(Pasal\s+\d+[A-Z]?)").expect("pasal regex"))
}

fn ws_re() -> &'static Regex {
    static RE: OnceLock<Regex> = OnceLock::new();
    RE.get_or_init(|| Regex::new(r"[ \t]+").expect("ws regex"))
}

fn clean_text(text: &str) -> String {
    if text.is_empty() {
        return String::new();
    }
    let norm = text.replace("\r\n", "\n").replace('\r', "\n");
    ws_re().replace_all(&norm, " ").trim().to_string()
}

fn read_zip_entry(archive: &mut ZipArchive<Cursor<&[u8]>>, name: &str) -> Option<String> {
    let mut file = archive.by_name(name).ok()?;
    let mut buf = String::new();
    file.read_to_string(&mut buf).ok()?;
    Some(buf)
}

fn collect_paragraph_text(p: Node<'_, '_>) -> String {
    let mut out = String::new();
    for desc in p.descendants() {
        if desc.is_element() {
            match desc.tag_name().name() {
                "t" => {
                    if let Some(t) = desc.text() {
                        out.push_str(t);
                    }
                }
                "tab" => out.push('\t'),
                "br" => out.push('\n'),
                _ => {}
            }
        }
    }
    out
}

fn collect_cell_text(tc: Node<'_, '_>) -> String {
    let mut parts = Vec::new();
    for child in tc.children() {
        if child.is_element() && child.tag_name().name() == "p" {
            parts.push(collect_paragraph_text(child));
        }
    }
    parts.join("\n")
}

#[derive(Default, Clone)]
struct DocxProperties {
    author: String,
    last_modified_by: String,
    created: Option<String>,
    modified: Option<String>,
    revision: Option<i64>,
}

struct ParsedDocx {
    props: DocxProperties,
    paragraphs: Vec<String>,
    first_table_rows: Vec<Vec<String>>,
}

fn parse_core_properties(xml: &str) -> DocxProperties {
    let mut props = DocxProperties::default();
    let Ok(doc) = Document::parse(xml) else {
        return props;
    };
    for node in doc.descendants().filter(|n| n.is_element()) {
        let text = node.text().unwrap_or("").trim().to_string();
        match node.tag_name().name() {
            "creator" => props.author = text,
            "lastModifiedBy" => props.last_modified_by = text,
            "created" if !text.is_empty() => props.created = Some(text),
            "modified" if !text.is_empty() => props.modified = Some(text),
            "revision" => props.revision = text.parse::<i64>().ok(),
            _ => {}
        }
    }
    props
}

fn parse_docx_bytes(bytes: &[u8]) -> Result<ParsedDocx, String> {
    let cursor = Cursor::new(bytes);
    let mut archive =
        ZipArchive::new(cursor).map_err(|e| format!("Bukan arsip DOCX valid: {e}"))?;
    let props = read_zip_entry(&mut archive, "docProps/core.xml")
        .map(|x| parse_core_properties(&x))
        .unwrap_or_default();

    let doc_xml = read_zip_entry(&mut archive, "word/document.xml")
        .ok_or_else(|| "word/document.xml tidak ditemukan".to_string())?;
    let doc = Document::parse(&doc_xml).map_err(|e| format!("XML DOCX rusak: {e}"))?;

    let mut paragraphs = Vec::new();
    let mut first_table_rows = Vec::new();

    if let Some(body) = doc
        .descendants()
        .find(|n| n.is_element() && n.tag_name().name() == "body")
    {
        for child in body.children().filter(|n| n.is_element()) {
            match child.tag_name().name() {
                "p" => {
                    let txt = collect_paragraph_text(child);
                    if !txt.trim().is_empty() {
                        paragraphs.push(txt);
                    }
                }
                "tbl" if first_table_rows.is_empty() => {
                    for tr in child
                        .children()
                        .filter(|n| n.is_element() && n.tag_name().name() == "tr")
                    {
                        let mut row = Vec::new();
                        for tc in tr
                            .children()
                            .filter(|n| n.is_element() && n.tag_name().name() == "tc")
                        {
                            row.push(clean_text(&collect_cell_text(tc)));
                        }
                        if !row.is_empty() {
                            first_table_rows.push(row);
                        }
                    }
                }
                _ => {}
            }
        }
    }

    Ok(ParsedDocx {
        props,
        paragraphs,
        first_table_rows,
    })
}

pub fn extract_docx_text(path: &Path) -> Result<String, String> {
    let bytes = fs::read(path).map_err(|e| e.to_string())?;
    let parsed = parse_docx_bytes(&bytes)?;
    Ok(parsed.paragraphs.join("\n"))
}

fn split_by_subdit(text: &str) -> BTreeMap<String, String> {
    let mut res = BTreeMap::new();
    if text.trim().is_empty() {
        return res;
    }
    let matches: Vec<_> = subdit_re().find_iter(text).collect();
    if matches.is_empty() {
        res.insert("UNLABELED".to_string(), text.trim().to_string());
        return res;
    }
    if matches[0].start() > 0 {
        let pre = text[..matches[0].start()].trim();
        if !pre.is_empty() {
            res.insert("PRE_UNLABELED".to_string(), pre.to_string());
        }
    }
    for (i, m) in matches.iter().enumerate() {
        let Some(caps) = subdit_re().captures(&text[m.start()..m.end()]) else {
            continue;
        };
        let mut tag = caps[1].to_ascii_uppercase();
        if tag == "PERHUBUGAN" {
            tag = "PERHUBUNGAN".to_string();
        } else if tag == "KKP" {
            tag = "KP".to_string();
        }
        let start = m.end();
        let end = if i + 1 < matches.len() {
            matches[i + 1].start()
        } else {
            text.len()
        };
        let val = text[start..end].trim();
        res.entry(tag)
            .and_modify(|existing: &mut String| {
                if !existing.is_empty() && !val.is_empty() {
                    existing.push('\n');
                }
                existing.push_str(val);
            })
            .or_insert_with(|| val.to_string());
    }
    res
}

fn normalize_disposisi(raw: &str) -> (String, Vec<Value>) {
    let mut anomalies = Vec::new();
    let t_strip = raw.trim();
    let t_upper = t_strip.to_ascii_uppercase();
    if t_strip.is_empty() {
        return ("BELUM_DIISI".to_string(), anomalies);
    }
    let mut unique_lines = Vec::new();
    for ln in t_strip.lines() {
        let u = ln.trim().to_ascii_uppercase();
        if !u.is_empty() && !unique_lines.contains(&u) {
            unique_lines.push(u);
        }
    }
    if unique_lines.len() > 1 {
        anomalies.push(json!({
            "kode": "MULTI_STATUS_BENTURAN",
            "deskripsi": format!("Kolom 3 memuat lebih dari satu status sikap: {}", unique_lines.join(" / ")),
        }));
        return ("MULTI_STATUS".to_string(), anomalies);
    }
    if t_strip == "baru" {
        anomalies.push(json!({
            "kode": "VARIASI_TYPO_TANGGAPAN",
            "deskripsi": "Penulisan status huruf kecil 'baru' (seharusnya 'BARU')",
        }));
        return ("BARU".to_string(), anomalies);
    }
    if t_upper == "USULAN BARU" {
        anomalies.push(json!({
            "kode": "VARIASI_TYPO_TANGGAPAN",
            "deskripsi": "Penulisan status 'USULAN BARU' (standar baris lain: 'BARU')",
        }));
        return ("BARU".to_string(), anomalies);
    }
    if t_upper == "PERUBAHAN REDAKSIONA" {
        anomalies.push(json!({
            "kode": "VARIASI_TYPO_TANGGAPAN",
            "deskripsi": "Typo status 'PERUBAHAN REDAKSIONA' (kurang huruf L)",
        }));
        return ("PERUBAHAN_REDAKSIONAL".to_string(), anomalies);
    }
    let canon = match t_upper.as_str() {
        "TETAP" => "TETAP",
        "PERUBAHAN REDAKSIONAL" => "PERUBAHAN_REDAKSIONAL",
        "PERUBAHAN SUBSTANSI" => "PERUBAHAN_SUBSTANSI",
        "BARU" => "BARU",
        _ if t_upper.contains("DIUBAH") => "DIUBAH",
        _ if t_upper.contains("DIHAPUS") => "DIHAPUS",
        _ if t_upper.contains("TAMBAH") || t_upper.contains("PENAMBAHAN") => "PENAMBAHAN",
        _ => t_upper.as_str(),
    };
    (canon.to_string(), anomalies)
}

fn detect_row_anomalies(
    naskah_ruu: &str,
    disposisi_clean: &str,
    usul_perubahan: &str,
    keterangan: &str,
    s4: &BTreeMap<String, String>,
    s5: &BTreeMap<String, String>,
    mut anomalies: Vec<Value>,
) -> Vec<Value> {
    let mut named = BTreeSet::new();
    for k in s4.keys().chain(s5.keys()) {
        if k != "UNLABELED" && k != "PRE_UNLABELED" {
            named.insert(k.clone());
        }
    }
    if disposisi_clean == "BELUM_DIISI" && (!usul_perubahan.is_empty() || !keterangan.is_empty()) {
        anomalies.push(json!({
            "kode": "TANGGAPAN_KOSONG_BERISI_CATATAN",
            "deskripsi": "Kolom 3 (Tanggapan) kosong, tetapi Kolom 4/5 berisi usulan atau catatan analisis.",
        }));
    }
    if disposisi_clean == "TETAP" && !usul_perubahan.is_empty() {
        let usul_stripped = subdit_re()
            .replace_all(usul_perubahan, "")
            .trim()
            .to_string();
        if !usul_stripped.is_empty() && usul_stripped != naskah_ruu.trim() {
            anomalies.push(json!({
                "kode": "TETAP_TAPI_ADA_USUL_BEDA",
                "deskripsi": "Kolom 3 tertulis 'TETAP', tetapi Kolom 4 memuat usulan perubahan rumusan atau catatan penghapusan.",
            }));
        }
    }
    if named.is_empty()
        && (!usul_perubahan.is_empty() || !keterangan.is_empty())
        && usul_perubahan.trim() != naskah_ruu.trim()
    {
        anomalies.push(json!({
            "kode": "USUL_TANPA_TAG_SUBDIT",
            "deskripsi": "Usulan perubahan atau keterangan tidak memiliki label prefix Subdit (KP:/Perkim:/Perhubungan:/PU:/PUU:).",
        }));
    }
    if named.len() > 1 {
        let mut has_berciri = Vec::new();
        let mut has_non = Vec::new();
        for (sub, txt) in s4 {
            if sub == "UNLABELED" || sub == "PRE_UNLABELED" {
                continue;
            }
            let low = txt.to_ascii_lowercase();
            if low.contains("berciri kepulauan") {
                has_berciri.push(sub.clone());
            } else if low.contains("daerah kepulauan")
                || low.contains("provinsi kepulauan")
                || low.contains("kabupaten/kota kepulauan")
            {
                has_non.push(sub.clone());
            }
        }
        if !has_berciri.is_empty() && !has_non.is_empty() {
            anomalies.push(json!({
                "kode": "INKONSISTENSI_DIKSI_BERCIRI",
                "deskripsi": format!(
                    "Perbedaan nomenklatur antar-subdit: {:?} memakai 'Daerah Berciri Kepulauan', sedangkan {:?} memakai 'Daerah Kepulauan'.",
                    has_berciri, has_non
                ),
            }));
        }
    }
    anomalies
}

fn sha256_hex(bytes: &[u8]) -> String {
    let mut hasher = Sha256::new();
    hasher.update(bytes);
    let digest = hasher.finalize();
    digest.iter().map(|b| format!("{b:02x}")).collect()
}

pub fn legal_audit_dim_docx(args: &Value) -> ToolOutcome {
    let raw_path = args
        .get("file_path")
        .and_then(Value::as_str)
        .unwrap_or("")
        .trim();
    if raw_path.is_empty() {
        return ToolOutcome::failure("Parameter 'file_path' wajib diisi.", "invalid_params");
    }
    let resolved = match resolve_legal_read_path(raw_path) {
        Ok(p) => p,
        Err(e) => {
            return ToolOutcome::failure(
                format!("Jalur berkas ditolak oleh kebijakan keamanan: {e}"),
                e,
            );
        }
    };
    if !resolved.is_file() {
        return ToolOutcome::failure(
            format!("Berkas tidak ditemukan: {raw_path}"),
            "file_not_found",
        );
    }
    let include_rows = args
        .get("include_rows")
        .and_then(Value::as_bool)
        .unwrap_or(false);

    let bytes = match fs::read(&resolved) {
        Ok(b) => b,
        Err(e) => return ToolOutcome::failure(scrub(&e.to_string()), "dim_audit_error"),
    };
    let parsed = match parse_docx_bytes(&bytes) {
        Ok(p) => p,
        Err(e) => return ToolOutcome::failure(scrub(&e), "dim_audit_error"),
    };
    if parsed.first_table_rows.is_empty() {
        return ToolOutcome::failure("Berkas DOCX tidak memiliki tabel DIM.", "dim_audit_error");
    }

    let headers = parsed.first_table_rows[0].clone();
    let mut current_bab = "PEMBUKAAN".to_string();
    let mut current_pasal = "Pembukaan".to_string();

    let mut disposisi_counter: HashMap<String, usize> = HashMap::new();
    let mut subdit_usel_counter: HashMap<String, usize> = HashMap::new();
    let mut subdit_ket_counter: HashMap<String, usize> = HashMap::new();
    let mut konfirmasi_counter: HashMap<String, usize> = HashMap::new();
    let mut anomaly_counter: HashMap<String, usize> = HashMap::new();

    #[derive(Default)]
    struct BabStat {
        active_rows: usize,
        disposisi: HashMap<String, usize>,
        subdits: HashMap<String, usize>,
        konfirmasi: HashMap<String, usize>,
    }
    let mut bab_stats: BTreeMap<String, BabStat> = BTreeMap::new();

    let mut active_rows_count = 0usize;
    let mut multi_subdit_rows = Vec::new();
    let mut anomaly_rows = Vec::new();
    let mut parsed_rows = Vec::new();

    for (r_idx, cells) in parsed.first_table_rows.iter().enumerate().skip(1) {
        if cells.len() < 5 {
            continue;
        }
        let (c1, c2, c3, c4, c5) = (&cells[0], &cells[1], &cells[2], &cells[3], &cells[4]);
        let c6 = cells.get(5).map(String::as_str).unwrap_or("");
        if c1 == "(1)" || c2 == "(2)" {
            continue;
        }
        if c1.is_empty()
            && c2.is_empty()
            && c3.is_empty()
            && c4.is_empty()
            && c5.is_empty()
            && c6.is_empty()
        {
            continue;
        }
        active_rows_count += 1;

        if bab_re().is_match(c2) {
            current_bab = c2.replace('\n', " ").trim().to_string();
        }
        if let Some(caps) = pasal_re().captures(c2) {
            current_pasal = caps[1].to_string();
        }

        let (disp_clean, base_anom) = normalize_disposisi(c3);
        *disposisi_counter.entry(disp_clean.clone()).or_default() += 1;

        let s4 = split_by_subdit(c4);
        let s5 = split_by_subdit(c5);
        let mut named_all = BTreeSet::new();
        for k in s4
            .keys()
            .filter(|k| *k != "UNLABELED" && *k != "PRE_UNLABELED")
        {
            *subdit_usel_counter.entry(k.clone()).or_default() += 1;
            named_all.insert(k.clone());
        }
        for k in s5
            .keys()
            .filter(|k| *k != "UNLABELED" && *k != "PRE_UNLABELED")
        {
            *subdit_ket_counter.entry(k.clone()).or_default() += 1;
            named_all.insert(k.clone());
        }
        let named_vec: Vec<String> = named_all.into_iter().collect();

        let konf_norm = c6.replace('\n', " ").trim().to_string();
        if !konf_norm.is_empty() {
            *konfirmasi_counter.entry(konf_norm.clone()).or_default() += 1;
        }

        let bab_entry = bab_stats.entry(current_bab.clone()).or_default();
        bab_entry.active_rows += 1;
        *bab_entry.disposisi.entry(disp_clean.clone()).or_default() += 1;
        for sb in &named_vec {
            *bab_entry.subdits.entry(sb.clone()).or_default() += 1;
        }
        if !konf_norm.is_empty() {
            *bab_entry.konfirmasi.entry(konf_norm.clone()).or_default() += 1;
        }

        let row_anomalies = detect_row_anomalies(c2, &disp_clean, c4, c5, &s4, &s5, base_anom);
        for an in &row_anomalies {
            if let Some(kode) = an.get("kode").and_then(Value::as_str) {
                *anomaly_counter.entry(kode.to_string()).or_default() += 1;
            }
        }

        if named_vec.len() > 1 {
            multi_subdit_rows.push(json!({
                "row_index": r_idx,
                "bab": current_bab,
                "pasal": current_pasal,
                "tanggapan_raw": c3,
                "subdit_aktif": named_vec,
                "naskah_preview": c2.replace('\n', " ").chars().take(120).collect::<String>(),
            }));
        }

        if !row_anomalies.is_empty() {
            anomaly_rows.push(json!({
                "row_index": r_idx,
                "bab": current_bab,
                "pasal": current_pasal,
                "tanggapan_raw": c3,
                "disposisi_kanonik": disp_clean,
                "subdit_aktif": named_vec,
                "anomali": row_anomalies,
                "naskah_preview": c2.replace('\n', " ").chars().take(100).collect::<String>(),
                "usul_preview": c4.replace('\n', " ").chars().take(120).collect::<String>(),
            }));
        }

        if include_rows {
            parsed_rows.push(json!({
                "row_index": r_idx,
                "no_dim": c1,
                "bab": current_bab,
                "pasal": current_pasal,
                "disposisi": disp_clean,
                "subdit_aktif": named_vec,
                "konfirmasi": konf_norm,
                "anomali_count": row_anomalies.len(),
            }));
        }
    }

    let mut bab_breakdown = Map::new();
    for (b, st) in bab_stats {
        bab_breakdown.insert(
            b,
            json!({
                "active_rows": st.active_rows,
                "disposisi": st.disposisi,
                "subdits": st.subdits,
                "konfirmasi": st.konfirmasi,
            }),
        );
    }

    let total_anomalies: usize = anomaly_counter.values().sum();
    let multi_samples: Vec<Value> = multi_subdit_rows.iter().take(40).cloned().collect();
    let mut result = Map::new();
    result.insert("file_path".into(), json!(resolved.to_string_lossy()));
    result.insert(
        "metadata".into(),
        json!({
            "author": parsed.props.author,
            "last_modified_by": parsed.props.last_modified_by,
            "created": parsed.props.created,
            "modified": parsed.props.modified,
            "revision": parsed.props.revision,
            "file_size_bytes": bytes.len(),
            "sha256": sha256_hex(&bytes),
        }),
    );
    result.insert("headers".into(), json!(headers));
    result.insert(
        "total_rows_table".into(),
        json!(parsed.first_table_rows.len()),
    );
    result.insert("active_rows_count".into(), json!(active_rows_count));
    result.insert(
        "multi_subdit_rows_count".into(),
        json!(multi_subdit_rows.len()),
    );
    result.insert("anomaly_rows_count".into(), json!(anomaly_rows.len()));
    result.insert("total_anomalies_count".into(), json!(total_anomalies));
    result.insert("disposisi_distribution".into(), json!(disposisi_counter));
    result.insert(
        "subdit_contribution".into(),
        json!({
            "usul_perubahan_col4": subdit_usel_counter,
            "keterangan_col5": subdit_ket_counter,
        }),
    );
    result.insert(
        "konfirmasi_distribution_col6".into(),
        json!(konfirmasi_counter),
    );
    result.insert("anomaly_distribution".into(), json!(anomaly_counter));
    result.insert("bab_breakdown".into(), Value::Object(bab_breakdown));
    result.insert("anomaly_details".into(), json!(anomaly_rows));
    result.insert("multi_subdit_samples".into(), json!(multi_samples));
    if include_rows {
        result.insert("rows".into(), json!(parsed_rows));
    }

    ToolOutcome::success(tag_untrusted(result, &[]))
}

#[derive(Clone, Copy, PartialEq, Eq)]
enum DiffOp {
    Equal(usize, usize, usize),
    Replace(usize, usize, usize, usize),
    Delete(usize, usize, usize, usize),
    Insert(usize, usize, usize, usize),
}

/// LCS-based row alignment opcodes setara `difflib.SequenceMatcher.get_opcodes`.
fn diff_opcodes(a: &[String], b: &[String]) -> Vec<DiffOp> {
    let n = a.len();
    let m = b.len();
    let mut dp = vec![vec![0usize; m + 1]; n + 1];
    for i in (0..n).rev() {
        for j in (0..m).rev() {
            dp[i][j] = if a[i] == b[j] {
                dp[i + 1][j + 1] + 1
            } else {
                dp[i + 1][j].max(dp[i][j + 1])
            };
        }
    }
    let mut ops = Vec::new();
    let (mut i, mut j) = (0usize, 0usize);
    while i < n || j < m {
        if i < n && j < m && a[i] == b[j] {
            let (si, sj) = (i, j);
            while i < n && j < m && a[i] == b[j] {
                i += 1;
                j += 1;
            }
            ops.push(DiffOp::Equal(si, i, sj));
        } else {
            let (si, sj) = (i, j);
            while i < n && j < m && a[i] != b[j] {
                if dp[i + 1][j] >= dp[i][j + 1] {
                    i += 1;
                } else {
                    j += 1;
                }
            }
            if i == n && j < m && si == i {
                j = m;
                ops.push(DiffOp::Insert(si, i, sj, j));
            } else if j == m && i < n && sj == j {
                i = n;
                ops.push(DiffOp::Delete(si, i, sj, j));
            } else if si < i && sj < j {
                ops.push(DiffOp::Replace(si, i, sj, j));
            } else if si < i {
                ops.push(DiffOp::Delete(si, i, sj, j));
            } else if sj < j {
                ops.push(DiffOp::Insert(si, i, sj, j));
            }
        }
    }
    ops
}

pub fn legal_compare_dim_versions(args: &Value) -> ToolOutcome {
    let raw_a = args
        .get("file_path_a")
        .and_then(Value::as_str)
        .unwrap_or("")
        .trim();
    let raw_b = args
        .get("file_path_b")
        .and_then(Value::as_str)
        .unwrap_or("")
        .trim();
    if raw_a.is_empty() || raw_b.is_empty() {
        return ToolOutcome::failure(
            "Parameter 'file_path_a' dan 'file_path_b' wajib diisi.",
            "invalid_params",
        );
    }
    let res_a = match resolve_legal_read_path(raw_a) {
        Ok(p) => p,
        Err(e) => return ToolOutcome::failure(format!("Jalur file_path_a ditolak: {e}"), e),
    };
    let res_b = match resolve_legal_read_path(raw_b) {
        Ok(p) => p,
        Err(e) => return ToolOutcome::failure(format!("Jalur file_path_b ditolak: {e}"), e),
    };
    if !res_a.is_file() {
        return ToolOutcome::failure(
            format!("Berkas A tidak ditemukan: {raw_a}"),
            "file_not_found",
        );
    }
    if !res_b.is_file() {
        return ToolOutcome::failure(
            format!("Berkas B tidak ditemukan: {raw_b}"),
            "file_not_found",
        );
    }

    let (bytes_a, bytes_b) = match (fs::read(&res_a), fs::read(&res_b)) {
        (Ok(a), Ok(b)) => (a, b),
        (Err(e), _) | (_, Err(e)) => {
            return ToolOutcome::failure(scrub(&e.to_string()), "dim_compare_error");
        }
    };
    let (doc_a, doc_b) = match (parse_docx_bytes(&bytes_a), parse_docx_bytes(&bytes_b)) {
        (Ok(a), Ok(b)) => (a, b),
        (Err(e), _) | (_, Err(e)) => {
            return ToolOutcome::failure(scrub(&e), "dim_compare_error");
        }
    };
    if doc_a.first_table_rows.is_empty() || doc_b.first_table_rows.is_empty() {
        return ToolOutcome::failure(
            "Salah satu berkas DOCX tidak memiliki tabel DIM.",
            "dim_compare_error",
        );
    }

    let sha_a = sha256_hex(&bytes_a);
    let sha_b = sha256_hex(&bytes_b);
    let keys_a: Vec<String> = doc_a
        .first_table_rows
        .iter()
        .map(|r| r.get(1).cloned().unwrap_or_default())
        .collect();
    let keys_b: Vec<String> = doc_b
        .first_table_rows
        .iter()
        .map(|r| r.get(1).cloned().unwrap_or_default())
        .collect();

    let col_names = [
        "NO_DIM",
        "NASKAH_RUU",
        "TANGGAPAN",
        "USUL_PERUBAHAN",
        "KETERANGAN",
        "KONFIRMASI",
    ];
    let ops = diff_opcodes(&keys_a, &keys_b);

    let mut structural_changes = Vec::new();
    let mut cell_diffs = Vec::new();
    let mut changed_columns: HashMap<String, usize> = HashMap::new();

    for op in ops {
        match op {
            DiffOp::Equal(i1, i2, j1) => {
                for k in 0..(i2 - i1) {
                    let ra = &doc_a.first_table_rows[i1 + k];
                    let rb = &doc_b.first_table_rows[j1 + k];
                    let a6: Vec<&str> = (0..6)
                        .map(|i| ra.get(i).map(String::as_str).unwrap_or(""))
                        .collect();
                    let b6: Vec<&str> = (0..6)
                        .map(|i| rb.get(i).map(String::as_str).unwrap_or(""))
                        .collect();
                    if a6 != b6 {
                        let mut col_changes = Vec::new();
                        for (ci, label) in col_names.iter().enumerate() {
                            if a6[ci] != b6[ci] {
                                *changed_columns.entry((*label).to_string()).or_default() += 1;
                                col_changes.push(json!({
                                    "column_index": ci + 1,
                                    "column_name": label,
                                    "before": a6[ci].chars().take(300).collect::<String>(),
                                    "after": b6[ci].chars().take(300).collect::<String>(),
                                }));
                            }
                        }
                        cell_diffs.push(json!({
                            "row_a": i1 + k,
                            "row_b": j1 + k,
                            "naskah_preview": b6[1].replace('\n', " ").chars().take(90).collect::<String>(),
                            "changes": col_changes,
                        }));
                    }
                }
            }
            DiffOp::Replace(i1, i2, j1, j2)
            | DiffOp::Delete(i1, i2, j1, j2)
            | DiffOp::Insert(i1, i2, j1, j2) => {
                let tag = match op {
                    DiffOp::Replace(..) => "replace",
                    DiffOp::Delete(..) => "delete",
                    DiffOp::Insert(..) => "insert",
                    DiffOp::Equal(..) => "equal",
                };
                let preview_b: Vec<String> = (j1..j2.min(j1 + 5))
                    .map(|j| {
                        let r = &doc_b.first_table_rows[j];
                        let c1 = r.get(1).map(String::as_str).unwrap_or("");
                        let c3 = r.get(3).map(String::as_str).unwrap_or("");
                        let chosen = if !c1.is_empty() { c1 } else { c3 };
                        chosen.chars().take(80).collect()
                    })
                    .collect();
                let delta = (j2 as isize - j1 as isize) - (i2 as isize - i1 as isize);
                structural_changes.push(json!({
                    "operation": tag,
                    "file_a_rows": [i1, i2],
                    "file_b_rows": [j1, j2],
                    "delta_rows": delta,
                    "preview_b": preview_b,
                }));
            }
        }
    }

    let identical_table = structural_changes.is_empty() && cell_diffs.is_empty();
    let row_delta = doc_b.first_table_rows.len() as isize - doc_a.first_table_rows.len() as isize;

    let mut result = Map::new();
    result.insert("identical_sha256".into(), json!(sha_a == sha_b));
    result.insert("identical_table_content".into(), json!(identical_table));
    result.insert(
        "file_a".into(),
        json!({
            "path": res_a.to_string_lossy(),
            "author": doc_a.props.author,
            "last_modified_by": doc_a.props.last_modified_by,
            "created": doc_a.props.created,
            "modified": doc_a.props.modified,
            "revision": doc_a.props.revision,
            "size_bytes": bytes_a.len(),
            "sha256": sha_a,
            "total_rows": doc_a.first_table_rows.len(),
        }),
    );
    result.insert(
        "file_b".into(),
        json!({
            "path": res_b.to_string_lossy(),
            "author": doc_b.props.author,
            "last_modified_by": doc_b.props.last_modified_by,
            "created": doc_b.props.created,
            "modified": doc_b.props.modified,
            "revision": doc_b.props.revision,
            "size_bytes": bytes_b.len(),
            "sha256": sha_b,
            "total_rows": doc_b.first_table_rows.len(),
        }),
    );
    result.insert(
        "summary".into(),
        json!({
            "row_count_delta": row_delta,
            "structural_blocks_changed": structural_changes.len(),
            "aligned_rows_with_cell_diffs": cell_diffs.len(),
            "changed_columns_distribution": changed_columns,
        }),
    );
    result.insert(
        "structural_changes".into(),
        json!(structural_changes.into_iter().take(50).collect::<Vec<_>>()),
    );
    result.insert(
        "cell_diffs".into(),
        json!(cell_diffs.into_iter().take(100).collect::<Vec<_>>()),
    );
    ToolOutcome::success(tag_untrusted(result, &[]))
}
