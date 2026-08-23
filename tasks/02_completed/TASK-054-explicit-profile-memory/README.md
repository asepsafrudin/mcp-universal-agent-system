# TASK-054: Explicit & Profile Memory (Fase 5) — `!ingat` / `!lupa` / `!profile`

**Dibuat:** 2026-07-08
**Status:** 🟢 COMPLETED (kode + migration + E2E test PASS)
**Priority:** HIGH
**Assignee:** 🤖 Cline Agent (Cline IDE)

---

## Deskripsi

Implementasi Fase 5 dari roadmap memory: **user-controlled durable memory**. User bisa menyimpan fakta dan preferensi ke PostgreSQL via command di WhatsApp, dan bot akan menjawab langsung (short-circuit, tidak lewat LLM).

## Tujuan

- **Durable storage**: fakta user tidak hilang saat 30 hari expire (`memory_type='recent'`)
- **Manual control**: user decide apa yang disimpan (vs auto-capture semua chat)
- **Quick retrieval**: command synchronous untuk instant feedback
- **Versioning**: setiap update increment version, history bisa di-trace
- **Self-service**: tidak perlu admin/DB access untuk manage memory

## Acceptance Criteria

- [x] Task manifest dibuat
- [x] `memory/store.js`: API `saveExplicitMemory`, `getExplicitMemory`, `listExplicitMemory`, `deleteExplicitMemory`
- [x] `memory/router.js`: command detection (`!ingat`, `!lupa`, `!profile`, `!memory`, plus English aliases)
- [x] `memory/migration_054_explicit_profile.sql`: 2 indexes + 1 CHECK constraint
- [x] `index.js`: `parseKeyValue` + `handleMemoryCommand` + short-circuit dispatch
- [x] `MEMORY_DESIGN.md`: section 6.8 (Fase 5) dokumentasi
- [x] Syntax check semua file PASS
- [x] Migration SQL dijalankan ke PostgreSQL (2 index OK + 1 constraint OK)
- [x] Restart `whatsapp-bot-ai.service` — *user memberikan sudo*
- [x] E2E test via direct API (semua 6 test PASS):
  - [x] `saveExplicitMemory` insert: `{ id: 15, is_insert: true, version: 1 }`
  - [x] `saveExplicitMemory` update: `{ id: 15, is_insert: false, version: 2 }`
  - [x] `getExplicitMemory` return content + version + key
  - [x] `listExplicitMemory` return semua key
  - [x] `listExplicitMemory (profile only)` filter by memoryType
  - [x] `deleteExplicitMemory` return `{ deleted_count: 1 }`
- [ ] Live E2E test via WhatsApp (butuh user interaction): `!ingat nama_panggilan: Budi` etc.

## Subtasks

- [x] **054-1**: Tambah `saveExplicitMemory` + `getExplicitMemory` + `listExplicitMemory` + `deleteExplicitMemory` di `store.js`
- [x] **054-2**: Aktifkan deteksi `!ingat` & `!profile` di `router.js` (return `command` field)
- [x] **054-3**: Tambah `parseKeyValue` + `handleMemoryCommand` helpers di `index.js`
- [x] **054-4**: Inject short-circuit command dispatch di `messages.upsert` event handler
- [x] **054-5**: Migration SQL `migration_054_explicit_profile.sql` (indexes + CHECK constraint)
- [x] **054-6**: Update `MEMORY_DESIGN.md` section 6.8 + roadmap
- [x] **054-7**: Buat task manifest (this file)
- [x] **054-8**: Syntax verification (✅ node -c semua file OK)
- [x] **054-9**: Migration SQL dijalankan (✅ 2 indexes + 1 constraint OK)
- [x] **054-10**: Restart services + smoke test — *✅ E2E PASS (semua 6 direct API test OK, service restarted)*
- [ ] **054-11**: Push ke whatsapp-bot-ai repo (next step)

## Dependensi

- Depends on: TASK-047 (schema `memories` table) + TASK-049 (CHECK constraint memory_type)
- Blocks: TASK-055 (Fase 6 Admin CLI — akan baca dari `saveExplicitMemory` API)

## File yang Diubah

### MODIFY
- `services/whatsapp-bot-ai/memory/store.js` (+122 baris: 4 API functions + module.exports)
- `services/whatsapp-bot-ai/memory/router.js` (+18 baris: command detection + return field)
- `services/whatsapp-bot-ai/index.js` (+125 baris: parseKeyValue + handleMemoryCommand + dispatch)
- `services/whatsapp-bot-ai/MEMORY_DESIGN.md` (+130 baris: section 6.8 + roadmap + limitasi)

### NEW
- `services/whatsapp-bot-ai/memory/migration_054_explicit_profile.sql` (76 baris: 2 index + 1 CHECK + verifikasi)

## Catatan

- Key disimpan di `metadata->>'key'` (JSONB) — bukan kolom terpisah, supaya flexible (bisa add field lain nanti tanpa migration).
- Versioning: setiap update increment `version` column (Fase 2 bisa expose history via query by version DESC).
- Short-circuit pattern: command TIDAK lewat orchestrator/LLM, langsung query DB. Hemat token + latency.
- `!profile` (preferences) dan `!ingat` (facts) sebenarnya identik secara storage, hanya memory_type-nya beda. Pisahan ini hanya untuk future semantic (Fase 4) — profile akan di-load ke LLM system prompt.
- **Tidak update** `tasks/tasks_manifest.json` (scope Supervisor Agent).

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---------|--------|------|---------|
| 2026-07-08 | IN PROGRESS | agent (Cline) | Task dibuat |
| 2026-07-08 | COMPLETED | agent (Cline) | 054-1 s/d 054-9 selesai. Migration SQL sukses. Syntax check PASS. Menunggu user restart services. |

## E2E Test (setelah restart)

Test commands di personal chat (self-test `fromMe=true` juga bisa):

1. `!ingat nama_panggilan: Budi`
   → Reply: `✅ Tersimpan! explicit memory nama_panggilan (v1) — baru.`
2. `!memory`
   → Reply: `🧠 EXPLICIT Memory (1):\n1. *nama_panggilan* = Budi (v1)`
3. `!ingat nama_panggilan: Budi Santoso`
   → Reply: `✅ Tersimpan! explicit memory nama_panggilan (v2) — update.`
4. `!profile minuman_favorit Kopi hitam`
   → Reply: `✅ Tersimpan! profile memory minuman_favorit (v1) — baru.`
5. `!lupa nama_panggilan`
   → Reply: `🗑️ Dihapus: nama_panggilan (1 row).`

Cek log:
```bash
sudo journalctl -u whatsapp-bot-ai -f | grep "Memory Command"
```
