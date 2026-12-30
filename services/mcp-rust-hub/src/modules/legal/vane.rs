//! Tool riset & evaluasi BPHN/7 Pilar modul `legal`:
//! - `legal_evaluate_bphn_6d`
//! - `vane_search`
//! - `vane_legal_search`
//! - `vane_deep_research`
//! - `vane_scrape_url`
//! - `vane_7pillars_analyze`

use std::collections::HashMap;
use std::fs;
use std::path::{Path, PathBuf};
use std::time::Duration;

use reqwest::blocking::Client;
use serde_json::{Value, json};

use crate::modules::core::pathguard::workspace_root;
use crate::modules::document::pdftext::extract_pdf_text;
use crate::modules::legal::docx_dim::extract_docx_text;
use crate::modules::legal::pathguard::{resolve_legal_read_path, scrub};
use crate::outcome::ToolOutcome;

fn env_or(key: &str, default: &str) -> String {
    std::env::var(key)
        .ok()
        .filter(|v| !v.trim().is_empty())
        .unwrap_or_else(|| default.to_string())
}

pub fn normalize_research_namespace(raw: Option<&str>) -> String {
    let ns = raw.unwrap_or("").trim();
    if ns.is_empty() || ns.eq_ignore_ascii_case("default") {
        "puu:regulasi:pencari".to_string()
    } else {
        ns.to_string()
    }
}

fn http_client(timeout_secs: u64) -> Result<Client, String> {
    Client::builder()
        .timeout(Duration::from_secs(timeout_secs))
        .no_proxy()
        .build()
        .map_err(|e| scrub(&e.to_string()))
}

fn synthesize_with_llm(
    system_prompt: &str,
    user_prompt: &str,
    preferred_model: &str,
) -> Result<(String, String, String), String> {
    // 1. Try Groq if GROQ_API_KEY is configured
    let groq_key = env_or("GROQ_API_KEY", "");
    if !groq_key.is_empty() {
        let model = if preferred_model.is_empty() {
            "qwen/qwen3-32b"
        } else {
            preferred_model
        };
        if let Ok(client) = http_client(45) {
            let resp = client
                .post("https://api.groq.com/openai/v1/chat/completions")
                .bearer_auth(&groq_key)
                .json(&json!({
                    "model": model,
                    "messages": [
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt},
                    ],
                    "temperature": 0.2,
                }))
                .send();
            if let Ok(r) = resp
                && r.status().is_success()
                && let Ok(val) = r.json::<Value>()
                && let Some(content) = val["choices"][0]["message"]["content"].as_str()
            {
                return Ok((content.to_string(), "groq".to_string(), model.to_string()));
            }
        }
    }

    // 2. Try local Ollama
    let ollama_url = env_or("OLLAMA_URL", "http://127.0.0.1:11434");
    let ollama_model = env_or("OLLAMA_MODEL", "qwen2.5:7b");
    if let Ok(client) = http_client(45) {
        let resp = client
            .post(format!("{}/api/chat", ollama_url.trim_end_matches('/')))
            .json(&json!({
                "model": ollama_model,
                "stream": false,
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
            }))
            .send();
        if let Ok(r) = resp
            && r.status().is_success()
            && let Ok(val) = r.json::<Value>()
            && let Some(content) = val["message"]["content"].as_str()
        {
            return Ok((content.to_string(), "ollama".to_string(), ollama_model));
        }
    }

    Err("Tidak ada penyedia LLM aktif (Groq/Ollama tidak tersedia).".to_string())
}

fn search_searxng(query: &str, num_results: usize) -> Vec<Value> {
    let searx_url = env_or("SEARXNG_URL", "http://127.0.0.1:8888");
    let Ok(client) = http_client(15) else {
        return Vec::new();
    };
    let Ok(resp) = client
        .get(format!("{}/search", searx_url.trim_end_matches('/')))
        .query(&[("q", query), ("format", "json")])
        .send()
    else {
        return Vec::new();
    };
    if !resp.status().is_success() {
        return Vec::new();
    }
    let Ok(val) = resp.json::<Value>() else {
        return Vec::new();
    };
    val.get("results")
        .and_then(Value::as_array)
        .map(|arr| {
            arr.iter()
                .take(num_results)
                .map(|item| {
                    json!({
                        "title": item.get("title").and_then(Value::as_str).unwrap_or(""),
                        "url": item.get("url").and_then(Value::as_str).unwrap_or(""),
                        "snippet": item.get("content").and_then(Value::as_str).unwrap_or(""),
                        "engine": "searxng",
                    })
                })
                .collect()
        })
        .unwrap_or_default()
}

