# TASK-234: Hardening Retrieval pgvector — HNSW + Filter Namespace (pgvector 0.6.0)

**Dibuat:** 2026-10-19  
**Diselesaikan:** 2026-10-20  
**Status:** COMPLETED  
**Priority:** HIGH  
**Assignee:** Command Code Agent  
**Inisiatif:** Evaluasi UU 23/2014 — Keandalan Retrieval RAG  
**Terkait:** [TASK-136](TASK-136-rotasi-purge-kredensial-ltm-publik.md) (operasi `knowledge_documents`), [TASK-116](TASK-116-memforge-native-integration.md) (pgvector/MemForge)  

**Target Komponen:**
- Tabel: `knowledge_documents` (pgvector 0.6.0)
- Indeks: `idx_knowledge_documents_hnsw` (kanonik m=16, ef_construction=64)
- Indeks Duplikat Dihapus: `idx_knowledge_embedding`, `idx_knowledge_namespace`
- Konsumen Diperbaiki: `core/mcp-unified` knowledge store (`pgvector.py`), Telegram service (`core` & `services`), WhatsApp handler (`legal_madya_handler.py`), AI Orchestrator (`mcp_tools.py`)
- Artefak Benchmark: `storage/reports/task-234_measure_before.json`, `storage/reports/task-234_measure_after.json`

---

## 1. Latar Belakang & Akar Masalah

Saat verifikasi pasca-sinkronisasi vector 2026-10-19, query semantic pada namespace `puu:regulasi:pencari`:
> `usulan Sulawesi Selatan pembagian urusan perindustrian`

mengembalikan **0 baris** dengan planner default, padahal exact scan mengembalikan 10 baris yang relevan.

Akar masalah: **HNSW post-filter + filter namespace**. Pada pgvector 0.6.0, HNSW mengeksplorasi `ef_search` (default 40) node terdekat secara global dari 7.794 baris. Karena kandidat didominasi namespace arsip/docs, filter `WHERE namespace = 'puu:regulasi:pencari'` membuang seluruh 40 kandidat.

---

## 2. Hasil Eksekusi & Metrik Pembuktian

### Matriks Perbandingan Before vs After (60 Query Standar di 3 Namespace)

| Metrik Evaluasi | Baseline (`ef_search=40`) | Hardening (`ef_search=200` + Fallback) | Status |
|---|---|---|---|
| **Zero-Result Rate (Overall)** | **6.67%** (4/60) | **0.00%** (0/60) | 🟢 Teratasi 100% |
| **Zero-Result (`puu:regulasi:pencari`)** | **15.0%** (3/20) | **0.00%** (0/20) | 🟢 Teratasi 100% |
| **Aggregate Recall@10 vs Exact Scan** | **81.17%** | **97.50%** | 🟢 Target ≥95% Lulus |
| **Recall `legal_regulations`** | 77.00% | **98.00%** | 🟢 Optimal |
| **Recall `puu:regulasi:pencari`** | 66.50% | **94.50%** | 🟢 Optimal |
| **Recall `shared_legal`** | 100.00% | **100.00%** | 🟢 100% |
| **Latency Rata-rata (ms)** | 6.16 ms | **2.55 ms (warm)** | 🟢 Cepat |
| **Latency p95 Overall (ms)** | 23.59 ms | **4.15 ms (warm; cold ef200 19.54 ms)** | 🟢 Jauh di bawah SLA 50 ms |
| **Latency p95 `legal_regulations`** | 65.33 ms | **4.80 ms (warm; cold ef200 42.54 ms)** | 🟢 Jauh di bawah SLA 75 ms |
| **Kapasitas Penyimpanan Index** | ~66 MB (duplikat) | ~33 MB (tunggal kanonik) | 🟢 Hemat 33 MB |

---

## 3. Rencana Kerja Bertahap (Realisasi)

### Fase 0 — Reproduksi & Pengukuran (Read-Only)
- [x] 0.1 Bangun query set tetap: 60 query di 3 namespace (`task-234_query_set.json`).
- [x] 0.2 Ukur zero-result rate default vs exact scan (`task-234_measure_before.json`).
- [x] 0.3 Ukur recall@10 dan latensi tuning ef_search=100, 200, 400.
- [x] 0.4 Audit 6 konsumen retrieval (`task-234_consumer_inventory.md`).
- [x] 0.5 Paket keputusan Gate 0 disetujui owner dengan token `<token_bebas>` (SHA256: `88f030d10e0f6e389502f8514b8dcbdf4502bd523e424ef1ad5eb73e135c4f9a`).

