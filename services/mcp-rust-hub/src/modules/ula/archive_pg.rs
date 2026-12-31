//! Pencarian arsip SRIKANDI (`srikandi_korespondensi.db`) dan korespondensi
//! PostgreSQL (:5433) untuk modul `ula`:
//! - `ula_search_srikandi_archive`
//! - `ula_search_archive`
//! - `ula_search_korespondensi_bangda`
//! - `ula_track_surat_detail`

use std::path::PathBuf;

use postgres::{Client, NoTls};
use rusqlite::{Connection, OpenFlags, params_from_iter};
use serde_json::{Value, json};

use crate::envcfg;
use crate::modules::core::pathguard::{scrub_sensitive_data, workspace_root};
use crate::outcome::ToolOutcome;

fn srikandi_db_path() -> PathBuf {
    if let Some(p) = envcfg::get("SRIKANDI_ARCHIVE_DB_PATH").filter(|s| !s.trim().is_empty()) {
        return PathBuf::from(p.trim());
    }
    workspace_root()
        .join("storage")
        .join("admin_data")
        .join("srikandi_korespondensi.db")
}

fn pg_connect() -> Result<Client, String> {
    let host = envcfg::get("PG_HOST")
        .or_else(|| envcfg::get("POSTGRES_HOST"))
        .unwrap_or_else(|| "127.0.0.1".to_string());
    let port = envcfg::get("PG_PORT")
        .or_else(|| envcfg::get("POSTGRES_PORT"))
        .unwrap_or_else(|| "5433".to_string());
    let db = envcfg::get("PG_DB")
        .or_else(|| envcfg::get("PG_DATABASE"))
        .or_else(|| envcfg::get("POSTGRES_DB"))
        .unwrap_or_else(|| "mcp_knowledge".to_string());
    let user = envcfg::get("PG_USER")
        .or_else(|| envcfg::get("POSTGRES_USER"))
        .unwrap_or_else(|| "mcp_user".to_string());
    let pass = envcfg::get("PG_PASSWORD")
        .or_else(|| envcfg::get("POSTGRES_PASSWORD"))
        .unwrap_or_default();

    let mut conn_str = format!("host={host} port={port} dbname={db} user={user} connect_timeout=5");
    if !pass.is_empty() {
        conn_str.push_str(&format!(" password={pass}"));
    }
    Client::connect(&conn_str, NoTls).map_err(|e| scrub_sensitive_data(&e.to_string()))
}

// --- 1. ula_search_srikandi_archive -----------------------------------------

pub fn ula_search_srikandi_archive(args: &Value) -> ToolOutcome {
    let db_path = srikandi_db_path();
    if !db_path.is_file() {
        return ToolOutcome::success(json!({
            "database_tersedia": false,
            "total": 0,
            "items": [],
            "pesan": "Database arsip SRIKANDI belum tersedia.",
        }));
    }
    let conn = match Connection::open_with_flags(&db_path, OpenFlags::SQLITE_OPEN_READ_ONLY) {
        Ok(c) => c,
        Err(e) => return ToolOutcome::failure(format!("DB_ERROR: {e}"), "DB_ERROR"),
    };
    let query = args
        .get("query")
        .and_then(Value::as_str)
        .map(str::trim)
        .filter(|s| !s.is_empty());
    let jenis = args
        .get("jenis")
        .and_then(Value::as_str)
        .map(str::trim)
        .filter(|s| !s.is_empty());
    let limit = args
        .get("limit")
        .and_then(Value::as_i64)
        .unwrap_or(20)
        .clamp(1, 100);

    let mut conds = Vec::new();
    let mut vals: Vec<String> = Vec::new();
    if let Some(q) = query {
        let term = format!("%{q}%");
        conds.push("(nomor_naskah LIKE ? OR perihal LIKE ? OR pengirim LIKE ? OR tujuan LIKE ?)");
        vals.push(term.clone());
        vals.push(term.clone());
        vals.push(term.clone());
        vals.push(term);
    }
    if let Some(j) = jenis {
        conds.push("jenis_naskah = ?");
        vals.push(j.to_string());
    }
    let where_sql = if conds.is_empty() {
        String::new()
    } else {
        format!(" WHERE {}", conds.join(" AND "))
    };
    let count_sql = format!("SELECT COUNT(*) FROM srikandi_surat{where_sql}");
    let total: i64 = conn
        .query_row(&count_sql, params_from_iter(vals.iter()), |r| r.get(0))
        .unwrap_or(0);

    let data_sql = format!(
        "SELECT nomor_naskah, tanggal_naskah, perihal, pengirim, tujuan, jenis_naskah, status
         FROM srikandi_surat{where_sql}
         ORDER BY tanggal_naskah DESC LIMIT {limit}"
    );
    let items: Vec<Value> = conn
        .prepare(&data_sql)
        .and_then(|mut st| {
            let mapped = st.query_map(params_from_iter(vals.iter()), |r| {
                Ok(json!({
                    "nomor_naskah": r.get::<_, Option<String>>(0)?,
                    "tanggal_naskah": r.get::<_, Option<String>>(1)?,
                    "perihal": r.get::<_, Option<String>>(2)?,
                    "pengirim": r.get::<_, Option<String>>(3)?,
                    "tujuan": r.get::<_, Option<String>>(4)?,
                    "jenis_naskah": r.get::<_, Option<String>>(5)?,
                    "status": r.get::<_, Option<String>>(6)?,
                }))
            })?;
            Ok(mapped.flatten().collect())
        })
        .unwrap_or_default();

    ToolOutcome::success(json!({
        "database_tersedia": true,
        "total": total,
        "items": items,
    }))
}

