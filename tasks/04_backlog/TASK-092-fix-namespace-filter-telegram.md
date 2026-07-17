# TASK-092: Fix Filter Namespace di knowledge_service Telegram

**Dibuat:** 2026-07-17  
**Status:** BACKLOG  
**Priority:** CRITICAL  
**Assignee:** TBD

---

## Deskripsi

`services/telegram-bot/services/knowledge_service.py` method `semantic_search()` menghitung variabel `ns = namespace or self.default_namespace` **tapi tidak pernah memakainya di SQL**. Query vector berjalan lintas seluruh tabel `knowledge_documents` tanpa filter namespace:

```python
rows = await conn.fetch("""
    SELECT id, content, metadata, namespace,
           1 - (embedding <=> $1::vector) as similarity
    FROM knowledge_documents
    WHERE 1 - (embedding <=> $1::vector) >= $2   -- ← tidak ada AND namespace = ...
    ORDER BY embedding <=> $1::vector
    LIMIT $3
""", embedding_str, min_similarity, top_k)
```

Akibatnya: query bot Telegram bisa mengembalikan dokumen dari namespace lain (`legal_regulations`, `ghs_rbac`, `knowledge_abstractions`) — melanggar jaminan isolasi yang didokumentasikan di `docs/06-database/01-schema-architecture.md` ("memories are never leaked across namespaces").

Catatan: engine core (`mcp-core-unified/mcp-unified/knowledge/stores/pgvector.py::search_similar`) sudah memfilter namespace dengan benar — bug ini hanya di implementasi paralel kanal Telegram.

## Acceptance Criteria

- [ ] (Wajib) Menjalankan `semantic_analyze_file` (Serena Tools) sebelum membaca atau memodifikasi file berukuran >100 baris.
- [ ] SQL `semantic_search` memfilter `AND namespace = $n` dan parameter `ns` benar-benar dipakai.
- [ ] Dead code dihapus: `sys.path.insert(... "knowledge")` yang tidak pernah meng-import apa pun, dan properti `self.rag_engine` yang selalu `None`.
- [ ] Regression test: 2 dokumen di namespace berbeda, query ke salah satu namespace TIDAK mengembalikan dokumen namespace lain.

## Subtasks

- [ ] 092-A: Tambahkan filter namespace ke SQL `semantic_search`
- [ ] 092-B: Bersihkan dead code (sys.path insert & rag_engine yatim)
- [ ] 092-C: Tulis regression test isolasi namespace

## Dependensi

- Depends on: None
- Blocks: TASK-099 (file ini nantinya diganti wrapper ke engine core — fix ini tetap wajib sebagai hotfix)

## Risiko & Mitigasi

| Risiko | Mitigasi |
|--------|----------|
| Dokumen lama ber-namespace `default` tidak lagi muncul di query Telegram | Cek dulu distribusi namespace: `SELECT namespace, COUNT(*) FROM knowledge_documents GROUP BY 1;` sesuaikan `RAG_NAMESPACE` di env bot |

## Catatan

Patch inti:
```python
rows = await conn.fetch("""
    SELECT id, content, metadata, namespace,
           1 - (embedding <=> $1::vector) as similarity
    FROM knowledge_documents
    WHERE namespace = $2
      AND 1 - (embedding <=> $1::vector) >= $3
    ORDER BY embedding <=> $1::vector
    LIMIT $4
""", embedding_str, ns, min_similarity, top_k)
```

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---------|--------|------|---------|
| 2026-07-17 | BACKLOG | kimi-audit | Task dibuat dari hasil audit eksternal |