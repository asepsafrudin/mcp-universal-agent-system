# TASK-097: Invalidasi SemanticQueryCache Saat Write

**Dibuat:** 2026-07-17  
**Status:** BACKLOG  
**Priority:** HIGH  
**Assignee:** TBD

---

## Deskripsi

`mcp-core-unified/mcp-unified/knowledge/rag_engine.py::SemanticQueryCache` menyimpan hasil query ke Redis (`rag:cache:{namespace}:{sha256(query)}`, TTL 24 jam), tetapi **`RAGEngine.add_document()` dan `delete_document()` tidak meng-invalidate cache**. Konsekuensi: setelah knowledge di-update (peraturan baru, koreksi isi pasal), query lama tetap mengembalikan jawaban basi hingga 24 jam — berbahaya untuk sistem *monitoring* yang nilai utamanya adalah freshness.

Catatan tambahan: nama "semantic cache" sebenarnya *exact-match normalized hash cache* — bukan semantic similarity. Itu OK (lebih aman), tapi dokumentasikan agar tidak menyesatkan.

## Acceptance Criteria

- [ ] (Wajib) Menjalankan `semantic_analyze_file` (Serena Tools) sebelum membaca atau memodifikasi file berukuran >100 baris.
- [ ] Setiap write/delete sukses pada suatu namespace meng-invalidate seluruh entry cache namespace tersebut. Pola yang disarankan: per-namespace **version stamp** — key cache menjadi `rag:cache:{ns}:{ver}:{hash}`, dan write menaikkan `INCR rag:ver:{ns}` (O(1), tanpa SCAN).
- [ ] Docstring `SemanticQueryCache` diperjelas: exact-match cache, TTL, dan jaminan invalidasi.
- [ ] Test integrasi: add_document versi baru → query yang sama mengembalikan konten baru (bukan cache lama).
- [ ] (Opsional, nilai tambah) Metrik `semantic_cache_hit` / `cache_invalidation` tercatat di observability untuk mengukur hit-rate.

## Subtasks

- [ ] 097-A: Implementasi version-stamp invalidation di RAGEngine
- [ ] 097-B: Perjelas docstring + README knowledge
- [ ] 097-C: Test integrasi write→invalidate→re-query

## Dependensi

- Depends on: None
- Blocks: None (kerjakan sebelum traffic cache tinggi)

## Risiko & Mitigasi

| Risiko | Mitigasi |
|--------|----------|
| Invalidasi terlalu agresif menurunkan hit-rate | Invalidasi per-namespace (bukan global); TTL 24 jam tetap sebagai pengaman |

## Catatan

File target: repo `mcp-core-unified`, path `mcp-unified/knowledge/rag_engine.py`. Commit ke repo core, lalu update submodule pointer di repo hub (`core`).

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---------|--------|------|---------|
| 2026-07-17 | BACKLOG | kimi-audit | Task dibuat dari hasil audit eksternal |