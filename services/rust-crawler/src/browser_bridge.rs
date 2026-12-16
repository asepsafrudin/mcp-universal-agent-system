//! Endpoint lokal Browser Bridge (`/v1/browser-bridge/*`), Redis Lua scripts, & `XAUTOCLAIM` sweeper.

use axum::{
    Json,
    extract::{Multipart, State},
    http::{HeaderMap, StatusCode},
    response::{IntoResponse, Response},
};
use chrono::Utc;
use redis::{AsyncCommands, Script, Value, aio::ConnectionManager};
use serde::{Deserialize, Serialize};
use sha2::{Digest, Sha256};
use std::{
    path::{Path, PathBuf},
    sync::Arc,
    time::Duration,
};
use tokio::{
    fs,
    io::AsyncWriteExt,
    time::{MissedTickBehavior, interval},
};

pub const STREAM_KEY: &str = "crawl:stream:browser";
pub const JOB_PREFIX: &str = "crawl:job:";
pub const GROUP_NAME: &str = "browser-workers";
pub const SWEEPER_CONSUMER: &str = "sweeper-reclaimer-01";
pub const LEASE_MIN_IDLE_MS: u64 = 90_000;
pub const SWEEP_INTERVAL_SEC: u64 = 30;
pub const MAX_BROWSER_ATTEMPTS: &str = "2";
pub const DEFAULT_STORAGE_DIR: &str = "/home/aseps/MCP/storage/documents/browser_assisted";

const LEASE_LUA: &str = r#"
local stream_key = KEYS[1]
local job_prefix = KEYS[2]
local group_name = ARGV[1]
local consumer_id = ARGV[2]
local now_ts = ARGV[3]
local max_attempts = tonumber(ARGV[4])

local entries = redis.call("XREADGROUP", "GROUP", group_name, consumer_id, "COUNT", 1, "STREAMS", stream_key, ">")
if not entries or #entries == 0 then
    return nil
end

local messages = entries[1][2]
if not messages or #messages == 0 then
    return nil
end

local lease_id = messages[1][1]
local fields = messages[1][2]

local job_id = nil
for i = 1, #fields, 2 do
    if fields[i] == "job_id" then
        job_id = fields[i + 1]
        break
    end
end

if not job_id then
    redis.call("XACK", stream_key, group_name, lease_id)
    return { "ERR_MISSING_JOB_ID", lease_id }
end

local job_key = job_prefix .. job_id
local current_state = redis.call("HGET", job_key, "state")

if current_state ~= "QUEUED_BROWSER" then
    redis.call("XACK", stream_key, group_name, lease_id)
    return { "SKIP_INVALID_STATE", lease_id, job_id, tostring(current_state) }
end

local attempts = tonumber(redis.call("HGET", job_key, "attempt_browser") or "0") + 1
if attempts > max_attempts then
    redis.call("HSET", job_key,
        "state", "FAILED_TERMINAL",
        "last_error_tag", "err:browser-max-attempts",
        "updated_at", now_ts
    )
    redis.call("XACK", stream_key, group_name, lease_id)
    return { "FAILED_MAX_ATTEMPTS", lease_id, job_id }
end

redis.call("HSET", job_key,
    "state", "RUNNING_BROWSER",
    "active_lease_id", lease_id,
    "leased_by", consumer_id,
    "attempt_browser", tostring(attempts),
    "updated_at", now_ts
)

local target_url = redis.call("HGET", job_key, "source_url") or ""
local canonical_key = redis.call("HGET", job_key, "canonical_key") or ""

return { "OK", lease_id, job_id, target_url, canonical_key, tostring(attempts) }
"#;

const ACK_INGEST_LUA: &str = r#"
local stream_key = KEYS[1]
local job_key = KEYS[2]
local dedupe_key = KEYS[3]

local group_name = ARGV[1]
local lease_id = ARGV[2]
local sha256 = ARGV[3]
local stored_path = ARGV[4]
local now_ts = ARGV[5]
local dedupe_ttl = tonumber(ARGV[6])

local current_state = redis.call("HGET", job_key, "state")
local active_lease = redis.call("HGET", job_key, "active_lease_id")

