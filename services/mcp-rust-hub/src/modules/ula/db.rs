//! Database SQLite (`ula_discovery.db`), register engine, intake, rekap, SLA,
//! validasi pra-kirim, dan discovery status untuk modul `ula`.

use std::fs;
use std::path::PathBuf;
use std::sync::OnceLock;

use chrono::{DateTime, Datelike, Utc};
use regex::Regex;
use rusqlite::{Connection, params, params_from_iter};
use serde_json::{Value, json};
use uuid::Uuid;

use crate::modules::core::pathguard::{
    AccessMode, resolve_safe_path, scrub_sensitive_data, workspace_root,
};
use crate::modules::document::pdftext::extract_pdf_text;
use crate::outcome::ToolOutcome;

pub fn ula_db_path() -> PathBuf {
    if let Ok(p) = std::env::var("ULA_DB_PATH")
        && !p.trim().is_empty()
    {
        return PathBuf::from(p.trim());
    }
    workspace_root()
        .join("storage")
        .join("ula_discovery")
        .join("ula_discovery.db")
}

pub fn get_ula_db() -> Result<Connection, String> {
    let path = ula_db_path();
    if let Some(parent) = path.parent() {
        fs::create_dir_all(parent).map_err(|e| e.to_string())?;
    }
    let conn = Connection::open(&path).map_err(|e| e.to_string())?;
    conn.execute_batch("PRAGMA journal_mode=WAL; PRAGMA busy_timeout=5000;")
        .map_err(|e| e.to_string())?;
    init_schema(&conn)?;
    Ok(conn)
}

fn init_schema(conn: &Connection) -> Result<(), String> {
    conn.execute_batch(
        "
        CREATE TABLE IF NOT EXISTS ula_intake_records (
            intake_id TEXT PRIMARY KEY,
            nomor_resi_sementara TEXT NOT NULL UNIQUE,
            waktu_registrasi_utc TEXT NOT NULL,
            kanal_asal TEXT NOT NULL,
            pengirim TEXT NOT NULL,
            perihal TEXT NOT NULL,
            sifat_surat TEXT NOT NULL DEFAULT 'BIASA',
            lampiran_path TEXT,
            catatan_loket TEXT,
            metadata_terekstrak_json TEXT,
            status_sync_srikandi TEXT NOT NULL DEFAULT 'PENDING_SRIKANDI_UPLOAD',
            unit_tujuan TEXT,
            nomor_agenda_srikandi TEXT,
            kategori_berkas TEXT NOT NULL DEFAULT 'EKSTERNAL',
            updated_at TEXT NOT NULL
        );
        CREATE INDEX IF NOT EXISTS idx_intake_waktu ON ula_intake_records(waktu_registrasi_utc);
        CREATE INDEX IF NOT EXISTS idx_intake_status ON ula_intake_records(status_sync_srikandi);
        CREATE INDEX IF NOT EXISTS idx_intake_unit ON ula_intake_records(unit_tujuan);

        CREATE TABLE IF NOT EXISTS ula_register_sequences (
            tahun INTEGER NOT NULL,
            kategori TEXT NOT NULL,
            unit_kode TEXT NOT NULL,
            last_number INTEGER NOT NULL DEFAULT 0,
            updated_at TEXT NOT NULL,
            PRIMARY KEY (tahun, kategori, unit_kode)
        );
        CREATE INDEX IF NOT EXISTS idx_reg_seq ON ula_register_sequences(tahun, kategori);

        CREATE TABLE IF NOT EXISTS ula_sla_audit_logs (
            audit_id TEXT PRIMARY KEY,
            doc_id TEXT NOT NULL,
            penerima_pic TEXT NOT NULL,
            alasan_eskalasi TEXT NOT NULL,
            approved_by_operator INTEGER NOT NULL DEFAULT 0,
            status TEXT NOT NULL,
            pesan TEXT NOT NULL,
            waktu_utc TEXT NOT NULL
        );
        CREATE INDEX IF NOT EXISTS idx_audit_waktu ON ula_sla_audit_logs(waktu_utc);
        ",
    )
    .map_err(|e| e.to_string())?;
    let _ = conn.execute(
        "ALTER TABLE ula_intake_records ADD COLUMN kategori_berkas TEXT NOT NULL DEFAULT 'EKSTERNAL';",
        [],
    );
    let _ = conn.execute(
        "CREATE INDEX IF NOT EXISTS idx_intake_kategori ON ula_intake_records(kategori_berkas);",
        [],
    );
    Ok(())
}

