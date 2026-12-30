//! Tool verifikasi & analisis hukum murni modul `legal`:
//! - `legal_verify_jurisdiction`
//! - `legal_verify_hierarchy`
//! - `legal_harmonization_matrix`
//! - `legal_opinion_irac`

use std::sync::OnceLock;

use regex::{Regex, RegexBuilder};
use serde_json::{Value, json};

use crate::outcome::ToolOutcome;

// --- 1. legal_verify_jurisdiction -------------------------------------------

struct UrusanSpec {
    key: &'static str,
    leading_kl: &'static str,
    co_kl: &'static [&'static str],
    legal_basis: &'static str,
}

const URUSAN_KL_MAP: &[UrusanSpec] = &[
    UrusanSpec {
        key: "pendidikan",
        leading_kl: "Kemendikbudristek",
        co_kl: &["Kemendagri (Pemda)", "Kemenag"],
        legal_basis: "UU 23/2014 Lampiran Urusan Pendidikan",
    },
    UrusanSpec {
        key: "kesehatan",
        leading_kl: "Kemenkes",
        co_kl: &["Kemendagri (Pemda)", "BPOM"],
        legal_basis: "UU 23/2014 Lampiran Urusan Kesehatan",
    },
    UrusanSpec {
        key: "pekerjaan_umum",
        leading_kl: "PUPR",
        co_kl: &["Kemendagri (Pemda)", "KLHK"],
        legal_basis: "UU 23/2014 Lampiran Urusan PU",
    },
    UrusanSpec {
        key: "perumahan",
        leading_kl: "Kemenpera / PUPR",
        co_kl: &["Kemendagri (Pemda)", "BPN"],
        legal_basis: "UU 23/2014 Lampiran Urusan Perumahan",
    },
    UrusanSpec {
        key: "pemberdayaan_masyarakat_desa",
        leading_kl: "Kemendesa PDTT",
        co_kl: &["Kemendagri", "Kemenkeu (DAD/ADD)"],
        legal_basis: "UU 6/2014 tentang Desa; UU 23/2014",
    },
    UrusanSpec {
        key: "lingkungan_hidup",
        leading_kl: "KLHK",
        co_kl: &["Kemendagri (Pemda)", "KKP"],
        legal_basis: "UU 23/2014 Lampiran Urusan LH; UU 32/2009",
    },
    UrusanSpec {
        key: "ketenteraman_ketertiban_perlindungan",
        leading_kl: "Kemendagri",
        co_kl: &["Polri", "BNPB"],
        legal_basis: "UU 23/2014 Lampiran Trantibumlinmas",
    },
    UrusanSpec {
        key: "keuangan_daerah",
        leading_kl: "Kemenkeu",
        co_kl: &["Kemendagri", "BPKP"],
        legal_basis: "UU 1/2022 HKPD; UU 17/2003",
    },
];

