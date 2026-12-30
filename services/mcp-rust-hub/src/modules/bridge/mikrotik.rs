//! Port `servers/bridge/tools/mikrotik.py`: RouterOS v7 REST + SSH, kebijakan
//! anti-destruktif (CRIT-B01), override koneksi eksplisit untuk host asing.

use std::collections::HashSet;
use std::env;
use std::sync::{Arc, LazyLock};
use std::time::Duration;

use regex::Regex;
use serde_json::{Map, Value, json};

use crate::modules::bridge::credentials as creds;
use crate::modules::bridge::pyutil;

const REST_TIMEOUT_SECS: u64 = 30;
#[allow(dead_code)]
const SSH_TIMEOUT_SECS: f64 = 20.0;
const ROUTER2_ALIASES: [&str; 3] = ["router2", "second", "lokal"];
const BLOCKED_REST_PREFIXES: [&str; 5] = [
    "user",
    "system/reset-configuration",
    "system/reboot",
    "system/shutdown",
    "file",
];
const OVERRIDE_KEYS: [&str; 8] = [
    "router",
    "router_host",
    "router_port",
    "router_scheme",
    "router_user",
    "router_password",
    "router_tls_verify",
    "router_ssh_port",
];

fn blocked_ssh_re() -> &'static Regex {
    static RE: LazyLock<Regex> = LazyLock::new(|| {
        Regex::new(
            r"(?i)(/system\s+(reset-configuration|reboot|shutdown)|/user\b|/file\s+(remove|set)|/import\b|/system\s+script|/system\s+scheduler|/tool\s+(fetch|sniffer)|\bremove\b|[;\n\r&|`$])",
        )
        .unwrap()
    });
    &RE
}

#[derive(Clone, Debug, Default)]
pub struct Overrides {
    pub router: Option<String>,
    pub router_host: Option<String>,
    pub router_port: Option<i64>,
    pub router_scheme: Option<String>,
    pub router_user: Option<String>,
    pub router_password: Option<String>,
    pub router_tls_verify: Option<bool>,
    pub router_ssh_port: Option<i64>,
}

impl Overrides {
    pub fn from_payload(payload: &Map<String, Value>) -> Self {
        let mut overrides = Overrides::default();
        for key in OVERRIDE_KEYS {
            let Some(value) = payload.get(key) else {
                continue;
            };
            if value.is_null() {
                continue;
            }
            match key {
                "router" | "router_host" | "router_scheme" | "router_user" | "router_password" => {
                    let text = match value {
                        Value::String(text) => text.clone(),
                        other => pyutil::repr_value(other).trim_matches('\'').to_string(),
                    };
                    match key {
                        "router" => overrides.router = Some(text),
                        "router_host" => overrides.router_host = Some(text),
                        "router_scheme" => overrides.router_scheme = Some(text),
                        "router_user" => overrides.router_user = Some(text),
                        _ => overrides.router_password = Some(text),
                    }
                }
                "router_port" => overrides.router_port = pyutil::py_int(value).ok(),
                "router_ssh_port" => overrides.router_ssh_port = pyutil::py_int(value).ok(),
                "router_tls_verify" => overrides.router_tls_verify = Some(pyutil::truthy(value)),
                _ => {}
            }
        }
        overrides
    }
}

#[derive(Clone, Debug)]
struct Conn {
    profile: String,
    host: String,
    port: i64,
    scheme: String,
    user: String,
    password: String,
    tls_verify: bool,
    ssh_port: Option<i64>,
}

fn as_bool(value: &str) -> bool {
    matches!(
        value.trim().to_lowercase().as_str(),
        "1" | "true" | "yes" | "on"
    )
}

fn configured_hosts() -> HashSet<String> {
    let mut hosts = HashSet::new();
    for key in ["MIKROTIK_HOST", "MIKROTIK2_HOST"] {
        let value = creds::get(key);
        if !value.is_empty() {
            hosts.insert(value.trim().to_lowercase());
        }
    }
    hosts
}

fn parse_port(raw: &str) -> Option<i64> {
    raw.trim().parse::<i64>().ok()
}