fn supd_re(pat: &str) -> Regex {
    Regex::new(pat).expect("supd regex")
}

pub fn normalize_directorate_name(unit_input: Option<&str>) -> String {
    let Some(raw) = unit_input.map(str::trim).filter(|s| !s.is_empty()) else {
        return "Sekretariat".to_string();
    };
    let upper = raw.to_ascii_uppercase();
    if supd_re(r"SUPD[\s_\-]*IV").is_match(&upper)
        || upper.contains("SUPD 4")
        || upper.contains("SUPD_4")
    {
        return "SUPD IV".to_string();
    }
    if supd_re(r"SUPD[\s_\-]*III").is_match(&upper)
        || upper.contains("SUPD 3")
        || upper.contains("SUPD_3")
    {
        return "SUPD III".to_string();
    }
    if supd_re(r"SUPD[\s_\-]*II").is_match(&upper)
        || upper.contains("SUPD 2")
        || upper.contains("SUPD_2")
    {
        return "SUPD II".to_string();
    }
    if supd_re(r"SUPD[\s_\-]*I($|[^IVX])").is_match(&upper)
        || upper.contains("SUPD 1")
        || upper.contains("SUPD_1")
    {
        return "SUPD I".to_string();
    }
    if upper.contains("PEIPD") || upper.contains("PERENCANAAN, EVALUASI") {
        return "PEIPD".to_string();
    }
    if [
        "SEKRETARIAT",
        "SETDITJEN",
        "SESDITJEN",
        "BAGIAN UMUM",
        "KEUANGAN",
        "KEPEGAWAIAN",
        "PERENCANAAN",
    ]
    .iter()
    .any(|k| upper.contains(k))
    {
        return "Sekretariat".to_string();
    }
    if upper.contains("PUU") || upper.contains("HUKUM") {
        return "Subdit PUU".to_string();
    }
    let cleaned: String = raw
        .chars()
        .filter(|c| c.is_ascii_alphanumeric() || c.is_ascii_whitespace())
        .collect::<String>()
        .trim()
        .to_string();
    if cleaned.is_empty() {
        "Sekretariat".to_string()
    } else {
        cleaned
    }
}

pub fn allocate_register_number(
    conn: &Connection,
    kategori: &str,
    unit_input: Option<&str>,
    tahun: i32,
) -> Result<(i64, String, String), String> {
    let kat = if kategori.trim().eq_ignore_ascii_case("INTERNAL") {
        "INTERNAL"
    } else {
        "EKSTERNAL"
    };
    let unit_kode = if kat == "EKSTERNAL" {
        "L".to_string()
    } else {
        normalize_directorate_name(unit_input)
    };
    let now_iso = Utc::now().to_rfc3339();
    let seq: i64 = conn
        .query_row(
            "INSERT INTO ula_register_sequences (tahun, kategori, unit_kode, last_number, updated_at)
             VALUES (?1, ?2, ?3, 1, ?4)
             ON CONFLICT(tahun, kategori, unit_kode) DO UPDATE SET
               last_number = last_number + 1,
               updated_at = excluded.updated_at
             RETURNING last_number",
            params![tahun, kat, unit_kode, now_iso],
            |r| r.get(0),
        )
        .map_err(|e| e.to_string())?;
    let formatted = if kat == "EKSTERNAL" {
        format!("{seq:04}/L/{tahun}")
    } else {
        format!("{seq:04}/{unit_kode}/Bangda/{tahun}")
    };
    Ok((seq, formatted, unit_kode))
}

// --- 1. ula_discovery_get_status --------------------------------------------