pub fn legal_verify_jurisdiction(args: &Value) -> ToolOutcome {
    let text = args
        .get("text")
        .or_else(|| args.get("regulation_text"))
        .and_then(Value::as_str)
        .unwrap_or("")
        .trim();
    if text.is_empty() {
        return ToolOutcome::failure(
            "Teks regulasi ('text' atau 'regulation_text') wajib diisi.",
            "invalid_params",
        );
    }

    let primary_kl = args
        .get("primary_kl")
        .or_else(|| args.get("tingkat_pemerintahan"))
        .and_then(Value::as_str)
        .unwrap_or("KEMENDAGRI")
        .trim()
        .to_ascii_uppercase();
    let instrument_type = args
        .get("instrument_type")
        .and_then(Value::as_str)
        .unwrap_or("PERDA_KABKOTA")
        .trim()
        .to_ascii_uppercase();
    let generate_skb = args
        .get("generate_skb")
        .and_then(Value::as_bool)
        .unwrap_or(false);

    let text_lower = text.to_ascii_lowercase();
    let primary_lower = primary_kl.to_ascii_lowercase();
    let mut touched_urusan = Vec::new();
    let mut overlaps = Vec::new();

    for u in URUSAN_KL_MAP {
        let kw_space = u.key.replace('_', " ");
        let kw_flat = u.key.replace('_', "");
        if text_lower.contains(&kw_space) || text_lower.contains(&kw_flat) {
            touched_urusan.push(u.key);
            let leading_low = u.leading_kl.to_ascii_lowercase();
            if !leading_low.contains(&primary_lower) && !primary_lower.contains(&leading_low) {
                overlaps.push(json!({
                    "urusan": u.key,
                    "leading_kl": u.leading_kl,
                    "co_kl": u.co_kl,
                    "legal_basis": u.legal_basis,
                    "recommendation": format!(
                        "Koordinasikan atau bentuk SKB dengan {} untuk urusan {}.",
                        u.leading_kl, kw_space
                    ),
                }));
            }
        }
    }

    let has_overlap = !overlaps.is_empty();
    let mut result = json!({
        "success": true,
        "primary_kl": primary_kl,
        "instrument_type": instrument_type,
        "portfolio_analysis": {
            "primary_kl": primary_kl,
            "instrument_type": instrument_type,
            "touched_urusan": touched_urusan,
            "overlap_count": overlaps.len(),
            "has_overlap": has_overlap,
            "overlap_findings": overlaps,
            "status": if has_overlap { "IRISAN_KEWENANGAN_TERDETEKSI" } else { "SESUAI_PORTOFOLIO" },
        }
    });

    if generate_skb
        && let Some(kl_list) = args.get("skb_participating_kl").and_then(Value::as_array)
        && !kl_list.is_empty()
    {
        let title = args
            .get("skb_title")
            .and_then(Value::as_str)
            .unwrap_or("Peraturan Bersama");
        let kl_names: Vec<String> = kl_list
            .iter()
            .filter_map(Value::as_str)
            .map(str::to_string)
            .collect();
        result["skb_framework"] = json!({
            "title": format!("Peraturan Bersama {}", kl_names.join(" dan ")),
            "regulation_title": title,
            "subject_matter": format!("Koordinasi Penyelenggaraan Urusan {primary_kl}"),
            "participating_kl": kl_names,
            "sections": [
                "Konsiderans Menimbang & Mengingat (UU 39/2008, UU 23/2014)",
                "Ruang Lingkup & Pembagian Kewenangan",
                "Mekanisme Koordinasi & Pelaporan",
                "Ketentuan Penutup"
            ],
        });
    }

    ToolOutcome::success(result)
}

// --- 2. legal_verify_hierarchy ----------------------------------------------

fn mengingat_re() -> &'static Regex {
    static RE: OnceLock<Regex> = OnceLock::new();
    RE.get_or_init(|| {
        Regex::new(r"(?im)(?:UU|PP|Perpres|Permendagri|Perda)\s+(?:No\.?\s*)?\d+\s+Tahun\s+\d{4}")
            .expect("mengingat regex")
    })
}

