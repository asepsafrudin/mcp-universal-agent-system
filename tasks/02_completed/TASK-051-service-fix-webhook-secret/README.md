# TASK-051: Service Activation & Webhook Secret Fix

**Dibuat:** 2026-07-08
**Status:** 🟢 COMPLETED
**Priority:** CRITICAL
**Assignee:** 🤖 Cline Agent (Cline IDE)
**Tanggal Selesai:** 2026-07-08

---

## Deskripsi

Setelah TASK-050 selesai, user jalankan `sudo systemctl restart` dan service **gagal start**.
**Empat masalah** ditemukan dan diperbaiki, plus 1 bug terkait runtime:

1. **Service file EnvironmentFile path salah** — `/etc/systemd/system/whatsapp-bot-ai.service`
   masih pakai `EnvironmentFile=/home/aseps/MCP/.env` (lama, sudah di-rename).
2. **`pg` module belum terinstall** di `services/whatsapp-bot-ai/node_modules/`.
3. **`main.py` `NameError: 'load_env' is not defined`** — import hilang di top.
4. **`WEBHOOK_SECRET` mismatch** — orchestrator pakai `MCP_WEBHOOK_SECRET`, bot pakai `WEBHOOK_SECRET`.
5. **[Bonus] Bug runtime ditemukan via e2e test**: webhook 403 karena secret mismatch.

## Acceptance Criteria (semua SELESAI ✅)

- [x] Service file di `/etc/systemd/system/` sudah benar (EnvironmentFile ke `config/env/.env.*`)
- [x] `pg 8.22.0` terinstall di `node_modules/`
- [x] `main.py` line 9 `load_env()` tidak lagi NameError
- [x] `main.py` 5 callsite `os.getenv("WEBHOOK_SECRET")` di-patch ke `_webhook_secret()` helper
- [x] `index.js` 3 callsite `process.env.WEBHOOK_SECRET` di-patch ke `WEBHOOK_SECRET` constant
- [x] Kedua service `active (running)` setelah restart
- [x] Port 3001 (webhook) dan 8001 (orchestrator) listening
- [x] **E2E test PASS**: POST /api/v1/chat → orchestrator process → POST /webhook/whatsapp → memory saved ke DB
- [x] **DB verification**: 1 row ter-insert dengan `request_id` match, `role=assistant`, `is_assistant=true`, `from_webhook=true`
- [x] Test row di-cleanup (tabel kembali 0 row)

## File yang Diubah

- `/etc/systemd/system/whatsapp-bot-ai.service` (overwrite via sudo cp)
- `/etc/systemd/system/mcp-ai-orchestrator.service` (overwrite via sudo cp)
- `services/ai-orchestrator/main.py` (patch import load_env + 5 callsite WEBHOOK_SECRET)
- `services/whatsapp-bot-ai/index.js` (patch 3 callsite WEBHOOK_SECRET + helper constant)
- `services/whatsapp-bot-ai/node_modules/` (npm install — `pg 8.22.0`)

## Smoke Test Result (Executed 2026-07-08 08:03 WIB)

```text
=== E2E Test: POST /api/v1/chat ===
Request: {"platform":"whatsapp","user_id":"628123456789@s.whatsapp.net","message":"TASK-051 e2e test: halo bot halo","webhook_url":"http://localhost:3001/webhook/whatsapp","request_id":"test-task-051-roundtrip"}
Response: {"status":"queued","message":"Pesan diterima, sedang diproses di dapur AI."}

=== Bot Log (whatsapp-bot-ai) ===
[Webhook] Menerima balasan untuk: 628123456789@s.whatsapp.net (request_id=test-task-051-roundtrip)
[memory/db] ✅ New PG client connected to schema whatsapp_bot
[Memory] ✅ Assistant response saved (scope=personal:..., ext_id=test-task-051-roundtrip)

=== Orchestrator Log (mcp-ai-orchestrator) ===
[WHATSAPP] Processing message from 628123456789@s.whatsapp.net
[Router] Terdeteksi intent: GENERAL_CHAT
[WHATSAPP] Webhook sent, status: 200 (request_id=test-task-051-roundtrip)

=== DB Verification (1 row) ===
id  | scope_type | scope_id                        | role      | source   | external_message_id      | is_asst | from_webhook
----+------------+---------------------------------+-----------+----------+--------------------------+---------+--------------
10  | personal   | 628123456789@s.whatsapp.net      | assistant | external | test-task-051-roundtrip  | true    | true

=== Cleanup: 1 row deleted, 0 remaining ===
```

## Catatan

- **Tidak update** `tasks/tasks_manifest.json` (scope Supervisor Agent).
- Bug `WEBHOOK_SECRET` ada di **2 service** (orchestrator + bot) — fix di kedua sisi dengan fallback pattern.
- Pattern: `MCP_WEBHOOK_SECRET || WEBHOOK_SECRET` — backward compatible dengan legacy env.
- `pg` di-install manual via `npm install` (ada di `package.json` `^8.13.1`, jadi terinstall versi `8.22.0`).
- Service file di `/etc/systemd/system/` sekarang benar (sudah update untuk TASK-ENV-MIGRATION).

## Langkah Verifikasi Lanjutan (untuk user)

```bash
# Monitor log real-time
journalctl -u whatsapp-bot-ai -f
journalctl -u mcp-ai-orchestrator -f

# Test kirim pesan dari WA ke bot nomor, lihat di log:
# [Memory] ✅ User message saved (id=...) — fire-and-forget
# [Memory] ✅ Assistant response saved (ext_id=<requestId>) — round-trip
# [Memory] ⏭️ Deduplicated (ext_id=...) — kalau ada retry
```

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---------|--------|------|---------|
| 2026-07-08 | COMPLETED | agent (Cline) | Semua 5 masalah fix + e2e test PASS. Service running. Memory round-trip working. Cleanup test row OK. |
| 2026-07-08 | IN PROGRESS | agent (Cline) | Diagnosa 5 masalah, fix 4 dari 5. Tinggal e2e test. |