pub fn ula_discovery_get_status(args: &Value) -> ToolOutcome {
    let include_details = args
        .get("include_details")
        .and_then(Value::as_bool)
        .unwrap_or(true);
    let path = ula_db_path();
    if !path.is_file() {
        return ToolOutcome::success(json!({
            "database_tersedia": false,
            "pesan": "Database ula_discovery.db belum ditemukan.",
            "total_sesi": 0,
        }));
    }
    let conn = match Connection::open(&path) {
        Ok(c) => c,
        Err(e) => {
            return ToolOutcome::failure(
                format!("Gagal membaca status discovery: {e}"),
                "DB_ERROR",
            );
        }
    };
    let mut stmt = match conn.prepare(
        "SELECT session_id, respondent_jid, respondent_name, status, completed_topics_json, respondent_confirmed, current_topic
         FROM interview_sessions ORDER BY created_at DESC",
    ) {
        Ok(s) => s,
        Err(e) => return ToolOutcome::failure(format!("Gagal membaca status discovery: {e}"), "DB_ERROR"),
    };
    let rows = stmt.query_map([], |r| {
        let sid: String = r.get(0)?;
        let rname: Option<String> = r.get(2)?;
        let status: Option<String> = r.get(3)?;
        let topics_json: Option<String> = r.get(4)?;
        let confirmed: i64 = r.get::<_, Option<i64>>(5)?.unwrap_or(0);
        let cur_topic: Option<String> = r.get(6)?;
        Ok((sid, rname, status, topics_json, confirmed != 0, cur_topic))
    });
    let Ok(iter) = rows else {
        return ToolOutcome::failure("Gagal membaca status discovery", "DB_ERROR");
    };
    let mut sessions = Vec::new();
    for item in iter.flatten() {
        let mut obj = json!({
            "session_id": item.0,
            "respondent_name": item.1,
            "status": item.2,
            "confirmed": item.4,
            "current_topic": item.5,
        });
        if include_details {
            let completed: Value = item
                .3
                .as_deref()
                .and_then(|s| serde_json::from_str(s).ok())
                .unwrap_or_else(|| json!([]));
            obj["completed_topics"] = completed;
        }
        sessions.push(obj);
    }
    ToolOutcome::success(json!({
        "database_tersedia": true,
        "total_sesi": sessions.len(),
        "sesi_aktif": sessions,
    }))
}

// --- 2. ula_check_klasifikasi_dan_pra_kirim ---------------------------------

fn kode_re() -> &'static Regex {
    static RE: OnceLock<Regex> = OnceLock::new();
    RE.get_or_init(|| Regex::new(r"^[0-9]+(\.[0-9]+)*$").expect("kode regex"))
}

pub fn ula_check_klasifikasi_dan_pra_kirim(args: &Value) -> ToolOutcome {
    let jenis = args
        .get("jenis_naskah")
        .and_then(Value::as_str)
        .unwrap_or("")
        .trim()
        .to_ascii_uppercase();
    let kode = args
        .get("kode_klasifikasi")
        .and_then(Value::as_str)
        .unwrap_or("")
        .trim();
    let unit = args
        .get("unit_pengolah")
        .and_then(Value::as_str)
        .unwrap_or("")
        .trim();
    if jenis.is_empty() {
        return ToolOutcome::failure("Parameter 'jenis_naskah' wajib diisi.", "INVALID_PARAMETER");
    }
    if kode.is_empty() {
        return ToolOutcome::failure(
            "Parameter 'kode_klasifikasi' wajib diisi.",
            "INVALID_PARAMETER",
        );
    }
    let lampiran_len = args
        .get("daftar_lampiran")
        .and_then(Value::as_array)
        .map(Vec::len)
        .unwrap_or(0);
    let perihal = args.get("perihal").and_then(Value::as_str);

    let mut findings = Vec::new();
    if !kode_re().is_match(kode) {
        findings.push(format!(
            "Format kode klasifikasi '{kode}' tidak standar (seharusnya pola angka bertitik, misal 100.4.3)."
        ));
    }
    if let Some(p) = perihal {
        let low = p.to_ascii_lowercase();
        if (low.contains("lampiran") || low.contains("terlampir")) && lampiran_len == 0 {
            findings.push(
                "Perihal menyebutkan adanya berkas lampiran, namun 'daftar_lampiran' kosong."
                    .to_string(),
            );
        }
    }
    let unit_up = unit.to_ascii_uppercase();
    if jenis == "NOTA_DINAS" && unit_up.contains("KEMENTERIAN") && !unit_up.contains("BANGDA") {
        findings.push(
            "Nota Dinas hanya digunakan untuk korespondensi internal lingkup Ditjen / Kementerian."
                .to_string(),
        );
    }

    let checklist_lolos = findings.is_empty();
    ToolOutcome::success(json!({
        "jenis_naskah": jenis,
        "kode_klasifikasi": kode,
        "unit_pengolah": unit,
        "jumlah_lampiran": lampiran_len,
        "checklist_lolos": checklist_lolos,
        "daftar_temuan": findings,
        "butuh_konfirmasi_petugas": !checklist_lolos,
        "rekomendasi": if checklist_lolos {
            "Naskah telah memenuhi parameter kelengkapan pra-kirim."
        } else {
            "Harap tinjau kembali temuan di atas sebelum diajukan ke pimpinan / SRIKANDI."
        },
    }))
}

