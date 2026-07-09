# CLAIMED BY AGENT

**Task:** TASK-052 — Contacts Consolidation (Unified DB + Auto-Sync)
**Claimed by:** 🤖 Cline Agent (Cline IDE)
**Claimed at:** 2026-07-08 08:09 WIB
**Session started:** 2026-07-08 08:09 WIB
**User context:** Konsolidasikan data kontak (Google + WhatsApp + RBAC segment) ke PostgreSQL terpusat, dengan auto-sync mingguan + on-demand tool.

## Status

- 🟡 **IN PROGRESS**

## Implementation Strategy

1. **Schema baru**: Tabel `whatsapp_bot.contacts` dengan kolom jid, name, segment, source, last_synced_at, dll.
2. **Sync module baru**: `contacts_sync_v2.py` (merge Google + WA → upsert DB).
3. **Backward compat**: `rbac.py` baca dari DB dulu, fallback ke JSON (transisi).
4. **Auto-sync**: Systemd timer `Mon 03:00 WIB` (concurrent dengan memory purge).
5. **On-demand**: Tool `sync_contacts` di ai-orchestrator, callable dari agent.

## Files Touched

- NEW: `services/whatsapp-bot-ai/memory/migration_052_contacts.sql`
- NEW: `services/ai-orchestrator/contacts_sync_v2.py`
- NEW: `services/ai-orchestrator/scheduler_contacts_sync.py`
- NEW: `infrastructure/systemd/contacts-sync.service`
- NEW: `infrastructure/systemd/contacts-sync.timer`
- MODIFY: `services/whatsapp-bot-ai/memory/schema.sql`
- MODIFY: `services/ai-orchestrator/rbac.py`
- MODIFY: `services/ai-orchestrator/mcp_tools.py`
- MODIFY: `services/whatsapp-bot-ai/index.js`

## Backup & Safety

- Backup `rbac_contacts.json` ke `rbac_contacts.json.bak.20260708` sebelum sync v2.
- Migration SQL idempotent (CREATE IF NOT EXISTS).
- Smoke test dengan dry-run flag untuk verifikasi sebelum real sync.
- `rbac.py` fallback chain: DB → JSON (graceful degradation).

## Rollback Plan

- `git checkout` untuk semua file yang diubah
- `DROP TABLE whatsapp_bot.contacts CASCADE` (DANGEROUS — pastikan tidak ada service yang pakai)
- Restore `rbac_contacts.json` dari backup
- Disable systemd timer: `systemctl disable contacts-sync.timer`

## Communication

- Task Progress: update via `task_progress` setiap tool call.
- Laporan akhir: setelah smoke test passed, panggil `attempt_completion` dengan ringkasan.