if current_state == "COMPLETED" then
    redis.call("XACK", stream_key, group_name, lease_id)
    return { "ALREADY_COMPLETED", redis.call("HGET", job_key, "sha256") or sha256 }
end

if current_state ~= "RUNNING_BROWSER" or active_lease ~= lease_id then
    return { "ERR_STALE_LEASE", tostring(current_state), tostring(active_lease) }
end

redis.call("HSET", job_key,
    "state", "COMPLETED",
    "acquisition_mode", "browser-assisted",
    "sha256", sha256,
    "stored_path", stored_path,
    "completed_at", now_ts,
    "updated_at", now_ts
)
redis.call("HDEL", job_key, "active_lease_id")

if dedupe_key ~= "" and dedupe_ttl > 0 then
    redis.call("SET", dedupe_key, sha256, "EX", dedupe_ttl)
end

local acked = redis.call("XACK", stream_key, group_name, lease_id)
return { "OK", tostring(acked), sha256 }
"#;

const RECLAIM_LUA: &str = r#"
local stream_key = KEYS[1]
local job_key = KEYS[2]

local group_name = ARGV[1]
local stale_lease_id = ARGV[2]
local job_id = ARGV[3]
local now_ts = ARGV[4]
local max_attempts = tonumber(ARGV[5])

local current_state = redis.call("HGET", job_key, "state")
local active_lease = redis.call("HGET", job_key, "active_lease_id")

if current_state ~= "RUNNING_BROWSER" or active_lease ~= stale_lease_id then
    redis.call("XACK", stream_key, group_name, stale_lease_id)
    return { "SKIP_NOT_ACTIVE", tostring(current_state) }
end

local attempts = tonumber(redis.call("HGET", job_key, "attempt_browser") or "1")
redis.call("HDEL", job_key, "active_lease_id")
redis.call("XACK", stream_key, group_name, stale_lease_id)

if attempts >= max_attempts then
    redis.call("HSET", job_key,
        "state", "FAILED_TERMINAL",
        "last_error_tag", "err:browser-lease-timeout",
        "last_error_detail", "Lease expired after max browser attempts",
        "updated_at", now_ts
    )
    return { "FAILED_TERMINAL", job_id, tostring(attempts) }
else
    local new_msg_id = redis.call("XADD", stream_key, "*", "job_id", job_id)
    redis.call("HSET", job_key,
        "state", "QUEUED_BROWSER",
        "last_error_tag", "warn:browser-lease-reclaimed",
        "requeued_stream_id", new_msg_id,
        "updated_at", now_ts
    )
    return { "REQUEUED", job_id, new_msg_id, tostring(attempts) }
end
"#;

/// State bersama untuk endpoint `/v1/browser-bridge/*`.
#[derive(Clone)]
pub struct BridgeState {
    pub redis: Option<ConnectionManager>,
    pub bridge_token: Option<String>,
    pub storage_dir: PathBuf,
    pub lease_script: Arc<Script>,
    pub ack_script: Arc<Script>,
}

impl BridgeState {
    /// Membuat state tanpa koneksi Redis (endpoint bridge akan mengembalikan 503).
    #[must_use]
    pub fn disabled(bridge_token: Option<String>) -> Self {
        Self {
            redis: None,
            bridge_token,
            storage_dir: PathBuf::from(DEFAULT_STORAGE_DIR),
            lease_script: Arc::new(Script::new(LEASE_LUA)),
            ack_script: Arc::new(Script::new(ACK_INGEST_LUA)),
        }
    }
}

#[derive(Deserialize)]
pub struct LeaseRequest {
    pub worker_id: String,
    #[allow(dead_code)]
    pub max_wait_ms: Option<u64>,
}

#[derive(Serialize)]
pub struct LeaseResponse {
    pub lease_id: String,
    pub job_id: String,
    pub canonical_key: String,
    pub target_url: String,
    pub expected_domain: String,
    pub lease_ttl_sec: u64,
}

#[derive(Deserialize)]
pub struct IngestManifest {
    pub lease_id: String,
    pub job_id: String,
    pub source_url: String,
    pub resolved_pdf_url: String,
    pub retrieved_at: String,
    pub client_sha256: String,
    pub metadata: serde_json::Value,
}