// --- 2. ula_search_archive --------------------------------------------------

pub fn ula_search_archive(args: &Value) -> ToolOutcome {
    let query = args
        .get("query")
        .or_else(|| args.get("kata_kunci"))
        .and_then(Value::as_str)
        .unwrap_or("")
        .trim();
    if query.is_empty() {
        return ToolOutcome::failure("Parameter 'query' wajib diisi.", "INVALID_PARAMETER");
    }
    let srikandi = ula_search_srikandi_archive(args);
    if !srikandi.success {
        return srikandi;
    }
    let mut data = srikandi.data.unwrap_or_else(|| json!({}));
    data["query"] = json!(query);
    ToolOutcome::success(data)
}

// --- 3. ula_search_korespondensi_bangda -------------------------------------

pub fn ula_search_korespondensi_bangda(args: &Value) -> ToolOutcome {
    let query = args
        .get("query")
        .and_then(Value::as_str)
        .map(str::trim)
        .filter(|s| !s.is_empty());
    let unit = args
        .get("unit")
        .and_then(Value::as_str)
        .map(str::trim)
        .filter(|s| !s.is_empty());
    let limit = args
        .get("limit")
        .and_then(Value::as_i64)
        .unwrap_or(20)
        .clamp(1, 100);

    let mut client = match pg_connect() {
        Ok(c) => c,
        Err(e) => return ToolOutcome::failure(format!("PG_UNAVAILABLE: {e}"), "PG_UNAVAILABLE"),
    };

    let mut conds = Vec::new();
    let mut params_vec: Vec<String> = Vec::new();
    if let Some(q) = query {
        let idx = params_vec.len() + 1;
        conds.push(format!(
            "(COALESCE(r.nomor_nd,'') ILIKE ${idx} OR COALESCE(r.hal,'') ILIKE ${idx} OR COALESCE(r.dari,'') ILIKE ${idx})"
        ));
        params_vec.push(format!("%{q}%"));
    }
    if let Some(u) = unit {
        let idx = params_vec.len() + 1;
        conds.push(format!("COALESCE(r.owner_unit,'') ILIKE ${idx}"));
        params_vec.push(format!("%{u}%"));
    }
    let where_sql = if conds.is_empty() {
        String::new()
    } else {
        format!(" WHERE {}", conds.join(" AND "))
    };
    let sql = format!(
        "SELECT r.id, r.nomor_nd, r.tanggal, r.hal, r.dari, r.owner_unit, r.posisi
         FROM public.korespondensi_raw_pool r{where_sql}
         ORDER BY COALESCE(r.tanggal, r.tanggal_diterima_ula) DESC NULLS LAST
         LIMIT {limit}"
    );
    let refs: Vec<&(dyn postgres::types::ToSql + Sync)> = params_vec
        .iter()
        .map(|s| s as &(dyn postgres::types::ToSql + Sync))
        .collect();
    let rows = match client.query(&sql, &refs) {
        Ok(r) => r,
        Err(e) => {
            return ToolOutcome::failure(
                format!("PG_QUERY_ERROR: {}", scrub_sensitive_data(&e.to_string())),
                "PG_QUERY_ERROR",
            );
        }
    };
    let items: Vec<Value> = rows
        .iter()
        .map(|r| {
            json!({
                "id": r.try_get::<_, i64>(0).ok(),
                "nomor_nd": r.try_get::<_, Option<String>>(1).ok().flatten(),
                "tanggal": r.try_get::<_, Option<chrono::NaiveDate>>(2).ok().flatten().map(|d| d.to_string()),
                "perihal": r.try_get::<_, Option<String>>(3).ok().flatten(),
                "dari": r.try_get::<_, Option<String>>(4).ok().flatten(),
                "owner_unit": r.try_get::<_, Option<String>>(5).ok().flatten(),
                "status_posisi": r.try_get::<_, Option<String>>(6).ok().flatten(),
            })
        })
        .collect();

    ToolOutcome::success(json!({
        "total": items.len(),
        "items": items,
    }))
}

