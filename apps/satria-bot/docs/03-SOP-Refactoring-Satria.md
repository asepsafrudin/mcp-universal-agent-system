# SOP Refactoring & Migrasi Satria Bot (Agentic Migration)

> **Versi**: 2.2.0 (Arsitektur Riil / Production Baseline)  
> **Status**: Fase 4 — Observasi Shadow Sedang Berjalan (Semua Modul Inti Siap)  
> **Target Servis**: `satria-cognitive-webhook.service` (Port 8105, User `aseps`)  
> **Terakhir Diperbarui**: 2026-10-06  

Dokumen ini memuat Standar Operasional Prosedur (SOP) resmi pengelolaan, observasi, dan pengalihan trafik (*cutover*) arsitektur baru Satria Bot (5-Layer Cognitive Architecture) di dalam `/home/aseps/MCP/workspace/satria-bot/`.

---

## 1. Aturan Dasar Keselamatan (Operational Guardrails)

1. **Read-Only pada Source Legacy**: Seluruh berkas di direktori sumber lama (`/home/aseps/MCP/services/whatsapp-bot-ai`) berstatus **HANYA BACA** (*Read-Only*). Dilarang menghapus atau mengubah berkas di sana sebelum migrasi dinyatakan selesai dan disetujui pengguna.
2. **Tanpa Sudo di Workspace (Zero Sudo)**: Eksekusi skrip, pembuatan folder, instalasi paket, dan manipulasi berkas wajib dijalankan sebagai *user* `aseps`. (Sesuai Aturan AGENTS.md §7).
3. **Storage Isolation**: Semua data yang dihasilkan bot (Log, File WA Masuk, Snapshot LTM) wajib diarahkan ke `storage/satria_data/` atau `storage/admin_data/`. Dilarang meninggalkan file residu di root workspace (Sesuai Aturan AGENTS.md §4).
4. **Alokasi Port Resmi**: Seluruh alokasi port wajib terdaftar di `config/port-registry.json`:
   - Port 8105: `satria-cognitive-webhook`
   - Port 3001: `whatsapp-bot-ai` (Baileys gateway)
   - Port 8001: `ai-orchestrator` / `mcp-unified-gateway`
5. **Protokol RunPod GPU (Cloud-First)**: Pemrosesan gambar dan dokumen OCR wajib didelegasikan ke endpoint RunPod Serverless (AGENTS.md §13), dilarang menjalankan vision model lokal berat.

---

## 2. Status Tahapan Migrasi (Strangler Fig Pattern)

Migrasi Satria Bot menggunakan metodologi bertahap *Strangler Fig Pattern* untuk menjamin ketiadaan waktu henti (*zero downtime*) bagi pengguna WhatsApp:

```text
[Fase 1: Discovery] ──► [Fase 2: Scaffolding] ──► [Fase 3: Modul Migrasi] ──► [Fase 4: Shadow & Cutover]
     (SELESAI)                (SELESAI)                  (SELESAI)                   (SEDANG BERJALAN)
```

### ✅ Fase 1: Observasi & Pemetaan (Discovery) — SELESAI
*   Memetakan konektor WhatsApp Baileys di `services/whatsapp-bot-ai/index.js`.
*   Menganalisis skema webhook `POST /webhook/whatsapp` di port 3001 dan variabel rahasia `X-Webhook-Secret`.
*   Mengidentifikasi sumber data 60 regulasi operasional Kemendagri berdasarkan struktur OTK Permendagri No. 9 Tahun 2025.

### ✅ Fase 2: Pembangunan Scaffolding (Workspace Prep) — SELESAI
*   Membuat struktur workspace di `/home/aseps/MCP/workspace/satria-bot/`.
*   Mendaftarkan port 8105 di `config/port-registry.json`.
*   Membuat service systemd `satria-cognitive-webhook.service` (`User=aseps`, `Restart=always`).
*   Mengonfigurasi drop-in override systemd `10-satria-shadow.conf` pada `whatsapp-bot-ai.service` untuk mengalirkan webhook ke port 8105.