#[derive(Serialize)]
pub struct IngestResponse {
    pub status: &'static str,
    pub job_id: String,
    pub sha256: String,
    pub stored_path: String,
}

#[derive(Deserialize)]
pub struct FailRequest {
    pub lease_id: String,
    pub job_id: String,
    pub error_code: String,
    pub detail: String,
}

struct ClaimedEntry {
    lease_id: String,
    job_id: Option<String>,
}

fn constant_time_eq(a: &[u8], b: &[u8]) -> bool {
    if a.len() != b.len() {
        return false;
    }
    let mut diff = 0u8;
    for (&x, &y) in a.iter().zip(b.iter()) {
        diff |= x ^ y;
    }
    diff == 0
}

/// Memverifikasi Bearer token dan header `Origin: chrome-extension://` (bila dikirim).
pub fn verify_bridge_auth(
    headers: &HeaderMap,
    expected_token: Option<&str>,
) -> Result<(), (StatusCode, &'static str)> {
    let Some(token) = expected_token.filter(|t| !t.trim().is_empty()) else {
        return Err((
            StatusCode::SERVICE_UNAVAILABLE,
            "Browser bridge token not configured",
        ));
    };

    let provided = headers
        .get("authorization")
        .and_then(|v| v.to_str().ok())
        .and_then(|v| v.strip_prefix("Bearer "))
        .map(str::trim)
        .unwrap_or("");

    if !constant_time_eq(provided.as_bytes(), token.as_bytes()) {
        return Err((StatusCode::UNAUTHORIZED, "Invalid bearer token"));
    }

    if let Some(origin) = headers.get("origin").and_then(|v| v.to_str().ok())
        && !origin.starts_with("chrome-extension://")
    {
        return Err((StatusCode::FORBIDDEN, "Invalid extension origin"));
    }

    Ok(())
}

/// Memvalidasi *magic bytes* `%PDF-` dan mencocokkan `SHA-256` dengan `client_sha256`.
pub fn validate_pdf_and_sha256(
    raw_bytes: &[u8],
    client_sha256: &str,
) -> Result<String, (StatusCode, &'static str)> {
    if !raw_bytes.starts_with(b"%PDF-") {
        return Err((
            StatusCode::UNPROCESSABLE_ENTITY,
            "Invalid payload: missing %PDF- magic bytes",
        ));
    }

    let mut hasher = Sha256::new();
    hasher.update(raw_bytes);
    let server_sha256 = hex::encode(hasher.finalize());

    if server_sha256 != client_sha256.trim().to_ascii_lowercase() {
        return Err((
            StatusCode::UNPROCESSABLE_ENTITY,
            "SHA-256 mismatch between browser and server",
        ));
    }

    Ok(server_sha256)
}

/// Menginisialisasi koneksi Redis, `XGROUP CREATE`, dan memuat Lua scripts saat startup.
pub async fn init_browser_bridge(
    redis_url: &str,
    bridge_token: Option<String>,
    storage_dir: Option<PathBuf>,
) -> Result<BridgeState, redis::RedisError> {
    let client = redis::Client::open(redis_url)?;
    let mut conn = ConnectionManager::new(client).await?;

    let group_init: redis::RedisResult<()> = redis::cmd("XGROUP")
        .arg("CREATE")
        .arg(STREAM_KEY)
        .arg(GROUP_NAME)
        .arg("0")
        .arg("MKSTREAM")
        .query_async(&mut conn)
        .await;

    if let Err(err) = group_init
        && !err.to_string().contains("BUSYGROUP")
    {
        return Err(err);
    }

    let lease_script = Arc::new(Script::new(LEASE_LUA));
    let ack_script = Arc::new(Script::new(ACK_INGEST_LUA));

    let lease_sha: String = lease_script.prepare_invoke().load_async(&mut conn).await?;
    let ack_sha: String = ack_script.prepare_invoke().load_async(&mut conn).await?;
    tracing::info!(lease_sha = %lease_sha, ack_sha = %ack_sha, "Lua scripts browser-bridge dimuat");

    Ok(BridgeState {
        redis: Some(conn),
        bridge_token,
        storage_dir: storage_dir.unwrap_or_else(|| PathBuf::from(DEFAULT_STORAGE_DIR)),
        lease_script,
        ack_script,
    })
}

