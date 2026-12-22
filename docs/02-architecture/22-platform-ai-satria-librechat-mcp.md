# 22-platform-ai-satria-librechat-mcp — Cetak Biru & Laporan Fase 0 Platform AI Berdaulat (LibreChat + `satria-mcp`)

> Cetak biru arsitektur, strategi bisnis dua tahap (Ritel → APBN/APBD), desain RBAC `satria-mcp`, serta laporan implementasi Fase 0.

---

## Overview

Dokumen ini merupakan sumber kebenaran arsitektur untuk pembangunan **Platform AI Berdaulat (*Sovereign AI Workbench*)** di atas ekosistem MCP Unified menggunakan antarmuka web **LibreChat** (`:3080`) dan gateway RBAC **`satria-mcp`** (`:8107`), berdampingan dengan kanal **WhatsApp Bot** yang sudah beroperasi (`:3001` / `:8105`).

Strategi pengembangan dibagi menjadi dua tahap:
1. **Fase 1 (B2C Ritel / Prosumer)** — validasi kebutuhan lapangan dan *unit economics* dengan akses ganda: *Managed Credits* (Midtrans QRIS) dan *Bring Your Own Key* (BYOK).
2. **Fase 2 (B2B / B2G APBN & APBD)** — paket instansi berdaulat untuk Kementerian Dalam Negeri (Kemendagri) dan Pemerintah Daerah.

---

## 1. Peta Lokasi & Pemanfaatan Infrastruktur Tersedia

Sesuai [Konvensi Proyek](../00-meta/04-project-conventions.md) dan [Port Registry](../../config/port-registry.json):

- **Virtual Environment Tunggal**: Seluruh komponen Python menggunakan `.venv/` di root proyek (dilarang membuat `.venv` lokal baru).
- **Manajemen Secret**: Kredensial nyata hanya disimpan di `config/env/` (izin `600`, tidak di-commit), sedangkan template disimpan pada `.env.example`.
- **Storage Isolation**: Upload pengguna, output `.docx`/`.pdf`, dan log diarahkan ke `storage/` dan `logs/`.

### Penempatan Direktori & Layanan

| Komponen | Status | Lokasi Relatif | Peran dalam Sistem |
|---|---|---|---|
| **Core MCP & Gateway** | *Sudah ada* | [`core/mcp-unified/`](../../core/mcp-unified/mcp_server_sse.py) (`:8000` SSE, `:8001` Gateway) | Mesin inti RAG, legal tools, OCR, dan orkestrasi internal (tetap privat) |
| **JEV & MAF Orchestration** | *Sudah ada* | [`servers/decision/`](../../servers/decision/main.py) (`:8009`) & [`servers/orchestrator/`](../../servers/orchestrator/main.py) (`:8010`) | *Triage* CPU deterministik (TF-IDF + LogisticRegression) & orkestrasi *Dual-Track Legal* |
| **Vane & Web Scraper** | *Sudah ada* | [`vane_connector.py`](../../core/mcp-unified/integrations/vane_connector.py) (`SearxNG :8091`, `Lightpanda :9222`) & [`web_scraping/`](../../core/mcp-unified/integrations/web_scraping/README.md) | Riset web & hukum tersitasi (*3-tier synthesis*) serta pipeline kurasi JDIH 4-level |
| **ULA SOP & `mcp-ula`** | *Dalam pembangunan* | [`workspace/ula-sop-discovery/`](../../workspace/ula-sop-discovery/README.md) | Basis data korespondensi ULA pelengkap SRIKANDI (khusus internal/B2G) |
| **Bot WhatsApp & Webhook** | *Sudah ada* | [`services/whatsapp-bot-ai/`](../../services/whatsapp-bot-ai) (`:3001`) & [`apps/satria-bot/`](../../apps/satria-bot/src/main.py) (`:8105`, `:8106`) | Kanal notifikasi proaktif & *quick-capture* seluler (berjalan paralel) |
| **Database & Cache** | *Sudah ada* | PostgreSQL Docker `mcp-postgres` (`:5432`), PostgreSQL native `mcp_knowledge` (`:5433`), Redis (`:6379`), Ollama (`:11434`), docTR (`:8090`) | `:5432` dipakai untuk aplikasi/billing/vektor ritel (terisolasi dari `:5433` produksi); `:6379` untuk antrean job & kuota |
| **`satria-mcp` (Manifest & RBAC)** | *Fase 0 Selesai* | [`services/satria-mcp/`](../../services/satria-mcp/README.md) (`:8107`) | **MCP Facade Server Mandiri**: kurasi 9 tool awal, RBAC, profil rekursif non-PII, & kuota |
| **LibreChat Stack (UI + DB Adapter)** | *Fase 0 Selesai* | [`services/librechat/`](../../services/librechat/README.md) (`:3080`, FerretDB `:27017`) | Antarmuka chat (Agents, BYOK, `balance`) memakai FerretDB di atas PostgreSQL `:5432` |
| **Billing Service (Midtrans)** | *Rencana Fase 2* | `workspace/satria-billing/` (`:8108`) | Halaman checkout QRIS & penerima webhook Midtrans idempoten |

### Strategi Database (Tanpa Menambah Engine Baru)
1. LibreChat membutuhkan protokol MongoDB (`MONGO_URI`). Untuk memaksimalkan mesin **PostgreSQL (`:5432` `mcp-postgres`)** yang sudah berjalan, stack LibreChat menggunakan **FerretDB (`:27017`)** yang menerjemahkan protokol MongoDB ke database `librechat_app` di PostgreSQL `:5432` *(dengan opsi fallback ke container MongoDB khusus internal bila pada pengujian Fase 1 ditemukan kendala kompatibilitas Mongoose)*.
2. Database produksi internal **`mcp_knowledge` (`:5433`)** dijaga **terpisah penuh** dari data pengguna ritel dan transaksi billing.