fn read_text_from_file_if_path(candidate: &str) -> (String, String) {
    let cleaned = candidate.trim();
    if cleaned.is_empty() || cleaned.len() > 500 || cleaned.contains('\n') {
        return (cleaned.to_string(), String::new());
    }
    let ws = workspace_root();
    let cand_path = Path::new(cleaned);
    let mut target: Option<PathBuf> = None;

    if cand_path.is_absolute() {
        if let Ok(p) = resolve_legal_read_path(cleaned)
            && p.is_file()
        {
            target = Some(p);
        }
    } else {
        for base in [
            ws.clone(),
            ws.join("storage").join("librechat").join("uploads"),
            ws.join("workspace"),
        ] {
            let joined = base.join(cleaned);
            if let Ok(p) = resolve_legal_read_path(&joined.to_string_lossy())
                && p.is_file()
            {
                target = Some(p);
                break;
            }
        }
    }

    let Some(path) = target else {
        return (candidate.to_string(), String::new());
    };
    let ext = path
        .extension()
        .and_then(|s| s.to_str())
        .map(str::to_ascii_lowercase)
        .unwrap_or_default();
    let stem = path
        .file_stem()
        .and_then(|s| s.to_str())
        .unwrap_or("")
        .to_string();

    match ext.as_str() {
        "txt" | "md" | "json" => {
            if let Ok(txt) = fs::read_to_string(&path) {
                return (txt, stem);
            }
        }
        "docx" => {
            if let Ok(txt) = extract_docx_text(&path) {
                return (txt, stem);
            }
        }
        "pdf" => {
            if let Ok(txt) = extract_pdf_text(&path) {
                return (txt, stem);
            }
        }
        _ => {}
    }
    (candidate.to_string(), String::new())
}

// --- 1. legal_evaluate_bphn_6d ----------------------------------------------

pub fn legal_evaluate_bphn_6d(args: &Value) -> ToolOutcome {
    let raw_text = args
        .get("text")
        .or_else(|| args.get("naskah_text"))
        .and_then(Value::as_str)
        .unwrap_or("")
        .trim();
    let (extracted, detected_title) = read_text_from_file_if_path(raw_text);
    if extracted.trim().is_empty() {
        return ToolOutcome::failure(
            "Teks peraturan ('text' atau 'naskah_text') wajib diisi atau merujuk ke berkas yang valid.",
            "invalid_params",
        );
    }

    let mut title = args
        .get("title")
        .and_then(Value::as_str)
        .unwrap_or("")
        .trim()
        .to_string();
    if title.is_empty() || title == "Evaluasi Peraturan Perundang-undangan (Pedoman BPHN)" {
        if !detected_title.is_empty() {
            title = format!("Evaluasi 6 Dimensi BPHN — {detected_title}");
        } else {
            let first = extracted
                .lines()
                .next()
                .unwrap_or("")
                .chars()
                .take(80)
                .collect::<String>()
                .trim_matches(|c: char| c == '#' || c.is_whitespace())
                .to_string();
            title = if first.is_empty() {
                "Evaluasi Yuridis 6 Dimensi BPHN".to_string()
            } else {
                first
            };
        }
    }

    let metadata = args
        .get("metadata")
        .filter(|v| v.is_object())
        .cloned()
        .unwrap_or_else(|| json!({}));
    let context_notes = args
        .get("context_notes")
        .and_then(Value::as_str)
        .unwrap_or("")
        .trim();

    let system_prompt = "Anda adalah Evaluator Peraturan Perundang-undangan BPHN Kemenkumham RI sesuai Pedoman No. PHN-HN.01.03-07 Tahun 2020. Lakukan evaluasi 6 Dimensi (Pancasila, Ketepatan Jenis PUU, Potensi Disharmoni Regulasi, Kejelasan Rumusan & Terminologi, Efektivitas Pelaksanaan & Kelembagaan, Dampak Sosial Ekonomi & Anggaran) dan berikan rekomendasi final: PERTAHANKAN / UBAH / CABUT.";
    let snippet: String = extracted.chars().take(12000).collect();
    let user_prompt = format!(
        "Judul: {title}\nMetadata: {metadata}\nCatatan Konteks: {context_notes}\n\nNaskah:\n{snippet}"
    );

    match synthesize_with_llm(system_prompt, &user_prompt, "") {
        Ok((analysis_md, provider, model)) => ToolOutcome::success(json!({
            "title": title,
            "analysis_version": "6D-v2.0-BPHN-PHN.01.03-07",
            "provider": provider,
            "model": model,
            "metadata": metadata,
            "analysis_markdown": analysis_md,
            "canvas_artifact": {
                "type": "markdown",
                "title": format!("Hasil Evaluasi 6 Dimensi BPHN — {title}"),
                "content": analysis_md,
            },
        })),
        Err(err) => ToolOutcome::failure(scrub(&err), "synthesis_error")
            .with_context(json!({"title": title, "version": "6D-v2.0-BPHN-PHN.01.03-07"})),
    }
}

