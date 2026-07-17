# TASK-093: Backfill Embedding Abstraksi Quantize-2

**Dibuat:** 2026-07-17  
**Status:** BACKLOG  
**Priority:** HIGH  
**Assignee:** TBD

---

## Deskripsi

`scripts/abstraction_layer2_v1.py::save_abstractions()` melakukan `INSERT INTO knowledge_documents (id, content, namespace, metadata)` **tanpa kolom embedding**. Sementara `scripts/backfill_memory_embeddings.py` hanya menangani tabel `memories` (384-dim). Akibatnya seluruh hasil distilasi Layer-2 (patterns, generalizations, entity_relationships, action_templates) memiliki `embedding = NULL` dan **tidak akan pernah muncul di semantic search** — pipeline berjalan tapi outputnya yatim.

## Acceptance Criteria

- [ ] (Wajib) Menjalankan `semantic_analyze_file` (Serena Tools) sebelum membaca atau memodifikasi file berukuran >100 baris.
- [ ] `save_abstractions()` mem-generate embedding (nomic-embed-text, 768-dim — sesuai standar `knowledge_documents` di AGENTS.md §5.2) sebelum insert; jika embedding gagal, record ditandai `metadata->>'embedding_status' = 'pending'` untuk retry, bukan dibiarkan NULL diam-diam.
- [ ] Script backfill `scripts/backfill_knowledge_embeddings.py` mengisi semua baris lama yang `embedding IS NULL` (batched, dengan progress log).
- [ ] Verifikasi SQL: `SELECT COUNT(*) FROM knowledge_documents WHERE embedding IS NULL;` = 0.
- [ ] Smoke test: query semantic ke namespace `knowledge_abstractions` mengembalikan hasil abstraksi yang relevan.

## Subtasks

- [ ] 093-A: Patch `save_abstractions()` — embed-on-insert + flag pending saat gagal
- [ ] 093-B: Buat `scripts/backfill_knowledge_embeddings.py` (mirror pola backfill_memory_embeddings, tapi model nomic-embed-text 768-dim)
- [ ] 093-C: Jalankan backfill + verifikasi SQL + smoke test retrieval

## Dependensi

- Depends on: None
- Blocks: TASK-099 (konsolidasi retrieval akan membaca data ini)

## Risiko & Mitigasi

| Risiko | Mitigasi |
|--------|----------|
| Ollama overload saat backfill banyak baris | Batch 20–50 baris + jeda; sanitize & potong konten maks 2000 char sesuai AGENTS.md |
| Dimensi salah (384 vs 768) merusak HNSW | Assert `len(embedding) == 768` sebelum UPDATE; test satu baris dulu |

## Catatan

Query audit awal:
```sql
SELECT namespace, COUNT(*) FROM knowledge_documents
WHERE embedding IS NULL GROUP BY namespace;
```

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---------|--------|------|---------|
| 2026-07-17 | BACKLOG | kimi-audit | Task dibuat dari hasil audit eksternal |