---

## 2. Arsitektur Teknis End-to-End

```mermaid
flowchart LR
    U["Pengguna Web (Ritel / ASN)"] -->|HTTPS| CF["Cloudflare Tunnel + Turnstile"]
    CF -->|UI & API| LC["LibreChat Server (:3080)"]
    CF -->|Webhook Midtrans| BILL["Billing Service (:8108)"]

    LC -->|Saldo & History| FDB["FerretDB (:27017)"]
    FDB --> PG5432[("PostgreSQL Docker (:5432)")]
    BILL -->|Verifikasi Signature + Idempotent Update| FDB
    BILL -->|Order & Ledger| PG5432
    BILL <-->|Snap / QRIS API| MT["Midtrans Gateway"]

    LC -->|LLM Cloud (Server Key / BYOK)| LLM["Gemini / OpenAI / Anthropic / Groq"]
    LC -->|LLM Lokal Privat| OL["Ollama (:11434)"]

    LC -->|"MCP Lokal (Bearer Token / User Header)"| SMCP["satria-mcp (:8107) — RBAC & Metering"]
    SMCP -->|Antrean Job & Kuota| RD[("Redis (:6379)")]
    SMCP -->|Data Ritel & Audit| PG5432
    SMCP -->|Referensi Regulasi Read-Only| PG[("PostgreSQL pgvector (:5433)")]
    SMCP -->|OCR Lokal Hemat Biaya| DOC["docTR OCR (:8090)"]

    SMCP -->|Triage CPU & Policy Routing| JEV["JEV Decision (:8009)"]
    SMCP -->|Orkestrasi Dual-Track| MAF["MAF Orchestrator (:8010)"]
    SMCP -->|Riset Web & Hukum| VANE["Vane / SearxNG (:8091)"]
    SMCP -->|Korespondensi Instansi Fase 2| ULA["mcp-ula (ULA-SRIKANDI)"]
    SMCP -->|Domain Logic Terkurasi| UNIFIED["mcp-unified (:8000 / :8001)"]

    SCRAPE["Web Scraping Bridge (JDIH + Lightpanda :9222)"] -->|Kurasi Berkala 4-Level| PG

    WA["WhatsApp Users"] <--> WAB["whatsapp-bot-ai (:3001)"] <--> SAT["satria-bot (:8105)"]
    SAT --> UNIFIED
```

### Aturan Isolasi Jaringan
1. Hanya **LibreChat (`:3080`)** dan endpoint webhook **Billing (`:8108`)** yang dibuka melalui Cloudflare Tunnel; `satria-mcp` (`:8107`), `mcp-unified` (`:8000`), JEV (`:8009`), MAF (`:8010`), dan seluruh database hanya mengikat ke `127.0.0.1` / jaringan Docker internal.
2. Webhook pembayaran wajib memverifikasi `signature_key` dan menerapkan *idempotency check* berdasarkan `order_id`.
3. Jalur WhatsApp (`:3001` / `:8105`) tetap aktif paralel untuk notifikasi proaktif dan *quick-capture*.

---

## 3. Desain `satria-mcp`, RBAC, dan 9 Tool Awal Ritel

### A. Klasifikasi Zona Risiko
- **Zona Hijau (`green`)**: *Read-only* publik & utilitas privat aman (terbuka di Tier `free` & `pro`).
- **Zona Kuning (`yellow`)**: Komputasi berat / berkuota (OCR, riset mendalam, analisis Track A/B — terbuka di Tier `pro`+ dengan kuota).
- **Zona Oranye (`orange`)**: Workflow instansi internal (`mcp-ula` internal, Srikandi, SIKERJA, notifikasi WA) — **dikunci total pada mode `retail`**, hanya dibuka pada Fase 2 instansi.
- **Zona Merah**: Tool infrastruktur host (`run_shell`, tulis filesystem host, DDL/DML DB langsung) — **tidak pernah didaftarkan di manifest**.

### B. Daftar 9 Tool Awal Ritel (`RETAIL_TOOL_CATALOG`)

| No | Tool | Zona & Tier | Pemetaan / Mekanisme |
|---|---|---|---|
| 1 | `cari_regulasi` | Hijau (`free`) | `vane_legal_search` / `legal_research` (*read-only*, sitasi sumber resmi) |
| 2 | `riset_cepat` | Hijau (`free`) | `vane_search` (filter domain aman, kuota harian) |
| 3 | `cek_kewenangan_daerah` | Hijau (`free`) | `legal_verify_jurisdiction` + `legal_verify_hierarchy` (UU 23/2014 & UU 12/2011) |
| 4 | `lacak_korespondensi` | Hijau (`free`) | Store privat per `(tenant_id, user_id)` (**Opsi A**: nol akses ke data internal PUU/Sekretariat) |
| 5 | `kelola_profil_saya` | Hijau (`free`) | Kontrol `view` / `update` / `reset` atas profil kerja rekursif non-PII (UU PDP) |
| 6 | `cek_status_job` | Hijau (`free`) | Cek progres antrean job berat di Redis (`:6379`) |
| 7 | `analisis_naskah_hukum` | Kuning (`pro`) | Komposit MAF Dual-Track (`legal_deontic_verify`, `legal_anatomy_validate`, `legal_harmonization_matrix` / `legal_opinion_irac`) |
| 8 | `riset_mendalam` | Kuning (`pro`) | `vane_deep_research` (`save_to_kb` dialihkan ke namespace privat `:5432`) |
| 9 | `ekstrak_dokumen` | Kuning (`pro`) | `universal_document_extract` + `docTR` (`:8090`) via antrean asinkron Redis |

### C. Workflow Pemetaan Profil Rekursif (Berjaminan Keamanan Data)

