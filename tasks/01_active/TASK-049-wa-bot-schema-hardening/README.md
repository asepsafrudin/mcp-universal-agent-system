# TASK-049: Schema Hardening — Idempotency, Constraint, Truncation

**Dibuat:** 2026-07-08
**Status:** 🟢 COMPLETED
**Priority:** HIGH (per feedback user)
**Assignee:** 🤖 Cline Agent (Cline IDE)
**Tanggal Selesai:** 2026-07-08

---

## Deskripsi

Tindak lanjut dari feedback user terhadap `services/whatsapp-bot-ai/memory/schema.sql`. User
menemukan 5 insight teknis tentang kualitas schema, dan meminta perbaikan (dengan catatan
beberapa "tidak mendesak"):

| # | Insight | Prioritas | Status |
|---|---|---|---|
| 1 | **Idempotency / dedup** — Baileys bisa kirim event duplikat | 🔴 Penting | ✅ SELESAI |
| 2 | **`role` boleh NULL untuk `recent`** — bug diam-diam | 🟡 Penting | ✅ SELESAI |
| 3 | **`scope_id VARCHAR(64)` mepet** | 🟢 Rendah | ✅ SELESAI |
| 4 | **`idx_memories_durable_scope` belum optimal** | ⚪ Tidak mendesak | ✅ TODO dicatat (Fase 2) |
| 5 | **Tidak ada batas `content`** | 🟢 Rendah | ✅ SELESAI |

## Acceptance Criteria (semua SELESAI ✅)

- [x] Task manifest dibuat di `tasks/01_active/TASK-049-wa-bot-schema-hardening/`
- [x] `CLAIMED_BY_AGENT.md` dibuat
- [x] `memory/migration_049_schema_hardening.sql` dibuat (ALTER idempotent, include view drop/recreate)
- [x] `memory/schema.sql` di-update (untuk fresh install: include kolom + constraint baru)
- [x] `memory/store.js` di-update: support `externalMessageId`, pakai `ON CONFLICT DO NOTHING`, truncate content >4000 char
- [x] `index.js` di-update: kirim `msg.key?.id` sebagai `externalMessageId` ke store.saveMessage
- [x] `MEMORY_DESIGN.md` di-update dengan section 6.5 (Fase 1c)
- [x] **Smoke test SQL PASSED**:
  - ✅ INSERT duplikat (same external_message_id) → return 0 rows (ON CONFLICT skip)
  - ✅ INSERT `memory_type='recent'` tanpa role → ERROR `chk_recent_requires_role`
  - ✅ Truncation (pure JS test): 4001+ char → terpotong ke 4000, 4000 tetap utuh
- [x] Migration SQL di-eksekusi ke existing DB (verifikasi di NOTICES: column, index, constraint, type semua OK)
- [x] Syntax check 4 file OK

## Subtasks (semua SELESAI ✅)

- [x] **049-A**: Task manifest + CLAIMED_BY_AGENT.md
- [x] **049-B**: Migration SQL file (ALTER untuk existing DB, include view drop/recreate)
- [x] **049-C**: Update `schema.sql` untuk fresh install (include semua perubahan 049)
- [x] **049-D**: Update `store.js`: support externalMessageId + ON CONFLICT + content truncation
- [x] **049-E**: Update `index.js`: pass `msg.key?.id` ke saveMessage
- [x] **049-F**: Update `MEMORY_DESIGN.md` section 6.5 (Fase 1c)
- [x] **049-G**: Run migration SQL ke existing DB
- [x] **049-H**: Smoke test (dedup, CHECK constraint, truncation)
- [x] **049-I**: Syntax check semua file

## Dependensi

- Depends on: TASK-047 (Fase 1a schema), TASK-048 (Fase 1b store) ✅
- Blocks: Tidak ada (improvement tambahan)

## File yang Diubah

### NEW (1 file)
- `services/whatsapp-bot-ai/memory/migration_049_schema_hardening.sql` (116 baris, include view drop/recreate)

