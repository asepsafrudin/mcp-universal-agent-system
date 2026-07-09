# TASK-048: WhatsApp Bot Memory — Fase 1b (Grup Chat + Assistant Response)

**Dibuat:** 2026-07-08
**Status:** 🟢 COMPLETED (Fase 1b)
**Priority:** HIGH
**Assignee:** 🤖 Cline Agent (Cline IDE)
**Tanggal Selesai:** 2026-07-08

---

## Deskripsi

Lanjutan dari TASK-047 (Fase 1a). Fase 1b memperluas cakupan memori:

1. **Aktifkan memory untuk grup chat** — `router.selectMemoryStores` sebelumnya skip grup
   (`isGroup=true`). Sekarang grup juga di-handle dengan `scope_type='group'`, `scope_id=groupJid`.
2. **Simpan assistant response** — saat bot menerima balasan dari ai-orchestrator via webhook
   `/webhook/whatsapp`, response di-INSERT ke `whatsapp_bot.memories` dengan `role='assistant'`
   dan `source='external'`.
3. **Metadata enrichment** — tambah `sender_name`, `group_name`, `quoted_message_id` ke JSONB
   agar bisa ditelusuri siapa ngomong apa di grup.

## Scope Fase 1b

- ✅ **Grup chat**: `scope_type='group'`, `scope_id=groupJid@xxx` (full)
- ✅ **Assistant response**: disimpan di webhook handler
- ✅ **Metadata enrichment**: sender_name, group_name, quoted_message_id
- ❌ **Profile/Explicit/Durable/Implicit memory**: masih belum (Fase 2+)
- ❌ **Semantic search / pgvector**: masih belum
- ❌ **ConsolidationJob**: masih belum

## Acceptance Criteria (semua SELESAI ✅)

- [x] Task manifest dibuat di `tasks/01_active/TASK-048-wa-bot-memory-fase1b/`
- [x] `CLAIMED_BY_AGENT.md` dibuat
- [x] `memory/router.js` di-update: grup juga `active=true` dengan `memory_types=['recent']`
- [x] `memory/store.js` ditambah helper `saveAssistantResponse(...)` (konvensi role=assistant, source=external)
- [x] `memory/store.js` ditambah helper `getAllRecentTurns(...)` (untuk debug/audit)
- [x] `memory/store.js` `saveMessage` support field `quotedMessageId` (opsional) → masuk metadata
- [x] `index.js` webhook handler `/webhook/whatsapp` di-update: setelah `sock.sendMessage` berhasil, INSERT response ke DB
- [x] `index.js` `messages.upsert` di-update: tambah `sender_name`, `group_name` (best-effort), `quotedMessageId` ke metadata
- [x] Dokumentasi di `services/whatsapp-bot-ai/MEMORY_DESIGN.md` di-update dengan section Fase 1b
- [x] **Smoke test SQL**: INSERT 4 row (personal user+assistant, group user+assistant), SELECT verify, retention 30 hari ✅
- [x] Syntax check semua file (4 file OK)

## Subtasks (semua SELESAI ✅)

- [x] **048-A**: Router update (grup aktif)
- [x] **048-B**: Store helper `saveAssistantResponse` + `getAllRecentTurns` + `quotedMessageId`
- [x] **048-C**: Webhook handler `/webhook/whatsapp` simpan assistant response
- [x] **048-D**: Metadata enrichment di `messages.upsert` (sender_name, group_name, quoted_message_id)
- [x] **048-E**: Update `MEMORY_DESIGN.md` dengan section Fase 1b
- [x] **048-F**: Smoke test SQL: 4 row verified, retention 30 hari, cleanup OK
- [x] **048-G**: Syntax check semua file ✅

## Dependensi

- Depends on: TASK-047 (Fase 1a — Recent Conversation Memory) ✅
- Blocks: TASK-049+ (Fase 2 — Write path & Consolidation), TASK-050+ (Fase 3 — Implicit Memory)

## Risiko & Mitigasi (Status)

