# 13 — Operasional Hybrid Health Agent & Triase Insiden (MAF + Baileys K1–K7)

> **Status**: Aktif sejak 2026-12-10 (`TASK-357`)
> **Owner**: `aseps` / Antigravity Agent
> **Kategori**: 04 — Operations
> **Rujukan Desain**: [`docs/09-proposals/27-penguatan-health-agent-hybrid-maf-dan-alert-wa.md`](../09-proposals/27-penguatan-health-agent-hybrid-maf-dan-alert-wa.md)

---

## 1. Gambaran Umum Arsitektur

Pemantauan kesehatan ekosistem MCP berjalan setiap 5 menit melalui cron [`scripts/ops/mcp_tier1_monitor.sh`](../../scripts/ops/mcp_tier1_monitor.sh) dengan pola **Hybrid Dua Lapis**:

1. **Tier 1 — Deterministik & Tahan Offline ([`scripts/mcp_health_monitor.py`](../../scripts/mcp_health_monitor.py)):**
   - Memeriksa layanan infrastruktur (`postgresql-main:5432`, `postgresql-secondary:5433`, `redis:6379`, `ollama:11434`, `whatsapp-bot-ai:3001`, `korespondensi-vite:3005`, `korespondensi-server:8082`, `ghs-keuangan-frontend:3008`, `ghs-keuangan-api:8088`, `dashtu-supd-ii-api:8003`).
   - Memeriksa status unit systemd user `ghs-keuangan-tunnel.service`; laporan Markdown merangkum status API, frontend, dan tunnel GHS. Tunnel Korespondensi `puu-tunnel.service` yang belum terpasang tidak dianggap sebagai kegagalan.
   - Memeriksa otak produksi MAF **`mcp-ai-orchestrator` (`:8001/health`)** dan memvalidasi kontrak JSON (`status == "ok"`, `runtime == "maf"`).
   - Memuat seluruh **11 server modular MCP** secara dinamis dari Single Source of Truth [`config/modular-servers.json`](../../config/modular-servers.json) (`core`, `memory`, `knowledge`, `skills`, `document`, `bridge`, `decision`, `orchestrator`, `office`, `ula`, `legal`).
   - Menulis status mesin ke `logs/health_status.json` dan laporan siap tindak lanjut ke `storage/reports/health_incident_latest.md`.

2. **Self-Healing Non-Sudo ([`scripts/ops/mcp_self_heal.py`](../../scripts/ops/mcp_self_heal.py)):**
   - Memulihkan server modular bermode `"ops_mode": "runner"` dan unit systemd user GHS yang diizinkan (`ghs-keuangan-backend`, frontend, dan tunnel) tanpa `sudo`; Korespondensi tetap dipantau tetapi unit system-level-nya tidak direstart oleh agent.
   - Untuk API/frontend GHS, restart baru dianggap berhasil setelah endpoint HTTP kembali merespons 200 (batas verifikasi 30 detik); tunnel diverifikasi dengan status unit `active`.
   - Dilengkapi *cooldown* (default 300 dtk) dan *circuit-breaker* (maks. 3 kegagalan pemulihan beruntun dalam 30 menit) di `storage/state/health_self_heal_state.json`, serta menghormati `storage/state/wa_gateway_hold.json`.
   - Temuan health yang kembali sehat menghapus hitungan kegagalan sebelumnya, agar kegagalan lama tidak terbawa ke insiden baru.
   - Cron memanggil self-heal juga pada siklus sehat untuk merekonsiliasi state kegagalan; layanan yang sehat tidak direstart.

3. **Tier 2 — Triase AI Mandiri via MAF OpenRouter ([`scripts/ops/health_triage_ai.py`](../../scripts/ops/health_triage_ai.py)):**
   - Dipanggil **hanya saat ada insiden dengan jejak error/traceback di log** (`has_error_in_log == True`) atau dengan flag `--force-triage`.
   - Dibangun di atas `ModelClientFactory.create_agent(provider="openrouter")` (`core/agent-framework/client.py`, MAF v1.19.0) sehingga tetap berfungsi walau `Ollama` lokal (`:11434`) sedang penuh/mati.
   - Menerapkan `redact_sensitive_log()` sebelum potongan log keluar mesin, menyimpan *cache/cooldown* 60 menit per `(service, error_signature)` di `storage/state/health_triage_ai_state.json`, dan mencatat metrik token ke `storage/token_usage.sqlite3` (`agent_id = "health-triage-agent"`).

4. **Digest Alert WhatsApp Anti-Bloat ([`scripts/ops/mcp_alert.py`](../../scripts/ops/mcp_alert.py)):**
   - Mengirim notifikasi lewat kanal resmi `scripts.satria_notifier` (`POST http://127.0.0.1:3001/api/send`).
   - Mengonsolidasikan seluruh temuan menjadi **maksimal 1 pesan Digest per transisi siklus** agar patuh pada kuota `outbound_policy.js` Baileys (`dailyCap = 10`, `perRecipientCap = 2` pesan/24 jam).
   - Mematuhi `storage/state/wa_gateway_hold.json`, `storage/state/wa_gateway_blocked.json`, serta jendela kirim `WA_SEND_WINDOW` (`07:00–21:00 WIB`; pesan di luar jendela diantrekan ke `storage/state/health-alert-wa-pending.json`).

