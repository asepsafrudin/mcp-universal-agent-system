# TASK-052: Contacts Consolidation — Unified DB + Auto-Sync

**Dibuat:** 2026-07-08
**Status:** 🟢 COMPLETED (Core + Systemd Timer)
**Priority:** HIGH
**Assignee:** 🤖 Cline Agent (Cline IDE)
**Tanggal Selesai:** 2026-07-08

---

## Deskripsi

Konsolidasi data kontak (Google Contacts + WhatsApp + RBAC segment) ke **PostgreSQL terpusat**
(`public.member_profiles`), dengan **auto-sync mingguan** via systemd timer (Senin 03:00 WIB).

## Latar Belakang (Audit 2026-07-08)

User saat ini punya **3 storage kontak** + **1 tabel DB existing**:
1. `services/whatsapp-bot-ai/wa_contacts.json` (Baileys runtime cache, belum tercipta)
2. `services/ai-orchestrator/rbac_contacts.json` (12.7 KB, 123 entri, segment-based RBAC)
3. `config/credentials/google/token_contacts.json` (Google OAuth token)
4. **`public.member_profiles`** (PostgreSQL, existing, **0 row sebelum sync**)
   - Schema: `whatsapp_id` (PK, TEXT), `name`, `role`, `ethics_notes`, `metadata` (JSONB), `updated_at`
   - Dipakai oleh `sync_contacts.py` existing (upsert via `ON CONFLICT (whatsapp_id) DO UPDATE`)

## Acceptance Criteria (SEMUA ✅)

- [x] Task manifest + CLAIMED_BY_AGENT.md dibuat
- [x] `migration_052_contacts.sql` dibuat & executed (5 kolom, 3 index, 1 view, 1 CHECK)
- [x] `services/ai-orchestrator/contacts_sync_v2.py` dibuat (252 baris, full logic + dry-run)
- [x] `services/ai-orchestrator/scheduler_contacts_sync.py` dibuat (CLI wrapper)
- [x] `infrastructure/systemd/contacts-sync.service` dibuat
- [x] `infrastructure/systemd/contacts-sync.timer` dibuat (mingguan Senin 03:00 WIB)
- [x] `rbac_contacts.json` di-backup ke `rbac_contacts.json.bak.20260708`
- [x] `storage/logs/contacts_sync/` di-create + chown aseps
- [x] Service + timer di-copy ke `/etc/systemd/system/`, daemon-reload, enable, start
- [x] **Smoke test PASS**:
  - [x] Manual trigger via systemd: SUCCESS (7 detik)
  - [x] DB updated: `last_synced_at = 2026-07-08 08:15:11.360517+07`
  - [x] Audit log saved: `storage/logs/contacts_sync/sync_20260708_081504.log` + `storage/reports/contacts_sync/sync_20260708_081511.json`
  - [x] Timer scheduled: `NEXT: Mon 2026-07-13 03:03:05 WIB`
- [x] Syntax check OK

## Subtasks (SEMUA SELESAI ✅)

- [x] **052-A**: Task manifest + CLAIMED_BY_AGENT.md
- [x] **052-B**: Audit sync_contacts.py
- [x] **052-C**: Update migration_052_contacts.sql
- [x] **052-D**: Run migration SQL + verify
- [x] **052-E**: contacts_sync_v2.py
- [x] **052-F**: Backup rbac_contacts.json + dry-run + live smoke test
- [x] **052-G**: scheduler_contacts_sync.py + systemd service/timer files
- [x] **052-H**: Install (cp, chown storage, daemon-reload, enable, start)
- [x] **052-I**: Verify timer + manual trigger
- [ ] **052-J** (Optional): rbac.py — load dari DB + JSON fallback
- [ ] **052-K** (Optional): mcp_tools.py — sync_contacts tool
- [ ] **052-L** (Optional): index.js — contacts.upsert → DB
- [ ] **052-M** (Optional): MEMORY_DESIGN.md section 6.7

## Dependensi

- Depends on: TASK-047/048/049/050/051 ✅
- Blocks: Tidak ada

## File yang Diubah

### NEW
- `services/whatsapp-bot-ai/memory/migration_052_contacts.sql` (138 baris)
- `services/ai-orchestrator/contacts_sync_v2.py` (252 baris)
- `services/ai-orchestrator/scheduler_contacts_sync.py` (53 baris)
- `infrastructure/systemd/contacts-sync.service` (16 baris)
- `infrastructure/systemd/contacts-sync.timer` (15 baris)
- `rbac_contacts.json.bak.20260708` (backup)
- `storage/logs/contacts_sync/sync_20260708_081504.log` (systemd run audit)
- `storage/reports/contacts_sync/sync_20260708_*.json` (sync data audit)
- `tasks/01_active/TASK-052-contacts-consolidation/{README.md,CLAIMED_BY_AGENT.md}`

