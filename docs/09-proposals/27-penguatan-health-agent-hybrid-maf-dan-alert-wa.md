# 27 — Rencana Penguatan Health Agent Hybrid (MAF OpenRouter) & Konsolidasi Alert WhatsApp

> **Status:** SELESAI DIIMPLEMENTASIKAN (`TASK-357` Fase 1–5 Tuntas, Gate Hijau) — 10 Desember 2026
> **Pemilik:** `aseps` · **Penyusun:** Antigravity Agent
> **Task Terkait:** [`tasks/02_completed/TASK-357-penguatan-health-agent-hybrid-maf-dan-alert-wa.md`](../../tasks/02_completed/TASK-357-penguatan-health-agent-hybrid-maf-dan-alert-wa.md)
> **Rujukan Arsitektur:**
> - [`tasks/02_completed/TASK-355-audit-efektivitas-maf-dan-harness-mcp.md`](../../tasks/02_completed/TASK-355-audit-efektivitas-maf-dan-harness-mcp.md) (Migrasi MAF v1.19.0, Fleet Modular 11/11, Gate CI, Token Usage Daily)
> - [`tasks/01_active/TASK-356-lokal-ai-router-ollama.md`](../../tasks/01_active/TASK-356-lokal-ai-router-ollama.md) (Profil RAM WSL 8 GB & pembagian beban Lokal vs Cloud)
> - [`docs/04-operations/11-aktivasi-gateway-whatsapp-post-blokir.md`](../04-operations/11-aktivasi-gateway-whatsapp-post-blokir.md) (Kebijakan Outbound Baileys `K1–K7`)
> - [`docs/04-operations/08-port-registry.md`](../04-operations/08-port-registry.md) & [`docs/04-operations/09-cron-registry.md`](../04-operations/09-cron-registry.md)

---

## 1. Latar Belakang & Temuan Audit Arsitektur

Pemantauan kesehatan Tier 1 saat ini dijalankan setiap 5 menit oleh cron `scripts/ops/mcp_tier1_monitor.sh`, yang memanggil `scripts/mcp_health_monitor.py` lalu `scripts/ops/mcp_self_heal.py` dan mengirim notifikasi melalui `scripts/ops/mcp_alert.py`.

Audit kesesuaian terhadap arsitektur terkini (10 Desember 2026) menemukan **empat kesenjangan struktural (drift)** pada rangkaian skrip tersebut:

| ID | Komponen | Fakta Terverifikasi (10 Des 2026) | Dampak Operasional |
|:--:|---|---|---|
| **G1** | **Target Pantauan (`mcp_health_monitor.py`)** | Hanya memantau 4 dari 11 server modular (`core:8002`, `office:8017`, `ula:8018`, `legal:8019`) dan **belum memantau** `mcp-ai-orchestrator` (`:8001/health`, otak utama MAF produksi). | 7 server modular (`memory:8004`, `knowledge:8005`, `skills:8006`, `document:8007`, `bridge:8008`, `decision:8009`, `orchestrator:8010`) serta runtime MAF `:8001` dapat mati tanpa terdeteksi monitor Tier 1. |
| **G2** | **Self-Healing (`scripts/ops/mcp_self_heal.py`)** | Masih menunjuk monolit pensiun `mcp-unified-sse` (`TASK-314`), salah nama container (`mcp-postgres` vs `mcp-pg`), dan mengeksekusi `systemctl restart` tanpa `sudo` (ditolak polkit serta berisiko melanggar `wa_gateway_hold.json`). Sebaliknya, runner modular (`ops_mode: "runner"`) yang sah dipulihkan tanpa `sudo` via `mcp_servers.py start` justru belum tercakup. | Self-healing otomatis gagal pada kasus paling umum (runner modular berhenti pasca-restart WSL). |
| **G3** | **Kanal Alert WhatsApp (`mcp_alert.py` & loop monitor)** | `mcp_alert.py` masih mengimpor `core/mcp-unified` (pensiun) dengan placeholder nomor `62812-xxxx-7890`. Selain itu, `mcp_health_monitor.py` memanggil `send_alert()` **di dalam loop per-service**. | Melanggar kebijakan anti-bloat Baileys `K1–K7` (`dailyCap=10`, `perRecipientCap=2` pesan/24 jam, jendela `07:00–21:00 WIB`). Saat >2 service turun serentak, kuota harian penerima langsung habis/tertolak. |
| **G4** | **Triase Insiden Kompleks (Tier 2 AI)** | Laporan `storage/reports/health_incident_latest.md` sudah memuat diagnosis deterministik, tetapi belum memiliki analis triase mandiri saat terjadi `Traceback`/kegagalan berulang di luar pola standar. | Saat `Ollama` lokal (`:11434`) terkendala batas RAM WSL 8 GB (`TASK-356`) atau terjadi crash aplikasi baru, operator belum mendapat ringkasan *Root-Cause Analysis* (RCA) otomatis. |

