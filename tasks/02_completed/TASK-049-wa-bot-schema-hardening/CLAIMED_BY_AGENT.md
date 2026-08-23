# CLAIMED BY AGENT

**Task:** TASK-049 — Schema Hardening (Idempotency, Constraint, Truncation)
**Claimed by:** 🤖 Cline Agent (Cline IDE)
**Claimed at:** 2026-07-08 07:44 WIB
**Session started:** 2026-07-08 07:44 WIB
**User context:** User memberikan 5 insight teknis tentang `services/whatsapp-bot-ai/memory/schema.sql`:
(1) idempotency/dedup, (2) check constraint role NOT NULL untuk recent, (3) scope_id VARCHAR(128),
(4) idx_durable_scope TODO (Fase 2), (5) content truncation di store.js.

## Status

- 🟡 **IN PROGRESS**

## Implementation Strategy

1. **Schema (dual file approach)**:
   - `schema.sql` di-rewrite untuk fresh install (include semua perubahan 049)
   - `migration_049_schema_hardening.sql` baru, untuk ALTER existing DB (idempotent)
2. **Store layer**:
   - `saveMessage` tambah param `externalMessageId` (opsional)
   - Pakai `INSERT ... ON CONFLICT (scope_type, scope_id, external_message_id) DO NOTHING` untuk dedup
   - Truncate content >4000 char, tambah metadata `truncated: true, original_length`
3. **Index.js**:
   - Pass `msg.key.id` (Baileys message ID) sebagai `externalMessageId` ke store
4. **Smoke test**:
   - INSERT duplikat (same external_message_id) → hanya 1 row
   - INSERT recent tanpa role → CHECK violation error
   - INSERT content 5000 char → tersimpan 4000 char + flag truncated

## Files Touched

- NEW: `services/whatsapp-bot-ai/memory/migration_049_schema_hardening.sql`
- MODIFY: `services/whatsapp-bot-ai/memory/schema.sql` (rewrite untuk fresh install)
- MODIFY: `services/whatsapp-bot-ai/memory/store.js` (ON CONFLICT + externalMessageId + truncation)
- MODIFY: `services/whatsapp-bot-ai/index.js` (pass msg.key.id)
- MODIFY: `services/whatsapp-bot-ai/MEMORY_DESIGN.md` (section Fase 1c)

## Backup & Safety

- Tabel `whatsapp_bot.memories` masih **kosong** (0 row) sejak terakhir cleanup, jadi ALTER aman.
- `ALTER TABLE ... ADD COLUMN` dengan default value aman untuk tabel kosong.
- Migration file menggunakan `IF NOT EXISTS` agar idempotent.
- Smoke test row akan di-cleanup setelah verifikasi.

## Rollback Plan

- `ALTER TABLE ... DROP COLUMN external_message_id;` (jika kolom baru bermasalah)
- `ALTER TABLE ... DROP CONSTRAINT chk_recent_requires_role;` (jika constraint terlalu strict)
- `git checkout` untuk store.js, index.js, schema.sql, MEMORY_DESIGN.md
- Tidak ada data yang hilang (kolom baru belum ada data, tabel kosong).

## Communication

- Task Progress: update via `task_progress` setiap tool call.
- Laporan akhir: setelah smoke test passed, panggil `attempt_completion` dengan ringkasan.