/// Mengurai respons `XAUTOCLAIM` menjadi `(next_cursor, entries)`.
fn parse_xautoclaim_response(val: Value) -> (String, Vec<ClaimedEntry>) {
    let mut next_cursor = "0-0".to_string();
    let mut entries = Vec::new();

    if let Value::Array(top) = val {
        if let Some(Value::BulkString(cursor_bytes)) = top.first() {
            next_cursor = String::from_utf8_lossy(cursor_bytes).to_string();
        }
        if let Some(Value::Array(msgs)) = top.get(1) {
            for msg in msgs {
                if let Value::Array(pair) = msg {
                    let lease_id = match pair.first() {
                        Some(Value::BulkString(b)) => String::from_utf8_lossy(b).to_string(),
                        _ => continue,
                    };
                    let mut job_id = None;
                    if let Some(Value::Array(kvs)) = pair.get(1) {
                        let mut iter = kvs.iter();
                        while let (Some(k), Some(v)) = (iter.next(), iter.next()) {
                            if let (Value::BulkString(kb), Value::BulkString(vb)) = (k, v)
                                && kb == b"job_id"
                            {
                                job_id = Some(String::from_utf8_lossy(vb).to_string());
                                break;
                            }
                        }
                    }
                    entries.push(ClaimedEntry { lease_id, job_id });
                }
            }
        }
    }

    (next_cursor, entries)
}

/// Menjalankan background sweeper `XAUTOCLAIM` setiap 30 detik.
pub fn spawn_browser_sweeper(mut conn: ConnectionManager) -> tokio::task::JoinHandle<()> {
    let reclaim_script = Arc::new(Script::new(RECLAIM_LUA));

    tokio::spawn(async move {
        let mut ticker = interval(Duration::from_secs(SWEEP_INTERVAL_SEC));
        ticker.set_missed_tick_behavior(MissedTickBehavior::Skip);

        loop {
            ticker.tick().await;
            let mut cursor = "0-0".to_string();

            loop {
                let raw_res: redis::RedisResult<Value> = redis::cmd("XAUTOCLAIM")
                    .arg(STREAM_KEY)
                    .arg(GROUP_NAME)
                    .arg(SWEEPER_CONSUMER)
                    .arg(LEASE_MIN_IDLE_MS)
                    .arg(&cursor)
                    .arg("COUNT")
                    .arg(20)
                    .query_async(&mut conn)
                    .await;

                let val = match raw_res {
                    Ok(v) => v,
                    Err(err) => {
                        tracing::warn!(error = %err, "Sweeper XAUTOCLAIM gagal");
                        break;
                    }
                };

                let (next_cursor, claimed) = parse_xautoclaim_response(val);
                let count = claimed.len();

                for entry in claimed {
                    let Some(job_id) = entry.job_id else {
                        let _: redis::RedisResult<i64> = redis::cmd("XACK")
                            .arg(STREAM_KEY)
                            .arg(GROUP_NAME)
                            .arg(&entry.lease_id)
                            .query_async(&mut conn)
                            .await;
                        continue;
                    };

                    let job_key = format!("{JOB_PREFIX}{job_id}");
                    let now_ts = Utc::now().to_rfc3339();

                    let lua_res: redis::RedisResult<Vec<String>> = reclaim_script
                        .key(STREAM_KEY)
                        .key(&job_key)
                        .arg(GROUP_NAME)
                        .arg(&entry.lease_id)
                        .arg(&job_id)
                        .arg(&now_ts)
                        .arg(MAX_BROWSER_ATTEMPTS)
                        .invoke_async(&mut conn)
                        .await;

                    match lua_res {
                        Ok(outcome) => {
                            tracing::info!(
                                lease_id = %entry.lease_id,
                                job_id = %job_id,
                                ?outcome,
                                "Sweeper mereklaim lease kedaluwarsa"
                            );
                        }
                        Err(err) => {
                            tracing::warn!(job_id = %job_id, error = %err, "Sweeper Lua gagal");
                        }
                    }
                }

                if next_cursor == "0-0" || count == 0 {
                    break;
                }
                cursor = next_cursor;
            }
        }
    })
}