```mermaid
flowchart TD
    R["1. Request Masuk (Header User / Bearer Token)"] --> P1["2. Resolve RBAC + Persona Profile"]
    P1 --> P2["3. Gate Tool & Kuota (list_tools / call_tool Filter)"]
    P2 --> P3["4. Context Enrichment -> JEV (:8009) & MAF (:8010)"]
    P3 --> P4["5. Eksekusi Tool (Namespace Privat tenant_id:user_id)"]
    P4 --> P5{"6. Validator Skema Non-PII & Anti-Injection"}
    P5 -->|"Lolos Whitelist"| P6["Update Persona State Terbatas + Telemetry Agregat"]
    P5 -->|"Terindikasi PII / Injection"| P7["Tolak Update (HTTP 422)"]
```

Empat jaminan keamanan profil rekursif di [`profile_store.py`](../../services/satria-mcp/src/profile_store.py):
1. **Strict Schema Whitelist**: hanya menyimpan atribut kerja non-PII (`profession_segment`, `jurisdiction_level`, `preferred_legal_track`, `output_style`, `domain_focus`); menolak NIK 16 digit, NIP 18 digit, email, nomor HP, serta pola *prompt injection*.
2. **Isolasi Total**: dikunci per `(tenant_id, user_id)` dan namespace `satria:user:{tenant_id}:{user_id}`.
3. **Bounded Size & Confidence**: maksimal 5 label `domain_focus` dan skor kepercayaan terikat `[0.0, 1.0]`.
4. **Hak Kontrol Penuh (UU PDP)**: tersedia aksi `view`, `update`, `reset`, dan `stateless_mode`.

### D. Pola Pertumbuhan & Promosi Fitur Berbasis MCP
Setiap tool di [`catalog.py`](../../services/satria-mcp/src/catalog.py) membawa metadata promosi (`slug`, `min_tier`, `status`, `promo_summary`) yang diekspos melalui endpoint `GET /catalog`. Penambahan tool baru di `services/satria-mcp/` otomatis tersedia di LibreChat (*zero-frontend rework*) dan langsung sinkron dengan halaman promosi/landing.

---

## 4. Integrasi Subsistem Ekosistem & Pengaya

1. **JEV (`:8009`) & MAF (`:8010` — *Dual-Track Legal*)**:
   JEV melakukan *triage* di CPU sebelum memanggil LLM berat, sedangkan MAF mengeksekusi komposit **Track A (Perancang PUU — Ditjen PP)** dan **Track B (Analis Hukum — BPHN)** secara deterministik agar model LLM ekonomis pada mode BYOK tetap konsisten.
2. **`mcp-ula` (Korespondensi ULA–SRIKANDI)**:
   Berbasis hasil [`workspace/ula-sop-discovery/`](../../workspace/ula-sop-discovery/README.md). Pada Fase 1 Ritel, data instansi dikunci total (`lacak_korespondensi` berjalan terisolasi per-user); pada Fase 2 B2G, `mcp-ula` dibuka untuk peran instansi terotorisasi.
3. **Vane Research (`SearxNG :8091` + `Lightpanda :9222`)**:
   Mengaya pencarian hukum tersitasi dengan pembatasan kuota `vane_deep_research` dan pengalihan `save_to_kb` ke namespace privat `:5432`.
4. **Web Scraping Knowledge Bridge vs OpenHands**:
   - [`web_scraping/`](../../core/mcp-unified/integrations/web_scraping/README.md) (`jdih_extractor` + validator 4-level) dijalankan **khusus sebagai pipeline backend terjadwal** pada domain JDIH ter-whitelist (tidak dibuka sebagai scraper URL bebas untuk mencegah SSRF).
   - [`openhands/`](../../core/mcp-unified/integrations/openhands/bridge.py) adalah agen coding otonom dalam Docker sandbox dan tetap dipertahankan **khusus perkakas internal pengembang**.

---

## 5. Strategi Komersialisasi: Fase 1 (Ritel) → Fase 2 (Kemendagri & Pemda)

### A. Fase 1 Ritel (Dual-Mode: Managed Credits + BYOK)
- **Hitungan Kredit LibreChat**: Rasio bawaan adalah `1.000 tokenCredits = $0.001 USD` (`1.000.000 kredit = $1.00 USD`). Paket berbayar via **Midtrans QRIS** harus memperhitungkan kurs, margin API, biaya QRIS (~0,7%), serta pemisahan **kuota tool berat `satria-mcp`** (OCR & riset mendalam) agar biaya server tidak jebol.
- **Mode BYOK (`user_provided`)**: Berjalan berdampingan sejak Beta bagi pengguna mahir, tetap tunduk pada tier RBAC dan kuota `satria-mcp`.
- **Pengamanan Registrasi Publik**: `ALLOW_EMAIL_VERIFICATION=true`, Cloudflare Turnstile, pembatasan model bagi user gratisan, dan ledger idempoten untuk webhook Midtrans.

### B. Fase 2 B2B / B2G (APBN & APBD) — 5 Pilar Branding Kemendagri
1. **PUU & Legal Copilot** (harmonisasi regulasi, uji kewenangan UU 23/2014, Matriks DIM, Naskah Akademik).
2. **Smart Naskah Dinas** (kaskade Nota Dinas berjenjang 3-Tier `.docx`).
3. **Srikandi & Korespondensi Hub** (ringkasan surat scan, deteksi tunggakan disposisi, integrasi `mcp-ula`).
4. **SIKERJA & TU Copilot** (konversi catatan kerja harian menjadi draf laporan kinerja patuh jam WIB).
5. **Sovereign Workspace** (RBAC jabatan, *PII Redaction Gateway* + *Policy Routing* ke Ollama lokal untuk dokumen rahasia, SSO OIDC/Keycloak, dan audit trail SPBE).

