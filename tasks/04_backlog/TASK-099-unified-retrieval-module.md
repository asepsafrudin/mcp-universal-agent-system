# TASK-099: Unified Retrieval Module — Satu Jalur untuk Semua Kanal

**Dibuat:** 2026-07-17  
**Status:** BACKLOG  
**Priority:** HIGH  
**Assignee:** TBD

---

## Deskripsi

Saat ini ada **≥4 implementasi retrieval paralel** yang tumbuh liar, masing-masing dengan SQL, threshold, dan perilaku sendiri:

1. Engine core `mcp-core-unified/mcp-unified/knowledge/stores/pgvector.py::search_similar` (namespace-benar, metadata filter OK, vector-only)
2. `services/telegram-bot/services/knowledge_service.py` (SQL mentah, bug namespace — TASK-092)
3. `services/ai-orchestrator/mcp_tools.py::search_mcp_knowledge`
4. `services/ai-orchestrator/mcp_tools.py::search_ghs_rules` (punya fallback chain bagus: vector 0.55 → vector 0.40 → ILIKE keyword, tapi hanya untuk GHS)

Konsekuensi: perbaikan di satu tempat tidak merambat; jawaban tidak konsisten antar kanal; fallback yang bagus di `search_ghs_rules` tidak dinikmati tool lain. **Satu pintu retrieval untuk semua kanal** adalah rekomendasi tunggal paling berdampak dari audit.

## Acceptance Criteria

- [ ] (Wajib) Menjalankan `semantic_analyze_file` (Serena Tools) sebelum membaca atau memodifikasi file berukuran >100 baris.
- [ ] (Wajib) Menggunakan `run_coding_task` (OpenHands) — modifikasi arsitektural lintas >2 file dan 2 repo.
- [ ] Modul baru `mcp-core-unified/mcp-unified/knowledge/retrieval.py` menyediakan `retrieve(query, namespace, top_k, metadata_filters, strategy)` dengan rantai fallback terpadu:
  1. **Vector** (threshold T1)
  2. **Vector longgar** (threshold T2 < T1)
  3. **Keyword** via `tsvector` Bahasa Indonesia (bukan ILIKE)
  4. **RRF fusion** (Reciprocal Rank Fusion) saat vector & keyword sama-sama menghasilkan kandidat
- [ ] Kolom `content_tsv tsvector GENERATED ALWAYS AS (to_tsvector('indonesian', content)) STORED` + GIN index di `knowledge_documents` (migrasi SQL baru).
- [ ] Ketiga konsumen paralel (knowledge_service Telegram, search_mcp_knowledge, search_ghs_rules) dimigrasi menjadi wrapper tipis yang memanggil modul core — SQL mentah per-tool dihapus.
- [ ] Setiap retrieval mencatat `query, namespace, stage_yang_berhasil, latency, doc_ids` ke observability (`_log_kb_query` / tabel setara) — seragam di semua kanal.
- [ ] Test parity: hasil query sebelum/sesudah migrasi konsisten untuk 10 query sampel per kanal.

## Subtasks

- [ ] 099-A: Modul `retrieval.py` + fallback chain + RRF
- [ ] 099-B: Migrasi tsvector + GIN index
- [ ] 099-C: Migrasi 3 konsumen paralel ke modul core
- [ ] 099-D: Logging retrieval terpadu + test parity

## Dependensi

- Depends on: TASK-092 (hotfix namespace), TASK-093 (data abstraksi sudah ber-embedding)
- Blocks: TASK-100, TASK-101, TASK-095(jika implementasi nyata)

## Risiko & Mitigasi

| Risiko | Mitigasi |
|--------|----------|
| Regresi kualitas jawaban di kanal yang sudah berjalan | Test parity per kanal; rollout per kanal (GHS dulu, lalu Telegram, lalu MCP tools) |
| `tsvector` config 'indonesian' tidak tersedia di versi PostgreSQL | Cek `SELECT cfgname FROM pg_ts_config;` — fallback ke 'simple' dengan catatan |

## Catatan

Threshold T1/T2 sementara boleh hardcode (0.55/0.40 mengikuti search_ghs_rules) — kalibrasi proper adalah TASK-101. Commit engine ke repo `mcp-core-unified`, lalu update submodule pointer `core/` di repo hub.

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---------|--------|------|---------|
| 2026-07-17 | BACKLOG | kimi-audit | Task dibuat dari hasil audit eksternal |