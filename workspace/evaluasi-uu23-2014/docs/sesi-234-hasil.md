# Hasil Sesi 234 — Hardening Retrieval pgvector (HNSW + Filter Namespace)

**Task:** [TASK-234](../../../tasks/02_completed/TASK-234-hardening-retrieval-pgvector-hnsw-filter.md)
**Status:** COMPLETED & VERIFIED
**Tanggal:** 2026-10-20
**Prompt asal:** [prompt-sesi-234-hardening-retrieval-pgvector.md](prompt-sesi-234-hardening-retrieval-pgvector.md)

---

## 1. Ringkasan

Retrieval terfilter namespace pada pgvector 0.6.0 diperbaiki dengan:
- `SET LOCAL hnsw.ef_search = 200` (dibaca dari `PGVECTOR_EF_SEARCH`) di dalam transaksi.
- Fallback exact scan hanya bila hasil HNSW kosong.
- Perbaikan bug namespace pada dua consumer Telegram.
- Sanitasi index duplikat dan DDL startup.
- Regression test yang terdaftar di `make gate`.

## 2. Metrik Before vs After (60 query, 3 namespace)

| Metrik | Before (`ef=40`) | After (`ef=200`) |
| :--- | ---: | ---: |
| Zero-result overall | 6,67% (4/60) | **0%** |
| Zero-result `puu:regulasi:pencari` | 15% (3/20) | **0%** |
| Recall@10 overall | 81,17% | **97,50%** |
| Recall `legal_regulations` | 77% | **98%** |
| Recall `puu:regulasi:pencari` | 66,5% | **94,5%** |
| p95 overall (warm) | 23,59 ms | **4,15 ms** |
| p95 `legal_regulations` (warm) | 65,33 ms | **4,80 ms** |

**Catatan metodologi:** angka p95 after adalah **warm-cache**. Run ef200 dingin
(`storage/reports/task-234_measure_ef200.json`) menunjukkan p95 **19,54 ms overall** dan
**42,54 ms `legal_regulations`**. Zero-result dan recall tetap valid.

## 3. Index & DDL

- Index akhir: `knowledge_documents_pkey`, `idx_knowledge_documents_metadata_year`,
  `idx_knowledge_documents_namespace`, `idx_knowledge_documents_hnsw`.
- `idx_knowledge_embedding` dan `idx_knowledge_namespace` sudah dihapus.
- DDL startup di tiga consumer hanya membuat index kanonik, sehingga index duplikat tidak
  dibuat ulang saat restart.

## 4. Consumer yang Diperbaiki

- `core/mcp-unified/knowledge/stores/pgvector.py` (asyncpg): transaksi + `SET LOCAL` + fallback.
- `core/mcp-unified/integrations/telegram/services/knowledge_service.py` (asyncpg): namespace fix + transaksi + fallback.
- `services/telegram-bot/services/knowledge_service.py` (asyncpg): namespace fix + transaksi + fallback.
- `core/mcp-unified/integrations/whatsapp/legal_madya_handler.py` (psycopg2): `with conn:` + `SET LOCAL`.
- `services/ai-orchestrator/mcp_tools.py` (psycopg3): `with conn.transaction():` + `SET LOCAL`.

**Bug kritis yang ditemukan saat verifikasi:** `PGVectorStore.search_similar` memakai
`os.getenv` tanpa `import os` → `NameError`. Import `os`/`json` ditambahkan dan diuji runtime:
**5 hasil**, top similarity **0,7337**.

## 5. Test & Gate

- `tests/pgvector_filtered_retrieval_test.py`: **5 passed** (index hygiene, zero-result,
  recall@10 vs exact, transaction isolation, consumer runtime).
- Target gate: `make test-pgvector-retrieval`, tercakup di `make gate`.
- Gate final: lint, 99 unit tests, 5 hooks config + 12 shell hooks, 3 tasks,
  5 global-rules, 5 uu23-parity, 5 pgvector-retrieval — **semua lulus**.

## 6. Artefak

- `storage/reports/task-234_query_set.json`
- `storage/reports/task-234_measure_before.json`
- `storage/reports/task-234_measure_ef200.json`
- `storage/reports/task-234_measure_after.json`
- `storage/reports/task-234_consumer_inventory.md`
- `tests/pgvector_filtered_retrieval_test.py`
- `tasks/05_status_reports/TASK-234-status.md`

## 7. Residual

- Query `usulan Kalimantan Selatan urusan kehutanan KHDTK` memiliki recall 0,4 di ef200
  (0,5 di ef400) meski mengembalikan 10 baris — outlier kualitas, bukan zero-result.
- `task-234_consumer_inventory.md` adalah potret Fase 0 (sebelum perubahan); status pasca-fix
  ada di task file dan status report.
- Bootstrap p95 dingin (`legal_regulations` 42,54 ms) masih di bawah SLA 50 ms, tetapi margin
  tipis; pantau setelah volume data bertambah.
