# TASK-357: Penguatan Health Agent Hybrid (MAF OpenRouter) & Konsolidasi Alert WhatsApp

**Dibuat:** 2026-12-10
**Status:** COMPLETED
**Priority:** HIGH
**Assignee:** Antigravity Agent / aseps
**Terkait:** TASK-314 (pensiun `mcp-unified`), TASK-355 (MAF v1.19.0 & fleet modular 11/11), TASK-356 (profil RAM WSL & AI router), [`docs/09-proposals/27-penguatan-health-agent-hybrid-maf-dan-alert-wa.md`](../../docs/09-proposals/27-penguatan-health-agent-hybrid-maf-dan-alert-wa.md), [`docs/04-operations/11-aktivasi-gateway-whatsapp-post-blokir.md`](../../docs/04-operations/11-aktivasi-gateway-whatsapp-post-blokir.md)

---

## 1. Latar Belakang

Hasil audit kesehatan ekosistem pada 10 Desember 2026 menemukan empat ketidaksesuaian antara skrip pemantau Tier 1 (`scripts/mcp_health_monitor.py`, `scripts/ops/mcp_self_heal.py`, `scripts/ops/mcp_alert.py`) dan arsitektur produksi terbaru:

1. **Blind spot cakupan layanan:** `mcp-ai-orchestrator` (`:8001/health`, runtime MAF produksi) dan 7 dari 11 server modular di `config/modular-servers.json` belum masuk pantauan `mcp_health_monitor.py`.
2. **Self-healing usang:** `scripts/ops/mcp_self_heal.py` masih menarget `mcp-unified-sse` (RETIRED) dan `systemctl restart` tanpa `sudo`, tetapi belum memulihkan server modular `ops_mode: "runner"` yang sah dinyalakan tanpa `sudo` lewat `scripts/ops/mcp_servers.py start`.
3. **Risiko pelanggaran kuota anti-blokir WhatsApp (`K1–K7`):** `mcp_alert.py` masih mengimpor `core/mcp-unified` yang sudah dihapus, sementara `mcp_health_monitor.py` memicu alert di dalam loop per-service (berpotensi melanggar `perRecipientCap = 2` pesan/24 jam pada gateway Baileys `:3001`).
4. **Kebutuhan triase insiden mandiri (Tier 2):** Diperlukan lapisan analisis *Root-Cause Analysis* (RCA) *on-demand* berbasis MAF (`ModelClientFactory` provider `openrouter`) yang hanya menyala saat ada `Traceback`/error nyata di log, mandiri dari `Ollama` lokal, menerapkan redaksi secret, dan mencatat token ke `storage/token_usage.sqlite3`.

Rancangan teknis lengkap dituangkan di [`docs/09-proposals/27-penguatan-health-agent-hybrid-maf-dan-alert-wa.md`](../../docs/09-proposals/27-penguatan-health-agent-hybrid-maf-dan-alert-wa.md).

---

## 2. Indikator Keberhasilan (Baseline → Target DoD)

| Indikator | Baseline (10 Des 2026) | Target DoD |
|---|---|---|
| Cakupan server modular MCP di monitor | 4/11 server | **11/11** dinamis dari `config/modular-servers.json` + `:8001` MAF |
| Self-heal non-sudo untuk `ops_mode=runner` | ❌ Tidak ada (masih `mcp-unified-sse`) | ✅ Otomatis via `mcp_servers.py start` + *cooldown* |
| Kanal alert WhatsApp (`mcp_alert.py`) | ❌ Impor `core/mcp-unified` rusak + loop per-service | ✅ Via `satria_notifier` (`:3001/api/send`), **maks. 1 digest/transisi**, patuh `K1–K7` |
| Triase AI Tier 2 (OpenRouter via MAF) | ❌ Belum ada | ✅ *On-demand* saat error log, redaksi secret, tercatat di `token_usage.sqlite3` |
| Dokumentasi & Gate CI | ❌ Belum ada runbook khusus & tes unit | ✅ Runbook `docs/04-operations/13-*.md` + unit test hijau di `make lint`/`pytest` |

---

## 3. Rencana Eksekusi Bertahap

### Fase 1 — Sinkronisasi Target Fleet & Self-Heal Non-Sudo
- Pantau `mcp-ai-orchestrator` (`:8001/health`) dan 11 server dari `config/modular-servers.json` di `scripts/mcp_health_monitor.py`.
- Bersihkan `scripts/ops/mcp_self_heal.py` dari referensi legacy dan arahkan pemulihan otomatis non-sudo hanya ke runner modular (`mcp_servers.py start <ids>`) dengan *cooldown* di `storage/state/` serta penghormatan `wa_gateway_hold.json`.

### Fase 2 — Konsolidasi Alert WhatsApp Anti-Bloat (`K1–K7`)
- Refactor `scripts/ops/mcp_alert.py` agar memakai `scripts.load_env` + `scripts.satria_notifier.send_satria_message`, validasi E.164 `MCP_ALERT_PHONE`, pre-check `wa_gateway_hold.json` / `wa_gateway_blocked.json`, dan jendela `WA_SEND_WINDOW` (`07:00–21:00 WIB`).
- Ganti pengiriman per-service menjadi **1 pesan Digest Konsolidasi per transisi siklus** dengan dedup/fingerprint.

