# Arsitektur Hybrid Browser-Assisted Crawler & State Machine (`rust-crawler`)

> **Status:** Rancangan Arsitektur | **Area:** `services/rust-crawler`, `services/satria-mcp`, `storage/documents/`

## 1. Konteks & Tujuan

Beberapa portal produk hukum daerah (seperti `jdih.jabarprov.go.id`) menerapkan proteksi Cloudflare (`HTTP 403` dengan header `cf-mitigated: challenge` atau halaman *Under Attack*), sedangkan portal lain terbuka (`peraturan.bpk.go.id`, `jdih.kemendagri.go.id`, `jdihn.go.id`).

Arsitektur ini memisahkan:
1. **Lapisan Klasifikasi & Fallback Deterministik** di `services/rust-crawler` (`:8110`), dan
2. **Lapisan Akuisisi *Hybrid Browser-Assisted*** di profil browser terpisah milik pengguna (tanpa mengekspor `cf_clearance` ke HTTP client eksternal dan tanpa *CAPTCHA solver* otomatis).

---

## 2. Taksonomi Tag Akses & Klasifikasi `cf-mitigated`

Diimplementasikan pada [taxonomy.rs](file:///home/aseps/MCP/services/rust-crawler/src/taxonomy.rs) dan [scraper_engine.rs](file:///home/aseps/MCP/services/rust-crawler/src/scraper_engine.rs):

| Kondisi Status & Header | Klasifikasi Utama | Tag Observability | Tindakan `rust-crawler` |
| --- | --- | --- | --- |
| `status == 403` dan `cf-mitigated == "challenge"` | `BlockedChallenge` | `block:js-challenge`, `resp:403-challenge` | Hentikan parsing DOM; picu fallback (`alt:bpk` → `alt:jdih-pusat`) atau antrekan ke browser |
| `status == 200` dan `cf-mitigated == "challenge"` | `BlockedChallenge` | `block:js-challenge`, `resp:200-challenge` | Hentikan ekstraksi; picu fallback / antrean browser |
| `cf-mitigated` ada (selain `"challenge"`, mis. `"managed"`) | `BlockedMitigated` | `block:cf-mitigated`, `resp:<status>-mitigated` | Catat nilai header; picu fallback |
| `status == 429` atau (`status == 503` dan `server == "cloudflare"`) | `RateLimitedOrOriginShield` | `block:cf-throttled`, `resp:<status>-cf` | Backoff singkat dengan jitter sebelum fallback |
| `status == 502` atau `status == 504` | `UpstreamGatewayError` | `err:gateway`, `resp:<status>-gateway` | Retry terbatas lalu fallback |
| `status == 200` tanpa `cf-mitigated` & konten valid | `Allowed` | `access:direct` | Lanjutkan ekstraksi Markdown / metadata |

### Catatan Strategi yang Ditolak (`REJECTED_STRATEGIES_NOTE`)
1. **Solver CAPTCHA otomatis:** tidak andal dan melanggar batas keamanan — diganti fallback `alt:*` atau sesi manual di browser.
2. **Proxy gratis publik:** tidak stabil dan berisiko keamanan.
3. **`nodriver` (AGPL-3.0), `camoufox`, `patchright`:** tidak dipakai di reader HTTP Rust karena pertimbangan lisensi dan kompleksitas *stealth evasion*.

---

## 3. Prinsip Desain *Hybrid Browser-Assisted*

1. **Jangan Ekspor `cf_clearance`:** `cf_clearance` terikat pada TLS/HTTP2 *fingerprint* dan IP browser asalnya. Pengambilan halaman/PDF dilakukan **di dalam konteks browser yang sama** (`fetch(pdfUrl, { credentials: "include" })`), bukan memindahkan cookie ke `reqwest`/`curl`.
2. **Browser sebagai *Edge Fetcher*:** browser hanya menyelesaikan sesi di profil terpisah, membaca metadata DOM, dan mengunduh *blob* PDF; parsing berat dan penyimpanan tetap di backend.
3. **Kontrak Payload & *Provenance* Ketat:** setiap hasil dari browser wajib menyertakan `acquisition_mode: "browser-assisted"`, `source_url`, `resolved_pdf_url`, `retrieved_at`, `metadata`, dan `provenance` (`cf_challenge_passed`, `content_type`, `sha256`, `byte_size`).

```json
{
  "job_id": "jdih-jabar-53762",
  "acquisition_mode": "browser-assisted",
  "source_url": "https://jdih.jabarprov.go.id/page/info/produk/53762",
  "resolved_pdf_url": "https://jdih.jabarprov.go.id/...",
  "retrieved_at": "2026-12-16T19:04:00+07:00",
  "metadata": {
    "jenis": "Peraturan Gubernur",
    "nomor": "1",
    "tahun": "2026",
    "tentang": "..."
  },
  "provenance": {
    "cf_challenge_passed": true,
    "content_type": "application/pdf",
    "sha256": "<hex_digest_64_chars>",
    "byte_size": 1048576
  }
}
```

---

## 4. State Machine & Antrean Redis

### 4.1 Definisi State (`JobState`)

```mermaid
flowchart LR
    QD["QUEUED_DIRECT"] --> RD["RUNNING_DIRECT"]
    RD -->|"200 + valid"| OK["COMPLETED"]
    RD -->|"cf-mitigated / 403 / 502"| FB["FALLBACK_BPK"]
    RD -->|"require_authoritative_region"| QB["QUEUED_BROWSER"]
    FB -->|"exact match"| OK
    FB -->|"miss"| FJ["FALLBACK_JDIHN"]
    FJ -->|"exact match"| OK
    FJ -->|"miss"| QB
    QB --> RB["RUNNING_BROWSER"]
    RB -->|"MIME %PDF- & SHA-256 valid"| OK
    RB -->|"gagal / TTL"| FT["FAILED_TERMINAL"]
    QB -->|"TTL habis"| FT
```

- **`require_authoritative_region`:** untuk regulasi daerah terbaru yang belum terindeks di BPK/JDIHN atau membutuhkan lampiran teknis resmi provinsi, rute dapat memotong fallback agregator dan langsung menuju `QUEUED_BROWSER`.
- **Validasi Entitas saat Fallback:** padanan dari `alt:bpk` (`peraturan.bpk.go.id`) maupun `alt:jdih-pusat` (`jdihn.go.id`) wajib mencocokkan minimal **`jenis`**, **`nomor`**, dan **`tahun`** serta menandai `is_fallback: true`.

### 4.2 Struktur Kunci Redis
- `crawl:job:{job_id}` (**Hash**): `state`, `source_url`, `canonical_key`, `attempt_direct`, `attempt_bpk`, `attempt_jdihn`, `attempt_browser`, `route_history`, `last_error_tag`, `updated_at`.
- `crawl:stream:direct` (**Stream**): antrean worker `rust-crawler` untuk pengambilan langsung & fallback HTTP.
- `crawl:stream:browser` (**Stream**): antrean khusus *browser-assisted bridge* (1 *consumer* aktif).
- `crawl:dedupe:{canonical_key}` (**String + TTL**): kunci *idempotency* lintas URL.
- `crawl:circuit:cf:{domain}` (**String + TTL**): *circuit breaker* per domain (mis. 3x `cf-mitigated: challenge` dalam 5 menit → lewati `RUNNING_DIRECT` selama 15 menit).

### 4.3 Guardrail Operasional
- **Atomic State Transition:** gunakan **Redis Lua script** untuk membaca `state`, memperbarui `crawl:job:{job_id}`, dan `XADD` ke stream berikutnya secara atomik.
- **Reclaim Job Menggantung:** *sweeper* 30 detik memakai `XAUTOCLAIM` pada `crawl:stream:browser` (batas 90 detik tanpa `XACK`), transisi ke `FAILED_TERMINAL` bila `attempt_browser >= 2`.
- **Keamanan Local Bridge:** bind `127.0.0.1`, wajib Bearer/Internal Token + validasi `Origin` ekstensi, cek `content-type == application/pdf` dan *magic bytes* **`%PDF-`**, hitung ulang **`SHA-256`**, serta *human-paced throttling* (1 tab aktif, jeda 5–12 detik) pada profil Chrome terpisah.

---

## 5. Peta Implementasi Bertahap

1. **Fase 1 — State Machine & Ingest Gate (`services/rust-crawler`):**
   - `src/state_machine.rs` (`JobState`, `TransitionEvent`, `next_state`, audit trail).
   - `src/ingest.rs` (`POST /v1/ingest/browser-assisted` dengan gate `%PDF-` & `SHA-256` → `storage/documents/browser_assisted/`).
2. **Fase 2 — Redis Streams, Lua Atomic Transition & `XAUTOCLAIM` Sweeper:**
   - Integrasi Redis `:6379` untuk `crawl:job:*`, `crawl:stream:*`, `crawl:dedupe:*`, dan `crawl:circuit:cf:*`.
3. **Fase 3 — Ekstensi Browser Lokal (Profil Chrome Terpisah):**
   - Ekstensi Manifest V3 dengan *human-paced throttling* yang mengirim payload PDF terverifikasi ke endpoint Fase 1.

---

## 6. Spesifikasi Endpoint Ingesti Lokal (`127.0.0.1`)

Seluruh endpoint diikat eksklusif pada loopback (`127.0.0.1:8110` atau gateway FastAPI lokal) dan dilindungi `Authorization: Bearer <LOCAL_BRIDGE_TOKEN>` (dimuat dari `config/env/`, tidak di-hardcode) serta validasi header `Origin: chrome-extension://<EXTENSION_ID>`.

| Endpoint | Fungsi | Status Respons |
| --- | --- | --- |
| `POST /v1/browser-bridge/lease` | Klaim 1 tugas dari `crawl:stream:browser` (`XREADGROUP`), transisi `QUEUED_BROWSER` → `RUNNING_BROWSER` | `200 OK` (ada tugas: `lease_id`, `job_id`, `canonical_key`, `target_url`, `lease_ttl_sec`) / `204 No Content` |
| `POST /v1/browser-bridge/ingest` | Terima `multipart/form-data` (`manifest` JSON + `file` PDF biner), jalankan gate validasi, simpan ke `storage/`, lalu `XACK` | `200 OK` (`COMPLETED`, `sha256`, `stored_path`) / `401` / `422` |
| `POST /v1/browser-bridge/fail` | Laporkan kegagalan/timeout render dari ekstensi untuk transisi/re-queue | `200 OK` |

### Gate Validasi Wajib pada `/v1/browser-bridge/ingest`
1. **Autentikasi & Origin:** verifikasi `Authorization: Bearer` (constant-time) dan `Origin` berawalan `chrome-extension://`.
2. **Signature Biner PDF:** tolak (`422`) bila 5 byte pertama file bukan `%PDF-` (mencegah HTML *challenge* 362 KB tersimpan sebagai PDF korup).
3. **Integritas `SHA-256`:** hitung ulang `SHA-256` di server dan wajib cocok dengan `client_sha256` pada `manifest`.
4. **Validitas Lease:** pastikan `lease_id` masih aktif dan belum direklaim oleh `XAUTOCLAIM`.

---

## 7. Alur Ekstensi Chrome (Manifest V3)

- **Manifest V3 (`manifest.json`):** `permissions: ["tabs", "scripting", "storage", "alarms"]`, `host_permissions` terbatas pada domain target dan `http://127.0.0.1:8110/*`.
- **Service Worker (`sw.js`):** memakai `chrome.alarms` & flag `isBusy` di `chrome.storage.session` (maks. 1 tab kerja aktif), memanggil `/v1/browser-bridge/lease`, membuka tab target non-aktif, lalu melakukan *upload* `FormData`, menutup tab, dan menunggu jeda acak 5–12 detik (*human-paced cooldown*).
- **Content Script (`content.js`):** melakukan *polling* DOM tiap 500 ms (maks. 30 detik) hingga bebas indikator *challenge* dan tautan PDF muncul, mengunduh biner lewat `fetch(resolvedPdfUrl, { credentials: "include" })`, memvalidasi 5 byte `%PDF-` + menghitung `SHA-256` via `crypto.subtle.digest`, lalu mengirim hasil ke `sw.js`.

---

## 8. Redis Lua Scripts Atomik (`EVAL` / `EVALSHA`)

### 8.1 `lease_browser_job.lua` (`XREADGROUP` + `RUNNING_BROWSER`)
Membaca 1 pesan baru (`>`) dari `crawl:stream:browser`, memvalidasi `state == "QUEUED_BROWSER"`, menaikkan `attempt_browser`, menyimpan `active_lease_id`, dan mengubah state menjadi `RUNNING_BROWSER` (non-blocking; lakukan *short polling* di sisi host bila hasil `nil`).

```lua
-- KEYS[1]: stream key ("crawl:stream:browser"), KEYS[2]: job prefix ("crawl:job:")
-- ARGV[1]: group ("browser-workers"), ARGV[2]: consumer_id, ARGV[3]: now_ts, ARGV[4]: max_attempts
local stream_key, job_prefix = KEYS[1], KEYS[2]
local group_name, consumer_id, now_ts = ARGV[1], ARGV[2], ARGV[3]
local max_attempts = tonumber(ARGV[4])

local entries = redis.call("XREADGROUP", "GROUP", group_name, consumer_id, "COUNT", 1, "STREAMS", stream_key, ">")
if not entries or #entries == 0 then return nil end
local messages = entries[1][2]
if not messages or #messages == 0 then return nil end

local lease_id, fields = messages[1][1], messages[1][2]
local job_id = nil
for i = 1, #fields, 2 do
    if fields[i] == "job_id" then job_id = fields[i + 1]; break end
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
    redis.call("HSET", job_key, "state", "FAILED_TERMINAL", "last_error_tag", "err:browser-max-attempts", "updated_at", now_ts)
    redis.call("XACK", stream_key, group_name, lease_id)
    return { "FAILED_MAX_ATTEMPTS", lease_id, job_id }
end

redis.call("HSET", job_key, "state", "RUNNING_BROWSER", "active_lease_id", lease_id, "leased_by", consumer_id, "attempt_browser", tostring(attempts), "updated_at", now_ts)
return { "OK", lease_id, job_id, redis.call("HGET", job_key, "source_url") or "", redis.call("HGET", job_key, "canonical_key") or "", tostring(attempts) }
```

### 8.2 `ack_browser_ingest.lua` (`COMPLETED` + `XACK` + Dedupe Lock)
Dijalankan setelah file `*.tmp` lulus validasi `%PDF-` + `SHA-256` dan di-`rename` secara atomik; menolak `ERR_STALE_LEASE` jika *lease* sudah berpindah tangan akibat `XAUTOCLAIM`.

```lua
-- KEYS[1]: stream, KEYS[2]: job_key, KEYS[3]: dedupe_key
-- ARGV[1]: group, ARGV[2]: lease_id, ARGV[3]: sha256, ARGV[4]: stored_path, ARGV[5]: now_ts, ARGV[6]: dedupe_ttl
local stream_key, job_key, dedupe_key = KEYS[1], KEYS[2], KEYS[3]
local group_name, lease_id, sha256, stored_path, now_ts = ARGV[1], ARGV[2], ARGV[3], ARGV[4], ARGV[5]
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

redis.call("HSET", job_key, "state", "COMPLETED", "acquisition_mode", "browser-assisted", "sha256", sha256, "stored_path", stored_path, "completed_at", now_ts, "updated_at", now_ts)
redis.call("HDEL", job_key, "active_lease_id")
if dedupe_key ~= "" and dedupe_ttl > 0 then
    redis.call("SET", dedupe_key, sha256, "EX", dedupe_ttl)
end
local acked = redis.call("XACK", stream_key, group_name, lease_id)
return { "OK", tostring(acked), sha256 }
```

### 8.3 Urutan Inisialisasi & Operasi File
- Startup: jalankan `XGROUP CREATE crawl:stream:browser browser-workers 0 MKSTREAM` (abaikan `BUSYGROUP`).
- Ingest: tulis ke `*.tmp` → verifikasi `%PDF-` & `SHA-256` → `rename` atomik → panggil `ack_browser_ingest.lua` (hapus file bila `ERR_STALE_LEASE`).

---

## 9. Blueprint Ekstensi Chrome Manifest V3 (`manifest.json` v1.1.0, `sw.js`, `content.js`)

Ekstensi dijalankan pada **profil Chrome terpisah** milik operator/auditor. Koneksi ke `http://127.0.0.1:8110/*` dilakukan dari `sw.js` (bukan dari *content script* HTTPS) agar diizinkan sebagai *loopback* tanpa *Mixed Content*.

- **`manifest.json` (v1.1.0):** `manifest_version: 3`, `permissions: ["tabs", "scripting", "storage", "alarms", "declarativeNetRequest"]`, `host_permissions: ["https://jdih.jabarprov.go.id/*", "http://127.0.0.1:8110/*"]`, `background.service_worker: "sw.js"`.
- **`sw.js` (Service Worker + `declarativeNetRequest`):**
  - Menggunakan `chrome.alarms` (interval ~15 detik) dan lock `activeJob` di `chrome.storage.session` (maks. **1 tab kerja aktif**, *watchdog* 75 detik).
  - Mengklaim tugas via `POST /v1/browser-bridge/lease` (`Authorization: Bearer <LOCAL_BRIDGE_TOKEN>` dari `chrome.storage.local`), membuka tab non-aktif, menyuntikkan `content.js` saat `status === "complete"`, dan menerima pesan ringan `JDIH_METADATA_READY`.
  - Setelah `JDIH_METADATA_READY` diterima, `sw.js` langsung menutup tab kerja (`downloading: true`), memasang *session rule* sementara (`chrome.declarativeNetRequest.updateSessionRules` dengan `initiatorDomains: [chrome.runtime.id]`) untuk menyisipkan `Referer` & `Origin` JDIH Jabar, mengunduh PDF via `fetch(resolvedPdfUrl, { credentials: "include" })`, memvalidasi 5 byte **`%PDF-`** (`0x25 0x50 0x44 0x46 0x2D`), menghitung **`SHA-256`**, mengunggah `FormData` ke `/v1/browser-bridge/ingest`, menghapus *session rule* di blok `finally`, dan menunggu jeda acak **5–10 detik**.
- **`content.js` (Ringan: Hanya Metadata & URL PDF):**
  - Polling DOM tiap 500 ms (maks. 30 detik) memastikan halaman bebas `::IM_UNDER_ATTACK_BOX::` / `#challenge-form` / `#cf-wrapper`.
  - Mencari URL PDF dari `a[href$=".pdf"]`, atribut `[data-file*='.pdf']` / `[data-url*='.pdf']`, atau `iframe[src]` parameter `nama_file` (PDF.js viewer), mengekstrak metadata tabel detail (`table tr`), dan mengirim pesan ringan `JDIH_METADATA_READY` tanpa mengalokasikan buffer PDF di *renderer* tab.

### Catatan Penyesuaian Sebelum Pengujian Lokal
- **Verifikasi Path Aset PDF:** cek URL `.pdf` aktual di tab *Network* DevTools saat `viewer.js` memuat dokumen (mis. `/assets/dokumen/...` atau `/uploads/...`) dan sesuaikan fallback di `findPdfUrl()`.
- **Dokumen Berukuran Besar:** untuk PDF puluhan MB, simpan biner di *IndexedDB* / `chrome.storage.session` bersama daripada `Array.from(bytes)` di `chrome.runtime.sendMessage` agar penggunaan memori tetap ringan.

---

## 10. Referensi Implementasi Rust (`axum` + `redis-rs`)

- **Dependensi Inti:** `axum` (`multipart`), `tokio`, `redis` (`tokio-comp`, `aio`, `script`), `serde`, `serde_json`, `sha2`, `hex`, `chrono`.
- **Startup (`SCRIPT LOAD` & `XGROUP`):**
  1. Inisialisasi `ConnectionManager` ke Redis (`127.0.0.1:6379`).
  2. Jalankan `XGROUP CREATE crawl:stream:browser browser-workers 0 MKSTREAM` (abaikan `BUSYGROUP`).
  3. Muat `LEASE_LUA` dan `ACK_INGEST_LUA` memakai `redis::Script::prepare_invoke().load_async(&mut conn)` saat startup; `invoke_async` otomatis memakai `EVALSHA` dan menangani `NOSCRIPT` bila cache Redis ter-flush.
- **Handler Endpoint:**
  - `/v1/browser-bridge/lease` → verifikasi Bearer token + `Origin: chrome-extension://`, panggil `lease_script`, kembalikan `200` / `204`.
  - `/v1/browser-bridge/ingest` → baca `manifest` + `file` (`multipart/form-data`), cek `%PDF-`, hitung `SHA-256`, tulis ke `*.tmp` → `fs::rename`, panggil `ack_script` (hapus file bila `ERR_STALE_LEASE`), tulis sidecar `.meta.json`.
  - `/v1/browser-bridge/fail` → cocokkan `active_lease_id`, transisikan ke `FAILED_TERMINAL` bila `attempt_browser >= 2` atau *re-queue* ke `crawl:stream:browser`.

### Catatan Adaptasi ke Workspace `/home/aseps/MCP`
- **Higiene Secret (`AGENTS.md` & `rust-engineering`):** muat `LOCAL_BRIDGE_TOKEN` dan `REDIS_URL` (dengan `AUTH` Redis dari `config/env/`), gunakan perbandingan token *constant-time*, dan hindari `.unwrap()`/`.expect()` di kode produksi.
- **Batas Multipart Axum:** pasang `.layer(DefaultBodyLimit::max(50 * 1024 * 1024))` pada `Router` agar dokumen lampiran > 2 MB tidak ditolak `413 Payload Too Large`.
- **Penempatan Layanan:** gabungkan router `/v1/browser-bridge/*` ke dalam `services/rust-crawler` (`:8110`, sudah terdaftar di `config/port-registry.json`) atau daftarkan port baru di `config/port-registry.json` bila dipisah sebagai service tersendiri.

---

## 11. Background Sweeper (`XAUTOCLAIM` + `reclaim_stale_browser_job.lua`)

Untuk mencegah job `RUNNING_BROWSER` menggantung di Pending Entries List (PEL) saat tab Chrome tertutup atau *extension* terputus:

- **Interval & Batas Waktu:** `SWEEP_INTERVAL_SEC = 30`, `LEASE_MIN_IDLE_MS = 90_000` (memberi jeda 15 detik di atas *watchdog* `sw.js` yang 75 detik agar ekstensi sempat mengirim `/fail` lebih dulu), `MAX_BROWSER_ATTEMPTS = 2`, consumer ID `sweeper-reclaimer-01`.
- **Alur `spawn_browser_sweeper`:**
  1. Memindai PEL via `XAUTOCLAIM crawl:stream:browser browser-workers sweeper-reclaimer-01 90000 <cursor> COUNT 20` hingga kursor kembali ke `"0-0"`.
  2. Menjalankan `reclaim_stale_browser_job.lua` secara atomik:
     - Jika `state != "RUNNING_BROWSER"` atau `active_lease_id != stale_lease_id` → langsung `XACK` (`SKIP_NOT_ACTIVE`).
     - Hapus `active_lease_id` (`HDEL`) + `XACK` pesan lama (sehingga *late upload* ditolak oleh `ERR_STALE_LEASE` di `ack_browser_ingest.lua`).
     - Jika `attempt_browser >= 2` → set `state = "FAILED_TERMINAL"` (`err:browser-lease-timeout`).
     - Jika `< 2` → `XADD` pesan baru ke `crawl:stream:browser` dan kembalikan `state = "QUEUED_BROWSER"` (`warn:browser-lease-reclaimed`).

---

## 12. Optimasi *Data Plane* Ekstensi untuk PDF Berukuran Besar (> 5–50 MB)

Untuk menghindari pembengkakan memori ~4–8x akibat `Array.from(bytes)` melalui `chrome.runtime.sendMessage`, pisahkan *control plane* (metadata ringan) dari *data plane* (biner PDF):

| Pendekatan | Beban Memori & CPU | Dukungan File > 50 MB | Catatan Teknis |
| --- | --- | --- | --- |
| **Opsi 1 (Utama): `sw.js` Fetch + `declarativeNetRequest`** | **Terendah** (langsung `Blob` di `sw.js`) | Sangat baik | `content.js` hanya mengirim `resolvedPdfUrl` + metadata; `sw.js` memasang `sessionRules` sementara untuk `Referer` lalu `fetch()` langsung memakai *cookie jar* profil yang sama. |
| **Opsi 2B (Cadangan): `executeScript` Chunked `ArrayBuffer`** | **Rendah** (Structured Clone per 8 MB) | Sangat baik | `content.js` menyimpan `window.__JDIH_STAGED_PDF__`; `sw.js` menarik potongan 8 MB via `chrome.scripting.executeScript` (*Structured Clone*, bukan JSON) lalu menghapus variabel staging sebelum tab ditutup. |
| **`Array.from(bytes)` via `sendMessage`** | **Tinggi** | Rawan OOM | Hanya layak untuk dokumen kecil (< 5 MB). |