fn resolve_conn(overrides: &Overrides) -> Result<Conn, String> {
    let router = overrides
        .router
        .clone()
        .unwrap_or_else(|| "default".to_string());
    let is_second = ROUTER2_ALIASES.contains(&router.to_lowercase().as_str());
    let prefix = if is_second { "MIKROTIK2" } else { "MIKROTIK" };

    let host = match &overrides.router_host {
        Some(value) => value.clone(),
        None => creds::get(&format!("{prefix}_HOST")),
    };
    if host.is_empty() {
        return Err(format!(
            "{prefix}_HOST is not configured. Set it in services/modular-mcp/.env."
        ));
    }

    if let Some(override_host) = &overrides.router_host {
        let foreign = !configured_hosts().contains(&override_host.trim().to_lowercase());
        if foreign && (overrides.router_user.is_none() || overrides.router_password.is_none()) {
            return Err("HOST_OVERRIDE_REQUIRES_EXPLICIT_CREDENTIALS: router_host tidak terdaftar; wajib menyertakan router_user dan router_password eksplisit.".to_string());
        }
    }

    let scheme = overrides
        .router_scheme
        .clone()
        .filter(|value| !value.is_empty())
        .or_else(|| {
            let value = creds::get(&format!("{prefix}_SCHEME"));
            if value.is_empty() { None } else { Some(value) }
        })
        .unwrap_or_else(|| "https".to_string());
    let port = match overrides.router_port {
        Some(port) => port,
        None => parse_port(&creds::get(&format!("{prefix}_PORT")))
            .unwrap_or(if scheme == "https" { 443 } else { 80 }),
    };
    let tls_verify = match overrides.router_tls_verify {
        Some(value) => value,
        None => as_bool(&creds::get(&format!("{prefix}_TLS_VERIFY"))),
    };
    let user = match &overrides.router_user {
        Some(value) => value.clone(),
        None => creds::get(&format!("{prefix}_USER")),
    };
    let password = match &overrides.router_password {
        Some(value) => value.clone(),
        None => creds::get(&format!("{prefix}_PASSWORD")),
    };
    let ssh_port = match overrides.router_ssh_port {
        Some(port) => Some(port),
        None => parse_port(&creds::get(&format!("{prefix}_SSH_PORT"))),
    };

    Ok(Conn {
        profile: if is_second {
            "router2".to_string()
        } else {
            "default".to_string()
        },
        host,
        port,
        scheme,
        user,
        password,
        tls_verify,
        ssh_port,
    })
}

fn safe_conn(conn: &Conn) -> Value {
    json!({
        "profile": conn.profile,
        "host": conn.host,
        "port": conn.port,
        "scheme": conn.scheme,
        "user": conn.user,
        "tls_verify": conn.tls_verify,
        "ssh_port": conn.ssh_port,
    })
}

pub fn check_rest_policy(method: &str, path: &str) -> Option<&'static str> {
    if method.to_uppercase() == "DELETE" {
        return Some("DESTRUCTIVE_METHOD_BLOCKED");
    }
    let normalized = path.trim().trim_start_matches('/').to_lowercase();
    if normalized.contains("..") {
        return Some("PATH_NOT_ALLOWED");
    }
    for prefix in BLOCKED_REST_PREFIXES {
        if normalized == prefix
            || normalized.starts_with(&format!("{prefix}/"))
            || normalized.starts_with(&format!("{prefix}?"))
        {
            return Some("DESTRUCTIVE_PATH_BLOCKED");
        }
    }
    None
}

pub fn check_ssh_policy(command: &Value) -> Option<&'static str> {
    let Some(command) = command.as_str() else {
        return Some("COMMAND_NOT_ALLOWED");
    };
    if command.trim().is_empty() || pyutil::chars_len(command) > 512 {
        return Some("COMMAND_NOT_ALLOWED");
    }
    if blocked_ssh_re().is_match(command) {
        return Some("DESTRUCTIVE_COMMAND_BLOCKED");
    }
    None
}

fn blocked_error(blocked: &str) -> Value {
    json!({
        "status": "error",
        "error": format!("Operasi diblokir kebijakan keamanan ({blocked})."),
        "error_code": blocked,
    })
}

fn query_value_to_string(value: &Value) -> String {
    match value {
        Value::String(text) => text.clone(),
        Value::Null => "None".to_string(),
        Value::Bool(flag) => {
            if *flag {
                "true".to_string()
            } else {
                "false".to_string()
            }
        }
        Value::Number(number) => number.to_string(),
        other => other.to_string(),
    }
}

