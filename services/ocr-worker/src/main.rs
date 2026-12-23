use oar_ocr::domain::tasks::TextDetectionConfig;
use oar_ocr::oarocr::{OAROCRBuilder, OARStructureBuilder};
use oar_ocr::utils::load_image;
use serde::Serialize;
use std::path::{Path, PathBuf};
use std::time::Instant;

#[derive(Debug, PartialEq, Eq)]
struct CliArgs {
    image_path: PathBuf,
    model_dir: PathBuf,
    mode: String,
    threads: usize,
    json_output: bool,
}

#[derive(Serialize)]
struct GeometryRegion {
    text: String,
    bbox: [f32; 4],
    confidence: Option<f32>,
}

#[derive(Serialize)]
struct OcrOutput {
    success: bool,
    engine: String,
    mode_requested: String,
    mode_used: String,
    text: String,
    lines: usize,
    #[serde(skip_serializing_if = "Option::is_none")]
    regions: Option<Vec<GeometryRegion>>,
    init_seconds: f64,
    predict_seconds: f64,
    elapsed_seconds: f64,
}

fn parse_args(args: &[String]) -> Result<CliArgs, String> {
    if args.len() < 2 {
        return Err(
            "Usage: ocr-worker <image_path> [--model-dir DIR] [--mode text|layout|geometry] [--threads N] [--json]"
                .to_string(),
        );
    }

    let mut image_path: Option<PathBuf> = None;
    let mut model_dir = std::env::var("OAR_OCR_MODEL_DIR")
        .map(PathBuf::from)
        .unwrap_or_else(|_| PathBuf::from("storage/models/oar-ocr"));
    let mut mode = "text".to_string();
    let mut threads: usize = 4;
    let mut json_output = false;

    let mut i = 1;
    while i < args.len() {
        match args[i].as_str() {
            "--model-dir" => {
                i += 1;
                let val = args.get(i).ok_or("Missing value for --model-dir")?;
                model_dir = PathBuf::from(val);
            }
            "--mode" => {
                i += 1;
                let val = args.get(i).ok_or("Missing value for --mode")?;
                if val != "text" && val != "layout" && val != "geometry" {
                    return Err(format!(
                        "Invalid --mode '{val}'; expected 'text', 'layout', or 'geometry'"
                    ));
                }
                mode = val.clone();
            }
            "--threads" => {
                i += 1;
                let val = args.get(i).ok_or("Missing value for --threads")?;
                threads = val
                    .parse::<usize>()
                    .map_err(|_| format!("Invalid --threads '{val}'"))?;
                if threads == 0 {
                    return Err("--threads must be >= 1".to_string());
                }
            }
            "--json" => {
                json_output = true;
            }
            arg if arg.starts_with('-') => {
                return Err(format!("Unknown flag: {arg}"));
            }
            arg => {
                if image_path.is_some() {
                    return Err(format!("Unexpected positional argument: {arg}"));
                }
                image_path = Some(PathBuf::from(arg));
            }
        }
        i += 1;
    }

    let image_path = image_path.ok_or("Missing required <image_path>")?;
    Ok(CliArgs {
        image_path,
        model_dir,
        mode,
        threads,
        json_output,
    })
}

fn require_file(path: &Path) -> Result<(), String> {
    if !path.is_file() {
        return Err(format!("Required file not found: {}", path.display()));
    }
    Ok(())
}

/// Convert simple HTML `<table>` blocks (without rowspan/colspan) into compact
/// GFM Markdown tables and strip redundant `<div ...>` wrappers so smaller
/// language models consume fewer tokens.
fn compact_markdown_for_llm(raw: &str) -> String {
    let cleaned = raw
        .replace("<div style=\"text-align: center;\">", "")
        .replace("</div>", "");

    let mut out = String::with_capacity(cleaned.len());
    let mut rest = cleaned.as_str();

    while let Some(start) = rest.find("<table") {
        out.push_str(&rest[..start]);
        let after_start = &rest[start..];
        if let Some(end_rel) = after_start.find("</table>") {
            let table_html = &after_start[..end_rel + "</table>".len()];
            if let Some(gfm) = try_table_to_gfm(table_html) {
                out.push_str(&gfm);
            } else {
                out.push_str(table_html);
            }
            rest = &after_start[end_rel + "</table>".len()..];
        } else {
            out.push_str(after_start);
            rest = "";
            break;
        }
    }
    out.push_str(rest);
    out.trim().to_string()
}

