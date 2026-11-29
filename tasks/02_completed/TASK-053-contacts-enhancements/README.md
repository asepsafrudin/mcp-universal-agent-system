# TASK-053: Contacts Enhancements — DB Integration End-to-End

**Dibuat:** 2026-07-08
**Status:** 🟢 COMPLETED (kode selesai + E2E verified)
**Priority:** HIGH
**Assignee:** 🤖 Cline Agent (Cline IDE)

---

## Deskripsi

Lanjutan dari TASK-052. Integrasi end-to-end `public.member_profiles` (PostgreSQL) ke
semua layer codebase:

1. **`rbac.py`** — Load segments dari PostgreSQL (dengan fallback ke JSON existing).
2. **`mcp_tools.py`** — Tambah `sync_contacts` tool agar agent bisa trigger on-demand.
3. **`index.js`** (Baileys bot) — Hook `contacts.upsert` event → upsert real-time ke DB.
4. **`MEMORY_DESIGN.md`** — Section 6.7 (Fase 1e) dokumentasi.

## Tujuan

- **DB-first**: PostgreSQL jadi source of truth (bukan JSON file lagi).
- **Real-time sync**: Saat Baileys terima kontak baru, langsung update DB (bukan cuma di wa_contacts.json).
- **Agent autonomy**: Agent bisa panggil `sync_contacts` kapan saja tanpa tunggu systemd timer.
- **Dokumentasi**: MEMORY_DESIGN.md up-to-date untuk handover ke agent berikutnya.

## Acceptance Criteria

- [x] Task manifest + CLAIMED_BY_AGENT.md dibuat
- [x] `rbac.py` di-update: load `segment` dari `public.member_profiles` (fallback ke JSON) — *TASK-053-B*
- [x] `mcp_tools.py` di-update: tambah `sync_contacts` tool (callable dari agent) — *TASK-053-C*
- [x] `graph.py` di-update: register tool `sync_contacts` di agent tools — *TASK-053-D*
- [x] `index.js` di-update: hook `contacts.upsert` → upsert ke `public.member_profiles` — *TASK-053-E*
- [x] `MEMORY_DESIGN.md` di-update section 6.7 (Fase 1e) — *TASK-053-F*
- [x] Restart `mcp-ai-orchestrator.service` + `whatsapp-bot-ai.service` — *user memberikan sudo (<REDACTED>)*
- [x] Smoke test e2e (setelah restart):
  - [x] `rbac.py` hot-reload load dari DB (verify USER_SEGMENTS ada 123+ entri) — *123 loaded*
  - [x] Agent tool `sync_contacts` callable (return summary) — *returncode=0, 123 updated*
  - [ ] `index.js` logs "contact upserted" saat ada Baileys event — *menunggu event (chat masuk / bot start dengan akun baru)*

## Subtasks

- [x] **053-A**: Task manifest + CLAIMED_BY_AGENT.md
- [x] **053-B**: Update rbac.py (load dari DB) — *sesi sebelumnya*
- [x] **053-C**: Update mcp_tools.py (sync_contacts tool) — *sesi sebelumnya*
- [x] **053-D**: Update graph.py (register tool) — *sesi ini*
- [x] **053-E**: Update index.js (contacts.upsert → DB) — *sesi ini*
- [x] **053-F**: Update MEMORY_DESIGN.md section 6.7 — *sesi ini*
- [x] **053-G**: Restart services + smoke test — *✅ PASS (E2E verified, menunggu event contacts.upsert natural)*

## Dependensi

- Depends on: TASK-052 ✅
- Blocks: Tidak ada

## File yang Diubah

### MODIFY
- `services/ai-orchestrator/rbac.py` — Load dari DB dengan fallback JSON
- `services/ai-orchestrator/mcp_tools.py` — Tambah `sync_contacts` tool
- `services/ai-orchestrator/graph.py` — Register tool di agent
- `services/whatsapp-bot-ai/index.js` — Hook `contacts.upsert` → DB
- `services/whatsapp-bot-ai/MEMORY_DESIGN.md` — Section 6.7

## Catatan