pub fn legal_verify_hierarchy(args: &Value) -> ToolOutcome {
    let text = args
        .get("text")
        .or_else(|| args.get("regulation_text"))
        .and_then(Value::as_str)
        .unwrap_or("")
        .trim();
    if text.is_empty() {
        return ToolOutcome::failure(
            "Teks regulasi ('text' atau 'regulation_text') wajib diisi.",
            "invalid_params",
        );
    }

    let raw_type = args
        .get("jenis_peraturan")
        .or_else(|| args.get("instrument_type"))
        .and_then(Value::as_str)
        .unwrap_or("PERDA_KABKOTA")
        .trim()
        .to_ascii_uppercase();

    let (instrument_type, level_hierarki) = if raw_type.contains("KAB") || raw_type == "PERDA" {
        ("PERDA_KABKOTA".to_string(), 7i64)
    } else if raw_type.contains("PROV") {
        ("PERDA_PROVINSI".to_string(), 6i64)
    } else if raw_type.contains("PERKADA")
        || raw_type.contains("PERBUP")
        || raw_type.contains("PERWALI")
    {
        ("PERKADA_KABKOTA".to_string(), 8i64)
    } else {
        let lvl = args
            .get("level_hierarki")
            .and_then(Value::as_i64)
            .unwrap_or(7);
        (raw_type, lvl)
    };

    let title = args
        .get("title")
        .and_then(Value::as_str)
        .map(str::to_string)
        .unwrap_or_else(|| format!("Rancangan {instrument_type}"));

    let lower = text.to_ascii_lowercase();
    let mut violations = Vec::new();
    let mut warnings = Vec::new();
    let mut score = 100i64;

    let is_local = instrument_type.contains("PERDA") || instrument_type.contains("PERKADA");
    if is_local
        && (lower.contains("urusan pertahanan")
            || lower.contains("politik luar negeri")
            || lower.contains("moneter dan fiskal")
            || lower.contains("yustisi"))
    {
        violations.push("Potensi ultra vires: menyinggung urusan pemerintahan absolut pusat (Pasal 10 UU 23/2014).");
        score -= 40;
    }

    if instrument_type.contains("PERKADA")
        && (lower.contains("pidana") || lower.contains("kurungan"))
    {
        violations.push("Perkada tidak berwenang memuat ketentuan sanksi pidana/kurungan (Pasal 15 UU 12/2011).");
        score -= 35;
    }

    let citations: Vec<String> = mengingat_re()
        .find_iter(text)
        .map(|m| m.as_str().to_string())
        .collect();
    if citations.is_empty() {
        warnings
            .push("Belum terdeteksi rujukan dasar hukum eksplisit (UU/PP/Perpres) pada naskah.");
        score -= 10;
    }

    let is_valid = violations.is_empty();
    let score = score.max(0);

    ToolOutcome::success(json!({
        "instrument_type": instrument_type,
        "level_hierarki": level_hierarki,
        "hierarchy_audit": {
            "overall_valid": is_valid,
            "instrument_classification": {
                "title": title,
                "declared_type": instrument_type,
                "level_hierarki": level_hierarki,
            },
            "hierarchy_validation": {
                "is_valid": is_valid,
                "score": score,
                "violations": violations,
                "warnings": warnings,
                "citations_detected": citations,
            },
            "vertical_conflict": Value::Null,
            "pilar_3_score": score,
            "verdict": if is_valid { "VALID ✅" } else { "PERLU PERBAIKAN ⚠️" },
        }
    }))
}

// --- 3. legal_harmonization_matrix ------------------------------------------

fn pasal_split_re() -> &'static Regex {
    static RE: OnceLock<Regex> = OnceLock::new();
    RE.get_or_init(|| Regex::new(r"Pasal\s+\d+").expect("pasal split regex"))
}

fn tahun_re() -> &'static Regex {
    static RE: OnceLock<Regex> = OnceLock::new();
    RE.get_or_init(|| Regex::new(r"(?i)\d+\s+tahun").expect("tahun regex"))
}

