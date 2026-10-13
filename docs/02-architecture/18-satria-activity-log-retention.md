# 📊 Kebijakan Retensi & Akses Log Interaksi SATRIA (`read_activity_log`)

> **Rujukan task:** TASK-157 (P1) — MCP tool `read_activity_log` + TASK-163 (tata kelola PDP, backlog).
> **Sumber data:** `storage/admin_data/satria_interactions/interactions_YYYYMMDD.jsonl`
> (ditulis `integrations/whatsapp/interaction_logger.py`, sudah disanitasi PII saat tulis).

---

## 1. Retensi

| Parameter | Nilai |
|-----------|-------|
| Default retensi | **90 hari** (`SATRIA_LOG_RETENTION_DAYS`, env `config/env/`) |
| Mekanisme | `cleanup_old_activity_logs()` di `integrations/whatsapp/tools.py` — hapus file `interactions_*.jsonl` lebih tua dari cutoff |
| Non-destruktif | File yang namanya tidak berpola tanggal tetap dipertahankan (`kept_files`) |

Jalankan cleanup berkala (cron/systemd timer) — lihat TASK-163 untuk penjadwalan resmi.

## 2. Akses Tool `read_activity_log`

| Aspek | Kebijakan |
|-------|-----------|
| Otorisasi | `caller_phone` **wajib** lolos `whitelist_guard.is_admin_user()`; selain itu `{"success": False, "error": "unauthorized: admin only"}` |
| Masking | Nomor WA selalu `dddd***` (4 digit + `***`); tidak ada nomor penuh di output agregat |
| Konten pesan | Default `include_content=false` (hanya statistik). Sampel `input_text` hanya bila `include_content=true` **dan** pemanggil admin terverifikasi — isi sudah disanitasi saat penulisan log |
| Batas | `days` 1–90, `limit` 1–200 (clamp otomatis) |

## 3. Output Agregat

`total_interactions`, `unique_users_masked`, `by_intent`, `by_day`, `by_hour`,
`tool_usage`, `fallback_count`, `response_time_ms {avg, p50, p95, samples}`.

## 4. Penghapusan Data Pengguna (Right to Erasure, UU 27/2022)

- Riwayat sesi + preferensi: `SatriaSessionManager.forget_user_data(phone)` (TASK-156).
- Entri JSONL historis: hapus manual per pola nomor termasking — lihat TASK-163 untuk prosedur resmi.