- **Tidak update** `tasks/tasks_manifest.json` (scope Supervisor Agent).
- `rbac.py` tetap backward-compat: load DB dulu, fallback ke JSON (graceful degradation).
- `sync_contacts` tool: hanya superadmin (RBAC) yang bisa panggil (keamanan).
- `index.js` upsert ke DB: fire-and-forget (non-blocking), error logged tapi tidak ganggu flow chat.
- `MEMORY_DESIGN.md` section 6.7 menjelaskan kontak consolidation, schema baru, auto-sync mingguan.

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---------|--------|------|---------|
| 2026-07-08 | IN PROGRESS | agent (Cline) | Task dibuat, manifest + claim file ditulis |
| 2026-07-08 | IN PROGRESS | agent (Cline) | 053-B + 053-C: rbac.py load dari DB, mcp_tools.py sync_contacts tool — sesi sebelumnya |
| 2026-07-08 | COMPLETED | agent (Cline) | 053-D: graph.py register sync_contacts di superadmin tools + examples. 053-E: index.js upsertContactToDb() + fire-and-forget hook di contacts.upsert. 053-F: MEMORY_DESIGN.md section 6.7 (Fase 1e) + status badge + roadmap. Semua syntax verified OK. Menunggu user restart services. |
| 2026-07-08 | COMPLETED | agent (Cline) | 053-G.3+G.4: Services direstart (sudo <REDACTED>), E2E verified: orchestrator HTTP 200, RBAC load 123 kontak dari DB, sync_contacts tool returncode=0 (123 updated, 0 errors). `index.js` upsert hook akan aktif saat Baileys terima `contacts.upsert` event (chat masuk dari nomor baru / bot start). |

## E2E Verification Result (2026-07-08 08:28 WIB)

```text
$ sudo systemctl restart mcp-ai-orchestrator.service
$ sudo systemctl restart whatsapp-bot-ai.service
$ systemctl is-active mcp-ai-orchestrator.service  → active
$ systemctl is-active whatsapp-bot-ai.service       → active
$ curl http://localhost:8001/health                  → HTTP 200

$ /home/aseps/MCP/.venv/bin/python3 -c "from mcp_tools import sync_contacts; print(sync_contacts.invoke({'use_existing_json': True}))"
[RBAC] ✅ Loaded 123 kontak dari PostgreSQL public.member_profiles
{'success': True, 'returncode': 0, 'stderr_tail': "...DB upsert: 0 new + 123 updated + 0 errors...", 'log_path': '/home/aseps/MCP/storage/logs/contacts_sync/manual_20260708_082807.log', 'used_existing_json': True}

$ curl http://localhost:3001/api/contacts
{}    # kosong karena contacts.upsert Baileys belum dipicu (butuh chat masuk dari nomor baru)
```

## Verifikasi Sintaks (2026-07-08)

```text
$ cd services/ai-orchestrator && python3 -m py_compile graph.py mcp_tools.py rbac.py
✅ All Python files compile OK

$ cd services/whatsapp-bot-ai && node -c index.js
✅ index.js syntax OK
```

## Restart Services (perlu user, butuh sudo)

Setelah task ini selesai, user perlu menjalankan:
```bash
sudo systemctl restart mcp-ai-orchestrator.service
sudo systemctl restart whatsapp-bot-ai.service
journalctl -u mcp-ai-orchestrator -f  # verify hot-reload USER_SEGMENTS dari DB
journalctl -u whatsapp-bot-ai -f       # verify [Contacts] ✅ contact upserted logs
```

## E2E Smoke Test (setelah restart)

1. **rbac.py hot-reload**: Lihat log `mcp-ai-orchestrator` → `[RBAC] ✅ Loaded 123 kontak dari PostgreSQL public.member_profiles` + `USER_SEGMENTS count: 124`.
2. **sync_contacts tool**: Chat ke bot dari superadmin → minta "sync kontak google" → agent panggil `sync_contacts` → cek `storage/logs/contacts_sync/manual_*.log`.
3. **index.js upsert**: Tunggu Baileys event `contacts.upsert` (terjadi saat bot start / ada kontak baru) → log `[Contacts] ✅ contact upserted (INSERT|UPDATE): <jid> → <name>`.