pub fn rest_request(
    method: &str,
    path: &str,
    params: Option<&Value>,
    json_body: Option<&Value>,
    overrides: &Overrides,
) -> Value {
    if let Some(blocked) = check_rest_policy(method, path) {
        return blocked_error(blocked);
    }
    let conn = match resolve_conn(overrides) {
        Ok(conn) => conn,
        Err(error) => {
            return json!({
                "status": "error",
                "error": error,
                "error_code": "connection_not_configured",
            });
        }
    };
    let url = format!(
        "{}://{}:{}/rest/{}",
        conn.scheme,
        conn.host,
        conn.port,
        path.trim_start_matches('/')
    );
    let mut builder =
        reqwest::blocking::Client::builder().timeout(Duration::from_secs(REST_TIMEOUT_SECS));
    if !conn.tls_verify {
        builder = builder.danger_accept_invalid_certs(true);
    }
    let client = match builder.build() {
        Ok(client) => client,
        Err(err) => {
            return json!({
                "status": "error",
                "error": creds::scrub(&format!("RouterOS request failed: {err}")),
                "error_code": "network_error",
                "connection": safe_conn(&conn),
            });
        }
    };
    let upper_method = method.to_uppercase();
    let Ok(http_method) = reqwest::Method::from_bytes(upper_method.as_bytes()) else {
        return json!({
            "status": "error",
            "error": creds::scrub(&format!("RouterOS request failed: invalid method '{method}'")),
            "error_code": "network_error",
            "connection": safe_conn(&conn),
        });
    };
    let mut request = client
        .request(http_method, &url)
        .basic_auth(&conn.user, Some(&conn.password));
    if let Some(params) = params.and_then(Value::as_object) {
        let pairs: Vec<(String, String)> = params
            .iter()
            .map(|(key, value)| (key.clone(), query_value_to_string(value)))
            .collect();
        if !pairs.is_empty() {
            request = request.query(&pairs);
        }
    }
    if let Some(body) = json_body
        && !body.is_null()
    {
        request = request.json(body);
    }
    let response = match request.send() {
        Ok(response) => response,
        Err(err) => {
            return json!({
                "status": "error",
                "error": creds::scrub(&format!("RouterOS request failed: {err}")),
                "error_code": "network_error",
                "connection": safe_conn(&conn),
            });
        }
    };
    let status = response.status().as_u16();
    let text = response.text().unwrap_or_default();
    if status >= 400 {
        let scrubbed = creds::scrub(&pyutil::chars_prefix(&text, 300));
        let error = if scrubbed.is_empty() {
            format!("HTTP {status}")
        } else {
            scrubbed
        };
        return json!({
            "status": "error",
            "error": error,
            "error_code": "routeros_error",
            "http_status": status,
            "connection": safe_conn(&conn),
        });
    }
    let data = match serde_json::from_str::<Value>(&text) {
        Ok(value) => value,
        Err(_) => Value::String(pyutil::chars_prefix(&text, 2000)),
    };
    json!({
        "status": "ok",
        "method": upper_method,
        "path": path,
        "data": data,
        "connection": safe_conn(&conn),
    })
}

pub fn get_identity(overrides: &Overrides) -> Value {
    rest_request("GET", "system/identity", None, None, overrides)
}

pub fn get_system_resource(overrides: &Overrides) -> Value {
    rest_request("GET", "system/resource", None, None, overrides)
}

pub fn get_interfaces(overrides: &Overrides) -> Value {
    rest_request("GET", "interface", None, None, overrides)
}

pub fn get_ip_addresses(overrides: &Overrides) -> Value {
    rest_request("GET", "ip/address", None, None, overrides)
}

pub fn ping(host: &str, count: i64, overrides: &Overrides) -> Value {
    let body = json!({
        "address": host,
        "count": count.clamp(1, 20),
    });
    rest_request("POST", "tool/ping", None, Some(&body), overrides)
}

struct SshHandler {
    known_hosts: Option<String>,
    host: String,
    port: u16,
}

impl russh::client::Handler for SshHandler {
    type Error = russh::Error;

    async fn check_server_key(
        &mut self,
        server_public_key: &russh::keys::PublicKeyOrCertificate,
    ) -> Result<bool, Self::Error> {
        match &self.known_hosts {
            None => Ok(true),
            Some(path) => {
                let public_key = server_public_key.public_key();
                Ok(
                    russh::keys::check_known_hosts_path(&self.host, self.port, &public_key, path)
                        .unwrap_or(false),
                )
            }
        }
    }
}

struct SshOutput {
    stdout: String,
    stderr: String,
    exit_status: Option<u32>,
}

