mod layout;
mod schema;
mod svg_render;

use std::io::{self, Read as _};

use layout::compose_layout;
use schema::{CanvasRequest, WorkerResponse};
use svg_render::{export_svg_to_png, render_svg_response};

const MAX_INPUT_BYTES: usize = 512 * 1024;

fn process_json(raw: &str) -> WorkerResponse {
    if raw.trim().is_empty() {
        return WorkerResponse::error("Input JSON kosong");
    }
    let req: CanvasRequest = match serde_json::from_str(raw) {
        Ok(v) => v,
        Err(e) => return WorkerResponse::error(format!("Payload JSON tidak valid: {e}")),
    };
    if req.blocks.is_empty() {
        return WorkerResponse::error("Minimal 1 blok visual wajib disertakan pada 'blocks'");
    }
    match compose_layout(&req) {
        Ok(layout) => {
            let mut resp = render_svg_response(&layout);
            if resp.ok
                && let (Some(svg), Some(png_dest)) =
                    (resp.svg.as_deref(), req.export_png_path.as_deref())
                && !png_dest.trim().is_empty()
            {
                match export_svg_to_png(svg, req.mode, png_dest.trim()) {
                    Ok(saved) => resp.png_path = Some(saved),
                    Err(err) => return WorkerResponse::error(err),
                }
            }
            resp
        }
        Err(err) => WorkerResponse::with_status(err.status, err.message),
    }
}

fn read_stdin_bounded() -> Result<String, String> {
    let mut buf = Vec::new();
    let stdin = io::stdin();
    let mut handle = stdin.lock().take((MAX_INPUT_BYTES + 1) as u64);
    handle
        .read_to_end(&mut buf)
        .map_err(|e| format!("Gagal membaca stdin: {e}"))?;
    if buf.len() > MAX_INPUT_BYTES {
        return Err(format!(
            "Ukuran input melebihi batas maksimum {} byte",
            MAX_INPUT_BYTES
        ));
    }
    String::from_utf8(buf).map_err(|e| format!("Input bukan UTF-8 valid: {e}"))
}