### MODIFIED (4 file)
- `services/whatsapp-bot-ai/memory/schema.sql` — rewrite untuk fresh install + tambah kolom + constraint baru
- `services/whatsapp-bot-ai/memory/store.js` — `externalMessageId` param, `ON CONFLICT DO NOTHING`, `truncateContent`
- `services/whatsapp-bot-ai/index.js` — pass `msg.key?.id` ke saveMessage
- `services/whatsapp-bot-ai/MEMORY_DESIGN.md` — section 6.5 (Fase 1c)

## Database Migration Result (Executed 2026-07-08 07:46 WIB)

```text
ALTER TABLE          ✅ external_message_id column added
COMMENT              ✅ column comment added
CREATE INDEX         ✅ idx_memories_dedup (UNIQUE PARTIAL)
DO                   ✅ chk_recent_requires_role constraint added
ALTER TABLE          ⚠️  FAILED (view depend) — fixed via DROP VIEW + recreate
CREATE VIEW          ✅ v_recent_memories recreated
COMMENT              ✅ scope_id comment updated

Final verification (NOTICE):
  external_message_id column exists: t
  idx_memories_dedup index exists: t
  chk_recent_requires_role constraint exists: t
  scope_id type: character varying(128)
```

## Smoke Test Results

### 1) DEDUP (idempotency)
```sql
INSERT ... RETURNING id          → id=6 (first insert)
INSERT ... RETURNING id          → 0 rows (ON CONFLICT skip, second insert with same ext_id)
SELECT COUNT(*)                  → 1 (hanya 1 row, dedup worked)
```

### 2) CHECK Constraint
```sql
INSERT (memory_type='recent', role=NULL, ...)  →
ERROR: new row for relation "memories" violates check constraint "chk_recent_requires_role"
```

### 3) Truncation (pure JS test, no pg needed)
```text
short (11 char):  output=11,  truncated=false
exactly 4000:     output=4000, truncated=false
4001 (edge case): output=4000, truncated=true, original=4001
5000 (over):      output=4000, truncated=true, original=5000
10000 (way over): output=4000, truncated=true, original=10000
```

## Catatan

- **Tidak update** `tasks/tasks_manifest.json` (scope Supervisor Agent).
- Tabel `whatsapp_bot.memories` **kosong** (0 row) — ALTER aman tanpa downtime.
- `migration_049_schema_hardening.sql` sekarang include `DROP VIEW IF EXISTS` + `CREATE OR REPLACE VIEW` agar idempotent untuk re-run.
- `schema.sql` di-rewrite untuk fresh install (Fase 1a + 1b + 1c semua included).
- Truncation dilakukan di **store.js** (Node.js), bukan di SQL — lebih cepat & bisa di-customize.
- Untuk `idx_memories_durable_scope` redesign: TIDAK dilakukan sekarang, hanya TODO dicatat di `schema.sql` + `migration_049_schema_hardening.sql` untuk Fase 2 (per user: "tidak perlu diperbaiki sekarang, tapi catat sebagai placeholder").

## Langkah Aktivasi (untuk user)

```bash
# 1. Install dependency Node (jika belum)
cd /home/aseps/MCP/services/whatsapp-bot-ai
npm install

# 2. (Opsional) Append env var untuk max content
echo 'WHATSAPP_MEMORY_MAX_CONTENT=4000' >> /home/aseps/MCP/config/env/.env.messaging

# 3. Restart services
sudo systemctl restart whatsapp-bot-ai.service
journalctl -u whatsapp-bot-ai -f
# Perhatikan log: "[Memory] ⏭️ Deduplicated (...)" jika ada duplikat
```

## Referensi

- Lihat: `services/whatsapp-bot-ai/MEMORY_DESIGN.md` section 6.5 (Fase 1c)
- Lihat: `services/whatsapp-bot-ai/memory/migration_049_schema_hardening.sql` (file migrasi)
- Lihat: `tasks/01_active/TASK-047-wa-bot-memory-fase1a/README.md` (Fase 1a)
- Lihat: `tasks/01_active/TASK-048-wa-bot-memory-fase1b/README.md` (Fase 1b)

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---------|--------|------|---------|
| 2026-07-08 | COMPLETED | agent (Cline) | Fase 1c selesai. 1 file baru, 4 file diubah. Migration SQL executed (setelah fix view drop/recreate). Smoke test semua PASS. |
| 2026-07-08 | IN PROGRESS | agent (Cline) | Task dibuat, manifest + claim file ditulis |