async fn run_ssh(
    host: &str,
    port: u16,
    user: &str,
    password: &str,
    command: &str,
    timeout_secs: f64,
    known_hosts: Option<String>,
) -> Result<SshOutput, String> {
    let timeout = Duration::from_secs_f64(timeout_secs.max(0.001));
    let config = Arc::new(russh::client::Config::default());
    let handler = SshHandler {
        known_hosts,
        host: host.to_string(),
        port,
    };
    let mut session = tokio::time::timeout(
        timeout,
        russh::client::connect(config, (host, port), handler),
    )
    .await
    .map_err(|_| "connect timed out".to_string())?
    .map_err(|err| format!("{err}"))?;
    let auth = tokio::time::timeout(timeout, session.authenticate_password(user, password))
        .await
        .map_err(|_| "authentication timed out".to_string())?
        .map_err(|err| format!("{err}"))?;
    if !auth.success() {
        return Err("authentication failed".to_string());
    }
    let channel = tokio::time::timeout(timeout, session.channel_open_session())
        .await
        .map_err(|_| "channel open timed out".to_string())?
        .map_err(|err| format!("{err}"))?;
    channel
        .exec(true, command.as_bytes().to_vec())
        .await
        .map_err(|err| format!("{err}"))?;
    let (mut read_half, _write_half) = channel.split();
    let mut stdout = String::new();
    let mut stderr = String::new();
    let mut exit_status = None;
    let collect = async {
        while let Some(message) = read_half.wait().await {
            match message {
                russh::ChannelMsg::Data { data } => {
                    stdout.push_str(&String::from_utf8_lossy(&data));
                }
                russh::ChannelMsg::ExtendedData { data, ext } => {
                    if ext == 1 {
                        stderr.push_str(&String::from_utf8_lossy(&data));
                    }
                }
                russh::ChannelMsg::ExitStatus { exit_status: code } => {
                    exit_status = Some(code);
                }
                russh::ChannelMsg::Eof => continue,
                russh::ChannelMsg::Close => break,
                _ => {}
            }
        }
    };
    tokio::time::timeout(timeout, collect)
        .await
        .map_err(|_| "command timed out".to_string())?;
    Ok(SshOutput {
        stdout,
        stderr,
        exit_status,
    })
}

pub fn ssh_command(command: &str, timeout_secs: f64, overrides: &Overrides) -> Value {
    let command_value = Value::String(command.to_string());
    if let Some(blocked) = check_ssh_policy(&command_value)
        && command.trim() != "/export"
    {
        return blocked_error(blocked);
    }
    let conn = match resolve_conn(overrides) {
        Ok(conn) => conn,
        Err(error) => {
            return json!({
                "status": "error",
                "error": error,
                "error_code": "connection_not_configured",
            });
        }
    };
    let ssh_port = conn.ssh_port.unwrap_or(22);
    let port = u16::try_from(ssh_port).unwrap_or(22);
    let known_hosts = env::var("MIKROTIK_SSH_KNOWN_HOSTS")
        .ok()
        .filter(|value| !value.is_empty());
    let connection = {
        let mut value = safe_conn(&conn);
        if let Value::Object(map) = &mut value {
            map.insert("ssh_port".to_string(), json!(ssh_port));
        }
        value
    };
    let runtime = tokio::runtime::Builder::new_current_thread()
        .enable_all()
        .build();
    let runtime = match runtime {
        Ok(runtime) => runtime,
        Err(err) => {
            return json!({
                "status": "error",
                "error": creds::scrub(&format!("SSH command failed: {err}")),
                "error_code": "ssh_error",
                "connection": connection,
            });
        }
    };
    let result = runtime.block_on(run_ssh(
        &conn.host,
        port,
        &conn.user,
        &conn.password,
        command,
        timeout_secs,
        known_hosts,
    ));
    match result {
        Ok(output) => json!({
            "status": "ok",
            "command": command,
            "stdout": output.stdout.trim(),
            "stderr": output.stderr.trim(),
            "exit_status": output.exit_status,
            "connection": connection,
        }),
        Err(error) => json!({
            "status": "error",
            "error": creds::scrub(&format!("SSH command failed: {error}")),
            "error_code": "ssh_error",
            "connection": connection,
        }),
    }
}

pub fn export_config(overrides: &Overrides) -> Value {
    ssh_command("/export", 60.0, overrides)
}

pub fn profiles_configured() -> Map<String, Value> {
    let mut map = Map::new();
    let default_ready = ["MIKROTIK_HOST", "MIKROTIK_USER", "MIKROTIK_PASSWORD"]
        .iter()
        .all(|key| creds::resolve(key).is_some());
    let second_ready = ["MIKROTIK2_HOST", "MIKROTIK2_USER", "MIKROTIK2_PASSWORD"]
        .iter()
        .all(|key| creds::resolve(key).is_some());
    map.insert("default".to_string(), json!(default_ready));
    map.insert("router2".to_string(), json!(second_ready));
    map
}