---

## 2. Prinsip Desain (Selaras Arsitektur Desember 2026)

1. **Hybrid Dua Lapis (Deterministik Utama + AI On-Demand):**
   - **Tier 1 (Deterministik, `< 1` dtk, biaya Rp 0, tahan offline):** Memeriksa TCP/HTTP `/health`, manifest `config/modular-servers.json` (SSOT), dan unit `systemd`, lalu menghasilkan `logs/health_status.json` serta `storage/reports/health_incident_latest.md`.
   - **Tier 2 (Triase AI via MAF OpenRouter, *Trigger-on-Failure*):** Hanya dipanggil ketika terdapat kegagalan dengan jejak error (`has_error_in_log == True` atau gagal pulih pasca-*self-heal*). Mandiri dari `Ollama` lokal maupun GPU Colab, dan bersifat **Read-Only Advisor** (tidak mengeksekusi shell/restart otonom).
2. **Standar Runtime MAF v1.19.0 (`TASK-355`):**
   - Tidak menulis klien HTTP OpenRouter ad-hoc. Triase Tier 2 wajib menggunakan `ModelClientFactory.create_client(provider="openrouter")` dari `core/agent-framework/client.py` dan mencatat pemakaian token ke `storage/token_usage.sqlite3` agar teragregasi oleh `scripts/ops/report_token_usage_daily.py`.
3. **Kepatuhan Penuh pada Kebijakan Outbound WhatsApp `K1–K7`:**
   - Pengiriman melalui kanal resmi `scripts/satria_notifier.py` (`POST http://127.0.0.1:3001/api/send` + `X-Webhook-Secret` + `sendQueue` + `ackTracker`).
   - **1 Siklus Transisi = Maksimal 1 Pesan Digest Konsolidasi** (menggabungkan seluruh service `CRITICAL`/`WARNING` atau `RECOVERED` dalam satu pesan ringkas ber-*fingerprint/cooldown*).
   - Wajib memeriksa `storage/state/wa_gateway_hold.json` (`hold == false`), ketiadaan `storage/state/wa_gateway_blocked.json`, validasi nomor E.164 Indonesia (`MCP_ALERT_PHONE`), dan jendela `WA_SEND_WINDOW` (`07:00–21:00 WIB`; di luar jendela disimpan ke `storage/state/health-alert-wa-pending.json`).
4. **Higiene Secret & Batas Otonomi Non-Sudo:**
   - Potongan log wajib melewati fungsi redaksi regex (`KEY`, `TOKEN`, `SECRET`, `PASSWORD`, `Bearer`, DSN PostgreSQL/Redis) sebelum dikirim ke OpenRouter.
   - `mcp_self_heal.py` dilarang memanggil `sudo` dan dilarang me-restart `whatsapp-bot-ai` saat `hold == true`. Auto-heal hanya dijalankan untuk runner ruang-pengguna (`python3 scripts/ops/mcp_servers.py start <id>`).

---

## 3. Alur Arsitektur Target

```mermaid
flowchart TD
    CRON["Cron */5: mcp_tier1_monitor.sh"] --> T1["Tier 1: mcp_health_monitor.py"]
    SSOT["config/modular-servers.json (11 Server)"] --> T1
    ORCH["mcp-ai-orchestrator (:8001/health)"] --> T1

    T1 --> OK{"Semua Sehat?"}
    OK -- "Ya (Transisi Pulih)" --> RPT_OK["Update health_incident_latest.md (ALL HEALTHY)"]
    RPT_OK --> DIGEST_OK["1x Digest RECOVERED (jika sebelumnya insiden)"]

    OK -- "Tidak (Ada Temuan)" --> HEAL["mcp_self_heal.py (Non-Sudo Runner Start)"]
    HEAL --> RECHECK["Verifikasi Ulang Status Pasca-Heal"]
    RECHECK --> ERR{"Masih Gagal / Ada Traceback?"}

    ERR -- "Ya" --> REDACT["Redaksi Secret/PII pada Tail Log"]
    REDACT --> T2["Tier 2: MAF ModelClientFactory (OpenRouter)"]
    T2 --> TOKEN["Catat ke storage/token_usage.sqlite3"]
    T2 --> RPT_INC["Tulis Diagnosis + RCA AI ke health_incident_latest.md"]

    ERR -- "Tidak (Pulih oleh Self-Heal)" --> RPT_HEAL["Catat Self-Healed di Laporan & Log"]

    RPT_INC --> DIGEST_INC["mcp_alert.py: 1x Digest Alert (Patuh K1-K7 & Jam Kirim)"]
    DIGEST_OK --> WA["satria_notifier -> :3001/api/send"]
    DIGEST_INC --> WA
```