### Fase 3 — Modul Triase Tier 2 Mandiri Berbasis MAF OpenRouter
- Buat `scripts/ops/health_triage_ai.py` di atas `core.agent_framework.client.ModelClientFactory` (`provider="openrouter"`).
- Terapkan scrubber redaksi secret/PII pada potongan log, *cooldown* 60 menit per `(service, error_hash)`, *timeout* 15 detik, *fail-soft* ke laporan deterministik, pencatatan ke `storage/token_usage.sqlite3`, dan penulisan RCA ke `storage/reports/health_incident_latest.md`.

### Fase 4 — Dokumentasi Tri-Tier & Unit Test Gate
- Tulis `docs/04-operations/13-health-agent-dan-triage-insiden.md` dan perbarui `docs/04-operations/README.md` serta `scripts/README.md`.
- Tambahkan `tests/test_health_monitor_triage.py` dan jalankan `make lint`, `make pii-check`, `make tasks-check`, serta `pytest`.

### Fase 5 — Verifikasi Fleet 11/11 & Laporan Penyelesaian WhatsApp
- Hidupkan seluruh runner modular (`11/11 healthy`) dan jalankan `scripts/mcp_health_monitor.py` hingga hijau (`exit 0`).
- Verifikasi pre-flight gateway `:3001/health` (`CONNECTED`, `ready: true`, `hold: false`, kuota tersedia), kirim **1 pesan laporan penyelesaian** ke WhatsApp pemilik, dan verifikasi `successCount` bertambah `+1` tanpa error.

---

## 4. Acceptance Criteria

- [x] Fase 1 selesai: `mcp_health_monitor.py` memantau `:8001` + 11 server manifest; `mcp_self_heal.py` bebas target pensiun & non-sudo.
- [x] Fase 2 selesai: `mcp_alert.py` bebas impor `core/mcp-unified`, patuh `wa_gateway_hold.json` & jam kirim, serta mengirim maks. 1 digest konsolidasi per transisi.
- [x] Fase 3 selesai: triase MAF OpenRouter berjalan *on-demand* dengan redaksi secret, *fail-soft*, dan tercatat di `storage/token_usage.sqlite3`.
- [x] Fase 4 selesai: `docs/04-operations/13-health-agent-dan-triage-insiden.md` terbit; unit test & `make lint` / `make pii-check` / `make tasks-check` hijau.
- [x] Fase 5 selesai: fleet `11/11 healthy`, monitor `exit 0` (`21/21` layanan sehat), dan 1 laporan penyelesaian WhatsApp terkirim (`successCount 2 -> 3`, `errorCount 0`).

---

## 5. Subtasks

- [x] 357-A: Sinkronisasi target fleet manifest + `:8001` & pembaruan `mcp_self_heal.py` non-sudo.
- [x] 357-B: Refactor `mcp_alert.py` + digest konsolidasi WhatsApp patuh `K1–K7`.
- [x] 357-C: Implementasi `scripts/ops/health_triage_ai.py` berbasis MAF OpenRouter + scrubber log + token tracker.
- [x] 357-D: Penulisan runbook `docs/04-operations/13-health-agent-dan-triage-insiden.md` + unit test `tests/test_health_monitor_triage.py`.
- [x] 357-E: Aktivasi fleet 11/11, verifikasi gate, dan pengiriman 1 laporan final WhatsApp.

---

## 6. Dependensi

- Depends on: TASK-314 (selesai), TASK-355 (selesai), kebijakan gateway Baileys `K1–K7` (aktif).

---

## 7. Risiko & Mitigasi

| Risiko | Mitigasi |
|---|---|
| Panggilan OpenRouter berulang saat crash persisten | Cooldown fingerprint 60 menit + knob `HEALTH_TRIAGE_AI_ENABLED=0` untuk mematikan instan |
| Pelanggaran kuota `perRecipientCap=2` di gateway Baileys | Konsolidasi 1 pesan digest per transisi siklus + cek `wa_gateway_hold.json` & jendela kirim |
| Kebocoran secret lewat tail log ke API eksternal | Redaksi regex berlapis sebelum request + hanya membaca tail log aplikasi (maks. 60 baris) |

---

## 8. Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---------|--------|------|---------|
| 2026-12-10 | ACTIVE | Antigravity Agent | Pembuatan rencana perubahan di `docs/09-proposals/27-*.md` dan registrasi `TASK-357` berdasarkan hasil audit kesesuaian arsitektur MAF + Baileys `K1–K7`. |
| 2026-12-10 | COMPLETED | Antigravity Agent | Fase 1–5 tuntas: `mcp_self_heal.py` otomatis memulihkan 7 runner di produksi (`11/11 healthy`, `21/21` layanan sehat); `health_triage_ai.py` (MAF OpenRouter + redaksi secret + `token_usage.sqlite3`) & `mcp_alert.py` (1x digest `K1–K7`) aktif; runbook `13-*.md` + 5 unit test lulus `make lint` & `make pii-check`; laporan WA terkirim (`successCount 2 -> 3`, `err=0`). |