// --- 3. ula_get_register_status ---------------------------------------------

pub fn ula_get_register_status(args: &Value) -> ToolOutcome {
    let tahun = args
        .get("tahun")
        .and_then(Value::as_i64)
        .map(|y| y as i32)
        .unwrap_or_else(|| Utc::now().year());
    let conn = match get_ula_db() {
        Ok(c) => c,
        Err(e) => return ToolOutcome::failure(e, "DB_ERROR"),
    };
    let mut stmt = match conn.prepare(
        "SELECT tahun, kategori, unit_kode, last_number, updated_at
         FROM ula_register_sequences WHERE tahun = ?1
         ORDER BY kategori ASC, unit_kode ASC",
    ) {
        Ok(s) => s,
        Err(e) => return ToolOutcome::failure(e.to_string(), "DB_ERROR"),
    };
    let rows = stmt.query_map(params![tahun], |r| {
        let t: i32 = r.get(0)?;
        let kat: String = r.get(1)?;
        let uk: String = r.get(2)?;
        let last: i64 = r.get(3)?;
        let upd: String = r.get(4)?;
        let fmt_last = if last <= 0 {
            "-".to_string()
        } else if kat == "EKSTERNAL" {
            format!("{last:04}/L/{t}")
        } else {
            format!("{last:04}/{uk}/Bangda/{t}")
        };
        Ok(json!({
            "tahun": t,
            "kategori": kat,
            "unit_kode": uk,
            "terakhir_nomor": last,
            "format_terakhir": fmt_last,
            "updated_at": upd,
        }))
    });
    let summary: Vec<Value> = rows.map(|it| it.flatten().collect()).unwrap_or_default();

    ToolOutcome::success(json!({
        "tahun": tahun,
        "total_buku_register": summary.len(),
        "daftar_register": summary,
    }))
}

// --- 4. ula_generate_daily_rekap --------------------------------------------

pub fn ula_generate_daily_rekap(args: &Value) -> ToolOutcome {
    let tgl = args
        .get("tanggal")
        .and_then(Value::as_str)
        .filter(|s| !s.trim().is_empty())
        .map(str::to_string)
        .unwrap_or_else(|| Utc::now().format("%Y-%m-%d").to_string());
    let unit_filter = args
        .get("unit_filter")
        .and_then(Value::as_str)
        .filter(|s| !s.trim().is_empty())
        .unwrap_or("SEMUA_UNIT");
    let fmt = args
        .get("format_keluaran")
        .and_then(Value::as_str)
        .unwrap_or("MARKDOWN")
        .trim()
        .to_ascii_uppercase();

    let conn = match get_ula_db() {
        Ok(c) => c,
        Err(e) => return ToolOutcome::failure(e, "DB_ERROR"),
    };
    let pattern = format!("{tgl}%");
    let rows: Vec<(String, String)> = if unit_filter == "SEMUA_UNIT" {
        let Ok(mut stmt) = conn.prepare(
            "SELECT kanal_asal, status_sync_srikandi FROM ula_intake_records WHERE waktu_registrasi_utc LIKE ?1",
        ) else {
            return ToolOutcome::failure("Query rekap gagal", "DB_ERROR");
        };
        stmt.query_map(params![pattern], |r| Ok((r.get(0)?, r.get(1)?)))
            .map(|it| it.flatten().collect())
            .unwrap_or_default()
    } else {
        let Ok(mut stmt) = conn.prepare(
            "SELECT kanal_asal, status_sync_srikandi FROM ula_intake_records WHERE waktu_registrasi_utc LIKE ?1 AND unit_tujuan = ?2",
        ) else {
            return ToolOutcome::failure("Query rekap gagal", "DB_ERROR");
        };
        stmt.query_map(params![pattern, unit_filter], |r| {
            Ok((r.get(0)?, r.get(1)?))
        })
        .map(|it| it.flatten().collect())
        .unwrap_or_default()
    };

    let total = rows.len();
    let loket = rows.iter().filter(|(k, _)| k == "FISIK_LOKET").count();
    let wa = rows.iter().filter(|(k, _)| k == "WHATSAPP").count();
    let kurir = rows.iter().filter(|(k, _)| k == "KURIR").count();
    let srikandi = rows.iter().filter(|(k, _)| k == "SRIKANDI").count();
    let pending = rows
        .iter()
        .filter(|(_, s)| s == "PENDING_SRIKANDI_UPLOAD")
        .count();

    let stats = json!({
        "total_masuk_hari_ini": total,
        "surat_masuk_loket_fisik": loket,
        "surat_masuk_whatsapp": wa,
        "surat_masuk_kurir": kurir,
        "surat_masuk_srikandi": srikandi,
        "pending_sync_srikandi": pending,
    });
    let md = format!(
        "# Laporan Rekapitulasi Harian ULA Ditjen Bina Bangda\n\
         **Tanggal:** {tgl} | **Unit:** {unit_filter}\n\n\
         - Total Masuk: **{total}** (Loket: {loket}, WhatsApp: {wa}, Kurir: {kurir}, SRIKANDI: {srikandi})\n\
         - Pending Sync SRIKANDI: **{pending}**\n"
    );

    if fmt == "JSON" {
        ToolOutcome::success(json!({
            "tanggal": tgl,
            "unit_filter": unit_filter,
            "ringkasan_angka": stats,
        }))
    } else {
        ToolOutcome::success(json!({
            "tanggal": tgl,
            "unit_filter": unit_filter,
            "ringkasan_angka": stats,
            "markdown": md,
        }))
    }
}

