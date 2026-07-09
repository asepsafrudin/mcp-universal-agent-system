# CLAIMED BY AGENT

**Task:** TASK-047 — WhatsApp Bot Memory Fase 1a
**Claimed by:** 🤖 Cline Agent (Cline IDE)
**Claimed at:** 2026-07-07 17:03 WIB
**Session started:** 2026-07-07 17:02 WIB
**User context:** Implementasi sistem memori berlapis untuk `services/whatsapp-bot-ai/` berdasarkan
diagram revisi `docs/09-proposals/Diagram_Memori_AI_Agent_Revisi.md`.

## Status

- 🟡 **IN PROGRESS** (sedang mengerjakan subtask 047-A s/d 047-I)
- Estimated completion: end of session (batch edit + smoke test)

## Implementation Strategy

1. **Schema-first**: Buat `whatsapp_bot.memories` table dengan field yang sudah generic
   (`scope_type`, `scope_id`, `memory_type`, `source`, `confidence_score`, `version`, `expires_at`).
2. **Modul memori terpisah**: `memory/db.js` (pool), `memory/store.js` (CRUD), `memory/router.js` (selector).
3. **Backward compat**: `index.js` diubah dengan `replace_in_file` (bukan rewrite penuh) agar briefing
   scheduler & message handling existing tidak rusak.
4. **History ke ai-orchestrator**: Tambah `history: list[Message]` di `ChatRequest` (Optional, default null).
5. **Test kecil dulu**: Smoke test 3 pesan personal chat, cek DB, restart bot, history masih ada.

## Files Touched (Planned)

- NEW: `services/whatsapp-bot-ai/memory/schema.sql`
- NEW: `services/whatsapp-bot-ai/memory/db.js`
- NEW: `services/whatsapp-bot-ai/memory/store.js`
- NEW: `services/whatsapp-bot-ai/memory/router.js`
- NEW: `services/whatsapp-bot-ai/MEMORY_DESIGN.md`
- MODIFY: `services/whatsapp-bot-ai/package.json` (tambah `pg`)
- MODIFY: `services/whatsapp-bot-ai/index.js` (ganti `messageCache` + kirim `history`)
- MODIFY: `services/whatsapp-bot-ai/.env.example` (tambah `WHATSAPP_MEMORY_*`)
- MODIFY: `services/ai-orchestrator/main.py` (ChatRequest.history + pass ke run_orchestrator)

## Backup & Safety

- Backup `index.js` ke `index.js.bak.20260707` sebelum edit besar (jika perlu)
- Backup `main.py` ke `main.py.bak.20260707` sebelum edit
- Migration SQL idempotent (pakai `CREATE IF NOT EXISTS` & `CREATE OR REPLACE`)
- Tidak commit ke git, hanya tulis file (per .clinerules: tidak boleh tulis `tasks_manifest.json`)

## Rollback Plan

- `git checkout` untuk `index.js` & `main.py` (jika ada masalah)
- `DROP SCHEMA whatsapp_bot CASCADE` untuk rollback migration (DANGEROUS — semua data hilang)
- `.env.example` bisa di-revert manual

## Communication

- Task Progress: di-update via `task_progress` setiap tool call.
- Laporan akhir: setelah smoke test berhasil, panggil `attempt_completion` dengan ringkasan.