/// Handler `POST /v1/browser-bridge/lease`.
pub async fn handle_lease(
    State(state): State<Arc<BridgeState>>,
    headers: HeaderMap,
    Json(payload): Json<LeaseRequest>,
) -> Response {
    if let Err(err) = verify_bridge_auth(&headers, state.bridge_token.as_deref()) {
        return err.into_response();
    }

    let Some(mut conn) = state.redis.clone() else {
        return (StatusCode::SERVICE_UNAVAILABLE, "Redis bridge not enabled").into_response();
    };

    let now_ts = Utc::now().to_rfc3339();
    let res: redis::RedisResult<Option<Vec<String>>> = state
        .lease_script
        .key(STREAM_KEY)
        .key(JOB_PREFIX)
        .arg(GROUP_NAME)
        .arg(&payload.worker_id)
        .arg(&now_ts)
        .arg(MAX_BROWSER_ATTEMPTS)
        .invoke_async(&mut conn)
        .await;

    match res {
        Ok(Some(items)) if items.first().map(|s| s.as_str()) == Some("OK") && items.len() >= 5 => {
            let target_url = items[3].clone();
            let expected_domain = url::Url::parse(&target_url)
                .ok()
                .and_then(|u| u.host_str().map(str::to_string))
                .unwrap_or_else(|| "jdih.jabarprov.go.id".to_string());
            let body = LeaseResponse {
                lease_id: items[1].clone(),
                job_id: items[2].clone(),
                target_url,
                canonical_key: items[4].clone(),
                expected_domain,
                lease_ttl_sec: 90,
            };
            (StatusCode::OK, Json(body)).into_response()
        }
        Ok(_) => StatusCode::NO_CONTENT.into_response(),
        Err(err) => (StatusCode::INTERNAL_SERVER_ERROR, err.to_string()).into_response(),
    }
}