### ✅ Fase 3: Migrasi Modul Logika (Layer 1 - Layer 5) — SELESAI
*   **Layer 1 (Data)**: Ingest 60 dokumen regulasi otentik ke pgvector namespace `puu:regulasi:operasional` via `ingest_seed_data.py`.
*   **Layer 3 (Reasoning & RAG)**: Pembangunan [`src/handlers/rag_handler.py`](file:///home/aseps/MCP/workspace/satria-bot/src/handlers/rag_handler.py) dengan integrasi semantic cache Redis.
*   **Layer 5 (Memori LTM)**: Pembangunan [`src/memory_manager.py`](file:///home/aseps/MCP/workspace/satria-bot/src/memory_manager.py) berbasis MemForge Native di namespace `bot:satria:memory` dengan *Zero-Leakage Policy* per `user_id`.
*   **Layer 5 (Media & OCR)**: Pembangunan [`src/handlers/ocr_handler.py`](file:///home/aseps/MCP/workspace/satria-bot/src/handlers/ocr_handler.py) berbasis RunPod Serverless GPU (`s1dfdtqol2p7ix`) dan direktori isolasi `storage/satria_data/inbox/`.
*   **Layer 5 (Outbound Client)**: Pembangunan [`src/whatsapp_client.py`](file:///home/aseps/MCP/workspace/satria-bot/src/whatsapp_client.py) untuk pengiriman balasan mandiri ke Baileys Gateway port 3001.

### 🔄 Fase 4: Observasi Bayangan & Pengalihan Trafik (Current Stage)
*   **Status Saat Ini**: Berjalan aktif dalam **Mode Shadow** (`SATRIA_MODE=shadow`).
*   Pesan dari pengguna WhatsApp riil masuk ke port 8105, diteruskan ke upstream dalam waktu < 10 ms, dan secara paralel diuji coba terhadap sistem RAG, LTM, dan OCR.
*   Log observasi dipantau di: [`storage/admin_data/satria_shadow/shadow_events.jsonl`](file:///home/aseps/MCP/storage/admin_data/satria_shadow/shadow_events.jsonl).

---

## 3. Prosedur Monitoring & Verifikasi Operasional

### 3.1. Memeriksa Kesehatan Layanan
```bash
# Periksa status service systemd
systemctl status satria-cognitive-webhook.service

# Verifikasi endpoint health
curl -s http://127.0.0.1:8105/health | jq .
```
Respon normal:
```json
{
  "status": "ok",
  "agent": "satria_cognitive_hub",
  "mode": "shadow",
  "upstream_reachable": true,
  "ltm_namespace": "bot:satria:memory",
  "ltm_active": true,
  "ocr_endpoint": "s1dfdtqol2p7ix",
  "ocr_active": true,
  "outbound_gateway": "http://127.0.0.1:3001/webhook/whatsapp",
  "outbound_active": true
}
```

### 3.2. Memantau Log Observasi Shadow Real-Time
```bash
tail -f storage/admin_data/satria_shadow/shadow_events.jsonl | jq .
```

### 3.3. Menjalankan Rangkaian Uji Unit Mandiri
```bash
# Uji coba LTM MemForge & Zero-Leakage
/home/aseps/MCP/.venv/bin/python workspace/satria-bot/scripts/test_memory_manager.py

# Uji coba Ekstraksi OCR RunPod GPU
/home/aseps/MCP/.venv/bin/python workspace/satria-bot/scripts/test_ocr_handler.py

# Uji coba Klien Outbound Baileys
/home/aseps/MCP/.venv/bin/python workspace/satria-bot/scripts/test_whatsapp_client.py
```

---

## 4. Panduan Transisi & Cutover Otonom (Fase 4 Langkah Akhir)

Ketika masa evaluasi observasi shadow (minimal 24 jam) telah terpenuhi dan disetujui oleh pengguna:

1. **Ubah Mode Satria ke Otonom**:
   - Set variabel lingkungan `SATRIA_MODE=autonomous` di konfigurasi environment.
   - Pada mode ini, Satria tidak lagi mem-proxy pesan ke service lama, melainkan langsung melakukan sintesis kognitif menggunakan konteks RAG + Memori LTM dan membalas via `SatriaWhatsAppClient`.
2. **Verifikasi Jalur Outbound Langsung**:
   - Uji kirim satu pesan percakapan dari nomor uji coba dan pastikan balasan diterima di ponsel pengguna dalam waktu < 3 detik.
3. **Pembersihan Modul Legacy (Decommissioning)**:
   - Nonaktifkan komponen pemrosesan AI di dalam `services/whatsapp-bot-ai` sehingga fungsinya murni menjadi **Headless Baileys Gateway**.