// --- 5. ula_register_intake -------------------------------------------------

pub fn ula_register_intake(args: &Value) -> ToolOutcome {
    let kanal = args
        .get("kanal_asal")
        .and_then(Value::as_str)
        .unwrap_or("")
        .trim()
        .to_ascii_uppercase();
    let pengirim = args
        .get("pengirim")
        .and_then(Value::as_str)
        .unwrap_or("")
        .trim();
    let perihal = args
        .get("perihal")
        .and_then(Value::as_str)
        .unwrap_or("")
        .trim();
    if kanal.is_empty() || pengirim.is_empty() || perihal.is_empty() {
        return ToolOutcome::failure(
            "Parameter 'kanal_asal', 'pengirim', dan 'perihal' wajib diisi.",
            "INVALID_PARAMETER",
        );
    }
    let sifat = args
        .get("sifat_surat")
        .and_then(Value::as_str)
        .unwrap_or("BIASA")
        .trim()
        .to_ascii_uppercase();
    let kategori = args
        .get("kategori_berkas")
        .and_then(Value::as_str)
        .unwrap_or("EKSTERNAL")
        .trim()
        .to_ascii_uppercase();
    let unit_tujuan = args
        .get("unit_tujuan")
        .and_then(Value::as_str)
        .map(str::trim)
        .filter(|s| !s.is_empty());
    let catatan = args
        .get("catatan_loket")
        .and_then(Value::as_str)
        .map(str::trim);
    let lampiran_raw = args
        .get("lampiran_path")
        .and_then(Value::as_str)
        .map(str::trim)
        .filter(|s| !s.is_empty());

    let mut extracted_text = String::new();
    let mut lampiran_resolved: Option<String> = None;
    if let Some(lp) = lampiran_raw {
        match resolve_safe_path(lp, AccessMode::Read) {
            Ok(p) => {
                lampiran_resolved = Some(p.to_string_lossy().into_owned());
                if p.is_file()
                    && p.extension()
                        .and_then(|s| s.to_str())
                        .is_some_and(|e| e.eq_ignore_ascii_case("pdf"))
                    && let Ok(txt) = extract_pdf_text(&p)
                {
                    extracted_text = txt.chars().take(2000).collect();
                }
            }
            Err(code) => {
                return ToolOutcome::failure(format!("Path lampiran tidak aman ({code})"), code);
            }
        }
    }

    let conn = match get_ula_db() {
        Ok(c) => c,
        Err(e) => return ToolOutcome::failure(e, "DB_ERROR"),
    };
    let tahun = Utc::now().year();
    let (_, resi, unit_kode) = match allocate_register_number(&conn, &kategori, unit_tujuan, tahun)
    {
        Ok(v) => v,
        Err(e) => return ToolOutcome::failure(e, "DB_ERROR"),
    };
    let intake_id = format!(
        "INT-{}",
        Uuid::new_v4().simple().to_string()[..12].to_uppercase()
    );
    let now_iso = Utc::now().to_rfc3339();
    let meta_json = json!({"extracted_preview": scrub_sensitive_data(&extracted_text)}).to_string();

    if let Err(e) = conn.execute(
        "INSERT INTO ula_intake_records (
            intake_id, nomor_resi_sementara, waktu_registrasi_utc, kanal_asal,
            pengirim, perihal, sifat_surat, lampiran_path, catatan_loket,
            metadata_terekstrak_json, status_sync_srikandi, unit_tujuan,
            kategori_berkas, updated_at
        ) VALUES (?1, ?2, ?3, ?4, ?5, ?6, ?7, ?8, ?9, ?10, 'PENDING_SRIKANDI_UPLOAD', ?11, ?12, ?13)",
        params![
            intake_id,
            resi,
            now_iso,
            kanal,
            pengirim,
            perihal,
            sifat,
            lampiran_resolved,
            catatan,
            meta_json,
            unit_tujuan.unwrap_or(&unit_kode),
            kategori,
            now_iso,
        ],
    ) {
        return ToolOutcome::failure(format!("Gagal menyimpan intake: {e}"), "DB_ERROR");
    }

    ToolOutcome::success(json!({
        "success": true,
        "intake_id": intake_id,
        "nomor_resi_sementara": resi,
        "kanal_asal": kanal,
        "kategori_berkas": kategori,
        "unit_kode": unit_kode,
        "status_sync_srikandi": "PENDING_SRIKANDI_UPLOAD",
        "waktu_registrasi_utc": now_iso,
    }))
}