// --- 4. ula_track_surat_detail ----------------------------------------------

pub fn ula_track_surat_detail(args: &Value) -> ToolOutcome {
    let nomor = args
        .get("identifier")
        .or_else(|| args.get("nomor_surat"))
        .or_else(|| args.get("query"))
        .and_then(Value::as_str)
        .unwrap_or("")
        .trim();
    if nomor.is_empty() {
        return ToolOutcome::failure(
            "Parameter 'identifier' atau 'nomor_surat' wajib diisi.",
            "INVALID_PARAMETER",
        );
    }
    let mut client = match pg_connect() {
        Ok(c) => c,
        Err(e) => return ToolOutcome::failure(format!("PG_UNAVAILABLE: {e}"), "PG_UNAVAILABLE"),
    };
    let pat = format!("%{nomor}%");
    let rows = if let Ok(id_num) = nomor.parse::<i64>() {
        let sql = "SELECT r.id, r.nomor_nd, r.tanggal, r.hal, r.dari, r.owner_unit, r.posisi
                   FROM public.korespondensi_raw_pool r
                   WHERE r.id = $1 OR COALESCE(r.nomor_nd,'') ILIKE $2 OR COALESCE(r.no_agenda,'') ILIKE $2
                   ORDER BY r.id DESC LIMIT 10";
        client.query(sql, &[&id_num, &pat])
    } else {
        let sql = "SELECT r.id, r.nomor_nd, r.tanggal, r.hal, r.dari, r.owner_unit, r.posisi
                   FROM public.korespondensi_raw_pool r
                   WHERE COALESCE(r.nomor_nd,'') ILIKE $1 OR COALESCE(r.no_agenda,'') ILIKE $1
                   ORDER BY r.id DESC LIMIT 10";
        client.query(sql, &[&pat])
    };
    let rows = match rows {
        Ok(r) => r,
        Err(e) => {
            return ToolOutcome::failure(
                format!("PG_QUERY_ERROR: {}", scrub_sensitive_data(&e.to_string())),
                "PG_QUERY_ERROR",
            );
        }
    };
    let items: Vec<Value> = rows
        .iter()
        .map(|r| {
            json!({
                "id": r.try_get::<_, i64>(0).ok(),
                "nomor_nd": r.try_get::<_, Option<String>>(1).ok().flatten(),
                "tanggal": r.try_get::<_, Option<chrono::NaiveDate>>(2).ok().flatten().map(|d| d.to_string()),
                "perihal": r.try_get::<_, Option<String>>(3).ok().flatten(),
                "dari": r.try_get::<_, Option<String>>(4).ok().flatten(),
                "owner_unit": r.try_get::<_, Option<String>>(5).ok().flatten(),
                "status_posisi": r.try_get::<_, Option<String>>(6).ok().flatten(),
            })
        })
        .collect();

    ToolOutcome::success(json!({
        "nomor_surat": nomor,
        "found": !items.is_empty(),
        "items": items,
    }))
}