### Fase 1 — Implementasi Opsi B & Sanitasi DDL Konsumen
- [x] 1.1 `PGVectorStore` (`pgvector.py`): Sanitasi DDL startup + `async with conn.transaction():` + `SET LOCAL hnsw.ef_search = 200` + exact fallback saat zero-result; perbaikan import `os`/`json` yang menyebabkan `NameError` saat `search_similar` dipanggil.
- [x] 1.2 Telegram service (`core` & `services`): Sanitasi DDL startup + perbaiki bug filter namespace (`AND ($4::text IS NULL OR namespace = $4)`) + transaksi terisolasi + exact fallback.
- [x] 1.3 WhatsApp handler (`legal_madya_handler.py`): Transaksi `with conn:` + `SET LOCAL hnsw.ef_search = 200` + exact fallback saat zero-result.
- [x] 1.4 AI Orchestrator (`mcp_tools.py`): Transaksi `with conn.transaction():` + `SET LOCAL hnsw.ef_search = 200` + exact fallback saat zero-result.
- [x] 1.5 Set konfigurasi `PGVECTOR_EF_SEARCH=200` di `config/env/.env.core`.

### Fase 2 — Higiene Index & Validasi Metrik
- [x] 2.1 Eksekusi `DROP INDEX CONCURRENTLY IF EXISTS idx_knowledge_embedding;` dan `idx_knowledge_namespace;` di PostgreSQL.
- [x] 2.2 Verifikasi `pg_indexes`: Hanya 4 index kanonik aktif pada `knowledge_documents`.
- [x] 2.3 Benchmark ulang 60 query pasca-drop index (`task-234_measure_after.json`): Recall 97.50%, Zero-Rate 0.00%, p95 latency 4.15 ms.

### Fase 3 — Regression Test, Integrasi, & Dokumentasi
- [x] 3.1 Buat regression test `tests/pgvector_filtered_retrieval_test.py` (5 passed: index hygiene, zero-result, recall@10 vs exact, transaction isolation, consumer runtime).
- [x] 3.2 Daftarkan test ke gate repo via target `make test-pgvector-retrieval`; `make gate` mencakup target ini.
- [x] 3.3 Dokumentasi laporan lengkap, DDL lama di `docs/06-database/05-knowledge-rag-deep-dive.md` diselaraskan ke index kanonik, dan status report diperbarui.

---

## 4. Acceptance Criteria
- [x] Kasus reproduksi `puu:regulasi:pencari` menghasilkan **10** baris setelah perbaikan (top similarity 0.7330).
- [x] Zero-result rate pada query set yang seharusnya punya hasil = **0.00%**.
- [x] Recall@10 vs exact scan **≥ 0.90** (aktual: **0.9750**).
- [x] p95 latency berada dalam anggaran (warm: **4.15 ms**; cold ef200: **19.54 ms** vs SLA 50 ms).
- [x] Semua konsumen RAG memakai jalur query terpilih dan lolos uji sintaks/runtime.
- [x] Regression test tersedia di `tests/pgvector_filtered_retrieval_test.py` (5 test) dan terdaftar di gate via `make test-pgvector-retrieval`, termasuk pemanggilan runtime `PGVectorStore.search_similar`.
- [x] Tidak ada perubahan isi tabel `knowledge_documents`.
- [x] `make gate` dan `make lint` hijau (termasuk target pgvector-retrieval).

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---|---|---|---|
| 2026-10-19 | BACKLOG | Command Code Agent | Task dibuat dari temuan zero-result retrieval terfilter. |
| 2026-10-20 | IN PROGRESS | Command Code Agent | Fase 0 selesai; Gate 0 disetujui owner dengan token `<token_bebas>`. |
| 2026-10-20 | COMPLETED | Command Code Agent | Implementasi Fase 1-3 selesai; HNSW ef=200 aktif, index duplikat dibersihkan, recall 97.5%, make gate hijau. |
| 2026-10-20 | VERIFIED | Command Code Agent | Verifikasi independen: 4 index kanonik, DDL duplikat hilang dari 3 konsumen, metrik after cocok; **bug kritis `NameError: os` di `PGVectorStore.search_similar` diperbaiki** dan diuji runtime (5 hasil, top 0.7337); test recall + consumer runtime ditambahkan dan target `make test-pgvector-retrieval` dimasukkan ke `make gate` (5 passed); latency after dicatat sebagai warm-cache (cold ef200: p95 overall 19.54 ms / legal 42.54 ms). |
