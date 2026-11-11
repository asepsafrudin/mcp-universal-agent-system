# RFC: Remote Sandbox Execution & Android Streaming API (Satria Layer 5)

> **Dokumen**: Request for Comments (RFC)  
> **Nomor**: RFC-SATRIA-004  
> **Status**: DRAFT FOR REVIEW  
> **Target Rilis**: Satria Bot v2.3.0  
> **Penyusun**: Senior DevOps & Lead Architect  
> **Terakhir Diperbarui**: 2026-10-06  
> **Workspace**: `/home/aseps/MCP/workspace/satria-bot/`  

---

## 1. Ringkasan Eksekutif (Executive Summary)

Dokumen ini mendefinisikan rancangan arsitektur untuk memperluas kapabilitas **Satria Bot** dengan **Remote Sandbox Execution (CLI/Shell)** dan **Endpoint API Streaming Mobile (ChatGPT-Style UI)**, yang secara eksklusif dibatasi oleh Role-Based Access Control (**RBAC: Superadmin Asep**).

Alih-alih mengeksekusi perintah terminal langsung di host operating system (`/home/aseps/MCP`) atau mengandalkan kanal pesan WhatsApp yang terbatas, arsitektur ini memperkenalkan:
1. **Dual-Tier Sandbox Runner**: Mengisolasi eksekusi perintah ke lingkungan virtualenv terverifikasi AST (Tier 1) dan kontainer Docker ephemeral (Tier 2).
2. **OpenAI-Compatible Streaming API**: Endpoint HTTP Server-Sent Events (SSE) standar industri yang memungkinkan antarmuka mobile Android (PWA/Flutter/Open WebUI) beroperasi dengan latensi rendah dan tampilan interaktif (rich markdown, syntax highlighting, dan dialog persetujuan tindakan).
3. **Guardrails & Governance Compliance**: Penegakan aturan ketat *Zero-Sudo*, *Storage Isolation*, dan *Human-in-the-Loop (HITL)*.

---

## 2. Latar Belakang & Pernyataan Masalah

### 2.1. Keterbatasan Kanal WhatsApp untuk Operasional DevOps
* **Ketiadaan Output Streaming**: WhatsApp tidak mendukung SSE token streaming. Output terminal panjang atau respons penalaran agent harus menunggu eksekusi selesai total, menimbulkan risiko *timeout* pada gateway Baileys (batas 15 detik).
* **Format Teks Terbatas**: Tidak ada dukungan tampilan terminal interaktif, perataan tabel ASCII/ANSI, pelipatan kode (*code folding*), maupun tombol *copy-paste* satu ketukan.
* **Batas Karakter & Rate Limit**: Pesan WhatsApp dipangkas jika melebihi ~4.000 karakter dan rentan terkena deteksi spam saat mengirim output log panjang.

### 2.2. Risiko Keamanan Eksekusi Langsung di Host
* Menjalankan perintah shell langsung di host OS (`/home/aseps/MCP`) berisiko menimbulkan kontaminasi repositori (misal pembuatan file sampah di root), pengubahan izin file kepemilikan tidak sengaja, hingga insiden *Remote Code Execution (RCE)* jika terjadi *Indirect Prompt Injection* melalui dokumen yang dibaca oleh OCR.

---

## 3. Model Ancaman & Prinsip Keamanan (Threat Modeling & Zero Trust)