// --- 6. ula_search_intake ---------------------------------------------------

pub fn ula_search_intake(args: &Value) -> ToolOutcome {
    let conn = match get_ula_db() {
        Ok(c) => c,
        Err(e) => return ToolOutcome::failure(e, "DB_ERROR"),
    };
    let status = args
        .get("status")
        .and_then(Value::as_str)
        .map(str::trim)
        .filter(|s| !s.is_empty());
    let kanal = args
        .get("kanal")
        .and_then(Value::as_str)
        .map(str::trim)
        .filter(|s| !s.is_empty());
    let kategori = args
        .get("kategori")
        .and_then(Value::as_str)
        .map(str::trim)
        .filter(|s| !s.is_empty());
    let unit = args
        .get("unit")
        .and_then(Value::as_str)
        .map(str::trim)
        .filter(|s| !s.is_empty());
    let search = args
        .get("search")
        .or_else(|| args.get("query"))
        .and_then(Value::as_str)
        .map(str::trim)
        .filter(|s| !s.is_empty());
    let limit = args
        .get("limit")
        .and_then(Value::as_i64)
        .unwrap_or(50)
        .clamp(1, 200);
    let offset = args
        .get("offset")
        .and_then(Value::as_i64)
        .unwrap_or(0)
        .max(0);

    let mut conds = Vec::new();
    let mut vals: Vec<String> = Vec::new();
    if let Some(s) = status {
        conds.push("status_sync_srikandi = ?");
        vals.push(s.to_ascii_uppercase());
    }
    if let Some(k) = kanal {
        conds.push("kanal_asal = ?");
        vals.push(k.to_ascii_uppercase());
    }
    if let Some(kat) = kategori {
        conds.push("kategori_berkas = ?");
        vals.push(kat.to_ascii_uppercase());
    }
    if let Some(u) = unit {
        conds.push("unit_tujuan = ?");
        vals.push(u.to_string());
    }
    if let Some(q) = search {
        let term = format!("%{q}%");
        conds.push("(pengirim LIKE ? OR perihal LIKE ? OR nomor_resi_sementara LIKE ? OR intake_id LIKE ?)");
        vals.push(term.clone());
        vals.push(term.clone());
        vals.push(term.clone());
        vals.push(term);
    }
    let where_sql = if conds.is_empty() {
        String::new()
    } else {
        format!(" WHERE {}", conds.join(" AND "))
    };
    let count_sql = format!("SELECT COUNT(*) FROM ula_intake_records{where_sql}");
    let total: i64 = conn
        .query_row(&count_sql, params_from_iter(vals.iter()), |r| r.get(0))
        .unwrap_or(0);

    let data_sql = format!(
        "SELECT intake_id, nomor_resi_sementara, waktu_registrasi_utc, kanal_asal,
                pengirim, perihal, sifat_surat, status_sync_srikandi, unit_tujuan,
                nomor_agenda_srikandi, kategori_berkas, updated_at
         FROM ula_intake_records{where_sql}
         ORDER BY waktu_registrasi_utc DESC LIMIT {limit} OFFSET {offset}"
    );
    let mut stmt = match conn.prepare(&data_sql) {
        Ok(s) => s,
        Err(e) => return ToolOutcome::failure(e.to_string(), "DB_ERROR"),
    };
    let items: Vec<Value> = stmt
        .query_map(params_from_iter(vals.iter()), |r| {
            Ok(json!({
                "intake_id": r.get::<_, String>(0)?,
                "nomor_resi_sementara": r.get::<_, String>(1)?,
                "waktu_registrasi_utc": r.get::<_, String>(2)?,
                "kanal_asal": r.get::<_, String>(3)?,
                "pengirim": r.get::<_, String>(4)?,
                "perihal": r.get::<_, String>(5)?,
                "sifat_surat": r.get::<_, String>(6)?,
                "status_sync_srikandi": r.get::<_, String>(7)?,
                "unit_tujuan": r.get::<_, Option<String>>(8)?,
                "nomor_agenda_srikandi": r.get::<_, Option<String>>(9)?,
                "kategori_berkas": r.get::<_, String>(10)?,
                "updated_at": r.get::<_, String>(11)?,
            }))
        })
        .map(|it| it.flatten().collect())
        .unwrap_or_default();

    ToolOutcome::success(json!({
        "total": total,
        "limit": limit,
        "offset": offset,
        "items": items,
    }))
}