---

## 2. Konfigurasi Variabel Lingkungan

Seluruh variabel dimuat dari `config/env/` melalui `scripts/load_env.py` (jangan pernah di-hardcode):

| Variabel | Sumber | Default | Fungsi |
| :--- | :--- | :--- | :--- |
| `OPENROUTER_API_KEY` | `.env.ai` | *(wajib untuk Tier 2)* | Kunci API OpenRouter untuk agen triase MAF |
| `HEALTH_TRIAGE_MODEL` | `.env.ai` | `OPENROUTER_DEFAULT_MODEL` | Override model ringan untuk triase log |
| `HEALTH_TRIAGE_AI_ENABLED` | `.env.ai` | `1` | Set `0` untuk mematikan Tier 2 secara instan |
| `HEALTH_TRIAGE_COOLDOWN_SEC` | `.env.ai` | `3600` | Cooldown dedup triase AI per signature error (detik) |
| `MCP_ALERT_PHONE` | `.env.messaging` / `.env.core` | *(fallback `satria_notifier`)* | Nomor penerima WhatsApp (divalidasi E.164 `628xx`, 11–13 digit) |
| `HEALTH_WA_ALERT_ENABLED` | `.env.messaging` | `1` | Set `0` untuk mode *log-only* tanpa kirim WhatsApp |
| `HEALTH_ALERT_COOLDOWN_SEC` | `.env.messaging` | `21600` (6 jam) | Cooldown dedup digest yang identik agar hemat `perRecipientCap=2` |
| `WA_SEND_WINDOW` | `.env.whatsapp-bot` | `07:00-21:00` | Jendela jam kirim aktif WIB |

---

## 3. Perintah Operasional Harian

```bash
cd /home/aseps/MCP

# 1. Jalankan pemeriksaan kesehatan lengkap (tanpa mengirim alert WA)
.venv/bin/python scripts/mcp_health_monitor.py --no-alert

# 2. Baca laporan insiden & rekomendasi tindak lanjut terbaru
cat storage/reports/health_incident_latest.md

# 3. Jalankan pemulihan otomatis non-sudo untuk runner modular dan unit user GHS
.venv/bin/python scripts/ops/mcp_self_heal.py

# 4. Uji format digest WhatsApp secara dry-run (tanpa mengirim ke jaringan)
.venv/bin/python scripts/ops/mcp_alert.py \
  --service mcp-fleet-digest \
  --status healthy \
  --message "Verifikasi rutin fleet 11/11 sehat" \
  --dry-run

# 5. Flush digest yang tertunda dari luar jam kirim (07:00-21:00 WIB)
.venv/bin/python scripts/ops/mcp_alert.py --flush-pending
```

---

## 4. Lokasi Artefak & State (Storage Isolation)

| Lokasi | Fungsi |
| :--- | :--- |
| `logs/health_status.json` | Snapshot JSON hasil pemeriksaan Tier 1 + diagnosis terbaru |
| `logs/health_monitor.log` | Log eksekusi berurutan `mcp_health_monitor.py` |
| `logs/heal_log.log` | Log eksekusi pemulihan runner `mcp_self_heal.py` |
| `storage/reports/health_incident_latest.md` | Laporan Markdown siap tindak lanjut (Tier 1 + RCA AI Tier 2) |
| `storage/state/health_self_heal_state.json` | Cooldown & circuit-breaker self-heal per service |
| `storage/state/health_triage_ai_state.json` | Cache & cooldown hasil triase OpenRouter |
| `storage/state/health_alert_digest_state.json` | Sidik jari digest WhatsApp terakhir untuk anti-bloat |
| `storage/state/health-alert-wa-pending.json` | Antrean maksimal 1 digest saat di luar `WA_SEND_WINDOW` |
| `storage/token_usage.sqlite3` | Pencatatan token agen `health-triage-agent` untuk laporan harian |

---

## 5. Troubleshooting & Rollback Cepat

- **Mematikan panggilan OpenRouter tanpa menghentikan cron:**
  Tambahkan `HEALTH_TRIAGE_AI_ENABLED=0` pada `config/env/.env.ai`. Tier 1 dan self-heal tetap berjalan penuh.
- **Membekukan seluruh pengiriman alert WhatsApp:**
  Tambahkan `HEALTH_WA_ALERT_ENABLED=0` atau aktifkan rem tangan `"hold": true` pada `storage/state/wa_gateway_hold.json` sesuai runbook [`11-aktivasi-gateway-whatsapp-post-blokir.md`](./11-aktivasi-gateway-whatsapp-post-blokir.md).
- **Runner ditahan oleh circuit-breaker (`3x gagal beruntun`):**
  Periksa log spesifik server di `logs/mcp-<id>-server.log` dan bagian RCA di `storage/reports/health_incident_latest.md`, perbaiki akar masalahnya, lalu jalankan `python3 scripts/ops/mcp_servers.py start <id>`.
