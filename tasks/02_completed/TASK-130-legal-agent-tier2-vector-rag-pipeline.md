# TASK-130: Legal Agent Tier 2 Dynamic Vector RAG Pipeline & Judicial Precedents Knowledge Ingestor

**Dibuat:** 2026-09-02  
**Status:** COMPLETED  
**Priority:** HIGH  
**Assignee:** Antigravity / AI Agent  

---

## Deskripsi

Implementasi arsitektur **Tier 2 Dynamic Vector RAG Pipeline** untuk Legal Agent, yang memisahkan penyimpanan preseden menjadi 2 tingkat:
1. **Tier 1 (Anchor YAML):** 15 preseden yudisial pilar di `precedent_memory.yaml` yang dimuat aktif ke memori reasoning Pass 1/Pass 2.
2. **Tier 2 (Vector Database RAG):** Ratusan putusan Mahkamah Agung (Hak Uji Materiil Perda, Kasasi TUN, Tipikor) dan Mahkamah Konstitusi pada namespace `putusan_pengadilan` di SQLite-vec (`memory_v2.db`) dan PostgreSQL `pgvector`, dengan pencarian kemiripan semantik dinamis (*on-demand cosine similarity*).

Tujuan Utama:
- Efisiensi storage maksimal (< 20 MB disk per 500 putusan).
- Pencarian preseden dinamis berbasis isu regulasi dengan latensi < 15ms.
- Integrasi otomatis dengan MCP Tool `legal_search_tier2_precedents` dan `legal_cross_reference`.

---

## Acceptance Criteria

- [x] Modul ingestor `core/mcp-unified/agents/profiles/legal/processors/tier2_precedent_vector_ingestor.py` dibangun dengan parser putusan semi-terstruktur.
- [x] Skrip batch seeding `scripts/ingest_tier2_legal_precedents.py` memuat korpus Fase 1 putusan MA HUM, MK, dan sengketa Perda ke namespace `putusan_pengadilan`.
- [x] Tool MCP `legal_search_tier2_precedents` terdaftar di `LegalTools` dan dapat dipanggil dengan parameter `query`, `namespace`, `top_k`, dan `min_similarity`.
- [x] Automated test suite `scripts/test_task130_tier2_vector_rag.py` memvalidasi akurasi query retrieval, fallback in-memory/sqlite-vec, dan integrasi dengan pipeline evaluasi hukum (100% PASS).

---

## Subtasks

- [x] **130-A: Schema & Processor Tier 2 Ingestor**
  - Buat `tier2_precedent_vector_ingestor.py` untuk ekstraksi terstruktur: No. Perkara, Lembaga, Norma Diuji, Ratio Decidendi, Amar, dan Kata Kunci.
- [x] **130-B: Curated Judicial Dataset Seeding**
  - Buat dataset putusan yudisial terstruktur Fase 1 di `storage/raw_documents/data/curated_judicial_precedents.json`.
- [x] **130-C: Batch Ingestion & Vectorization Script**
  - Buat `scripts/ingest_tier2_legal_precedents.py` untuk memasukkan dokumen ke `pgvector` / `sqlite-vec` / `working_memory`.
- [x] **130-D: Tool Registration `legal_search_tier2_precedents`**
  - Tambahkan fungsi pencarian preseden Tier 2 ke `LegalTools` dan registrasikan di MCP registry.
- [x] **130-E: Unit Test, Benchmark & LTM Snapshot**
  - Buat test script dan simpan LTM snapshot penyelesaian arsitektur Tier 2 RAG.