// --- 2. vane_search ---------------------------------------------------------

pub fn vane_search(args: &Value) -> ToolOutcome {
    let query = args
        .get("query")
        .and_then(Value::as_str)
        .unwrap_or("")
        .trim();
    if query.is_empty() {
        return ToolOutcome::failure("Parameter 'query' wajib diisi.", "invalid_params");
    }
    let mut num_results = args
        .get("num_results")
        .and_then(Value::as_i64)
        .unwrap_or(8)
        .clamp(1, 20) as usize;
    let mode = args
        .get("mode")
        .and_then(Value::as_str)
        .unwrap_or("balanced")
        .trim()
        .to_ascii_lowercase();
    if mode == "speed" {
        num_results = num_results.min(5);
    } else if mode == "quality" {
        num_results = num_results.max(10);
    }

    let sources = search_searxng(query, num_results);
    let sys_prompt = args
        .get("system_prompt")
        .and_then(Value::as_str)
        .unwrap_or("Anda adalah asisten riset hukum Indonesia. Jawab berdasarkan sumber terpercaya dengan sitasi.");
    let src_ctx: String = sources
        .iter()
        .enumerate()
        .map(|(i, s)| {
            format!(
                "[{}] {} ({})\n{}",
                i + 1,
                s["title"].as_str().unwrap_or(""),
                s["url"].as_str().unwrap_or(""),
                s["snippet"].as_str().unwrap_or("")
            )
        })
        .collect::<Vec<_>>()
        .join("\n\n");
    let user_prompt = format!("Pertanyaan: {query}\n\nSumber:\n{src_ctx}");

    match synthesize_with_llm(sys_prompt, &user_prompt, "qwen/qwen3.6-27b") {
        Ok((answer, provider, model)) => ToolOutcome::success(json!({
            "success": true,
            "query": query,
            "mode": mode,
            "answer": answer,
            "sources": sources,
            "provider": provider,
            "model_used": model,
        })),
        Err(err) => ToolOutcome::failure(
            format!("Gagal melakukan pencarian riset: {}", scrub(&err)),
            "vane_error",
        ),
    }
}

// --- 3. vane_legal_search ---------------------------------------------------

pub fn vane_legal_search(args: &Value) -> ToolOutcome {
    let query = args
        .get("query")
        .and_then(Value::as_str)
        .unwrap_or("")
        .trim();
    if query.is_empty() {
        return ToolOutcome::failure("Parameter 'query' wajib diisi.", "invalid_params");
    }
    let regulation = args
        .get("regulation")
        .and_then(Value::as_str)
        .unwrap_or("UU 23/2014")
        .trim();
    let num_results = args
        .get("num_results")
        .and_then(Value::as_i64)
        .unwrap_or(10)
        .clamp(1, 20) as usize;

    let sources = search_searxng(&format!("{query} {regulation}"), num_results);
    let sys_prompt = format!(
        "Anda adalah ahli hukum tata negara dan perundang-undangan Indonesia yang spesialis dalam {regulation}. Jangan mengarang nomor pasal atau judul UU yang tidak tertulis di sumber."
    );
    let src_ctx: String = sources
        .iter()
        .enumerate()
        .map(|(i, s)| {
            format!(
                "[{}] {} ({})\n{}",
                i + 1,
                s["title"].as_str().unwrap_or(""),
                s["url"].as_str().unwrap_or(""),
                s["snippet"].as_str().unwrap_or("")
            )
        })
        .collect::<Vec<_>>()
        .join("\n\n");

    match synthesize_with_llm(
        &sys_prompt,
        &format!("Pertanyaan: {query} ({regulation})\n\nSumber:\n{src_ctx}"),
        "qwen/qwen3.6-27b",
    ) {
        Ok((answer, provider, model)) => ToolOutcome::success(json!({
            "success": true,
            "query": query,
            "regulation": regulation,
            "local_db_matches": 0,
            "answer": answer,
            "sources": sources,
            "provider": provider,
            "model_used": model,
        })),
        Err(err) => ToolOutcome::failure(
            format!("Gagal melakukan riset hukum: {}", scrub(&err)),
            "vane_legal_error",
        ),
    }
}