pub fn legal_harmonization_matrix(args: &Value) -> ToolOutcome {
    let text = args
        .get("rancangan_text")
        .or_else(|| args.get("text"))
        .and_then(Value::as_str)
        .unwrap_or("")
        .trim();
    if text.is_empty() {
        return ToolOutcome::failure(
            "Naskah rancangan ('rancangan_text' atau 'text') wajib diisi.",
            "invalid_params",
        );
    }
    let jenis_peraturan = args
        .get("jenis_peraturan")
        .and_then(Value::as_str)
        .unwrap_or("PERDA")
        .trim()
        .to_ascii_uppercase();

    let matches: Vec<_> = pasal_split_re().find_iter(text).collect();
    let mut articles: Vec<(String, String)> = Vec::new();
    if matches.is_empty() {
        articles.push(("Pasal 1".to_string(), text.to_string()));
    } else {
        for (idx, m) in matches.iter().enumerate() {
            let ref_name = m.as_str().to_string();
            let end = if idx + 1 < matches.len() {
                matches[idx + 1].start()
            } else {
                text.len()
            };
            let body = text[m.end()..end].trim();
            articles.push((ref_name.clone(), format!("{ref_name}\n{body}")));
        }
    }

    let ambiguous_terms = [
        "diupayakan",
        "diharapkan",
        "seyogianya",
        "sebaiknya",
        "diusahakan",
    ];
    let deontic_mods = ["wajib", "harus", "dilarang", "dapat", "berwenang", "adalah"];

    let mut compliant_count = 0usize;
    let mut has_rejected = false;
    let mut has_sanksi_violation = false;
    let mut md_lines = vec![
        format!("# Matriks E-Harmonisasi — Rancangan {jenis_peraturan}"),
        String::new(),
        "| No | Pasal | Rumusan Rancangan | Catatan Harmonisasi & Regulasi Terkait | Rumusan Rekomendasi | Status |".to_string(),
        "|---:|---|---|---|---|---|".to_string(),
    ];

    for (i, (ref_name, art_text)) in articles.iter().enumerate() {
        let lower = art_text.to_ascii_lowercase();
        let mut catatan = Vec::new();
        let mut rekomendasi = art_text.clone();
        let mut status = "SESUAI";
        let mut reg_terkait = "UU No. 23 Tahun 2014 tentang Pemerintahan Daerah";

        let found_ambig: Vec<&str> = ambiguous_terms
            .iter()
            .copied()
            .filter(|w| lower.contains(w))
            .collect();
        if !found_ambig.is_empty() {
            status = "PERLU_REVISI";
            catatan.push(format!(
                "Ditemukan frasa non-normatif: '{}' yang dilarang Lampiran II UU 12/2011.",
                found_ambig.join(", ")
            ));
            reg_terkait = "Lampiran II UU No. 12 Tahun 2011";
            for w in found_ambig {
                if let Ok(re) = RegexBuilder::new(&format!(r"\b{w}\b"))
                    .case_insensitive(true)
                    .build()
                {
                    rekomendasi = re.replace_all(&rekomendasi, "wajib").into_owned();
                }
            }
        }

        if lower.contains("urusan pertahanan")
            || lower.contains("politik luar negeri")
            || lower.contains("fiskal nasional")
        {
            status = "DITOLAK";
            has_rejected = true;
            catatan.push(
                "Pelanggaran Kewenangan: Memuat urusan pemerintahan absolut pusat yang dilarang diatur Perda."
                    .to_string(),
            );
            reg_terkait = "Pasal 9 ayat (1) dan Pasal 10 UU No. 23 Tahun 2014";
            rekomendasi = "[PASAL DIHAPUS - Di luar kewenangan konkuren daerah]".to_string();
        }

        if (lower.contains("penjara") || lower.contains("kurungan")) && tahun_re().is_match(&lower)
        {
            status = "PERLU_REVISI";
            has_sanksi_violation = true;
            catatan.push(
                "Sanksi pidana melebihi batas maksimal Perda (Maksimal kurungan 6 bulan atau denda Rp 50.000.000)."
                    .to_string(),
            );
            reg_terkait = "Pasal 238 UU No. 23 Tahun 2014";
            rekomendasi = tahun_re()
                .replace_all(&rekomendasi, "paling lama 6 (enam) bulan")
                .into_owned();
        }

        if status == "SESUAI" && !deontic_mods.iter().any(|m| lower.contains(m)) {
            status = "PERLU_REVISI";
            catatan.push(
                "Kaidah Deontik: Rumusan norma belum memuat modalitas hukum yang jelas (suruhan/larangan/kebolehan/wewenang)."
                    .to_string(),
            );
            reg_terkait = "Lampiran II UU No. 12 Tahun 2011";
        }

        let catatan_text = if status == "SESUAI" {
            compliant_count += 1;
            "Telah selaras secara vertikal dengan peraturan yang lebih tinggi dan taat kaidah perancangan."
                .to_string()
        } else {
            catatan.join(" ")
        };

        let draf_esc = art_text.replace('\n', " ").replace('|', "\\|");
        let rec_esc = rekomendasi.trim().replace('\n', " ").replace('|', "\\|");
        let cat_esc = format!("{catatan_text} ({reg_terkait})").replace('|', "\\|");
        md_lines.push(format!(
            "| {} | {} | {} | {} | {} | {} |",
            i + 1,
            ref_name,
            draf_esc,
            cat_esc,
            rec_esc,
            status
        ));
    }

    let total = articles.len();
    let readiness = if total > 0 {
        (compliant_count as f64) / (total as f64) * 100.0
    } else {
        100.0
    };
    let is_cleared = readiness >= 90.0 && !has_rejected;
    let status_label = if is_cleared {
        "🟢 MEMENUHI SYARAT SURAT SELESAI HARMONISASI"
    } else if has_rejected {
        "🔴 DITOLAK / PERLU PERBAIKAN MENDASAR"
    } else {
        "🟡 PERLU PENYEMPURNAAN NORMA"
    };

    ToolOutcome::success(json!({
        "jenis_peraturan": jenis_peraturan,
        "status_harmonisasi": status_label,
        "total_norma_dianalisis": total,
        "readiness_index": readiness,
        "is_cleared": is_cleared,
        "pelanggaran_sanksi_perda": has_sanksi_violation,
        "markdown_report": md_lines.join("\n"),
    }))
}