---

## 4. Rencana Implementasi Bertahap

> Setiap fase dieksekusi berurutan, diverifikasi dengan tes/`make lint`, dan mengikuti aturan *Code is Code, Data is Storage*.

### Fase 1 — Sinkronisasi Cakupan Fleet & Self-Heal Non-Sudo
- **Berkas:** `scripts/mcp_health_monitor.py`, `scripts/ops/mcp_self_heal.py`, `scripts/ops/mcp_tier1_monitor.sh`.
- **Perubahan:**
  1. Tambahkan `mcp-ai-orchestrator` (`:8001/health`, verifikasi `status == "ok"` dan `runtime == "maf"`) ke layanan kritis.
  2. Muat seluruh 11 server modular secara dinamis dari `config/modular-servers.json` (`core` + 10 runner; hormati `health_probe_timeout_seconds` manifest agar `orchestrator:8010` tidak false-timeout).
  3. Di `mcp_self_heal.py`: hapus target pensiun `mcp-unified-sse` dan perintah `systemctl`/`docker` yang tidak sinkron; ganti dengan pemulihan batch non-sudo untuk runner modular yang mati menggunakan `python3 scripts/ops/mcp_servers.py start <ids>` dengan batas *cooldown* (`storage/state/health_self_heal_state.json`) serta pengecekan `wa_gateway_hold.json`.
- **DoD Fase 1:** `mcp_health_monitor.py` memantau penuh fleet modular + `:8001`; simulasi 1 runner mati berhasil dipulihkan non-sudo oleh `mcp_self_heal.py`.

### Fase 2 — Kanal Alert WhatsApp Anti-Bloat (`K1–K7`)
- **Berkas:** `scripts/ops/mcp_alert.py`, `scripts/mcp_health_monitor.py`.
- **Perubahan:**
  1. Bersihkan `mcp_alert.py` dari impor `core/mcp-unified`; muat env via `scripts.load_env` dan kirim pesan melalui `scripts.satria_notifier.send_satria_message` dengan validasi nomor E.164 (`MCP_ALERT_PHONE`).
  2. Tambahkan guard kepatuhan Baileys: periksa `wa_gateway_hold.json`, `wa_gateway_blocked.json`, jendela `WA_SEND_WINDOW` (`07:00–21:00 WIB`, simpan ke `storage/state/health-alert-wa-pending.json` bila di luar jam), serta *cooldown/dedup* state di `storage/state/health_alert_digest_state.json`.
  3. Ubah `mcp_health_monitor.py` agar menggantikan pengiriman per-service di dalam loop dengan **1 panggilan Digest Konsolidasi per transisi status** (mencantumkan ringkasan penyebab & perintah pemulihan).
- **DoD Fase 2:** Multi-service failure dalam 1 siklus hanya menghasilkan tepat 1 pesan digest (bukan $N$ pesan); tidak ada referensi `core/mcp-unified` tersisa di `scripts/ops/mcp_alert.py`.

### Fase 3 — Triase Insiden Tier 2 Mandiri via MAF OpenRouter
- **Berkas:** `scripts/ops/health_triage_ai.py` (modul helper baru berfokus tunggal), `scripts/mcp_health_monitor.py`.
- **Perubahan:**
  1. Buat `scripts/ops/health_triage_ai.py` menggunakan `ModelClientFactory.create_client(provider="openrouter", model_name=os.getenv("HEALTH_TRIAGE_MODEL") or os.getenv("OPENROUTER_DEFAULT_MODEL"))`.
  2. Terapkan `redact_sensitive_log(lines)` sebelum menyusun prompt ringkas (maks. 60 baris log, batas output ≤ 250 kata: *Akar Masalah*, *Bukti Log*, *Langkah Perbaikan Non-Destruktif*).
  3. Catat token input/output ke `storage/token_usage.sqlite3` (nama agen: `health-triage-agent`) agar muncul di laporan harian `TASK-355 Fase F`.
  4. Panggil hanya bila ada service gagal dengan `has_error_in_log == True` (atau `--triage-ai` eksplisit) dengan *cooldown* per-(service, hash error) agar tidak memanggil API berulang tiap 5 menit untuk error yang sama; *timeout* 15 detik dan *fail-soft* ke laporan deterministik bila API gagal/offline.
