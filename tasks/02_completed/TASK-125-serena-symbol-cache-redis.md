# TASK-125: Serena Symbol-Level Indexing & 3-Layer Redis Cache Architecture

**Dibuat:** 2026-09-01  
**Status:** COMPLETED ✅  
**Priority:** HIGH  
**Assignee:** Antigravity / AI Agent  

---

## Deskripsi

Implementasi arsitektur indexing level simbol berbasis Language Server Protocol (Serena LSP/AST) dengan penyimpanan berjenjang (3-layer) pada Redis Cache dan PostgreSQL LTM. 

Tujuan utama task ini adalah:
1. **Efisiensi Token Maksimal (90-95% reduksi):** Mengganti pendekatan *context dumping* seluruh file/library menjadi query simbol atomik (`signature`, `docstring_short`, `usage snippets`).
2. **Indexing Sekali, Query Berkali-kali:** Menyimpan hasil symbol map, call graph, dan pattern ke Redis sehingga agent tidak re-parse library di setiap sesi.
3. **Pencegahan Halusinasi API:** Agent mendapatkan definisi tipe, parameter valid, dan pattern penggunaan nyata langsung dari kode asli library.
4. **Pemisahan Domain:** Memisahkan *pengetahuan struktural* (Serena), *pengetahuan konsep* (RAG Docs), dan *orkestrasi alur* (LangGraph/MCP).

---

## Arsitektur Skema Data (3-Layer Redis)

1. **Metadata & Versioning:** `lib:{library}:{version}:meta`
2. **Symbol Index:** `lib:{library}:{version}:symbol:{symbol_path}`
3. **Usage Pattern & Snippets:** 
   - `lib:{library}:{version}:usage:{symbol_path}`
   - `snippet:{library}:{version}:{snippet_id}`

---

## Acceptance Criteria

- [x] (Wajib) Menjalankan `semantic_analyze_file` (Serena Tools) sebelum membaca atau memodifikasi file berukuran >100 baris.
- [x] Model Pydantic untuk 3-layer schema (`SymbolIndexItem`, `UsagePatternItem`, `SnippetItem`, `LibraryMetaIndex`) terdefinisi di `core/mcp-unified/memory/symbol_indexer/schema.py`.
- [x] Layer adapter Redis untuk get/set/staleness-check beroperasi stabil di `core/mcp-unified/memory/symbol_indexer/redis_cache.py`.
- [x] Skrip batch pre-indexing `scripts/index_core_libraries.py` berhasil meng-index library utama (`pydantic`, `mcp`, `fastapi`, `asyncpg`, `httpx`).
- [x] Tool MCP `get_symbol_info` teregistrasi di MCP Unified dengan dukungan resolusi tingkat detail (`summary`, `usage`, `full`).
- [x] Pengujian unit test memastikan token overhead per query simbol berada di bawah 150 token dengan latensi < 10ms dari Redis (7/7 tests passed).

---

## Subtasks

- [x] **125-A: Schema Definition & Pydantic Models**
  - Definisikan `SymbolIndexItem`, `UsagePatternItem`, `SnippetItem`, dan `LibraryMetaIndex` pada `core/mcp-unified/memory/symbol_indexer/schema.py`.
- [x] **125-B: Redis Cache & Storage Adapter**
  - Buat module `redis_cache.py` untuk mengelola key pattern `lib:{lib}:{ver}:*` dan `snippet:{lib}:{ver}:*`, lengkap dengan pipeline batching dan fallback ke LTM.
- [x] **125-C: AST & Serena Symbol Extractor Refinement**
  - Perbarui `extractor.py` untuk mengekstraksi `docstring_short`, parameter types, return type, exception raises, dan snippet referensi penggunaan.
- [x] **125-D: Pre-Indexing Script untuk Core Libraries**
  - Buat `scripts/index_core_libraries.py` untuk meng-index top core libraries dari environment aktif `.venv` ke Redis.
- [x] **125-E: MCP Tool Registration `get_symbol_info`**
  - Daftarkan tool `get_symbol_info` ke dalam MCP Unified Tool Registry dengan skema parameter `symbol_path`, `detail_level` (`summary` | `usage` | `full`), dan `library_version`.
- [x] **125-F: Unit Test, Token Benchmark & Verifikasi**
  - Buat automated test di `core/mcp-unified/memory/symbol_indexer/tests/test_symbol_cache.py` untuk memverifikasi akurasi retrieval dan efisiensi token.

---

## Dependensi

- Depends on: `TASK-123` (Serena Symbol GraphRAG Indexer) & `TASK-118` (Integrasi Redis MCP)
- Blocks: None (Dapat digunakan langsung oleh seluruh agent & LangGraph workflow)

---

## Risiko & Mitigasi

| Risiko | Mitigasi |
|--------|----------|
| Overhead compute awal saat parsing library besar | Jalankan pre-indexing offline/background via script, simpan cache persisten |
| Versi library di venv berubah (stale cache) | Pinning versi dan verifikasi `source_commit`/version string pada key `meta` |
| Redis restart / cache eviction | Sediakan fallback mirror ke SQLite/PostgreSQL LTM jika cache miss di Redis |

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---------|--------|------|---------|
| 2026-09-01 | ACTIVE | Antigravity | Task dibuat berdasarkan spesifikasi 3-layer caching Serena |
| 2026-09-01 | COMPLETED | Antigravity | Semua subtask (125-A s/d 125-F) selesai & terverifikasi 7/7 tests passed |