---

## 6. Laporan Eksekusi & Verifikasi Fase 0 (2026-11-12)

### Pekerjaan yang Telah Diselesaikan
1. **Registrasi Port (`config/port-registry.json` v1.5 — 49 entri)**:
   - Terdaftar: `3080` (`librechat-web`), `8107` (`satria-mcp`), `8108` (`satria-billing`), dan `27017` (`librechat-ferretdb`).
   - Hasil cek port sebelum registrasi: keempat port bebas pakai (`ss -tln`).
2. **Scaffolding [`services/satria-mcp/`](../../services/satria-mcp/README.md)** *(memakai `/home/aseps/MCP/.venv/`)*:
   - `src/config.py`, `src/rbac.py`, `src/catalog.py`, `src/profile_store.py`, `src/correspondence_store.py`, `src/quota.py`, `src/server.py`, `.env.example`, `pyproject.toml`, dan `tests/test_fase0_foundation.py`.
3. **Scaffolding [`services/librechat/`](../../services/librechat/README.md)**:
   - `docker-compose.yml` (LibreChat + FerretDB → PostgreSQL `:5432`), `librechat.yaml` (konfigurasi `balance`, Ollama lokal, BYOK, dan `mcpServers`), `.env.example`, dan `README.md`.

### Bukti Verifikasi (Setelah Edit Terakhir)
- Validasi JSON `config/port-registry.json`: **Lulus** (`ports: 49`).
- Lint Ruff (`/home/aseps/MCP/.venv/bin/ruff check /home/aseps/MCP/services/satria-mcp`): **All checks passed!**.
- Unit Test (`/home/aseps/MCP/.venv/bin/python -m pytest /home/aseps/MCP/services/satria-mcp/tests -v`): **5 passed in 0.22s** (0 warning):
  - `test_health_and_public_catalog_has_9_tools`
  - `test_rbac_free_vs_pro_tools_filtering`
  - `test_free_user_blocked_from_pro_and_unknown_internal_tools`
  - `test_recursive_profile_rejects_pii_and_prompt_injection`
  - `test_lacak_korespondensi_strict_per_user_isolation`

### Catatan Ruang Lingkup yang Belum Dijalankan pada Fase 0
- Telah dilanjutkan ke **Fase 1 (Sub-fase 1A)** pada bagian di bawah; aktivasi runtime database/container masuk ke **Sub-fase 1B**.

---

## 7. Laporan Eksekusi & Verifikasi Fase 1 — Sub-fase 1A (2026-11-12)

### Pekerjaan yang Telah Diselesaikan
1. **Transport MCP SSE & Skema Resmi ([`mcp_sse.py`](../../services/satria-mcp/src/mcp_sse.py) & [`schemas.py`](../../services/satria-mcp/src/schemas.py))**:
   - Mengimplementasikan server MCP resmi (`mcp.server.Server("satria-mcp")`) dengan `RobustSseServerTransport("/sse/messages/")` dan `ResponseAlreadySent`.
   - Sesi SSE diautentikasi via Bearer Token dan diikat ke `contextvars` sehingga `list_tools()` hanya menampilkan 6 tool untuk `free` dan 9 tool untuk `pro` lengkap dengan `inputSchema`.
2. **Dispatcher Terpadu & Upstream Bridge ([`dispatcher.py`](../../services/satria-mcp/src/dispatcher.py) & [`upstream_bridge.py`](../../services/satria-mcp/src/upstream_bridge.py))**:
   - Menyatukan eksekusi tool HTTP `/mcp/call` dan MCP SSE `call_tool` dalam [`ToolDispatcher`](../../services/satria-mcp/src/dispatcher.py).
   - Menghubungkan tool regulasi/riset/analisis ke `mcp-unified` (`:8000/sse`), JEV (`:8009` dengan fallback deterministik lokal), dan `docTR` (`:8090`).
   - Pengaman aktif: `riset_mendalam` memaksa `save_to_kb=False` ke upstream agar `:5433` global aman, dan `ekstrak_dokumen` memvalidasi sandbox path upload serta menjalankan job asinkron.
3. **Adapter Persistensi PostgreSQL & Redis ([`pg_stores.py`](../../services/satria-mcp/src/pg_stores.py) & [`redis_backend.py`](../../services/satria-mcp/src/redis_backend.py))**:
   - Menyiapkan `PostgresProfileStore`, `PostgresCorrespondenceStore` (parameterized queries), `RedisQuotaManager`, dan `RedisJobQueue` (`:6379`) berdampingan dengan adapter in-memory untuk unit test.
4. **Temuan Lingkungan untuk Sub-fase 1B**:
   - `mcp-redis` (`:6379`) mensyaratkan autentikasi password (`NOAUTH`), sehingga `.env.example` diperbarui dengan placeholder password Redis.
   - Host memiliki `Docker version 29.1.3` tanpa plugin `docker compose` / `docker-compose`, sehingga container `ferretdb` dan `librechat` pada Sub-fase 1B dijalankan via `docker run` (atau setelah `docker-compose-v2` dipasang).

### Bukti Verifikasi (Setelah Edit Terakhir)
- Lint Ruff (`/home/aseps/MCP/.venv/bin/ruff check /home/aseps/MCP/services/satria-mcp`): **All checks passed!**.
- Unit & Integrasi Test (`/home/aseps/MCP/.venv/bin/python -m pytest /home/aseps/MCP/services/satria-mcp/tests -v`): **9 passed in 1.33s** (5 test Fase 0 + 4 test Fase 1 di [`test_fase1_mcp_sse.py`](../../services/satria-mcp/tests/test_fase1_mcp_sse.py)).
- Validasi sintaks YAML `services/librechat/docker-compose.yml` & `librechat.yaml`: **YAML OK**.