fn main() {
    let resp = match read_stdin_bounded() {
        Ok(raw) => process_json(&raw),
        Err(err) => WorkerResponse::error(err),
    };
    match serde_json::to_string(&resp) {
        Ok(json_out) => println!("{json_out}"),
        Err(e) => {
            eprintln!("Gagal serialisasi WorkerResponse: {e}");
            std::process::exit(1);
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use layout::word_wrap;
    use svg_render::sanitize_svg;

    #[test]
    fn test_word_wrap_indonesian_and_utf8() {
        let wrapped = word_wrap("Peraturan Pemerintah tentang Tata Kelola SPBE Daerah", 18);
        assert!(wrapped.len() >= 3);
        for line in &wrapped {
            assert!(line.chars().count() <= 18);
        }
    }

    #[test]
    fn test_compose_callout_and_matrix_chatbot_canvas() {
        let payload = r#"{
            "mode": "chatbot_canvas",
            "title": "Ringkasan Evaluasi Raperda",
            "blocks": [
                {
                    "block_id": "kpi",
                    "col_span": 12,
                    "type": "callout_summary",
                    "data": {
                        "cards": [
                            {"label": "Dasar Hukum", "value": "UU 23/2014", "tone": "info"},
                            {"label": "Status", "value": "Lewat SLA", "note": "8 berkas", "tone": "danger"}
                        ]
                    }
                },
                {
                    "block_id": "matriks",
                    "col_span": 12,
                    "type": "structured_matrix",
                    "data": {
                        "headers": ["Pasal", "Semula", "Menjadi"],
                        "rows": [["Pasal 14", "Opsional", "Wajib terhubung Portal Data"]]
                    }
                }
            ]
        }"#;

        let resp = process_json(payload);
        assert!(resp.ok);
        assert_eq!(resp.status, "ok");
        assert_eq!(resp.width, 1200);
        let svg = resp.svg.expect("SVG harus terisi");
        assert!(svg.contains("<svg"));
        assert!(svg.contains("UU 23/2014"));
        assert!(svg.contains("Pasal 14"));
    }

    #[test]
    fn test_presentation_16x9_overflow_guardrail() {
        let mut rows = Vec::new();
        for i in 0..25 {
            rows.push(format!(r#"["Pasal {i}", "Ketentuan lama yang sangat panjang", "Ketentuan baru yang diperbarui"]"#));
        }
        let payload = format!(
            r#"{{
                "mode": "presentation_16x9",
                "title": "Matriks Harmonisasi",
                "blocks": [{{
                    "block_id": "m1",
                    "col_span": 12,
                    "type": "structured_matrix",
                    "data": {{
                        "headers": ["Pasal", "Semula", "Menjadi"],
                        "rows": [{}]
                    }}
                }}]
            }}"#,
            rows.join(",")
        );

        let resp = process_json(&payload);
        assert!(!resp.ok);
        assert_eq!(resp.status, "overflow_detected");
        let ov = resp.overflow.expect("OverflowInfo harus ada");
        assert!(ov.current_height > 720);
        assert_eq!(ov.max_height, 720);
        assert_eq!(ov.suggested_action, "split_into_slides");
        assert!(ov.recommended_splits >= 2);
    }

    #[test]
    fn test_svg_sanitizer_blocks_script_and_external_uri() {
        assert!(sanitize_svg("<svg><script>alert(1)</script></svg>").is_err());
        assert!(sanitize_svg("<svg><image href=\"https://evil.example/x.png\"/></svg>").is_err());
        assert!(sanitize_svg("<svg onload=\"alert(1)\"></svg>").is_err());
        assert!(sanitize_svg("<svg><rect x=\"0\" y=\"0\"/></svg>").is_ok());
    }

    #[test]
    fn test_isometric_stack_timeline_and_quadrant_composite() {
        let payload = r#"{
            "mode": "doc_attachment",
            "title": "Peta Kewenangan & Kronologi Tindak Lanjut",
            "blocks": [
                {
                    "block_id": "iso_urusan",
                    "col_span": 6,
                    "type": "isometric_stack",
                    "data": {
                        "title": "3 Lapisan Kewenangan",
                        "layers": [
                            {"label": "Pemerintah Pusat", "sublabel": "NSPK & Pembinaan"},
                            {"label": "Pemerintah Provinsi", "sublabel": "Koordinasi Lintas Kab/Kota"},
                            {"label": "Pemerintah Kab/Kota", "sublabel": "Pelaksanaan Operasional"}
                        ]
                    }
                },
                {
                    "block_id": "linimasa",
                    "col_span": 6,
                    "type": "chronological_timeline",
                    "data": {
                        "title": "Kronologi Nota Dinas",
                        "orientation": "vertical",
                        "events": [
                            {"date": "2026-01-06", "actor": "SUPD II", "label": "Nota Dinas Terbit", "status": "selesai"},
                            {"date": "2026-01-08", "actor": "PUU", "label": "Telaah Hukum", "status": "proses"}
                        ]
                    }
                },
                {
                    "block_id": "kuadran",
                    "col_span": 12,
                    "type": "quadrant_matrix",
                    "data": {
                        "title": "Matriks Prioritas Program",
                        "quadrants": [
                            {"position": "top_right", "title": "Quick Wins", "items": ["Integrasi Loket ULA", "Validasi Mermaid Rust"]},
                            {"position": "top_left", "title": "Proyek Strategis", "items": ["Harmonisasi RPP"]}
                        ]
                    }
                }
            ]
        }"#;

        let resp = process_json(payload);
        assert!(resp.ok);
        assert_eq!(resp.status, "ok");
        assert_eq!(resp.width, 1000);
        let svg = resp.svg.expect("SVG harus terisi");
        assert!(svg.contains("<polygon"));
        assert!(svg.contains("Pemerintah Pusat"));
        assert!(svg.contains("2026-01-06"));
        assert!(svg.contains("Quick Wins"));
        assert!(svg.contains("Kemudahan Implementasi"));
    }

    #[test]
    fn test_timeline_horizontal_mode() {
        let payload = r#"{
            "mode": "presentation_16x9",
            "title": "Roadmap Implementasi",
            "blocks": [
                {
                    "block_id": "rm",
                    "col_span": 12,
                    "type": "chronological_timeline",
                    "data": {
                        "orientation": "horizontal",
                        "events": [
                            {"date": "Fase 1", "actor": "Core", "label": "Layout 2-Fase", "status": "selesai"},
                            {"date": "Fase 2", "actor": "Visual", "label": "Isometrik & Timeline", "status": "selesai"},
                            {"date": "Fase 3", "actor": "Grafik", "label": "Flow & Plotters", "status": "proses"}
                        ]
                    }
                }
            ]
        }"#;

        let resp = process_json(payload);
        assert!(resp.ok);
        assert_eq!(resp.width, 1280);
        assert_eq!(resp.height, 720);
        let svg = resp.svg.expect("SVG harus terisi");
        assert!(svg.contains("Fase 1"));
        assert!(svg.contains("Isometrik"));
    }

    #[test]
    fn test_flow_network_mermaid_svg_and_stat_chart_plotters() {
        let payload = r#"{
            "mode": "chatbot_canvas",
            "title": "Dashboard Alur & Kinerja ULA",
            "blocks": [
                {
                    "block_id": "alur",
                    "col_span": 6,
                    "type": "flow_network",
                    "data": {
                        "title": "Alur Disposisi",
                        "mermaid": "flowchart LR\n  A[\"Loket ULA\"] --> B[\"Sesba\"]\n  B --> C[\"Substansi\"]"
                    }
                },
                {
                    "block_id": "grafik",
                    "col_span": 6,
                    "type": "stat_chart",
                    "data": {
                        "title": "Volume Surat per Unit",
                        "chart_type": "bar",
                        "y_label": "Jumlah",
                        "categories": ["SUPD I", "SUPD II", "PUU"],
                        "series": [
                            {"name": "Masuk", "values": [12.0, 18.0, 9.0]}
                        ]
                    }
                }
            ]
        }"#;

        let resp = process_json(payload);
        assert!(resp.ok, "error: {:?}", resp.error);
        assert_eq!(resp.status, "ok");
        let svg = resp.svg.expect("SVG harus terisi");
        assert!(svg.contains("Loket ULA"));
        assert!(svg.contains("Volume Surat per Unit"));
    }

    #[test]
    fn test_flow_network_syntax_error_self_correction() {
        let payload = r#"{
            "mode": "chatbot_canvas",
            "title": "Tes Error Mermaid",
            "blocks": [
                {
                    "block_id": "bad_flow",
                    "col_span": 12,
                    "type": "flow_network",
                    "data": {
                        "mermaid": "   "
                    }
                }
            ]
        }"#;

        let resp = process_json(payload);
        assert!(!resp.ok);
        assert_eq!(resp.status, "syntax_error");
        assert!(resp.error.unwrap_or_default().contains("bad_flow"));
    }

    #[test]
    fn test_export_png_via_resvg() {
        let tmp_png = std::env::temp_dir().join("diagram_worker_test_out.png");
        let _ = std::fs::remove_file(&tmp_png);
        let payload = format!(
            r#"{{
                "mode": "doc_attachment",
                "title": "Tes Ekspor PNG",
                "export_png_path": "{}",
                "blocks": [{{
                    "block_id": "kpi",
                    "col_span": 12,
                    "type": "callout_summary",
                    "data": {{"cards": [{{"label": "Status", "value": "OK"}}]}}
                }}]
            }}"#,
            tmp_png.to_string_lossy().replace('\\', "\\\\")
        );

        let resp = process_json(&payload);
        assert!(resp.ok, "error: {:?}", resp.error);
        assert!(resp.png_path.is_some());
        let bytes = std::fs::read(&tmp_png).expect("PNG harus terbuat");
        assert!(bytes.starts_with(&[0x89, b'P', b'N', b'G']));
        let _ = std::fs::remove_file(&tmp_png);
    }

    #[test]
    fn test_structured_graph_with_groups_and_edges() {
        let payload = r#"{
            "mode": "chatbot_canvas",
            "title": "Alur Harmonisasi Regulasi",
            "blocks": [
                {
                    "block_id": "sg_1",
                    "col_span": 12,
                    "type": "structured_graph",
                    "data": {
                        "title": "Mekanisme Evaluasi Raperda",
                        "direction": "LR",
                        "groups": [
                            {"id": "daerah", "label": "Pemerintah Daerah", "tone": "info"},
                            {"id": "pusat", "label": "Kemendagri", "tone": "success"}
                        ],
                        "nodes": [
                            {"id": "n1", "label": "Pengajuan Draf Raperda", "group_id": "daerah", "tone": "info"},
                            {"id": "n2", "label": "Verifikasi Administrasi ULA", "group_id": "pusat", "tone": "warning"},
                            {"id": "n3", "label": "Penerbitan Hasil Evaluasi", "group_id": "pusat", "tone": "success"}
                        ],
                        "edges": [
                            {"from": "n1", "to": "n2", "label": "Kirim Berkas"},
                            {"from": "n2", "to": "n3", "label": "Selesai"}
                        ]
                    }
                }
            ]
        }"#;

        let resp = process_json(payload);
        assert!(resp.ok, "error: {:?}", resp.error);
        let svg = resp.svg.expect("SVG harus ada");
        assert!(svg.contains("Pemerintah Daerah"));
        assert!(svg.contains("Verifikasi Administrasi"));
        assert!(svg.contains("Kirim Berkas"));
    }

    #[test]
    fn test_structured_graph_invalid_edge_returns_syntax_error() {
        let payload = r#"{
            "mode": "chatbot_canvas",
            "title": "Tes Error Structured Graph",
            "blocks": [
                {
                    "block_id": "bad_sg",
                    "col_span": 12,
                    "type": "structured_graph",
                    "data": {
                        "nodes": [{"id": "a", "label": "Node A"}],
                        "edges": [{"from": "a", "to": "missing"}]
                    }
                }
            ]
        }"#;

        let resp = process_json(payload);
        assert!(!resp.ok);
        assert_eq!(resp.status, "syntax_error");
        assert!(resp.error.unwrap_or_default().contains("missing"));
    }
}
