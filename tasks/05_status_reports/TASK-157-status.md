# STATUS REPORT — TASK-157

## Current Status: BACKLOG (diparkir 2026-12-21)

> ℹ️ Header distandarkan oleh Supervisor Agent agar terparsing `task-manager.py`. Status deklaratif task file = BACKLOG; isi laporan menunjukkan implementasi inti selesai (menunggu review/aktivasi) — reklasifikasi diusulkan via TASK-177.

**Dilaporkan:** 2026-10-05 (Cline IDE Agent)
**Status:** IMPLEMENTASI INTI SELESAI (menunggu review/aktivasi sesi)
**Epic:** `tasks/04_backlog/TASK-157-mcp-tool-read-activity-log.md`

## Ringkasan Perubahan

### 1. `core/mcp-unified/integrations/whatsapp/tools.py`

- Tool baru **`read_activity_log(ctx, caller_phone, days=7, intent=None, limit=50, include_content=False) -> str (JSON)`**:
  - Otorisasi: `caller_phone` wajib lolos `whitelist_guard.is_admin_user()`, else `unauthorized: admin only`.
  - Sumber: `InteractionLogger.load_recent_interactions(days)` (clamp days 1–90, limit 1–200).
  - Output agregat: `total_interactions`, `unique_users_masked`, `by_intent`, `by_day`, `by_hour`, `tool_usage`, `fallback_count`, `response_time_ms {avg, p50, p95, samples}`.
  - Normalisasi intent lintas format entri (`intent` / `non_service_category` / `is_non_service` / `tool:tool_name` / `unknown`).
  - Masking nomor `dddd***`; konten pesan hanya bila `include_content=true` (admin, sudah disanitasi saat tulis).
- Helper: `_mask_phone_number`, `_parse_entry_timestamp`, `_entry_intent`, `_aggregate_activity_logs`.
- `cleanup_old_activity_logs(retention_days=None, log_dir=None)` (157-D): hapus `interactions_*.jsonl` lebih tua dari `SATRIA_LOG_RETENTION_DAYS` (default 90).

### 2. `core/mcp-unified/core/bootstrap.py` (§5c)

- `read_activity_log` ditambahkan ke daftar tool WhatsApp yang diregistrasi (5 → 6 tool).

### 3. `tests/test_satria_read_activity_log.py` (baru) — **7/7 lulus**

Masking, normalisasi intent, agregasi (tanpa nomor penuh di output), unauthorized non-admin,
authorized + filter intent + sampel termasking, cleanup retensi.

### 4. `docs/02-architecture/18-satria-activity-log-retention.md` (baru) + README terupdate

Kebijakan retensi 90 hari, matriks akses, prosedur erasure (rujukan `forget_user_data` TASK-156).

## Validasi

- Syntax AST OK; registrasi registry terverifikasi (`get_tool('read_activity_log')` + signature).
- 15/15 lulus gabungan test TASK-156 + TASK-157.
- Catatan observasi (di luar scope, tidak diubah): `whatsapp_send_formal_report` di `tools.py` **belum** diregistrasi di bootstrap §5c — kandidat follow-up kecil.

## Belum Dilakukan (aktivasi sesi berikutnya)

- Live call tool via hub SSE (`http://localhost:8000`) setelah restart service — verifikasi end-to-end.
- Penjadwalan cleanup berkala (cron/systemd) — ranah TASK-163.
- Sinkron `tasks/tasks_manifest.json` (ranah Supervisor Agent).