- **DoD Fase 3:** Potongan log ber-secret terbukti teredaksi pada unit test; hasil triase tersisip rapi ke `storage/reports/health_incident_latest.md` tanpa memblokir Tier 1 bila OpenRouter dimatikan/timeout.

### Fase 4 — Dokumentasi Operasional Tri-Tier & Unit Test Gate
- **Berkas:** `docs/04-operations/13-health-agent-dan-triage-insiden.md`, `docs/04-operations/README.md`, `scripts/README.md`, `tests/test_health_monitor_triage.py`.
- **Perubahan:**
  1. Tulis runbook operasional `13-health-agent-dan-triage-insiden.md` (arsitektur Tier 1/Tier 2, matriks env `OPENROUTER_*` & `WA_*`, lokasi state/report di `storage/`, prosedur uji manual & troubleshooting).
  2. Perbarui tabel indeks di `docs/04-operations/README.md` dan `scripts/README.md`.
  3. Tambahkan `tests/test_health_monitor_triage.py` (uji redaksi secret, konsolidasi 1x digest anti-bloat, guard `wa_gateway_hold`, pembacaan manifest 11 server, dan fallback mock MAF OpenRouter).
- **DoD Fase 4:** `make lint`, `make pii-check`, `make tasks-check`, dan `pytest tests/test_health_monitor_triage.py` lulus hijau.

### Fase 5 — Verifikasi End-to-End Fleet 11/11 & Pengiriman 1 Laporan WhatsApp
- **Tindakan Operasional (Terverifikasi):**
  1. Nyalakan seluruh runner modular yang belum aktif via `python3 scripts/ops/mcp_servers.py start` hingga `mcp_servers.py status` mencapai **11/11 healthy** (selaras baseline `TASK-355 Fase B`).
  2. Jalankan `python3 scripts/mcp_health_monitor.py` → pastikan seluruh layanan `healthy` (exit `0`) dan `storage/reports/health_incident_latest.md` berstatus `✅ ALL HEALTHY`.
  3. Jalankan pre-flight gateway WhatsApp sesuai SOP `wa-gateway-operations` §7 (`GET http://127.0.0.1:3001/health` → `CONNECTED`, `ready: true`, `hold: false`, `terpakaiNonOtp < dailyCap`), lalu kirim **1 pesan laporan penyelesaian** ke WhatsApp pemilik dan verifikasi `successCount` bertambah `+1` serta `errorCount == 0`.
- **DoD Fase 5:** Bukti output `11/11` server sehat, gate hijau, dan bukti `message_id` / `successCount +1` tercatat transparan di laporan penutupan task.

---

## 5. Risiko, Guardrail, & Rollback

| Risiko | Guardrail / Mitigasi | Langkah Rollback |
|---|---|---|
| Cron 5-menit memicu panggilan OpenRouter berulang saat terjadi crash persisten | Cooldown fingerprint `(service, error_signature)` minimal 60 menit di `storage/state/` + flag `HEALTH_TRIAGE_AI_ENABLED` (default `1`, dapat di-set `0` kapan saja) | Set `HEALTH_TRIAGE_AI_ENABLED=0` di `config/env/.env.ai` → kembali murni Tier 1 deterministik tanpa restart layanan |
| Ledakan pesan WhatsApp saat terjadi gangguan massal (mis. DB atau jaringan restart) | Agregasi wajib 1 digest per transisi siklus + patuh penuh pada `outbound_policy.js` (`perRecipientCap=2`, `dailyCap=10`) | Set `HEALTH_WA_ALERT_ENABLED=0` atau pasang `hold: true` di `storage/state/wa_gateway_hold.json` |
| Kebocoran kredensial di potongan log ke pihak ketiga (OpenRouter) | Scrubber regex berlapis sebelum request keluar + pembatasan hanya 60 baris tail log aplikasi (bukan dump env) | Nonaktifkan Tier 2 (`HEALTH_TRIAGE_AI_ENABLED=0`) |
| `orchestrator:8010` `/health` lambat memicu false alarm di cron | Gunakan `health_probe_timeout_seconds` dari `config/modular-servers.json` (atau cek ringan port + `/health` sesuai batas manifest) | Sesuaikan timeout per-server di manifest tanpa mengubah kode monitor |
