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
struct OcrOutput {
    success: bool,
    engine: String,
    mode_requested: String,
    mode_used: String,
    text: String,
    lines: usize,
    init_seconds: f64,
    predict_seconds: f64,
    elapsed_seconds: f64,
}

fn parse_args(args: &[String]) -> Result<CliArgs, String> {
    if args.len() < 2 {
        return Err(
            "Usage: ocr-worker <image_path> [--model-dir DIR] [--mode text|layout] [--threads N] [--json]"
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
                if val != "text" && val != "layout" {
                    return Err(format!("Invalid --mode '{val}'; expected 'text' or 'layout'"));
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

        let md = result.to_markdown();
        let lines = md.lines().count();
        let elapsed_seconds = (t_total.elapsed().as_secs_f64() * 1000.0).round() / 1000.0;
        return Ok(OcrOutput {
            success: true,
            engine: "oar-ocr:pp-doclayout+slanet_plus".to_string(),
            mode_requested: cfg.mode.clone(),
            mode_used: "layout".to_string(),
            lines,
            text: md,
            init_seconds,
            predict_seconds,
            elapsed_seconds,
        });
    }

    let t_init = Instant::now();
    let mut builder = OAROCRBuilder::new(det_path, rec_path, dict_path);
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
    for page in results {
        for region in page.text_regions {
            if let Some(text) = region.text {
                let trimmed = text.trim();
                if !trimmed.is_empty() {
                    lines_vec.push(trimmed.to_string());
                }
            }
        }
    }

    let text = lines_vec.join("\n");
    let elapsed_seconds = (t_total.elapsed().as_secs_f64() * 1000.0).round() / 1000.0;
    Ok(OcrOutput {
        success: true,
        engine: "oar-ocr:pp-ocrv5_mobile".to_string(),
        mode_requested: cfg.mode.clone(),
        mode_used: "text".to_string(),
        lines: lines_vec.len(),
        text,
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
            "layout".into(),
            "--threads".into(),
            "2".into(),
            "--json".into(),
        ];
        let parsed = parse_args(&args).expect("should parse valid args");
        assert_eq!(parsed.image_path, PathBuf::from("sample.png"));
        assert_eq!(parsed.mode, "layout");
        assert_eq!(parsed.threads, 2);
        assert!(parsed.json_output);
    }

    #[test]
    fn parse_args_rejects_invalid_mode_and_zero_threads() {
        let bad_mode: Vec<String> = vec!["ocr-worker".into(), "a.png".into(), "--mode".into(), "bad".into()];
        assert!(parse_args(&bad_mode).is_err());

        let zero_threads: Vec<String> =
            vec!["ocr-worker".into(), "a.png".into(), "--threads".into(), "0".into()];
        assert!(parse_args(&zero_threads).is_err());
    }
}
