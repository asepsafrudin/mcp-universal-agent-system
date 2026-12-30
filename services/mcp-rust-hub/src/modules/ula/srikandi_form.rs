//! Interactive form (`display_interactive_form`) dan 4 tool SRIKANDI
//! (`srikandi_register_profile`, `srikandi_check_session`,
//! `srikandi_list_profiles`, `srikandi_purge_expired_sessions`) via D3 delegasi.

use std::sync::OnceLock;

use regex::Regex;
use serde_json::{Map, Value, json};

use crate::modules::core::dev_tasks::resolve_python_bin;
use crate::modules::core::exec::{DEFAULT_MAX_OUTPUT_BYTES, run_exec_guarded};
use crate::modules::core::pathguard::{scrub_sensitive_data, workspace_root};
use crate::outcome::ToolOutcome;

fn profile_id_re() -> &'static Regex {
    static RE: OnceLock<Regex> = OnceLock::new();
    RE.get_or_init(|| Regex::new(r"^[a-zA-Z0-9_-]{1,64}$").expect("profile id regex"))
}

// --- 1. display_interactive_form --------------------------------------------

fn build_ula_preset(preset: &str, prefill: Option<&Map<String, Value>>) -> Value {
    let mut fields = match preset {
        "ula_intake" => vec![
            json!({"name": "kanal_asal", "label": "Kanal Asal", "type": "select", "required": true, "options": ["FISIK_LOKET", "WHATSAPP", "KURIR", "SRIKANDI"]}),
            json!({"name": "pengirim", "label": "Pengirim", "type": "text", "required": true}),
            json!({"name": "perihal", "label": "Perihal", "type": "textarea", "required": true}),
            json!({"name": "sifat_surat", "label": "Sifat Surat", "type": "select", "required": false, "options": ["BIASA", "PENTING", "SEGERA", "RAHASIA"], "default": "BIASA"}),
            json!({"name": "kategori_berkas", "label": "Kategori Berkas", "type": "select", "required": false, "options": ["EKSTERNAL", "INTERNAL"], "default": "EKSTERNAL"}),
            json!({"name": "unit_tujuan", "label": "Unit Tujuan", "type": "text", "required": false}),
        ],
        _ => vec![
            json!({"name": "intake_id", "label": "ID Tiket Intake", "type": "text", "required": true}),
            json!({"name": "status_sync_srikandi", "label": "Status Sinkronisasi", "type": "select", "required": true, "options": ["PENDING_SRIKANDI_UPLOAD", "UPLOADED_SRIKANDI", "SELESAI"]}),
            json!({"name": "nomor_agenda_srikandi", "label": "Nomor Agenda SRIKANDI", "type": "text", "required": false}),
            json!({"name": "unit_tujuan", "label": "Unit Tujuan", "type": "text", "required": false}),
        ],
    };

    if let Some(pf) = prefill {
        for f in &mut fields {
            if let Some(name) = f.get("name").and_then(Value::as_str)
                && let Some(val) = pf.get(name)
            {
                f["default"] = val.clone();
            }
        }
    }

    json!({
        "contract_version": "1.0",
        "preset": preset,
        "title": if preset == "ula_intake" { "Formulir Intake Surat Loket ULA" } else { "Formulir Koreksi Metadata Surat ULA" },
        "fields": fields,
    })
}

