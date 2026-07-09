# TASK-050: Emoji-safe Truncation + Assistant Idempotency + Audit

**Dibuat:** 2026-07-08
**Status:** 🟢 COMPLETED
**Priority:** HIGH (per feedback user)
**Assignee:** 🤖 Cline Agent (Cline IDE)
**Tanggal Selesai:** 2026-07-08

---

## Deskripsi

Tindak lanjut dari feedback user terhadap TASK-049. User menemukan 3 hal:

| # | Insight | Status |
|---|---|---|
| 1 | **Truncation berisiko potong karakter di tengah (emoji)** | ✅ SELESAI (code-point aware) |
| 2 | **`saveAssistantResponse` masih rawan duplikat** (webhook retry) | ✅ SELESAI (requestId round-trip) |
| 3 | **Belum terverifikasi: saveMessage blocking vs fire-and-forget** | ✅ SELESAI (fire-and-forget) |

## Acceptance Criteria (semua SELESAI ✅)

- [x] Task manifest dibuat
- [x] CLAIMED_BY_AGENT.md dibuat
- [x] Audit index.js: saveMessage blocking (await) → diubah ke fire-and-forget
- [x] store.js: `truncateContent` code-point aware (emoji-safe)
- [x] store.js: `saveAssistantResponse` support `externalMessageId` param (untuk idempotency)
- [x] ai-orchestrator/main.py: `ChatRequest.request_id` field + echo di webhook payload
- [x] index.js: generate `requestId` (crypto.randomUUID), kirim ke orchestrator, terima + simpan dengan idempotency
- [x] index.js: webhook handler terima `request_id` dari body, panggil `saveAssistantResponse(..., externalMessageId=request_id)`
- [x] MEMORY_DESIGN.md section 6.6 (Fase 1d) ditambahkan
- [x] Smoke test PASS (emoji-safe truncation, syntax check 5 file)

## Subtasks (semua SELESAI ✅)

- [x] **050-A**: Task manifest + CLAIMED_BY_AGENT.md
- [x] **050-B**: Audit index.js saveMessage call pattern (ditemukan `await` di line 242)
- [x] **050-C**: store.js truncateContent code-point aware
- [x] **050-D**: store.js saveAssistantResponse support externalMessageId
- [x] **050-E**: ai-orchestrator/main.py: ChatRequest.request_id
- [x] **050-F**: ai-orchestrator/main.py: process_ai_task echo request_id di webhook
- [x] **050-G**: index.js: generate requestId + kirim ke orchestrator
- [x] **050-H**: index.js: webhook handler terima requestId + saveAssistantResponse idempotency
- [x] **050-I**: MEMORY_DESIGN.md section 6.6
- [x] **050-J**: Smoke test (emoji-safe truncate, syntax check)
- [x] **050-K**: Syntax check 5 file OK

## Dependensi

- Depends on: TASK-047/048/049 ✅
- Blocks: Tidak ada

## File yang Diubah

### MODIFIED (4 file)
- `services/whatsapp-bot-ai/memory/store.js` — `truncateContent` code-point aware, `saveAssistantResponse` signature update
- `services/whatsapp-bot-ai/index.js` — `crypto.randomUUID()` import, generate requestId, fire-and-forget saveMessage, webhook handler pass requestId
- `services/ai-orchestrator/main.py` — `ChatRequest.request_id` field, echo di webhook payload
- `services/whatsapp-bot-ai/MEMORY_DESIGN.md` — section 6.6 (Fase 1d)

## Smoke Test Results (Executed 2026-07-08 07:55 WIB)

### Emoji-safe Truncation (pure JS)
```text
3 emoji only (6 UTF-16, 3 code points):
  output: utf16=6, code_points=3, truncated=false, invalid_surrogate=false ✅

5000 emoji (10000 UTF-16):
  output: utf16=8000, code_points=4000, truncated=true, invalid_surrogate=false ✅
  (terpotong di 4000 code points = 8000 UTF-16 units)

4001 ASCII:
  output: utf16=4000, code_points=4000, truncated=true, invalid_surrogate=false ✅

Zalgo text (combining marks):
  output: utf16=4000, code_points=4000, truncated=true, invalid_surrogate=false ✅
```

### Syntax Check (5 file)
```text
memory/db.js: OK
memory/store.js: OK
memory/router.js: OK
index.js: OK
main.py: OK (Python ast.parse)
```

## Audit Result: saveMessage

**Ditemukan di `index.js` (Fase 1c)**: `await memoryStore.saveMessage(...)` di line 242, di dalam `messages.upsert` handler.

**Tindakan (Fase 1d)**: Refactored ke **fire-and-forget pattern**:
```js
memoryStore.saveMessage(...).then(result => {
  console.log(`[Memory] ✅ User message saved (id=${result.id})`);
}).catch(err => {
  console.warn('[Memory] Gagal save user message (non-fatal):', err.message);
});
// Tidak await — paralel dengan forward ke orchestrator
```

**`getRecentTurns` TETAP await** karena critical path untuk konteks LLM.

## Catatan

- **Tidak update** `tasks/tasks_manifest.json` (scope Supervisor Agent).
- `requestId` dari `crypto.randomUUID()` (Node 18+ available di Node 20.20.2).
- Orchestrator: jika `request_id` None/null di payload, tidak di-echo di webhook (graceful degradation).
- `truncateContent` code-point aware sudah cukup untuk 99% kasus chat WA. Untuk ZWJ cluster (e.g., 👨‍👩‍👧‍👦) masih ada edge case — perlu `Intl.Segmenter` (Node 16+) di fase berikutnya.
- Fire-and-forget saveMessage berarti jika DB down, error di-log tapi user TIDAK terpengaruh (silently dropped dengan log). Untuk MVP ini acceptable; production mungkin perlu retry queue.

## Langkah Aktivasi (untuk user)

```bash
# 1. Restart services
sudo systemctl restart whatsapp-bot-ai.service mcp-ai-orchestrator.service

# 2. Monitor log
journalctl -u whatsapp-bot-ai -f
# Perhatikan: "[Memory] ✅ User message saved (id=...)" (fire-and-forget)
# Perhatikan: "[Memory] ⏭️ User message deduplicated (ext_id=...)" (jika ada duplikat)
# Perhatikan: "[Memory] ✅ Assistant response saved (ext_id=<requestId>)" (jika webhook OK)
```

## Referensi

- Lihat: `services/whatsapp-bot-ai/MEMORY_DESIGN.md` section 6.6 (Fase 1d)
- Lihat: `tasks/01_active/TASK-047-wa-bot-memory-fase1a/README.md` (Fase 1a)
- Lihat: `tasks/01_active/TASK-048-wa-bot-memory-fase1b/README.md` (Fase 1b)
- Lihat: `tasks/01_active/TASK-049-wa-bot-schema-hardening/README.md` (Fase 1c)

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---------|--------|------|---------|
| 2026-07-08 | COMPLETED | agent (Cline) | Fase 1d selesai. 4 file diubah. Emoji-safe truncate tested. Audit saveMessage → fire-and-forget. requestId round-trip. Syntax OK. |
| 2026-07-08 | IN PROGRESS | agent (Cline) | Task dibuat, manifest + claim file ditulis |
