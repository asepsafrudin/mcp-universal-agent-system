# TASK-057: WhatsApp Bot Memory — Fase 3 (Implicit Memory)

**Dibuat:** 2026-07-09
**Status:** ✅ COMPLETED
**Priority:** HIGH (urutan roadmap #2 per user, 2026-07-09 — setelah Fase 6 selesai)
**Assignee:** 🤖 Cline Agent (Cline IDE)
**Completed At:** 2026-07-09
**Dependency:** TASK-056 (Fase 6 Admin UI/CLI selesai — dipakai untuk inspect hasil Fase 3)

---

## Deskripsi

Implementasi **Fase 3** dari roadmap memory AI agent: **Implicit Memory** — auto-extract pola interaksi dari chat history, disimpan sebagai `memory_type='implicit'`. Berbeda dari `durable` (Fase 2) yang menangkap fakta eksplisit, `implicit` menangkap **pola perilaku** (kapan user aktif, kata/topik yang sering dibicarakan).

## Tujuan (per roadmap)

- **Jam aktif**: histogram 24 jam → kapan user paling sering chat
- **Topik populer**: top-N kata (filtered by stopwords) dari chat user
- **Cron batch mingguan**: jalan Minggu 02:00 WIB, scan row recent 7 hari terakhir
- **Tidak dipakai sebagai LLM context langsung**: hanya untuk admin inspect (Fase 6) atau enhancement masa depan
- **Cegah "isi sampah"**: threshold minimum interaksi, confidence rendah, soft-delete 90 hari

## Keputusan Desain (per user, 2026-07-09)

| Aspek | Keputusan | Alasan |
|---|---|---|
| **Window cron** | Mingguan (Minggu 02:00 WIB) | Pola interaksi butuh window waktu yang cukup |
| **Threshold min interaksi per scope** | 5 (env: `WHATSAPP_MEMORY_IMPLICIT_MIN_INTERACTIONS=5`) | Configurable tanpa redeploy |
| **Retention** | 90 hari (soft delete `expires_at = NOW() + 90d`) | recent 30 < implicit 90 < durable ∞ |
| **Top-N topik** | 10 | Wajar untuk mulai |
| **Stopwords** | List bahasa Indonesia (~30 kata) | Tanpa ini, top-10 isinya "yang/dan/itu" |
| **Scope** | Personal only untuk v1 | Grup punya noise multi-user |
| **Filter query** | `memory_type='recent' AND role='user'` (BUKAN durable, BUKAN assistant) | Durable = hasil merge cron 04:00, bukan chat asli. Assistant = frasa LLM generic |
| **Pemakaian di LLM** | **TIDAK** dipakai sebagai context (hanya admin inspect) | Implicit = inferensi kasar, risiko bias interpretasi |

## File Baru / Diubah

| File | Status | Fungsi |
|---|---|---|
| `services/whatsapp-bot-ai/memory/migration_057_implicit_memory.sql` | **NEW** | Idempotent migration: index untuk query pola |
| `services/whatsapp-bot-ai/memory/stopwords_id.js` | **NEW** | ~30 stopword bahasa Indonesia |
| `services/whatsapp-bot-ai/memory/store.js` | **MODIFIED** | + 3 API: `aggregateImplicitPatterns`, `getImplicitPatterns`, `purgeImplicitOlderThan` |
| `services/whatsapp-bot-ai/index.js` | **MODIFIED** | + Cron scheduler (Minggu 02:00 WIB) |
| `services/whatsapp-bot-ai/bin/admin-memory-cli.js` | **MODIFIED** | + flag `--include-implicit` di sub-command `stats` |
| `services/whatsapp-bot-ai/MEMORY_DESIGN.md` | **MODIFIED** | + Section 6.11 (Fase 3) |
| `services/whatsapp-bot-ai/memory/schema.sql` | **MODIFIED** | Include index baru (untuk fresh install) |
| `services/whatsapp-bot-ai/admin_routes.js` | **MODIFIED** | Table "📈 Implicit Memory Breakdown (Fase 3)" di /admin/stats |

## Subtasks — Completed

- [x] **057-1**: Migration SQL + schema.sql update
- [x] **057-2**: 3 API store.js (aggregate, get, purge)
- [x] **057-3**: Stopword list ID (~30 kata)
- [x] **057-4**: Cron scheduler di index.js
- [x] **057-5**: Test E2E di DB nyata
- [x] **057-6**: Update CLI (implicit breakdown di stats)
- [x] **057-7**: Update Web UI (stats page implicit breakdown)
- [x] **057-8**: Dokumentasi MEMORY_DESIGN § 6.11
- [x] **057-9**: Commit & push

## Dependensi
- TASK-056 (Fase 6 Admin UI/CLI) — DONE
- TASK-055 (Fase 2 Durable) — DONE (sebagai sumber data recent)
- TASK-054 (Fase 5 Explicit) — DONE

## Referensi
- `services/whatsapp-bot-ai/MEMORY_DESIGN.md` § 8 (roadmap)
- `services/whatsapp-bot-ai/memory/schema.sql`
- `services/whatsapp-bot-ai/memory/store.js` (existing API)
- `services/whatsapp-bot-ai/index.js` (cron patterns)