| Vektor Ancaman | Dampak Potensial | Mitigasi Arsitektur |
|---|---|---|
| **WhatsApp Session Hijacking / SIM Swap** | Akses terminal ilegal via nomor WA | Autentikasi dipisah dari WhatsApp: Menggunakan **JWT Bearer Token** + Biometrik (Fingerprint di Android) + Network Tunnel (Cloudflare/Tailscale). |
| **Indirect Prompt Injection** | Dokumen OCR atau teks forward memerintahkan eksekusi shell destruktif | Pemisahan rute: Perintah CLI diisolasi melalui intent eksplisit deterministik; tindakan destruktif wajib melalui **Human-in-the-Loop (HITL)**. |
| **Eskalasi Hak Akses (`sudo`)** | Perusakan kepemilikan file `.venv` dan repositori git | Penegakan deterministik `check_sudo_forbidden` via [`EnforcementMiddleware`](file:///home/aseps/MCP/core/mcp-unified/execution/middleware.py). Seluruh proses berjalan sebagai `aseps:aseps`. |
| **Host Filesystem Contamination** | File residu mengotori root `/home/aseps/MCP/` | Path Allowlist deterministik: Eksekusi dibatasi hanya menulis ke `storage/satria_data/sandbox/` atau `/tmp/sandbox/`. |
| **Hang / Infinite Loop Process** | Kebocoran memori / CPU throttling | Batas waktu deterministik (*hard timeout*) 60 detik per perintah dengan pembatalan proses otomatis (`SIGTERM` ➔ `SIGKILL`). |

---

## 4. Arsitektur Dual-Tier Sandbox

Arsitektur memanfaatkan aset sandbox yang sudah tersedia di ekosistem [`core/mcp-unified`](file:///home/aseps/MCP/core/mcp-unified/):

```text
                                [ Request Masuk ]
                                       │
                                       ▼
                     [ Enforcement Middleware Guard ]
                     - Cek RBAC: Superadmin Asep
                     - Cek Larangan Sudo
                     - Cek Path Allowlist
                                       │
                     ┌─────────────────┴─────────────────┐
                     ▼                                   ▼
        [ TIER 1: Virtualenv Sandbox ]        [ TIER 2: Docker OCI Sandbox ]
        (Pakai `sandbox_runner.py`)           (Pola OpenHands Container Bridge)
        ─────────────────────────────         ────────────────────────────────
        • Runtime: .venv/bin/python           • Runtime: Docker `python:3.12-slim`
        • AST Syntax Pre-verification         • Ephemeral: `docker run --rm`
        • Eksekusi skrip internal & ETL       • Host mount: Read-Only (`/home/aseps/MCP`)
        • Latensi: < 15 ms                    • RW mount: `storage/.../sandbox/`
        • Isolasi: Process-level              • Latensi: ~800 ms (startup kontainer)
                                              • Isolasi: Kernel cgroups/namespaces
```

### 4.1. Kriteria Pemilihan Tier:
* **Tier 1**: Digunakan untuk verifikasi skrip Python, inspeksi data, query regulasi, verifikasi seed, dan eksekusi skrip pemeliharaan internal yang berada di `scripts/`.
* **Tier 2**: Digunakan untuk eksekusi perintah shell acak, instalasi dependensi pengujian, pengujian kode asing, atau perintah sistem non-standar.

---

## 5. Spesifikasi Kontrak API (API Contract)

Endpoint akan di-host pada FastAPI service [`satria-cognitive-webhook`](file:///home/aseps/MCP/workspace/satria-bot/src/main.py) (Port 8105) di bawah prefix `/api/v1/`.

### 5.1. Streaming Chat Endpoint (OpenAI Compatible)
* **Metode**: `POST`
* **Path**: `/api/v1/chat/completions`
* **Headers**:
  * `Authorization: Bearer <SUPERADMIN_JWT_SECRET>`
  * `Content-Type: application/json`
  * `Accept: text/event-stream`

#### Payload Request:
```json
{
  "model": "satria-admin-agent",
  "messages": [
    {"role": "user", "content": "Tolong cek status service satria dan kapasitas disk saat ini"}
  ],
  "stream": true,
  "temperature": 0.2
}
```

#### Payload Streaming Response (Server-Sent Events):
```text
data: {"id":"chatcmpl-satria-01","object":"chat.completion.chunk","choices":[{"delta":{"content":"Memeriksa kesehatan sistem...\n\n"}}]}

data: {"id":"chatcmpl-satria-01","object":"chat.completion.chunk","choices":[{"delta":{"content":"```bash\n[Systemd Status]\n● satria-cognitive-webhook.service - Satria Cognitive Webhook\n   Active: active (running) since Tue 2026-10-06 12:33:00 WIB\n\n[Disk Usage]\nFilesystem      Size  Used Avail Use%\n/dev/sda1        50G   18G   30G  38%\n```\n"}}]}

data: {"id":"chatcmpl-satria-01","object":"chat.completion.chunk","choices":[{"delta":{"content":"Semua layanan dan kapasitas penyimpanan dalam kondisi prima, Pak Asep."}}]}

data: [DONE]
```

---

### 5.2. Direct Sandbox Execution Endpoint
Khusus untuk eksekusi perintah terminal deterministik langsung dari developer console mobile tanpa melalui penalaran LLM.

* **Metode**: `POST`
* **Path**: `/api/v1/sandbox/exec`
* **Headers**: `Authorization: Bearer <SUPERADMIN_JWT_SECRET>`

#### Payload Request:
```json
{
  "command": "python3 scripts/verify_seed_data.py",
  "tier": "tier1",
  "timeout_seconds": 30,
  "cwd": "/home/aseps/MCP"
}
```

#### Payload Response:
```json
{
  "success": true,
  "exit_code": 0,
  "stdout": "✅ Seluruh 60 regulasi otentik terverifikasi valid.",
  "stderr": "",
  "duration_ms": 138.4,
  "trace_id": "TRC-1791280000-A1B2C3D4"
}
```

---

### 5.3. Protokol Human-in-the-Loop (HITL Action Interceptor)
Jika perintah terdeteksi mengandung kata kunci destruktif (misal: `rm`, `drop`, `truncate`, `kill`, `systemctl stop`):
1. Backend menghentikan eksekusi sementara dan menghasilkan `action_ticket_id`.
2. Backend mengirim event SSE:
   ```json
   {
     "status": "pending_approval",
     "action_ticket_id": "ACT-9982",
     "command": "systemctl restart satria-cognitive-webhook",
     "risk_level": "medium",
     "impact": "Layanan webhook akan reload selama ~1 detik."
   }
   ```
3. Aplikasi Android menampilkan pop-up konfirmasi: **[Izinkan]** atau **[Batalkan]**.
4. Aplikasi mengirim konfirmasi balik ke `POST /api/v1/sandbox/confirm` dengan payload `{"ticket_id": "ACT-9982", "approved": true}` untuk melanjutkan eksekusi.

---

## 6. Integrasi Antarmuka Android (Frontend Architecture)

Untuk menjamin antarmuka yang cepat, fleksibel, dan terisolasi dari risiko reverse-engineering APK pihak ketiga, antarmuka Android menggunakan salah satu dari dua pendekatan:

### Opsi Utama: PWA / Native Webview Client (Disarankan)
* Antarmuka web responsif berbasis **Next.js / Vite + Tailwind** yang dirancang khusus untuk mobile view (layout gelembung obrolan seperti ChatGPT/Claude).
* Di-compile menjadi APK Android menggunakan wrapper WebView (seperti Capacitor / TWA) atau di-install sebagai **Progressive Web App (PWA)** pada layar utama ponsel.
* Mendukung rendering Markdown, KaTeX, highlight syntax kode terminal, tombol salin kode, dan trigger biometrik lokal (*WebAuthn / Local Auth*).

### Opsi Sekunder: Open-Source Mobile Client
* Memanfaatkan klien mobile yang mendukung custom OpenAI Base URL (seperti **Chatbox Mobile** atau **Open WebUI Mobile Client**).
* Cukup mengarahkan setting Base URL ke `https://<subdomain-tunnel>/api/v1` dan memasukkan API Key Superadmin.

---

## 7. Desain Jaringan & Keamanan Ingress (Network Ingress)

Endpoint internal port `8105` dilarang dibuka langsung ke internet publik via port forwarding router. Ingress diamankan menggunakan:

1. **Jalur Utama: Cloudflare Tunnel (Zero Trust Access)**:
   * Tunnel daemon menghubungkan `localhost:8105` ke hostname privat (misal: `satria-admin.internal-domain`).
   * Cloudflare Access menerapkan proteksi ganda (mTLS sertifikat perangkat atau One-Time PIN via email resmi).
2. **Jalur Alternatif: Tailscale Private Mesh VPN**:
   * Ponsel Android terhubung ke jaringan Tailnet yang sama dengan server host.
   * Akses API menggunakan IP internal Tailscale (`http://100.x.y.z:8105`), menjamin isolasi total 100% dari internet publik.

---

## 8. Rencana Tahapan Implementasi & Kriteria Pengujian (Roadmap & DoD)

| Tahap | Aktivitas Utama | Kriteria Keberhasilan (Definition of Done) |
|---|---|---|
| **Fase 1: Dokumen & Persetujuan** | Review & Finalisasi RFC-004 | Dokumen disetujui, update PRD & TDD selesai. |
| **Fase 2: Unit Test Sandbox Terisolasi** | Pembuatan skrip `scripts/test_sandbox_executor.py` | Uji eksekusi Tier 1 & Tier 2 lolos, pencegahan sudo terverifikasi 100%. |
| **Fase 3: Endpoint Streaming Staging** | Penambahan router `/api/v1/` di `src/main.py` | Endpoint SSE merespons stream token valid dengan latensi < 150 ms. |
| **Fase 4: Verifikasi Klien Mobile** | Sambungkan PWA / Chatbox mobile ke endpoint | UI streaming berjalan mulus di Android, format monospace tampil rapi. |
| **Fase 5: Dokumentasi & SOP Operasional** | Pembuatan SOP panduan penggunaan admin | SOP siap di `docs/`, audit trail tercatat di `CLAIMED_BY_AGENT.md`. |

---

> [!NOTE]  
> Selama seluruh fase implementasi ini berlangsung, fungsionalitas inti produksi **Satria Webhook di Port 8105 (Mode Shadow WhatsApp)** tetap berjalan tanpa gangguan (*zero downtime*).