/// Handler `POST /v1/browser-bridge/ingest`.
pub async fn handle_ingest(
    State(state): State<Arc<BridgeState>>,
    headers: HeaderMap,
    mut multipart: Multipart,
) -> Response {
    if let Err(err) = verify_bridge_auth(&headers, state.bridge_token.as_deref()) {
        return err.into_response();
    }

    let Some(mut conn) = state.redis.clone() else {
        return (StatusCode::SERVICE_UNAVAILABLE, "Redis bridge not enabled").into_response();
    };

    let mut manifest_opt: Option<IngestManifest> = None;
    let mut file_bytes_opt: Option<Vec<u8>> = None;

    while let Ok(Some(field)) = multipart.next_field().await {
        match field.name() {
            Some("manifest") => {
                if let Ok(text) = field.text().await {
                    manifest_opt = serde_json::from_str::<IngestManifest>(&text).ok();
                }
            }
            Some("file") => {
                if let Ok(bytes) = field.bytes().await {
                    file_bytes_opt = Some(bytes.to_vec());
                }
            }
            _ => {}
        }
    }

    let (Some(manifest), Some(raw_bytes)) = (manifest_opt, file_bytes_opt) else {
        return (StatusCode::BAD_REQUEST, "Missing manifest or file field").into_response();
    };

    let server_sha256 = match validate_pdf_and_sha256(&raw_bytes, &manifest.client_sha256) {
        Ok(digest) => digest,
        Err(err) => return err.into_response(),
    };

    let safe_job_id: String = manifest
        .job_id
        .chars()
        .filter(|c| c.is_ascii_alphanumeric() || *c == '-' || *c == '_')
        .collect();
    if safe_job_id.is_empty() {
        return (StatusCode::BAD_REQUEST, "Invalid job_id").into_response();
    }

    if let Err(err) = fs::create_dir_all(&state.storage_dir).await {
        return (StatusCode::INTERNAL_SERVER_ERROR, err.to_string()).into_response();
    }

    let tmp_pdf = state.storage_dir.join(format!("{safe_job_id}.pdf.tmp"));
    let final_pdf = state.storage_dir.join(format!("{safe_job_id}.pdf"));
    let final_meta = state.storage_dir.join(format!("{safe_job_id}.meta.json"));

    if let Err(err) = write_temp_and_rename(&tmp_pdf, &final_pdf, &raw_bytes).await {
        return err.into_response();
    }

    let stored_path_str = final_pdf.to_string_lossy().to_string();
    let job_key = format!("{JOB_PREFIX}{}", manifest.job_id);
    let canonical_key: String = conn
        .hget(&job_key, "canonical_key")
        .await
        .unwrap_or_default();
    let dedupe_key = if canonical_key.is_empty() {
        String::new()
    } else {
        format!("crawl:dedupe:{canonical_key}")
    };

    let now_ts = Utc::now().to_rfc3339();
    let lua_res: redis::RedisResult<Vec<String>> = state
        .ack_script
        .key(STREAM_KEY)
        .key(&job_key)
        .key(&dedupe_key)
        .arg(GROUP_NAME)
        .arg(&manifest.lease_id)
        .arg(&server_sha256)
        .arg(&stored_path_str)
        .arg(&now_ts)
        .arg("86400")
        .invoke_async(&mut conn)
        .await;

    match lua_res {
        Ok(items)
            if matches!(
                items.first().map(|s| s.as_str()),
                Some("OK" | "ALREADY_COMPLETED")
            ) =>
        {
            let sidecar = serde_json::json!({
                "job_id": manifest.job_id,
                "acquisition_mode": "browser-assisted",
                "source_url": manifest.source_url,
                "resolved_pdf_url": manifest.resolved_pdf_url,
                "retrieved_at": manifest.retrieved_at,
                "sha256": server_sha256,
                "metadata": manifest.metadata,
            });
            if let Ok(meta_bytes) = serde_json::to_vec_pretty(&sidecar) {
                let _ = fs::write(&final_meta, meta_bytes).await;
            }
            (
                StatusCode::OK,
                Json(IngestResponse {
                    status: "COMPLETED",
                    job_id: manifest.job_id,
                    sha256: server_sha256,
                    stored_path: stored_path_str,
                }),
            )
                .into_response()
        }
        Ok(items) => {
            let _ = fs::remove_file(&final_pdf).await;
            (
                StatusCode::CONFLICT,
                format!("Stale or invalid lease: {items:?}"),
            )
                .into_response()
        }
        Err(err) => {
            let _ = fs::remove_file(&final_pdf).await;
            (StatusCode::INTERNAL_SERVER_ERROR, err.to_string()).into_response()
        }
    }
}

async fn write_temp_and_rename(
    tmp_path: &Path,
    final_path: &Path,
    bytes: &[u8],
) -> Result<(), (StatusCode, &'static str)> {
    let mut file = fs::File::create(tmp_path).await.map_err(|_| {
        (
            StatusCode::INTERNAL_SERVER_ERROR,
            "Failed creating temp PDF",
        )
    })?;
    if file.write_all(bytes).await.is_err() || file.sync_all().await.is_err() {
        let _ = fs::remove_file(tmp_path).await;
        return Err((StatusCode::INTERNAL_SERVER_ERROR, "Failed writing temp PDF"));
    }
    fs::rename(tmp_path, final_path).await.map_err(|_| {
        let _ = std::fs::remove_file(tmp_path);
        (StatusCode::INTERNAL_SERVER_ERROR, "Failed atomic rename")
    })?;
    Ok(())
}