// --- 4. legal_opinion_irac --------------------------------------------------

pub fn legal_opinion_irac(args: &Value) -> ToolOutcome {
    let case_summary = args
        .get("case_summary")
        .or_else(|| args.get("fakta"))
        .and_then(Value::as_str)
        .unwrap_or("")
        .trim();
    if case_summary.is_empty() {
        return ToolOutcome::failure(
            "Ringkasan kasus ('case_summary' atau 'fakta') wajib diisi.",
            "invalid_params",
        );
    }

    let judul_kasus = args
        .get("judul_kasus")
        .and_then(Value::as_str)
        .unwrap_or("Telaah Yuridis Penyelenggaraan Urusan Pemerintahan");
    let pemohon = args
        .get("pemohon")
        .and_then(Value::as_str)
        .unwrap_or("Pemerintah Daerah");
    let nomor_memo = args
        .get("nomor_memo")
        .and_then(Value::as_str)
        .unwrap_or("MEMO/LO/PUU-BANGDA");
    let jenjang = args
        .get("jenjang")
        .and_then(Value::as_str)
        .unwrap_or("Ahli Madya");

    let low = case_summary.to_ascii_lowercase();
    let level_risiko = if low.contains("korupsi")
        || low.contains("kerugian negara")
        || low.contains("tanpa dasar hukum")
    {
        "TINGGI"
    } else if low.contains("anggaran") || low.contains("apbd") || low.contains("pengadaan") {
        "SEDANG"
    } else {
        "RENDAH"
    };

    let preview: String = case_summary.chars().take(100).collect();
    let kesimpulan = format!(
        "Berdasarkan kerangka IRAC & AUPB (UU 30/2014), tindakan {pemohon} perlu berpedoman pada asas kecermatan, kepastian hukum, dan batas kewenangan UU 23/2014 (risiko tata kelola: {level_risiko})."
    );
    let exec_summary = format!(
        "Telaah Hukum ({jenjang}) atas '{judul_kasus}' bagi {pemohon}. Risiko keuangan/tata kelola: {level_risiko}."
    );

    let md_doc = format!(
        "# LEGAL OPINION (IRAC)\n\
         **Nomor Memo:** {nomor_memo}\n\
         **Pemohon:** {pemohon}\n\
         **Judul:** {judul_kasus}\n\n\
         ## 1. Issue (Isu Hukum)\n\
         Apakah tindakan terkait '{preview}...' telah sesuai dengan kewenangan UU 23/2014 dan AUPB (UU 30/2014)?\n\n\
         ## 2. Rule (Dasar Hukum)\n\
         - UU 23/2014 tentang Pemerintahan Daerah (Pasal 9 s.d. Pasal 18)\n\
         - UU 30/2014 tentang Administrasi Pemerintahan (Pasal 10 AUPB)\n\n\
         ## 3. Analysis (Analisis Yuridis & AUPB)\n\
         {case_summary}\n\n\
         Tingkat risiko tata kelola/keuangan teridentifikasi: **{level_risiko}**.\n\n\
         ## 4. Conclusion (Kesimpulan & Rekomendasi)\n\
         {kesimpulan}\n"
    );

    ToolOutcome::success(json!({
        "nomor_memo": nomor_memo,
        "judul_kasus": judul_kasus,
        "kesimpulan": kesimpulan,
        "level_risiko_keuangan": level_risiko,
        "executive_summary": exec_summary,
        "markdown_document": md_doc,
    }))
}