// --- 7. ula_update_intake_status --------------------------------------------

pub fn ula_update_intake_status(args: &Value) -> ToolOutcome {
    let intake_id = args
        .get("intake_id")
        .and_then(Value::as_str)
        .unwrap_or("")
        .trim();
    let new_status = args
        .get("status_sync_srikandi")
        .or_else(|| args.get("status"))
        .and_then(Value::as_str)
        .unwrap_or("")
        .trim()
        .to_ascii_uppercase();
    if intake_id.is_empty() || new_status.is_empty() {
        return ToolOutcome::failure(
            "Parameter 'intake_id' dan 'status_sync_srikandi' wajib diisi.",
            "INVALID_PARAMETER",
        );
    }
    let agenda = args
        .get("nomor_agenda_srikandi")
        .and_then(Value::as_str)
        .map(str::trim);
    let unit = args
        .get("unit_tujuan")
        .and_then(Value::as_str)
        .map(str::trim);
    let now_iso = Utc::now().to_rfc3339();

    let conn = match get_ula_db() {
        Ok(c) => c,
        Err(e) => return ToolOutcome::failure(e, "DB_ERROR"),
    };
    let changed = conn
        .execute(
            "UPDATE ula_intake_records
             SET status_sync_srikandi = ?1,
                 nomor_agenda_srikandi = COALESCE(?2, nomor_agenda_srikandi),
                 unit_tujuan = COALESCE(?3, unit_tujuan),
                 updated_at = ?4
             WHERE intake_id = ?5 OR nomor_resi_sementara = ?5",
            params![new_status, agenda, unit, now_iso, intake_id],
        )
        .unwrap_or(0);
    if changed == 0 {
        return ToolOutcome::failure(
            format!("Tiket intake '{intake_id}' tidak ditemukan."),
            "NOT_FOUND",
        );
    }
    ToolOutcome::success(json!({
        "success": true,
        "intake_id": intake_id,
        "status_sync_srikandi": new_status,
        "updated_at": now_iso,
    }))
}

// --- 8. ula_track_disposisi_sla ---------------------------------------------

