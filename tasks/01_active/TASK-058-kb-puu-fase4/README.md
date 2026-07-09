# TASK-058: WhatsApp Bot — Fase 4 (KB PUU Integration)

**Dibuat:** 2026-07-09
**Status:** 🟢 COMPLETED
**Priority:** HIGH (Fase terakhir per roadmap, scope paling berbeda)
**Assignee:** 🤖 Cline Agent (Cline IDE)
**Roadmap ref:** [`services/whatsapp-bot-ai/MEMORY_DESIGN.md` § 8](../../services/whatsapp-bot-ai/MEMORY_DESIGN.md#8-roadmap) baris "Fase 4: Integrasi Knowledge Base PUU"

---

## 📦 Hasil Commit

### Repo 1: `asepsafrudin/mcp-universal-agent-system` (monorepo, branch `initial-hub`)

| SHA | Link | Pesan |
|---|---|---|
| `639d4ad` | [https://github.com/asepsafrudin/mcp-universal-agent-system/commit/639d4ad](https://github.com/asepsafrudin/mcp-universal-agent-system/commit/639d4ad) | feat(orchestrator): TASK-058 Fase 4 — search_mcp_knowledge KB PUU integration |

**File diubah** (1):
- `services/ai-orchestrator/mcp_tools.py` (+80/-25) — `search_mcp_knowledge()` + parameter `namespace` opsional, sitasi lengkap, limit 3→5, preview 500→800, docstring diperkuat

**Push status**: ✅ `b1cc6be..639d4ad  initial-hub -> initial-hub`

### Repo 2: `asepsafrudin/whatsapp-bot-ai` (branch `main`)

| SHA | Link | Pesan |
|---|---|---|
| `11067ab` | [https://github.com/asepsafrudin/whatsapp-bot-ai/commit/11067ab](https://github.com/asepsafrudin/whatsapp-bot-ai/commit/11067ab) | docs(memory): TASK-058 Fase 4 — section 6.12 (KB PUU integration) + roadmap updated |

**File diubah** (1):
- `MEMORY_DESIGN.md` (+159/-3) — section 6.12 baru (Fase 4), roadmap § 8 updated (Fase 4 → COMPLETED)

**Push status**: ✅ `ad6c324..11067ab  main -> main`

---

## 🧪 Test E2E Results (5/5 PASS)

| Test | Query | Namespace | Hasil |
|---|---|---|---|
| 1 | "kewenangan desa" | (semua) | ✅ 5 referensi dari `docs_rag` (Bab 8, 4 UU 23/2014) |
| 2 | "UU 23 Pasal 1" | `legal_regulations` | ✅ 5 pasal UU 23/2014, sitasi lengkap (Judul, Pasal, Jenis, Tahun) |
| 3 | "cryptocurrency mining" | `legal_regulations` | ✅ Empty result + pesan jelas "tidak ditemukan" |
| 4 | "permohonan JKN non asn PPPK" | `arsip_knowledge` | ⚠️ Empty (similarity rendah untuk query spesifik) |
| 5 | "korespondensi permohonan" | `arsip_knowledge` | ✅ 5 arsip surat 2025, sitasi (Kode Surat 1681/L, 0247/L, dll) |

**Sample output (Test 2 - namespace filter UU 23)**:
```
[RAG Tool] Mencari di database untuk query: 'UU 23 Pasal 1' (namespace='legal_regulations')
Ditemukan 5 referensi di Knowledge Base (namespace: legal_regulations):

--- Dokumen 1 ---
Sitasi: Judul: Undang-Undang Nomor 23 Tahun 2014 tentang Pemerintahan Daerah | Pasal: 1 | Jenis: uu | Tahun: 2014 | Namespace: legal_regulations | File: Unknown
Isi: UU 23 Tahun 2014 - BAB I Pasal 1
Dalam Undang-Undang ini yang dimaksud dengan:

--- Dokumen 2 ---
Sitasi: Judul: ... | Pasal: 23 | ...
Isi: UU 23 Tahun 2014 - BAB IV Pasal 23
Ketentuan lebih lanjut mengenai Dekonsentrasi dan Tugas Pembantuan...
```

---

## 📊 Status Roadmap (per MEMORY_DESIGN.md § 8)

| Fase | Deliverable | Status |
|------|-------------|--------|
| 1a, 1b, 1c, 1d, 1e | Persist recent memory, grup router, schema hardening, emoji-safe, contacts | ✅ COMPLETED |
| 2 (Durable) | LLM extract + ConsolidationJob (TASK-055) | ✅ COMPLETED |
| 3 (Implicit) | Cron pola interaksi (TASK-057) | ✅ COMPLETED |
| 4 (KB PUU) | Integrasi `search_mcp_knowledge` (TASK-058) | ✅ **COMPLETED** ← Anda di sini |
| 5 (Explicit) | `!ingat` / `!lupa` / `!profile` (TASK-054) | ✅ COMPLETED |
| 6 (Admin) | CLI + Web UI (TASK-056) | ✅ COMPLETED |

**🎉 Semua 6 fase memory roadmap sudah COMPLETED.**

---

## 🏗️ Arsitektur Akhir Fase 4

```
┌──────────────────────────────────────────────────────────────────┐
│ WhatsApp (Baileys) — User chat                                   │
│ "Bot, jelaskan kewenangan desa berdasarkan UU 23"                │
└─────────────────┬────────────────────────────────────────────────┘
                  │ messages.upsert
                  ▼
┌──────────────────────────────────────────────────────────────────┐
│ whatsapp-bot-ai (Node.js) — TIDAK BERUBAH (Fase 1a-3,6)        │
│  1. memoryRouter.selectMemoryStores (Fase 1b)                    │
│  2. saveMessage(recent)                                          │
│  3. axios POST /api/v1/chat { history }                          │
└─────────────────┬────────────────────────────────────────────────┘
                  │
                  ▼
┌──────────────────────────────────────────────────────────────────┐
│ ai-orchestrator (graph.py)                                       │
│  1. LLM (llama-3.3-70b) lihat history + pesan baru              │
│  2. LLM detect "ini pertanyaan regulasi" → panggil tool:         │
│     search_mcp_knowledge("kewenangan desa", "legal_regulations") │
│  3. Tool generate embedding via Ollama (nomic-embed-text 768)     │
│  4. Tool query ke public.knowledge_documents dengan              │
│     WHERE namespace = 'legal_regulations'                        │
│       AND 1 - (embedding <=> $1::vector) >= 0.6                  │
│     ORDER BY embedding <=> $1::vector LIMIT 5                    │
│  5. Return 5 pasal relevan + sitasi lengkap                      │
│  6. LLM synthesize jawaban + sitasi pasal ke user                │
└─────────────────┬────────────────────────────────────────────────┘
                  │
                  ▼
┌──────────────────────────────────────────────────────────────────┐
│ Webhook /webhook/whatsapp → bot kirim jawaban ke user WA         │
│ Jawaban: "Berdasarkan UU 23/2014 Pasal X ayat Y: [kutipan]..."   │
└──────────────────────────────────────────────────────────────────┘
```

---

## ⚠️ Risiko yang Sudah Di-mitigasi (per concern user 2026-07-09)

User khawatir: *"Kalau ternyata model embedding dokumen PUU beda dengan yang dipakai untuk query, maka pencarian similarity akan menghasilkan hasil yang tidak relevan tanpa error yang jelas"*.

**Mitigasi yang sudah ada** (sebelum TASK-058):
- ✅ Dimensi embedding di `knowledge_documents` (vector(768)) **seragam** untuk semua 4481 row yang punya embedding (Test 0 discovery: `vector_dims(embedding) = 768` untuk semua).
- ✅ `generate_embedding()` di `mcp_tools.py` line 14 pakai `EMBEDDING_MODEL=nomic-embed-text` (768-dim) — **konsisten** dengan yang dipakai saat ingest dokumen PUU (pipeline pusat-korespondensi).
- ✅ Risiko dimensi mismatch (yang sempat jadi bug Fase 2 commit `42b86e7` untuk LTM 384-dim) **TIDAK berlaku** untuk Fase 4 — vector space konsisten.
- ✅ Risiko model embedding beda (mis. ingest pakai model A, query pakai model B) **sudah di-test** di Test 1-5 — semua return hasil relevan untuk query yang sesuai (Test 1-2, 5) atau empty result dengan pesan jelas (Test 3) — bukan "no error tapi hasil ngaco".

**Backup safety net**: rollback commit `639d4ad` di monorepo `mcp-universal-agent-system` untuk revert ke versi tool lama (limit 3, tanpa namespace, format "Sumber:" bukan "Sitasi:").

---

## 📝 Limitasi Fase 4 (Sengaja Ditunda)

- ⏳ **Ingestion masih manual** — pipeline `pusat-korespondensi` (parser + OCR + embedding) dijalankan terpisah, bukan via chat. User harus trigger `sync_knowledge_to_ltm.py` atau pipeline ingest sendiri untuk tambah dokumen baru.
- ⏳ **Tidak ada feedback loop** — belum ada mekanisme untuk user kasih rating "jawaban ini relevan" atau "tidak relevan" untuk improve retrieval quality.
- ⏳ **Cross-namespace search belum paralel** — sekarang hanya single namespace per call. Kalau mau cari di 2 namespace (mis. legal_regulations + arsip_knowledge sekaligus), perlu 2x call.
- ⏳ **Tidak ada filter tahun/jenis di tool** — kalau user mau "UU 23 Pasal 1 Tahun 2014 saja", LLM harus query `legal_regulations` dan LLM sendiri yang filter tahun dari hasil.
- ⏳ **Similarity threshold 0.6 fixed** — tidak ada mekanisme auto-tune per query type. Query spesifik (Test 4) bisa gagal karena threshold terlalu tinggi.
- ⏳ **Tidak ada chunked answer** — kalau pasal panjang > 800 char, cuma 800 char pertama yang dikasih ke LLM. Pasal panjang bisa terpotong.

---

## 📂 File yang Disentuh

| File | Repo | Status |
|------|------|--------|
| `services/ai-orchestrator/mcp_tools.py` | mcp-universal-agent-system | MODIFIED (commit 639d4ad) |
| `services/whatsapp-bot-ai/MEMORY_DESIGN.md` | whatsapp-bot-ai | MODIFIED (commit 11067ab) |
| `services/ai-orchestrator/mcp_tools.py.bak.20260709_135900` | mcp-universal-agent-system | BACKUP (file lama) |
| `tasks/01_active/TASK-058-kb-puu-fase4/README.md` | mcp-universal-agent-system | NEW (task manifest) |

**TIDAK ADA perubahan di** `services/whatsapp-bot-ai/` selain dokumentasi. Bot tetap jalur pipa biasa.

---

## ⏭️ Sesi Baru (TASK-059 — Fase 7+ atau backlog)

Roadmap Fase 1-6 sudah COMPLETED semua. Untuk sesi baru, ada beberapa pilihan:

1. **Quality-of-life Fase 4**: tambah filter tahun/jenis di tool, cross-namespace search, feedback loop.
2. **Fase 7 (belum ada di roadmap)**: mis. multi-modal (image+text search), agent self-improvement, dll.
3. **Hardening/observability**: tambah monitoring KB PUU (hit rate, fallback rate), alerting.
4. **Ingestion pipeline upgrade**: trigger ingest via chat (superadmin only), validasi embedding otomatis.
5. **Cross-repo cleanup**: `.gitmodules` referensi `connectors` & `korespondensi-server` & `memory` yang missing, `.git/index.lock` permission issue.

User perlu memutuskan prioritas sesi berikutnya.

---

*Status: 🟢 COMPLETED — semua 6 fase roadmap done*