fn try_table_to_gfm(table_html: &str) -> Option<String> {
    if table_html.contains("colspan") || table_html.contains("rowspan") {
        return None;
    }

    let mut rows: Vec<Vec<String>> = Vec::new();
    let mut pos = table_html;
    while let Some(tr_start) = pos.find("<tr") {
        let after_tr = &pos[tr_start..];
        let tr_tag_end = after_tr.find('>')?;
        let tr_body_start = &after_tr[tr_tag_end + 1..];
        let tr_end = tr_body_start.find("</tr>")?;
        let tr_inner = &tr_body_start[..tr_end];

        let mut cells: Vec<String> = Vec::new();
        let mut cpos = tr_inner;
        while let Some(td_start) = cpos.find("<td").or_else(|| cpos.find("<th")) {
            let after_td = &cpos[td_start..];
            let td_tag_end = after_td.find('>')?;
            let td_body = &after_td[td_tag_end + 1..];
            let (td_end, close_len) = match (td_body.find("</td>"), td_body.find("</th>")) {
                (Some(a), Some(b)) => {
                    if a <= b {
                        (a, 5)
                    } else {
                        (b, 5)
                    }
                }
                (Some(a), None) => (a, 5),
                (None, Some(b)) => (b, 5),
                (None, None) => return None,
            };
            let cell_raw = &td_body[..td_end];
            let cell_clean = cell_raw
                .replace("<br/>", "; ")
                .replace("<br>", "; ")
                .replace('|', "\\|")
                .split_whitespace()
                .collect::<Vec<_>>()
                .join(" ");
            cells.push(cell_clean);
            cpos = &td_body[td_end + close_len..];
        }

        if !cells.is_empty() {
            rows.push(cells);
        }
        pos = &tr_body_start[tr_end + "</tr>".len()..];
    }

    if rows.is_empty() {
        return None;
    }

    let max_cols = rows.iter().map(|r| r.len()).max().unwrap_or(0);
    if max_cols == 0 {
        return None;
    }

    let mut md = String::new();
    for (idx, row) in rows.iter().enumerate() {
        let mut padded = row.clone();
        padded.resize(max_cols, String::new());
        md.push_str("| ");
        md.push_str(&padded.join(" | "));
        md.push_str(" |\n");
        if idx == 0 {
            md.push('|');
            for _ in 0..max_cols {
                md.push_str(" --- |");
            }
            md.push('\n');
        }
    }
    Some(md.trim_end().to_string())
}

fn run(cfg: &CliArgs) -> Result<OcrOutput, String> {
    require_file(&cfg.image_path)?;

    let det_path = cfg.model_dir.join("pp-ocrv5_mobile_det.onnx");
    let rec_path = cfg.model_dir.join("pp-ocrv5_mobile_rec.onnx");
    let dict_path = cfg.model_dir.join("ppocrv5_dict.txt");
    let ori_path = cfg.model_dir.join("pp-lcnet_x1_0_textline_ori.onnx");

    require_file(&det_path)?;
    require_file(&rec_path)?;
    require_file(&dict_path)?;

    unsafe {
        std::env::set_var("OMP_NUM_THREADS", cfg.threads.to_string());
    }

    let t_total = Instant::now();
    let layout_path = cfg.model_dir.join("pp-doclayout_plus-l.onnx");
    let slanet_path = cfg.model_dir.join("slanet_plus.onnx");
    let table_dict_path = cfg.model_dir.join("table_structure_dict_ch.txt");

    if cfg.mode == "layout"
        && layout_path.is_file()
        && slanet_path.is_file()
        && table_dict_path.is_file()
    {
        let t_init = Instant::now();
        let structure = OARStructureBuilder::new(layout_path)
            .with_table_structure_recognition(slanet_path, "wireless")
            .table_structure_dict_path(table_dict_path)
            .with_ocr(det_path, rec_path, dict_path)
            .build()
            .map_err(|e| format!("Failed to initialize OARStructure pipeline: {e}"))?;
        let init_seconds = (t_init.elapsed().as_secs_f64() * 1000.0).round() / 1000.0;

        let t_pred = Instant::now();
        let result = structure
            .predict(&cfg.image_path)
            .map_err(|e| format!("Structure prediction failed: {e}"))?;
        let predict_seconds = (t_pred.elapsed().as_secs_f64() * 1000.0).round() / 1000.0;

        let md = compact_markdown_for_llm(&result.to_markdown());
        let lines = md.lines().count();
        let elapsed_seconds = (t_total.elapsed().as_secs_f64() * 1000.0).round() / 1000.0;
        return Ok(OcrOutput {
            success: true,
            engine: "oar-ocr:pp-doclayout+slanet_plus".to_string(),
            mode_requested: cfg.mode.clone(),
            mode_used: "layout".to_string(),
            lines,
            text: md,
            regions: None,
            init_seconds,
            predict_seconds,
            elapsed_seconds,
        });
    }

    let det_cfg = TextDetectionConfig {
        score_threshold: std::env::var("OAR_DET_SCORE_THRESHOLD")
            .ok()
            .and_then(|v| v.parse::<f32>().ok())
            .unwrap_or(0.25),
        box_threshold: std::env::var("OAR_DET_BOX_THRESHOLD")
            .ok()
            .and_then(|v| v.parse::<f32>().ok())
            .unwrap_or(0.50),
        unclip_ratio: std::env::var("OAR_DET_UNCLIP_RATIO")
            .ok()
            .and_then(|v| v.parse::<f32>().ok())
            .unwrap_or(1.6),
        limit_side_len: Some(
            std::env::var("OAR_DET_LIMIT_SIDE_LEN")
                .ok()
                .and_then(|v| v.parse::<u32>().ok())
                .unwrap_or(1920),
        ),
        ..TextDetectionConfig::default()
    };

    let t_init = Instant::now();
    let mut builder =
        OAROCRBuilder::new(det_path, rec_path, dict_path).text_detection_config(det_cfg);
    if ori_path.is_file() {
        builder = builder.with_text_line_orientation_classification(ori_path);
    }
    let ocr = builder
        .build()
        .map_err(|e| format!("Failed to initialize OAROCR pipeline: {e}"))?;
    let init_seconds = (t_init.elapsed().as_secs_f64() * 1000.0).round() / 1000.0;

    let img = load_image(&cfg.image_path)
        .map_err(|e| format!("Failed to load image '{}': {e}", cfg.image_path.display()))?;

    let t_pred = Instant::now();
    let results = ocr
        .predict(vec![img])
        .map_err(|e| format!("OCR prediction failed: {e}"))?;
    let predict_seconds = (t_pred.elapsed().as_secs_f64() * 1000.0).round() / 1000.0;

    let mut lines_vec: Vec<String> = Vec::new();
    let mut geo_regions: Vec<GeometryRegion> = Vec::new();
    let want_geo = cfg.mode == "geometry";

    for page in results {
        for region in page.text_regions {
            if let Some(text) = region.text {
                let trimmed = text.trim();
                if !trimmed.is_empty() {
                    lines_vec.push(trimmed.to_string());
                    if want_geo {
                        let bb = &region.bounding_box;
                        geo_regions.push(GeometryRegion {
                            text: trimmed.to_string(),
                            bbox: [bb.x_min(), bb.y_min(), bb.x_max(), bb.y_max()],
                            confidence: region.confidence,
                        });
                    }
                }
            }
        }
    }

    let text = lines_vec.join("\n");
    let mode_used = if want_geo { "geometry" } else { "text" };
    let elapsed_seconds = (t_total.elapsed().as_secs_f64() * 1000.0).round() / 1000.0;
    Ok(OcrOutput {
        success: true,
        engine: "oar-ocr:pp-ocrv5_mobile".to_string(),
        mode_requested: cfg.mode.clone(),
        mode_used: mode_used.to_string(),
        lines: lines_vec.len(),
        text,
        regions: if want_geo { Some(geo_regions) } else { None },
        init_seconds,
        predict_seconds,
        elapsed_seconds,
    })
}