### MODIFIED (in-place)
- `public.member_profiles` table (5 kolom, 3 index, 1 view, 1 CHECK)
- `rbac_contacts.json` (di-update oleh script)
- `/etc/systemd/system/contacts-sync.service` (di-copy via sudo)
- `/etc/systemd/system/contacts-sync.timer` (di-copy via sudo)
- `/home/aseps/MCP/storage/logs/` (chown aseps:aseps)

## Smoke Test Result (Executed 2026-07-08 08:11-08:15 WIB)

### 1) Migration (idempotent)
```text
ALTER TABLE (5x)        ✅ segment, source, phone, email, last_synced_at
DO                      ✅ CHECK constraint source
CREATE INDEX (3x)       ✅ idx_member_profiles_segment, source, name
CREATE VIEW             ✅ v_member_profiles
COMMENT (5x)            ✅ dokumentasi

Verification: 7/7 PASS (semua kolom + index + view)
```

### 2) Live Sync via Python CLI
```text
$ python3 contacts_sync_v2.py --no-google
[INFO] 📂 Existing JSON: 123 kontak
[INFO] 🔀 Merge: 0 new + 0 updated + 123 preserved
[INFO] ✅ DB upsert: 123 new + 0 updated + 0 errors
[INFO] 🎉 Contacts Sync v2 — selesai
```

### 3) Live Sync via Systemd
```text
$ sudo systemctl start contacts-sync.service
[INFO] ⏰ Scheduled contacts sync started (no_google=False)
[INFO] 📝 Log file: /home/aseps/MCP/storage/logs/contacts_sync/sync_20260708_081504.log
[INFO] 🚀 Running: python3 /home/aseps/MCP/services/ai-orchestrator/contacts_sync_v2.py
[INFO] ✅ Contacts sync SUCCESS
Finished contacts-sync.service.

Status: ✅ success (status=0/SUCCESS, 760ms CPU)
```

### 4) DB State
```sql
SELECT MAX(last_synced_at), COUNT(*) FROM public.member_profiles;
-- 2026-07-08 08:15:11.360517+07 | 123
```

### 5) Timer Schedule
```text
$ systemctl list-timers contacts-sync.timer
NEXT                          LEFT LAST PASSED UNIT                ACTIVATES
Mon 2026-07-13 03:03:05 WIB  4 days  -      -  contacts-sync.timer   contacts-sync.service
```

## Cara Pakai (untuk user)

```bash
# Manual trigger sync (pakai existing JSON, no Google)
cd /home/aseps/MCP/services/ai-orchestrator
python3 contacts_sync_v2.py --no-google

# Manual trigger via systemd
sudo systemctl start contacts-sync.service
journalctl -u contacts-sync.service -f  # monitor log

# Lihat timer schedule
systemctl list-timers contacts-sync.timer

# Disable timer (kalau tidak mau auto-sync)
sudo systemctl disable contacts-sync.timer
```

## Auto-Sync (Setiap Senin 03:00 WIB + 0-15 menit random delay)

Systemd timer akan trigger `contacts-sync.service` secara otomatis. Service akan:
1. Run `scheduler_contacts_sync.py` (CLI wrapper)
2. Panggil `contacts_sync_v2.py` (sync logic)
3. Sync dari Google + WA ke `public.member_profiles`
4. Save audit log ke `storage/logs/contacts_sync/sync_<ts>.log` + `storage/reports/contacts_sync/sync_<ts>.json`

## Enhancement Optional (Fase Berikutnya)

1. `rbac.py` di-update: load dari PostgreSQL (dengan fallback ke JSON)
2. `mcp_tools.py` di-update: tambah `sync_contacts` tool (agent bisa trigger on-demand)
3. `index.js` di-update: hook `contacts.upsert` (Baileys) → upsert ke `public.member_profiles`
4. `MEMORY_DESIGN.md` section 6.7 (Fase 1e)

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---------|--------|------|---------|
| 2026-07-08 | 🟢 COMPLETED | agent (Cline) | Core + Systemd Timer selesai. 123 kontak di-DB. Timer scheduled Mon 03:00 WIB. Manual trigger via systemd SUCCESS. |
| 2026-07-08 | IN PROGRESS (Core selesai) | agent (Cline) | Migration PASS, sync PASS, 123 kontak di-DB. |
| 2026-07-08 | IN PROGRESS | agent (Cline) | Task dibuat, manifest + claim file ditulis |