### Status Persetujuan & Eksekusi Sub-fase 1B
- Seluruh langkah Sub-fase 1B telah disetujui dan dijalankan pada **2026-11-12** (rincian temuan dan verifikasi pada Bagian 8 di bawah).

---

## 8. Laporan Eksekusi & Verifikasi Fase 1 — Sub-fase 1B (Runtime PoC Lokal)

### Pekerjaan & Penyesuaian Teknis Nyata
1. **Inisialisasi Role & Database Terisolasi di `mcp-postgres` (`:5432`)**:
   - Membuat role `satria_app` dan dua database terisolasi: `satria_retail` (tabel `satria_user_profiles` & `satria_private_correspondence`) dan `librechat_app` — tanpa menyentuh `:5433` (`mcp_knowledge`).
   - Menyiapkan `config/env/.env.satria-mcp` dan `config/env/.env.librechat` (izin `0600`, bebas tabrakan kunci env).
2. **Evaluasi Live FerretDB v1 → Aktivasi Rencana Cadangan `mongo:7`**:
   - Pengujian langsung menunjukkan FerretDB `v1.24.2` gagal pada port debug `:8088` (terpakai `ghs-keuangan-api`) dan belum mendukung opsi indeks TTL `expireAfterSeconds` yang diwajibkan koleksi `AgentTriggerDelivery` LibreChat `v0.8.8`.
   - Mengaktifkan rencana cadangan [`run-librechat.sh`](../../services/librechat/run-librechat.sh): `mongo:7` di `127.0.0.1:27017` (data di `storage/librechat/mongo/`) khusus store internal LibreChat, sedangkan `satria-mcp` tetap memakai PostgreSQL `:5432` + Redis `:6379` (DB `/2`). Entri port `27017` diperbarui di [Port Registry](../../config/port-registry.json).
3. **Hardening SSRF MCP di [`librechat.yaml`](../../services/librechat/librechat.yaml)**:
   - LibreChat `v0.8.8` menolak akses MCP lokal sebelum whitelist dikonfigurasi (`Domain "http://127.0.0.1:8107" is not allowed`). Ditambahkan `mcpSettings.allowedDomains: ["127.0.0.1:8107"]` dan `version: 1.3.17`.
4. **Boot Layanan Lokal**:
   - `satria-mcp` aktif di `127.0.0.1:8107` via [`run-satria-mcp.sh`](../../services/satria-mcp/scripts/run-satria-mcp.sh).
   - `satria-librechat-mongo` (`:27017`) dan `satria-librechat-web` (`127.0.0.1:3080`) aktif dengan `--network host`.

### Bukti Verifikasi Live PoC (2026-11-12)
- **Handshake LibreChat ↔ `satria-mcp` SSE (`/sse`)**:
  - `[MCP][satria-free]`: inisialisasi `104ms`, **6 tools** terdeteksi (`cari_regulasi`, `riset_cepat`, `cek_kewenangan_daerah`, `lacak_korespondensi`, `kelola_profil_saya`, `cek_status_job`).
  - `[MCP][satria-pro]`: inisialisasi `101ms`, **9 tools** terdeteksi (6 tool Free + `analisis_naskah_hukum`, `riset_mendalam`, `ekstrak_dokumen`).
- **Uji End-to-End API LibreChat (`127.0.0.1:3080`)**:
  - `GET /` → `200 OK`; `POST /api/auth/register` → `200`; `POST /api/auth/login` → `200`.
  - `GET /api/balance` → `200` dengan saldo awal `tokenCredits: 50000`, `autoRefillEnabled: false`.
  - `GET /api/endpoints` → `200` (`Ollama Lokal`, `OpenAI (BYOK)`, `Gemini (BYOK)`).
  - `GET /api/mcp/tools` → `200`.
- **Uji Live `satria-mcp` (`:8107`) ke DB & Upstream**:
  - `lacak_korespondensi` (`create` & `search`) ke PostgreSQL `satria_retail` (`:5432`) & kuota Redis DB `/2` (`:6379`): sukses (`count: 1`).
  - `cari_regulasi` melalui SSE `:8107` meneruskan pemanggilan ke `mcp-unified` (`:8000/sse` → `vane_legal_search`): `ok: True`.

### Catatan Ruang Lingkup yang Belum Dijalankan pada Fase 1B
- Uji interaktif percakapan UI browser menggunakan LLM aktif (Ollama lokal / BYOK API key) + aktivasi `SCHEDULES_SINGLE_PROCESS=true` / `USE_REDIS_STREAMS` pada LibreChat (saat ini scheduler write route dinonaktifkan oleh LibreChat karena berjalan single-process tanpa Redis streams).
- Layanan `workspace/satria-billing/` (`:8108` Midtrans QRIS) telah dilanjutkan ke **Sub-fase 2A** pada bagian di bawah.

---

## 9. Laporan Eksekusi & Verifikasi Fase 2 — Sub-fase 2A (`satria-billing`)

### Pekerjaan yang Telah Diselesaikan
1. **Dependensi Runtime (`.venv`)**:
   - Memasang `pymongo` (`4.19.0`) dan memperbarui `pyOpenSSL` (`25.3.0` → `26.4.0`) agar kompatibel dengan `cryptography 50.0.0` yang terpasang di `.venv`.