pub fn ula_track_disposisi_sla(args: &Value) -> ToolOutcome {
    let sla_hours = args
        .get("ambang_batas_jam")
        .or_else(|| args.get("sla_hours"))
        .and_then(Value::as_i64)
        .unwrap_or(48)
        .max(1);
    let unit_filter = args
        .get("unit_kerja")
        .and_then(Value::as_str)
        .map(str::trim)
        .filter(|s| !s.is_empty());

    let conn = match get_ula_db() {
        Ok(c) => c,
        Err(e) => return ToolOutcome::failure(e, "DB_ERROR"),
    };
    let mut sql = "SELECT intake_id, nomor_resi_sementara, waktu_registrasi_utc, pengirim, perihal, unit_tujuan, status_sync_srikandi FROM ula_intake_records WHERE status_sync_srikandi = 'PENDING_SRIKANDI_UPLOAD'".to_string();
    let mut bind: Vec<String> = Vec::new();
    if let Some(u) = unit_filter {
        sql.push_str(" AND unit_tujuan = ?");
        bind.push(u.to_string());
    }
    sql.push_str(" ORDER BY waktu_registrasi_utc ASC");

    let mut stmt = match conn.prepare(&sql) {
        Ok(s) => s,
        Err(e) => return ToolOutcome::failure(e.to_string(), "DB_ERROR"),
    };
    let now = Utc::now();
    let mut overdue = Vec::new();
    let mut on_track = 0usize;

    if let Ok(rows) = stmt.query_map(params_from_iter(bind.iter()), |r| {
        Ok((
            r.get::<_, String>(0)?,
            r.get::<_, String>(1)?,
            r.get::<_, String>(2)?,
            r.get::<_, String>(3)?,
            r.get::<_, String>(4)?,
            r.get::<_, Option<String>>(5)?,
            r.get::<_, String>(6)?,
        ))
    }) {
        for (iid, resi, ts, pengirim, perihal, unit, status) in rows.flatten() {
            let age_hours = DateTime::parse_from_rfc3339(&ts)
                .map(|dt| (now - dt.with_timezone(&Utc)).num_hours())
                .unwrap_or(0);
            if age_hours >= sla_hours {
                overdue.push(json!({
                    "intake_id": iid,
                    "nomor_resi_sementara": resi,
                    "umur_jam": age_hours,
                    "pengirim": pengirim,
                    "perihal": perihal,
                    "unit_tujuan": unit,
                    "status": status,
                }));
            } else {
                on_track += 1;
            }
        }
    }

    ToolOutcome::success(json!({
        "ambang_batas_jam": sla_hours,
        "total_overdue": overdue.len(),
        "total_on_track": on_track,
        "daftar_overdue": overdue,
    }))
}

// --- 9. ula_dispatch_sla_reminder -------------------------------------------

pub fn ula_dispatch_sla_reminder(args: &Value) -> ToolOutcome {
    let doc_id = args
        .get("doc_id")
        .or_else(|| args.get("intake_id"))
        .and_then(Value::as_str)
        .unwrap_or("")
        .trim();
    let pic = args
        .get("penerima_pic")
        .and_then(Value::as_str)
        .unwrap_or("")
        .trim();
    let alasan = args
        .get("alasan_eskalasi")
        .and_then(Value::as_str)
        .unwrap_or("Keterlambatan SLA disposisi/upload SRIKANDI")
        .trim();
    let approved = args
        .get("approved_by_operator")
        .and_then(Value::as_bool)
        .unwrap_or(false);

    if doc_id.is_empty() || pic.is_empty() {
        return ToolOutcome::failure(
            "Parameter 'doc_id' dan 'penerima_pic' wajib diisi.",
            "INVALID_PARAMETER",
        );
    }

    let status = if approved {
        "QUEUED_FOR_DISPATCH"
    } else {
        "PENDING_OPERATOR_APPROVAL"
    };
    let pesan = format!("Pengingat SLA berkas {doc_id} untuk {pic}: {alasan}");
    let audit_id = format!(
        "SLA-{}",
        Uuid::new_v4().simple().to_string()[..12].to_uppercase()
    );
    let now_iso = Utc::now().to_rfc3339();

    let conn = match get_ula_db() {
        Ok(c) => c,
        Err(e) => return ToolOutcome::failure(e, "DB_ERROR"),
    };
    let _ = conn.execute(
        "INSERT INTO ula_sla_audit_logs (audit_id, doc_id, penerima_pic, alasan_eskalasi, approved_by_operator, status, pesan, waktu_utc)
         VALUES (?1, ?2, ?3, ?4, ?5, ?6, ?7, ?8)",
        params![
            audit_id,
            doc_id,
            pic,
            alasan,
            if approved { 1 } else { 0 },
            status,
            pesan,
            now_iso,
        ],
    );

    ToolOutcome::success(json!({
        "audit_id": audit_id,
        "doc_id": doc_id,
        "penerima_pic": pic,
        "approved_by_operator": approved,
        "status": status,
        "pesan": pesan,
        "waktu_utc": now_iso,
    }))
}
