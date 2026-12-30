//! Definisi & dispatch tool modul `ula` (18 tool).
//! Kontrak baseline beku `servers/tests/baselines/ula.json`.

use serde_json::Value;

use crate::modules::ula::{archive_pg, db, srikandi_form};
use crate::outcome::ToolOutcome;

const ULA_BASELINE: &str = include_str!("../../../../../servers/tests/baselines/ula.json");

pub fn list_tools() -> Result<Vec<Value>, String> {
    let doc: Value = serde_json::from_str(ULA_BASELINE).map_err(|e| e.to_string())?;
    let tools = doc
        .get("tools")
        .and_then(Value::as_array)
        .cloned()
        .ok_or_else(|| "baseline ula tidak memuat tools".to_string())?;
    Ok(tools)
}

pub fn returns_text(name: &str) -> &'static str {
    match name {
        "display_interactive_form" => {
            "Objek JSON FormContract v1.0 tervalidasi untuk dirender oleh LibreChat UI."
        }
        "srikandi_register_profile" => "JSON profil akun SRIKANDI termasking dan status enkripsi",
        "ula_check_klasifikasi_dan_pra_kirim" => {
            "JSON berisikan checklist_lolos, daftar_temuan, dan butuh_konfirmasi_petugas"
        }
        "ula_discovery_get_status" => {
            "JSON berisikan total_sesi, responden_terdaftar, status_kompilasi, dan daftar_sesi"
        }
        "ula_generate_daily_rekap" => {
            "JSON berisikan ringkasan_angka, rincian_operasional, dan teks rekap Markdown jika diminta"
        }
        _ => "",
    }
}

pub fn dispatch(name: &str, args: &Value) -> ToolOutcome {
    match name {
        "ula_discovery_get_status" => db::ula_discovery_get_status(args),
        "ula_check_klasifikasi_dan_pra_kirim" => db::ula_check_klasifikasi_dan_pra_kirim(args),
        "ula_get_register_status" => db::ula_get_register_status(args),
        "ula_generate_daily_rekap" => db::ula_generate_daily_rekap(args),
        "ula_register_intake" => db::ula_register_intake(args),
        "ula_search_intake" => db::ula_search_intake(args),
        "ula_update_intake_status" => db::ula_update_intake_status(args),
        "ula_track_disposisi_sla" => db::ula_track_disposisi_sla(args),
        "ula_dispatch_sla_reminder" => db::ula_dispatch_sla_reminder(args),
        "ula_search_srikandi_archive" => archive_pg::ula_search_srikandi_archive(args),
        "ula_search_archive" => archive_pg::ula_search_archive(args),
        "ula_search_korespondensi_bangda" => archive_pg::ula_search_korespondensi_bangda(args),
        "ula_track_surat_detail" => archive_pg::ula_track_surat_detail(args),
        "display_interactive_form" => srikandi_form::display_interactive_form(args),
        "srikandi_register_profile" => srikandi_form::srikandi_register_profile(args),
        "srikandi_check_session" => srikandi_form::srikandi_check_session(args),
        "srikandi_list_profiles" => srikandi_form::srikandi_list_profiles(args),
        "srikandi_purge_expired_sessions" => srikandi_form::srikandi_purge_expired_sessions(args),
        _ => ToolOutcome::failure(format!("Unknown tool: {name}"), "UNKNOWN_TOOL"),
    }
}