2. **Service [`workspace/satria-billing/`](../../workspace/satria-billing/README.md) (`127.0.0.1:8108`)**:
   - [`packages.py`](../../workspace/satria-billing/src/packages.py): paket `hemat` (Rp 35.000 → `1.000.000` kredit + 50 OCR / 100 heavy), `analis` (Rp 99.000 → `3.000.000` kredit + 250 OCR / 250 heavy), `prosumer` (Rp 249.000 → `8.000.000` kredit + 1.000 OCR / 1.000 heavy).
   - [`midtrans.py`](../../workspace/satria-billing/src/midtrans.py): klien asinkron Midtrans Snap API (`httpx.AsyncClient`), verifikasi `signature_key` SHA-512 (*constant-time*), serta mode simulator lokal bertanda tangan SHA-512 yang terkunci otomatis jika `MIDTRANS_IS_PRODUCTION=true`.
   - [`ledger.py`](../../workspace/satria-billing/src/ledger.py): tabel PostgreSQL `:5432` `satria_billing_orders` & `satria_user_entitlements` (claim atomik `WHERE status != 'paid'`) dan sink kredit asinkron `MongoLibreChatCreditSink` (`balances` + `transactions` di `:27017`).
   - [`server.py`](../../workspace/satria-billing/src/server.py): UI checkout `/`, `/api/v1/billing/packages` (sinkron dengan `satria-mcp :8107/catalog`), `/api/v1/billing/checkout`, `/api/v1/billing/midtrans/webhook`, dan `/api/v1/billing/simulator/pay/{order_id}`.
   - Runtime env `config/env/.env.satria-billing` (izin `0600`) & launcher [`run-satria-billing.sh`](../../workspace/satria-billing/scripts/run-satria-billing.sh).

### Bukti Verifikasi Sub-fase 2A (Setelah Edit Terakhir)
- **Lint Ruff & Unit Test**:
  - `ruff check services/satria-mcp workspace/satria-billing` → `All checks passed!`.
  - `pytest workspace/satria-billing/tests` → **3 passed** (validasi user terdaftar, penolakan signature palsu `403`, idempotency webhook ganda, status `expire`, serta blokir simulator di mode produksi).
- **Uji Live End-to-End (`:8108` ↔ `:8107` ↔ `:5432` ↔ `:27017` ↔ `:3080`)**:
  - `GET http://127.0.0.1:8108/health` → `200 OK`; `GET /api/v1/billing/packages` → `3` paket & `9` fitur MCP dari `:8107/catalog`.
  - Checkout `hemat` untuk user LibreChat baru (saldo awal `50.000`) → bayar 1x via simulator bertanda tangan SHA-512 → `credited` (`+1.000.000`), API `GET :3080/api/balance` langsung membaca **`1050000` `tokenCredits`**.
  - Simulasi pengiriman webhook kedua untuk `order_id` yang sama → `already_processed`, saldo tetap **`1050000`** (zero double-credit).

### Status Lanjutan
- Sinkronisasi entitlement dan hardening lokal LibreChat telah diselesaikan pada **Sub-fase 2B** di bawah; kredensial eksternal (Midtrans Sandbox Keys, SMTP, & Turnstile) disiapkan saat masuk **Fase 3 (Closed Beta via Tunnel)**.

---

## 10. Laporan Eksekusi & Verifikasi Fase 2 — Sub-fase 2B (Sync Entitlement & Hardening)