pub fn display_interactive_form(args: &Value) -> ToolOutcome {
    let preset = args
        .get("preset")
        .and_then(Value::as_str)
        .unwrap_or("")
        .trim();
    let raw_contract = args.get("contract").filter(|v| !v.is_null());

    if !preset.is_empty() && raw_contract.is_none() {
        if preset != "ula_intake" && preset != "ula_koreksi" {
            return ToolOutcome::failure(
                format!("Preset '{preset}' tidak dikenal. Pilihan valid: ula_intake, ula_koreksi."),
                "INVALID_PRESET",
            );
        }
        let prefill_owned: Option<Map<String, Value>> = match args.get("prefill") {
            None => None,
            Some(v) if v.is_null() => None,
            Some(Value::Object(m)) => Some(m.clone()),
            Some(Value::String(s)) if s.trim().is_empty() => None,
            Some(Value::String(s)) => match serde_json::from_str::<Value>(s) {
                Ok(Value::Object(m)) => Some(m),
                _ => {
                    return ToolOutcome::failure(
                        "Prefill tidak valid: harus objek JSON.",
                        "INVALID_PREFILL",
                    );
                }
            },
            _ => {
                return ToolOutcome::failure(
                    "Prefill tidak valid: harus objek atau string JSON.",
                    "INVALID_PREFILL",
                );
            }
        };
        return ToolOutcome::success(build_ula_preset(preset, prefill_owned.as_ref()));
    }

    let Some(contract_val) = raw_contract else {
        return ToolOutcome::failure(
            "Harus menyertakan 'preset' ('ula_intake' atau 'ula_koreksi') atau 'contract' JSON.",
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
        _ => {
            return ToolOutcome::failure("Kontrak form tidak valid.", "INVALID_CONTRACT");
        }
    };
    if !parsed.is_object() || parsed.get("fields").and_then(Value::as_array).is_none() {
        return ToolOutcome::failure(
            "Kontrak form tidak valid: field 'fields' wajib array.",
            "INVALID_CONTRACT",
        );
    }
    ToolOutcome::success(parsed)
}

// --- 2..5. SRIKANDI session/profile tools via D3 Python delegation ----------

fn run_srikandi_py(script: &str, payload: &Value) -> ToolOutcome {
    let Some(py) = resolve_python_bin() else {
        return ToolOutcome::failure("Python runtime tidak ditemukan", "SRIKANDI_UNAVAILABLE");
    };
    let ws = workspace_root();
    let payload_str = payload.to_string();
    let argv = vec![py, "-c".to_string(), script.to_string(), payload_str];
    let res = match run_exec_guarded(&argv, Some(&ws), 30.0, DEFAULT_MAX_OUTPUT_BYTES) {
        Ok(r) => r,
        Err(e) => return ToolOutcome::failure(scrub_sensitive_data(&e), "SRIKANDI_ERROR"),
    };
    if res.returncode != 0 {
        let msg = if !res.stderr.trim().is_empty() {
            &res.stderr
        } else {
            &res.stdout
        };
        return ToolOutcome::failure(scrub_sensitive_data(msg), "SRIKANDI_ERROR");
    }
    let last_line = res.stdout.trim().lines().last().unwrap_or("{}");
    match serde_json::from_str::<Value>(last_line) {
        Ok(v) => ToolOutcome::success(v),
        Err(_) => ToolOutcome::success(json!({"raw_output": scrub_sensitive_data(&res.stdout)})),
    }
}

pub fn srikandi_register_profile(args: &Value) -> ToolOutcome {
    let pid = args
        .get("profile_id")
        .and_then(Value::as_str)
        .unwrap_or("")
        .trim();
    if !profile_id_re().is_match(pid) {
        return ToolOutcome::failure(
            "profile_id harus 1-64 karakter alfanumerik, '_' atau '-'.",
            "INVALID_PARAMETER",
        );
    }
    let username = args
        .get("username")
        .and_then(Value::as_str)
        .unwrap_or("")
        .trim();
    if username.is_empty() {
        return ToolOutcome::failure("username tidak boleh kosong.", "INVALID_PARAMETER");
    }
    let script = r#"
import json, sys
from shared.browser.srikandi.auth_manager import SrikandiAccountProfile, srikandi_auth_manager
p = json.loads(sys.argv[1])
prof = SrikandiAccountProfile(
    profile_id=p["profile_id"].strip(),
    username=p["username"].strip(),
    password=p.get("password") or "",
    label=(p.get("label") or p["profile_id"]).strip(),
    unit_kerja=(p.get("unit_kerja") or "").strip(),
    ttl_hours=p.get("ttl_hours"),
)
srikandi_auth_manager.register_profile(prof)
print(json.dumps({"success": True, "profile_id": prof.profile_id, "label": prof.label, "unit_kerja": prof.unit_kerja, "encrypted": True}))
"#;
    run_srikandi_py(script, args)
}

pub fn srikandi_check_session(args: &Value) -> ToolOutcome {
    let pid = args
        .get("profile_id")
        .and_then(Value::as_str)
        .unwrap_or("")
        .trim();
    if !profile_id_re().is_match(pid) {
        return ToolOutcome::failure(
            "profile_id harus 1-64 karakter alfanumerik, '_' atau '-'.",
            "INVALID_PARAMETER",
        );
    }
    let script = r#"
import json, sys
from shared.browser.srikandi.auth_manager import srikandi_auth_manager
p = json.loads(sys.argv[1])
res = srikandi_auth_manager.check_session(p["profile_id"].strip())
print(json.dumps(res if isinstance(res, dict) else {"valid": bool(res)}))
"#;
    run_srikandi_py(script, args)
}

pub fn srikandi_list_profiles(args: &Value) -> ToolOutcome {
    let script = r#"
import json
from shared.browser.srikandi.auth_manager import srikandi_auth_manager
profiles = srikandi_auth_manager.list_profiles()
print(json.dumps({"profiles": profiles, "total": len(profiles)}))
"#;
    run_srikandi_py(script, args)
}

pub fn srikandi_purge_expired_sessions(args: &Value) -> ToolOutcome {
    let script = r#"
import json
from shared.browser.srikandi.auth_manager import srikandi_auth_manager
res = srikandi_auth_manager.purge_expired_sessions()
print(json.dumps(res if isinstance(res, dict) else {"purged": res}))
"#;
    run_srikandi_py(script, args)
}