/// Handler `POST /v1/browser-bridge/fail`.
pub async fn handle_fail(
    State(state): State<Arc<BridgeState>>,
    headers: HeaderMap,
    Json(payload): Json<FailRequest>,
) -> Response {
    if let Err(err) = verify_bridge_auth(&headers, state.bridge_token.as_deref()) {
        return err.into_response();
    }

    let Some(mut conn) = state.redis.clone() else {
        return (StatusCode::SERVICE_UNAVAILABLE, "Redis bridge not enabled").into_response();
    };

    let job_key = format!("{JOB_PREFIX}{}", payload.job_id);
    let now_ts = Utc::now().to_rfc3339();

    let active_lease: Option<String> = conn.hget(&job_key, "active_lease_id").await.unwrap_or(None);
    if active_lease.as_deref() != Some(payload.lease_id.as_str()) {
        return (StatusCode::CONFLICT, "Lease mismatch").into_response();
    }

    let attempts: u32 = conn.hget(&job_key, "attempt_browser").await.unwrap_or(1);
    let next = if attempts >= 2 {
        "FAILED_TERMINAL"
    } else {
        "QUEUED_BROWSER"
    };

    let _: redis::RedisResult<()> = redis::pipe()
        .hset(&job_key, "state", next)
        .hset(&job_key, "last_error_tag", &payload.error_code)
        .hset(&job_key, "last_error_detail", &payload.detail)
        .hset(&job_key, "updated_at", &now_ts)
        .hdel(&job_key, "active_lease_id")
        .query_async(&mut conn)
        .await;

    let _: redis::RedisResult<i64> = conn
        .xack(STREAM_KEY, GROUP_NAME, &[&payload.lease_id])
        .await;
    if next == "QUEUED_BROWSER" {
        let _: redis::RedisResult<String> = conn
            .xadd(STREAM_KEY, "*", &[("job_id", payload.job_id.as_str())])
            .await;
    }

    (StatusCode::OK, Json(serde_json::json!({ "state": next }))).into_response()
}

#[cfg(test)]
mod tests {
    use super::*;
    use axum::http::HeaderValue;

    #[test]
    fn validates_pdf_magic_bytes_and_sha256() {
        let html_fake = b"<html>challenge</html>";
        assert_eq!(
            validate_pdf_and_sha256(html_fake, "0000"),
            Err((
                StatusCode::UNPROCESSABLE_ENTITY,
                "Invalid payload: missing %PDF- magic bytes"
            ))
        );

        let pdf_bytes = b"%PDF-1.7 sample";
        let expected = hex::encode(Sha256::digest(pdf_bytes));
        assert_eq!(validate_pdf_and_sha256(pdf_bytes, &expected), Ok(expected));
        assert_eq!(
            validate_pdf_and_sha256(pdf_bytes, "deadbeef"),
            Err((
                StatusCode::UNPROCESSABLE_ENTITY,
                "SHA-256 mismatch between browser and server"
            ))
        );
    }

    #[test]
    fn verifies_bearer_token_and_chrome_extension_origin() {
        let mut headers = HeaderMap::new();
        headers.insert("authorization", HeaderValue::from_static("Bearer tok-123"));
        headers.insert(
            "origin",
            HeaderValue::from_static("chrome-extension://abcdefghijklmnop"),
        );
        assert!(verify_bridge_auth(&headers, Some("tok-123")).is_ok());

        headers.insert("origin", HeaderValue::from_static("https://evil.example"));
        assert_eq!(
            verify_bridge_auth(&headers, Some("tok-123")),
            Err((StatusCode::FORBIDDEN, "Invalid extension origin"))
        );
    }

    #[test]
    fn parses_xautoclaim_entries_correctly() {
        let raw = Value::Array(vec![
            Value::BulkString(b"1797-0".to_vec()),
            Value::Array(vec![Value::Array(vec![
                Value::BulkString(b"1700-0".to_vec()),
                Value::Array(vec![
                    Value::BulkString(b"job_id".to_vec()),
                    Value::BulkString(b"jdih-1".to_vec()),
                ]),
            ])]),
        ]);
        let (cursor, entries) = parse_xautoclaim_response(raw);
        assert_eq!(cursor, "1797-0");
        assert_eq!(entries.len(), 1);
        assert_eq!(entries[0].lease_id, "1700-0");
        assert_eq!(entries[0].job_id.as_deref(), Some("jdih-1"));
    }

    #[test]
    fn extracts_expected_domain_from_target_url() {
        let parsed = url::Url::parse("https://jdih.jatengprov.go.id/produk/12")
            .ok()
            .and_then(|u| u.host_str().map(str::to_string));
        assert_eq!(parsed.as_deref(), Some("jdih.jatengprov.go.id"));
    }
}