| Risiko | Status | Mitigasi Aktual |
|---|---|---|
| Grup chat punya volume pesan tinggi → DB membengkak | ✅ Mitigated | Index sudah di `(scope_type, scope_id, memory_type, created_at DESC)`. LIMIT 10 per getRecentTurns. |
| Webhook dipanggil paralel → race condition saat INSERT | ✅ Mitigated | `pg.Pool` handle paralel. `id BIGSERIAL` aman. |
| Assistant response bisa sangat panjang → DB size | ✅ Mitigated | TEXT (unlimited), tapi biasanya <4KB. |
| Quoted message ID tidak konsisten | ✅ Mitigated | Pakai `quoted_message_id` optional di metadata JSONB. |
| `groupMetadata()` gagal/fetch lambat | ✅ Mitigated | `try/catch` best-effort, jika gagal `enrichedGroupName = null`. Tidak fatal. |

## File yang Diubah

### MODIFIED (4 file)
- `services/whatsapp-bot-ai/memory/router.js` — hapus skip grup, aktifkan `[recent]` untuk semua
- `services/whatsapp-bot-ai/memory/store.js` — tambah `saveAssistantResponse`, `getAllRecentTurns`, support `quotedMessageId`
- `services/whatsapp-bot-ai/index.js` — webhook handler panggil `saveAssistantResponse`; messages.upsert tambah metadata enrichment
- `services/whatsapp-bot-ai/MEMORY_DESIGN.md` — section Fase 1b ditambahkan

## Database Smoke Test (Executed 2026-07-08 07:40 WIB)

```text
INSERT 0 2  -- personal user+assistant (scope: 6287871393744@s.whatsapp.net)
INSERT 0 2  -- group user+assistant    (scope: 120363426109888899@g.us)

SELECT result (4 rows):
 id | scope_type | role       | source   | sender_name | group_name        | quoted_message_id | is_assistant | content
----+------------+------------+----------+-------------+-------------------+-------------------+--------------+--------
  2 | personal   | user       | inferred | Asep        | NULL              | ABC123            | NULL         | Halo bot, recap meeting PUU...
  3 | personal   | assistant  | external | NULL        | NULL              | NULL              | true         | Tentu! Meeting PPU kemarin...
  4 | group      | user       | inferred | Rina        | GREEN GARDEN GHS  | NULL              | NULL         | @bot tolong jelaskan AI memory...
  5 | group      | assistant  | external | NULL        | NULL              | NULL              | true         | Tentu Rina! AI memory itu...

Retention check: 2/2 row with 30-day retention ✅
Cleanup: 4 row deleted (2 user + 2 assistant) ✅
Final state: 0 row remaining
```

## Catatan

- **Tidak update** `tasks/tasks_manifest.json` (scope Supervisor Agent).
- Migration SQL TIDAK perlu diubah (schema sudah generic).
- Bot TIDAK akan merespons semua pesan grup (tetap hanya jika mention/!ai/@groq). Yang berubah:
  **jika bot merespons grup, percakapan akan tersimpan ke DB**, sama seperti personal.
- `groupMetadata()` di-fetch best-effort. Jika gagal, `group_name` = NULL (tidak menggangu flow).
- `quotedMessageId` dari `extendedTextMessage.contextInfo.stanzaId` atau `imageMessage.contextInfo.stanzaId`.

## Langkah Aktivasi (sama dengan Fase 1a)

```bash
cd /home/aseps/MCP/services/whatsapp-bot-ai
npm install  # pg sudah ada sejak Fase 1a
sudo systemctl restart whatsapp-bot-ai.service
journalctl -u whatsapp-bot-ai -f
```

## Referensi

- Lihat: `services/whatsapp-bot-ai/MEMORY_DESIGN.md` untuk desain lengkap (Fase 1a + 1b)
- Lihat: `tasks/01_active/TASK-047-wa-bot-memory-fase1a/README.md` (Fase 1a — fondasi)
- Lihat: `docs/09-proposals/Diagram_Memori_AI_Agent_Revisi.md`

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---------|--------|------|---------|
| 2026-07-08 | COMPLETED | agent (Cline) | Fase 1b selesai. 4 file diubah. Smoke test verified (4 row INSERT, retention OK, cleanup OK). |
| 2026-07-08 | IN PROGRESS | agent (Cline) | Task dibuat, manifest + claim file ditulis |