### Pekerjaan yang Telah Diselesaikan
1. **Sinkronisasi Entitlement Dinamis ([`entitlement_store.py`](../../services/satria-mcp/src/entitlement_store.py))**:
   - Menambahkan [`PostgresEntitlementStore`](../../services/satria-mcp/src/entitlement_store.py#L84-L139) dan [`compute_effective_context`](../../services/satria-mcp/src/entitlement_store.py#L29-L44) di `satria-mcp` (`:8107`).
   - Memperbarui [`rbac.py`](../../services/satria-mcp/src/rbac.py), [`dispatcher.py`](../../services/satria-mcp/src/dispatcher.py), [`mcp_sse.py`](../../services/satria-mcp/src/mcp_sse.py), dan [`server.py`](../../services/satria-mcp/src/server.py) untuk membaca header `X-User-Email`:
     - Sesi inspeksi startup global tanpa `X-User-Email` tetap melihat 9 schema tool agar LibreChat dapat mendaftarkan definisi tool.
     - Sesi pengguna nyata dibatasi oleh `satria_user_entitlements` di PostgreSQL `:5432`: pengguna belum bayar diturunkan efektifnya ke `free` (6 tool Zona Hijau, ditolak `403` pada tool Zona Kuning); pengguna berbayar mendapat 9 tool dan kuota `ocr_pages_remaining` / `heavy_ops_remaining` terpotong atomik di PostgreSQL (`429` saat habis).
2. **Per-User Header & Hardening LibreChat ([`librechat.yaml`](../../services/librechat/librechat.yaml) & [`.env.example`](../../services/librechat/.env.example))**:
   - Menambahkan header `X-User-Id: '{{LIBRECHAT_USER_ID}}'` dan `X-User-Email: '{{LIBRECHAT_USER_EMAIL}}'` pada `mcpServers` (`satria-free` & `satria-pro`).
   - Menambahkan `SCHEDULES_SINGLE_PROCESS=true` ke `config/env/.env.librechat` dan `.env.example` (mengatasi error `[schedules] scheduler NOT started`), serta menyiapkan template variabel `EMAIL_*` (SMTP) dan `TURNSTILE_*` (Cloudflare Turnstile).
3. **Verifikasi Pipeline Regulasi JDIH ([`cron-registry.json`](../../config/cron-registry.json))**:
   - Terverifikasi bahwa `cron_monitor_peraturan_bpk.py` dan `cron_monitor_peraturan_goid.py` sudah terdaftar aktif (setiap 5 hari pukul 21:00 WIB), sehingga tidak dibuat cron duplikat.

### Bukti Verifikasi Sub-fase 2B (Setelah Edit Terakhir & Uji Live)
- **Lint Ruff & Unit Test**:
  - `ruff check services/satria-mcp workspace/satria-billing` → `All checks passed!`.
  - `pytest services/satria-mcp/tests` → **12 passed** (9 test Fase 0–1 + 3 test baru di [`test_subfase2b_entitlements.py`](../../services/satria-mcp/tests/test_subfase2b_entitlements.py)).
  - `pytest workspace/satria-billing/tests` → **3 passed**.
- **Log LibreChat (`:3080`)**: `[schedules] engine started`, `Server readiness checks passing`.
- **Uji Live End-to-End Per-User RBAC (`:3080` ↔ `:8108` ↔ `:8107` ↔ `:5432`)**:
  - User belum bayar (`unpaid_user@satria.local`) memakai `tok-pro-test` → `tier: "free"` (6 tool), panggilan `ekstrak_dokumen` ditolak `403`.
  - User baru LibreChat di `http://127.0.0.1:3080` sebelum bayar: `/api/mcp/tools` pada `satria-pro` mengembalikan **6 tools**. Setelah checkout & bayar Paket Hemat via `:8108` + `POST /api/mcp/satria-pro/reinitialize`, `/api/mcp/tools` langsung mengembalikan **9 tools**.
  - Panggilan live `analisis_naskah_hukum` oleh user berbayar (`bill_97c213a5@satria.local`) mengembalikan `200 OK` dan memotong `heavy_ops_remaining` di PostgreSQL `:5432` (`100` → `99`).

### Syarat Kredensial Eksternal Sebelum Membuka Publik Penuh
- Isi `MIDTRANS_SERVER_KEY` & `MIDTRANS_CLIENT_KEY` Sandbox/Production di `config/env/.env.satria-billing` dan set `MIDTRANS_ALLOW_LOCAL_SIMULATOR=false`.
- Isi kredensial SMTP (`EMAIL_*`) + aktifkan `ALLOW_EMAIL_VERIFICATION=true` serta isi `TURNSTILE_SITE_KEY` / `TURNSTILE_SECRET_KEY` di `config/env/.env.librechat`.

---

## 11. Laporan Eksekusi & Verifikasi Fase 3 Awal — Cloudflare Tunnel (`satria.supd2.net`)

### Pekerjaan yang Telah Diselesaikan
1. **Provisioning Cloudflare Named Tunnel (`satria-ai`) & DNS CNAME**:
   - Membuat tunnel `satria-ai` (`ef1afa53-6115-459e-80ac-a42311287a73`) dan record DNS CNAME `satria.supd2.net` (`proxied: true`) pada zone `supd2.net`.
   - Aturan ingress terpasang:
     - `^/api/v1/billing/simulator` → `http_status:403` (diblokir di edge tunnel).
     - `^/api/v1/billing` & `^/billing$` → `http://127.0.0.1:8108` (`satria-billing`).
     - Root & seluruh path LibreChat lainnya → `http://127.0.0.1:3080` (`satria-librechat-web`).
     - `satria-mcp` (`:8107`), `mcp-unified` (`:8000`), PostgreSQL, MongoDB, dan Redis **tidak diekspos ke publik**.
2. **Hardening Ganda Simulator & Domain LibreChat**:
   - Menambahkan penjagaan header proxy (`cf-connecting-ip`, `cf-ray`, `x-forwarded-for`) pada `/api/v1/billing/simulator/pay/{order_id}` di [`server.py`](../../workspace/satria-billing/src/server.py) agar selalu ditolak `403` bila diakses lewat tunnel, serta menambahkan route alias `/billing`.
   - Memperbarui `DOMAIN_CLIENT=https://satria.supd2.net` & `DOMAIN_SERVER=https://satria.supd2.net` di `config/env/.env.librechat` dan [`.env.example`](../../services/librechat/.env.example).
   - Menyimpan kredensial tunnel ke `config/env/.env.satria-tunnel` (izin `0600`) dan menjalankan daemon via [`run-satria-tunnel.sh`](../../services/librechat/run-satria-tunnel.sh) menggunakan `TUNNEL_TOKEN` env (tanpa membocorkan token di argumen proses).
3. **Aktivasi Midtrans Production Snap API (`satria-billing`)**:
   - Memuat Server Key Production (`satria_bot_saas_api_key.txt`) ke `config/env/.env.satria-billing` (izin `0600`), menyetel `MIDTRANS_IS_PRODUCTION=true` dan `MIDTRANS_ALLOW_LOCAL_SIMULATOR=false`.
   - Menambahkan dukungan popup Snap.js + tautan pembayaran `redirect_url` pada [`_render_checkout_html`](../../workspace/satria-billing/src/server.py).
   - **Bukti Verifikasi Live**: `POST https://satria.supd2.net/api/v1/billing/checkout` mengembalikan `200 OK`, `payment_mode: "production"`, `snap_token` (`len=36`), dan `redirect_url` (`https://app.midtrans.com/snap/v4/redirection/...`), serta endpoint simulator tetap mengembalikan `403`.

---

## 12. Laporan Eksekusi Fase 3A — Kesiapan Compliance Midtrans, Email Routing, Cloud LLM & Persistensi Systemd

1. **Storefront & Kebijakan `/billing` (`satria-billing`)**:
   - Memperbarui halaman `/billing` ([`server.py`](../../workspace/satria-billing/src/server.py) & [`config.py`](../../workspace/satria-billing/src/config.py)) agar memuat deskripsi layanan, tabel daftar paket & harga IDR, form checkout Midtrans Snap (`app.midtrans.com/snap/snap.js`), Syarat Layanan & *Refund Policy*, Kebijakan Privasi (UU No. 27 Tahun 2022), serta kontak pengelola (`support@supd2.net`).
   - Seluruh uji unit (`pytest`: 4 passed) dan `ruff check` lulus; halaman publik `https://satria.supd2.net/billing` mengembalikan `200 OK` tanpa kebocoran kunci server.
2. **Cloudflare Email Routing (`support@supd2.net`)**:
   - Mengaktifkan Email Routing pada zona `supd2.net` (`status: ready`, record MX & SPF Cloudflare aktif) dengan rule `support@supd2.net` → `asepsafrudin@gmail.com` terverifikasi dan lulus uji kirim-terima *end-to-end*.
3. **Hardening UX LibreChat & Offload Inferensi Cloud (`satria-librechat-web`)**:
   - Menambahkan `interface.privacyPolicy` (`https://satria.supd2.net/billing#privasi`) dan `interface.termsOfService` (`https://satria.supd2.net/billing#ketentuan`) pada [`librechat.yaml`](../../services/librechat/librechat.yaml), serta `CUSTOM_FOOTER` pada [`run-librechat.sh`](../../services/librechat/run-librechat.sh) untuk menuntun pengguna BYOK/gratis ke `/billing`.
   - Mengganti endpoint `Ollama Lokal` dengan `Groq Cloud` (`openai/gpt-oss-120b` & `qwen/qwen3.6-27b` terverifikasi `HTTP 200`) agar beban inferensi pada server lokal menjadi 0%, sementara BYOK OpenAI & Gemini tetap aktif.
4. **Persistensi Layanan (`systemd --user` + `Linger=yes`)**:
   - Mendaftarkan dan mengaktifkan `satria-mcp.service`, `satria-billing.service`, dan `satria-tunnel.service` di `~/.config/systemd/user/` (`active` & `enabled`).

---

## 13. Roadmap Implementasi Lanjutan (Fase 3B–4)

- **Fase 3B — Hardening Beta Penuh**: Setelah Midtrans Production Step 3 (*Business review*) disetujui, lakukan 1 uji transaksi riil paket `hemat` (`Rp 35.000`) via QRIS untuk memverifikasi alur *settlement* webhook → saldo LibreChat & upgrade `satria-mcp` `pro`, aktifkan SMTP (`ALLOW_EMAIL_VERIFICATION=true`) & Cloudflare Turnstile, serta (opsional) bangun **Virtual API Key + LLM Gateway (`/v1/...`)** untuk penjualan API key CLI/IDE (mis. Command Code AI).
- **Fase 4 — Kesiapan B2B / B2G (APBN & APBD) *(DITUNDA / DEFERRED — 22 Desember 2026)*:** Integrasikan `mcp-ula`, *PII Redaction Gateway*, *Policy Routing* ke LLM lokal, SSO instansi (OIDC/Keycloak), dan paket deployment *on-premise* (ditunda hingga ada pilot/kebutuhan B2G resmi).

---

## 14. Pemutakhiran Operasional Stack LibreChat (18 Desember 2026)

1. **Perbaikan Pipeline RAG (`satria-librechat-rag`)**:
   - Menghapus akhiran `/v1` pada `OLLAMA_BASE_URL` menjadi `http://127.0.0.1:11434` di `config/env/.env.librechat` dan [`.env.example`](../../services/librechat/.env.example) agar klien Ollama memanggil `/api/embed` (`nomic-embed-text`) tanpa galat `404`.
2. **Dukungan Korpus & Data Excel (`librechat.yaml`)**:
   - Menambahkan MIME `.xlsx` dan `.xls` ke `fileConfig.endpoints.default.supportedMimeTypes` serta menaikkan batas unggah menjadi `fileLimit: 15`, `fileSizeLimit: 25` MB, `totalSizeLimit: 100` MB, dan `serverFileSizeLimit: 30` MB.
3. **Diversifikasi Provider LLM & Migrasi 5 Agent ke `Deploy`**:
   - Menambahkan endpoint **`DeepSeek`** (`https://api.deepseek.com/v1`, `deepseek-chat`, `deepseek-reasoner`, `max_tokens: 8192`) dan **`Deploy`** (`https://api.deploy.com/api/v1`, `deepseek-ai/deepseek-v4.1-flash-1214`, `deepseek-ai/deepseek-v4.1-flash-1017`, `zai-org/glm-5.3-flash`, `max_tokens: 16384`) di [`librechat.yaml`](../../services/librechat/librechat.yaml), serta menyetel `max_tokens: 16384` untuk `Groq Cloud`.
   - Mengalihkan kelima Agent MongoDB (`Riset Regulasi`, `Draft Naskah`, `Audit & Ekstraksi`, `Build & Diagram`, `Loket ULA Bangda`) ke provider **`Deploy`** (`deepseek-ai/deepseek-v4.1-flash-1214`), terverifikasi menyelesaikan output HTML Canvas panjang (`13.946` token, `35.237` karakter) secara utuh tanpa pemotongan.
4. **Standarisasi Project & Guard Token (`eval_librechat_agents_harness.py`)**:
   - Mengisi `instructions` project `DUKUNGAN FISKAL PEMERINTAH PUSAT` (`chatprojects`, `contextRevision: 3`) untuk mewajibkan `type="text/html"` di Canvas (melarang `type="text/markdown"` yang tampil sebagai *raw text*) dan membatasi pemborosan token/tool loop.
   - Menambahkan deteksi ambang token `HIGH_TOKEN_TURN` (`>= 12000`) dan `HIGH_TOKEN_CONVERSATION` (`>= 50000`) pada [`eval_librechat_agents_harness.py`](../../scripts/eval_librechat_agents_harness.py).

---

## Referensi

- [Standar Dokumentasi](../00-meta/01-documentation-standards.md)
- [Konvensi Proyek](../00-meta/04-project-conventions.md)
- [Port Registry](../../config/port-registry.json)
- [Dual-Track Legal Governance SOP](../../.agents/skills/dual-track-legal-governance/SKILL.md)
- [Vane Research SOP](../../.agents/skills/legal-research-vane/SKILL.md)
- [ULA SOP Discovery](../../workspace/ula-sop-discovery/README.md)

---

*Last Updated: 2026-12-18*

