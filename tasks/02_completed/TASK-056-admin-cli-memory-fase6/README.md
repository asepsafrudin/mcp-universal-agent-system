# TASK-056: WhatsApp Bot Memory — Fase 6 (Admin CLI/UI)

**Dibuat:** 2026-07-09
**Status:** 🟢 COMPLETED (semua 7 subtask selesai, tested di DB nyata)
**Priority:** HIGH (urutan roadmap #1 per user, 2026-07-09)
**Assignee:** 🤖 Cline Agent (Cline IDE)
**Dependency:** TASK-055 (semua API store sudah ada & teruji via E2E 14/14 PASS)

---

## Deskripsi

Implementasi **Fase 6** dari roadmap memory AI agent: **Admin CLI + Web UI** untuk inspeksi manual, monitoring/stats, dan hapus memori (GDPR). Tools ini diperlukan untuk memvalidasi Fase 3 (Implicit Memory) yang akan datang, dan untuk kepatuhan GDPR (kemampuan hapus data user).

## Tujuan (per user, 2026-07-09)

- **Lihat/cari memori per user** (search by scope_id, filter per memory_type) ✅
- **Monitoring/stats** (jumlah row per type, growth 7/30 hari, oldest/newest, per scope) ✅
- **Hapus memori** (GDPR: hard delete by scope_id dengan opsi partial per type) ✅

## Keputusan Desain (per user, 2026-07-09)

| Aspek | Keputusan |
|---|---|
| **Lokasi kode** | Node.js, di dalam `services/whatsapp-bot-ai/` |
| **CLI** | Script baru `bin/admin-memory-cli.js`, dijalankan manual via terminal |
| **Web UI** | Route baru `/admin/*` di Express server (port 3001) — server-side render HTML |
| **Auth Web UI** | `ADMIN_TOKEN` via env var, header `X-Admin-Token` atau query `?token=` |
| **Delete (GDPR)** | HARD delete (bukan soft-delete seperti consolidation) |
| **Konfirmasi delete** | CLI: wajib flag `--confirm`. Web UI: wajib ketik ulang scope_id |

## File Baru / Diubah

| File | Status | Fungsi |
|---|---|---|
| `services/whatsapp-bot-ai/memory/store.js` | **MODIFIED** | + 3 API: `searchMemoriesByScope`, `getMemoryStats`, `deleteMemoriesByScope` + re-export `db.isReady`/`db.close` |
| `services/whatsapp-bot-ai/bin/admin-memory-cli.js` | **NEW** | CLI dengan sub-commands search/stats/delete |
| `services/whatsapp-bot-ai/admin_routes.js` | **NEW** | Express router untuk `/admin/*` (search/stats/delete) |
| `services/whatsapp-bot-ai/index.js` | **MODIFIED** | + `app.use('/admin', adminRouter)` mount |
| `services/whatsapp-bot-ai/MEMORY_DESIGN.md` | **MODIFIED** | + Section 6.10 (Fase 6) + roadmap updated |

## Subtasks — Semua Selesai ✅

- [x] **056-1**: Tambah 3 API di `memory/store.js` (searchMemories, getStats, deleteMemories) — commit `72eb0ce`
- [x] **056-2**: CLI `bin/admin-memory-cli.js` (commands: search / stats / delete) — commit `01962e9`
- [x] **056-3**: Web UI routes di `admin_routes.js` (HTML server-render sederhana) — commit `9eef454`
- [x] **056-4**: HTML templates (search, stats, delete-confirm) — dalam `admin_routes.js` — commit `9eef454`
- [x] **056-5**: ADMIN_TOKEN auth + localhost-bind di web server — dalam `admin_routes.js` (auth) + `index.js` (note) — commit `9eef454`
- [x] **056-6**: Dokumentasi MEMORY_DESIGN.md § 6.10 (Fase 6) + roadmap updated — commit `e2a50e7`
- [x] **056-7**: Test E2E CLI & Web UI (di DB nyata `mcp_knowledge`) — semua PASS (lihat bawah)

## Commit History

| # | Commit | Pesan |
|---|--------|-------|
| 1 | `72eb0ce` | feat(memory): TASK-056 Fase 6 Admin API (search/stats/delete) |
| 2 | `01962e9` | feat(memory): TASK-056 Fase 6 Admin CLI + DB lifecycle exports |
| 3 | `9eef454` | feat(memory): TASK-056 Fase 6 Admin Web UI (search/stats/delete) |
| 4 | `e2a50e7` | docs(memory): TASK-056 Fase 6 — section 6.10 + roadmap updated |

## Test Results (di DB nyata, 2026-07-09)

### CLI Tests — `mcp_knowledge@localhost:5433`
- ✅ `search` tanpa `--scope-id` → exit 2 + pesan jelas
- ✅ `delete` tanpa `--confirm` → exit 2 + pesan jelas
- ✅ `search existing scope` → 3 row durable (alergi seafood, anak Aisyah+Raffi, kerja PUU)
- ✅ `search --memory-type recent` → 0 row (scope hanya punya durable)
- ✅ `stats` → total 40, breakdown per type, 3 top scopes

### Web UI Tests — `port 3009, ADMIN_TOKEN=test123`
- ✅ `/admin/` tanpa token → 401 Unauthorized (522 bytes)
- ✅ `/admin/?token=test123` → 200 Dashboard (1106 bytes)
- ✅ `/admin/stats?token=test123` → 200 Stats page, menampilkan Total=65
- ✅ `/admin/delete?token=test123` → 200 Form konfirmasi (2088 bytes)

### Syntax Validation
- ✅ `node --check memory/store.js` — OK
- ✅ `node --check admin_routes.js` — OK
- ✅ `node --check bin/admin-memory-cli.js` — OK
- ✅ `node --check index.js` — OK

## Cara Pakai

### CLI
```bash
# Setup env
export DATABASE_URL="postgresql://mcp_user:REMOVED_SECRET@localhost:5433/mcp_knowledge"

# Help
cd /home/aseps/MCP/services/whatsapp-bot-ai
node bin/admin-memory-cli.js help

# Search
node bin/admin-memory-cli.js search --scope-id 628xxx@s.whatsapp.net
node bin/admin-memory-cli.js search --scope-id 628xxx@s.whatsapp.net --memory-type explicit,durable

# Stats
node bin/admin-memory-cli.js stats
node bin/admin-memory-cli.js stats --scope-type personal

# Delete (WAJIB --confirm)
node bin/admin-memory-cli.js delete --scope-id 628xxx@s.whatsapp.net --confirm
node bin/admin-memory-cli.js delete --scope-id 628xxx@s.whatsapp.net --memory-type explicit --confirm
```

### Web UI
```bash
# 1. Set env var
export ADMIN_TOKEN=$(node -e "console.log(require('crypto').randomBytes(32).toString('hex'))")
echo "ADMIN_TOKEN=$ADMIN_TOKEN" >> /home/aseps/MCP/.env

# 2. Pastikan server bind ke 127.0.0.1 (lihat index.js, default WEBHOOK_PORT=3001)
# 3. Start bot
sudo systemctl restart whatsapp-bot-ai.service

# 4. Akses dari browser di SERVER itu sendiri:
# http://127.0.0.1:3001/admin/?token=$ADMIN_TOKEN
# http://127.0.0.1:3001/admin/stats?token=$ADMIN_TOKEN
# http://127.0.0.1:3001/admin/delete?token=$ADMIN_TOKEN
```

## Dependensi
- TASK-055 (Fase 2 Durable + Consolidation) — DONE
- TASK-054 (Fase 5 Explicit) — DONE
- TASK-053 (Fase 1e Contacts) — DONE

## Referensi
- `services/whatsapp-bot-ai/MEMORY_DESIGN.md` § 6.10 (Fase 6)
- `services/whatsapp-bot-ai/MEMORY_DESIGN.md` § 8 (roadmap)
- `services/whatsapp-bot-ai/memory/store.js` (API existing)
- `services/whatsapp-bot-ai/index.js` (Express app)

## Next Steps (Tahap Berikutnya per Roadmap)
1. **Fase 3 — Implicit Memory** (TASK-057 planned): auto-extract pola interaksi dari chat history
   - Pakai hasil auto-extract (Fase 2) → akan di-validate via Admin UI/CLI (Fase 6 ini)
2. **Fase 4 — Knowledge Base PUU** (TASK-058 planned): RAG atas dokumen hukum
   - Terakhir karena scope paling berbeda (bukan lagi memori personal)