// --- 4. vane_deep_research --------------------------------------------------

pub fn vane_deep_research(args: &Value) -> ToolOutcome {
    let query = args
        .get("query")
        .or_else(|| args.get("main_query"))
        .and_then(Value::as_str)
        .unwrap_or("")
        .trim();
    if query.is_empty() {
        return ToolOutcome::failure("Parameter 'query' wajib diisi.", "invalid_params");
    }
    let namespace = normalize_research_namespace(args.get("namespace").and_then(Value::as_str));
    let mut all_queries = vec![query.to_string()];
    if let Some(subs) = args.get("sub_queries").and_then(Value::as_array) {
        for s in subs.iter().take(3) {
            if let Some(st) = s.as_str()
                && !st.trim().is_empty()
            {
                all_queries.push(st.trim().to_string());
            }
        }
    } else {
        all_queries.push(format!("dasar hukum {query}"));
        all_queries.push(format!("implementasi regulasi {query}"));
        all_queries.push(format!("analisis kewenangan {query}"));
    }

    let mut sections = Vec::new();
    let mut all_sources: HashMap<String, Value> = HashMap::new();

    for q in &all_queries {
        let srcs = search_searxng(q, 6);
        let ctx: String = srcs
            .iter()
            .map(|s| {
                format!(
                    "- {} ({}): {}",
                    s["title"].as_str().unwrap_or(""),
                    s["url"].as_str().unwrap_or(""),
                    s["snippet"].as_str().unwrap_or("")
                )
            })
            .collect::<Vec<_>>()
            .join("\n");
        if let Ok((ans, _, model)) = synthesize_with_llm(
            "Anda adalah peneliti hukum Indonesia. Ringkas temuan berdasarkan sumber.",
            &format!("Topik: {q}\n\n{ctx}"),
            "qwen/qwen3.6-27b",
        ) {
            sections.push(json!({
                "query": q,
                "answer": ans,
                "model": model,
            }));
            for s in srcs {
                if let Some(u) = s.get("url").and_then(Value::as_str)
                    && !u.is_empty()
                {
                    all_sources.entry(u.to_string()).or_insert(s);
                }
            }
        }
    }

    if sections.is_empty() {
        return ToolOutcome::failure(
            "Seluruh sub-kueri riset mendalam tidak menghasilkan respons.",
            "vane_empty",
        );
    }

    let summary = sections
        .iter()
        .map(|s| {
            format!(
                "### {}\n{}",
                s["query"].as_str().unwrap_or(""),
                s["answer"].as_str().unwrap_or("")
            )
        })
        .collect::<Vec<_>>()
        .join("\n\n");
    let sources_vec: Vec<Value> = all_sources.into_values().collect();
    let total_sources = sources_vec.len();

    ToolOutcome::success(json!({
        "main_query": query,
        "summary": summary,
        "sections": sections,
        "all_sources": sources_vec,
        "total_sources": total_sources,
        "namespace": namespace,
        "saved_to_kb": false,
        "kb_result": Value::Null,
    }))
}

// --- 5. vane_scrape_url -----------------------------------------------------