fn main() {
    let raw_args: Vec<String> = std::env::args().collect();
    let cfg = match parse_args(&raw_args) {
        Ok(c) => c,
        Err(msg) => {
            eprintln!("{msg}");
            std::process::exit(2);
        }
    };

    match run(&cfg) {
        Ok(out) => {
            if cfg.json_output {
                match serde_json::to_string(&out) {
                    Ok(s) => println!("{s}"),
                    Err(e) => {
                        eprintln!("JSON serialization error: {e}");
                        std::process::exit(1);
                    }
                }
            } else {
                println!("{}", out.text);
            }
        }
        Err(err) => {
            if cfg.json_output {
                let payload = serde_json::json!({
                    "success": false,
                    "error": err,
                });
                println!("{payload}");
            } else {
                eprintln!("Error: {err}");
            }
            std::process::exit(1);
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn parse_args_defaults_and_flags() {
        let args: Vec<String> = vec![
            "ocr-worker".into(),
            "sample.png".into(),
            "--mode".into(),
            "geometry".into(),
            "--threads".into(),
            "2".into(),
            "--json".into(),
        ];
        let parsed = parse_args(&args).expect("should parse valid args");
        assert_eq!(parsed.image_path, PathBuf::from("sample.png"));
        assert_eq!(parsed.mode, "geometry");
        assert_eq!(parsed.threads, 2);
        assert!(parsed.json_output);
    }

    #[test]
    fn parse_args_rejects_invalid_mode_and_zero_threads() {
        let bad_mode: Vec<String> = vec![
            "ocr-worker".into(),
            "a.png".into(),
            "--mode".into(),
            "bad".into(),
        ];
        assert!(parse_args(&bad_mode).is_err());

        let zero_threads: Vec<String> = vec![
            "ocr-worker".into(),
            "a.png".into(),
            "--threads".into(),
            "0".into(),
        ];
        assert!(parse_args(&zero_threads).is_err());
    }

    #[test]
    fn converts_simple_html_table_to_gfm() {
        let html = "<div style=\"text-align: center;\"><table border=\"1\"><tbody><tr><td>NO</td><td>NAMA</td></tr><tr><td>1</td><td>Budi<br/>Analis</td></tr></tbody></table></div>";
        let gfm = compact_markdown_for_llm(html);
        assert!(gfm.contains("| NO | NAMA |"));
        assert!(gfm.contains("| --- | --- |"));
        assert!(gfm.contains("| 1 | Budi; Analis |"));
        assert!(!gfm.contains("<table"));
    }

    #[test]
    fn preserves_html_table_with_colspan() {
        let html =
            "<table><tr><td colspan=\"2\">Header</td></tr><tr><td>A</td><td>B</td></tr></table>";
        let out = compact_markdown_for_llm(html);
        assert!(out.contains("<table"));
    }
}