pub fn vane_scrape_url(args: &Value) -> ToolOutcome {
    let url = args.get("url").and_then(Value::as_str).unwrap_or("").trim();
    if url.is_empty() || (!url.starts_with("http://") && !url.starts_with("https://")) {
        return ToolOutcome::failure(
            "Parameter 'url' wajib berupa tautan http/https yang valid.",
            "invalid_params",
        );
    }
    let timeout = args
        .get("timeout")
        .and_then(Value::as_i64)
        .unwrap_or(15)
        .clamp(1, 60) as u64;
    let crawler_url = env_or("RUST_CRAWLER_URL", "http://127.0.0.1:8110");
    let client = match http_client(timeout + 5) {
        Ok(c) => c,
        Err(e) => return ToolOutcome::failure(e, "vane_scrape_error"),
    };
    let resp = client
        .post(format!("{}/v1/scrape", crawler_url.trim_end_matches('/')))
        .json(&json!({"url": url, "timeout_secs": timeout, "max_chars": 24000}))
        .send();

    match resp {
        Ok(r) => {
            let status = r.status().as_u16();
            let val: Value = r.json().unwrap_or_else(|_| json!({}));
            if status == 200 {
                let md = val.get("markdown").and_then(Value::as_str).unwrap_or("");
                ToolOutcome::success(json!({
                    "success": true,
                    "url": url,
                    "markdown": md,
                    "char_count": md.chars().count(),
                    "engine": "rust-crawler",
                }))
            } else {
                let err = val
                    .get("error")
                    .and_then(Value::as_str)
                    .unwrap_or("Gagal mengekstrak URL.");
                ToolOutcome::failure(scrub(err), "scrape_failed")
            }
        }
        Err(e) => ToolOutcome::failure(
            format!("Gagal mengekstrak URL: {}", scrub(&e.to_string())),
            "scrape_failed",
        ),
    }
}

// --- 6. vane_7pillars_analyze -----------------------------------------------

pub fn vane_7pillars_analyze(args: &Value) -> ToolOutcome {
    let mut title = args
        .get("title")
        .and_then(Value::as_str)
        .unwrap_or("")
        .trim()
        .to_string();
    let draft = args
        .get("draft_content")
        .or_else(|| args.get("text"))
        .and_then(Value::as_str)
        .unwrap_or("")
        .trim();
    if title.is_empty() && draft.is_empty() {
        return ToolOutcome::failure(
            "Parameter 'title' atau 'draft_content' wajib diisi.",
            "invalid_params",
        );
    }
    if title.is_empty() {
        let first = draft
            .lines()
            .next()
            .unwrap_or("")
            .chars()
            .take(80)
            .collect::<String>()
            .trim_matches(|c: char| c == '#' || c.is_whitespace())
            .to_string();
        title = if first.is_empty() {
            "Evaluasi 7 Pilar DIM v2.0".to_string()
        } else {
            first
        };
    }

    let context_notes = args
        .get("context")
        .or_else(|| args.get("context_notes"))
        .and_then(Value::as_str)
        .unwrap_or("")
        .trim();
    let metadata = args
        .get("metadata")
        .filter(|v| v.is_object())
        .cloned()
        .unwrap_or_else(|| json!({}));
    let namespace = normalize_research_namespace(args.get("namespace").and_then(Value::as_str));

    let sys_prompt = "Anda adalah analis regulasi Ditjen Bangda Kemendagri. Evaluasi draf menggunakan kerangka 7 Pilar DIM v2.0 (Kewenangan UU 23/2014, Kelembagaan OPD, Hierarki UU 12/2011, SDM/PPNS, Finansial UU HKPD 1/2022, Sarpras SPBE, Prosedur/SPM) dan Matriks Disposisi 6 Kode (APPROVED, PARKING_LOT, ENCLAVE, ALTERNATIVE_VEHICLE, OUT_OF_SCOPE, FUTURE_AGENDA).";
    let snippet: String = draft.chars().take(12000).collect();
    let user_prompt = format!(
        "Judul: {title}\nMetadata: {metadata}\nKonteks: {context_notes}\n\nDraf:\n{snippet}"
    );

    match synthesize_with_llm(sys_prompt, &user_prompt, "") {
        Ok((analysis, provider, model)) => ToolOutcome::success(json!({
            "success": true,
            "title": title,
            "provider": provider,
            "model_used": model,
            "analysis_7pillars": analysis,
            "namespace": namespace,
            "saved_to_kb": false,
        })),
        Err(err) => ToolOutcome::failure(
            format!("Gagal melakukan analisis 7 Pilar: {}", scrub(&err)),
            "vane_7pillars_error",
        ),
    }
}
