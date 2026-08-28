# TASK-123: Serena Symbol Indexer & Code Knowledge Graph Integration untuk OpenHands

**Dibuat:** 2026-08-28  
**Status:** ✅ COMPLETED  
**Priority:** HIGH  
**Assignee:** Antigravity / OpenHands  
**Workspace:** `/home/aseps/MCP`  

---

## 🎯 Ringkasan & Tujuan

Membangun pipeline **Code Intelligence GraphRAG** yang memanfaatkan kemampuan AST & Language Server Protocol (LSP) dari **Serena** untuk mengekstrak simbol kode, signature method, type annotations, dan relasi inheritance/decorator pada library Python (dimulai dari `pydantic` v2). 

Hasil ekstraksi disimpan secara terstruktur ke dalam **Graph Memory (TASK-122)** di namespace `code_symbols`, sehingga **OpenHands** dan Agent IDE dapat melakukan lookup signature yang 100% deterministik dan akurat, mengeliminasi halusinasi deprecation API (seperti Pydantic v1 vs v2) dan menghemat token context hingga 80%.

---

## 📋 Acceptance Criteria (Kriteria Keberhasilan)

- [x] **1. Modul Ekstraktor Simbol (`core/mcp-unified/memory/symbol_indexer/`)**
  - Implementasi parser AST & symbol inspector yang mengekstrak metadata kelas, fungsi, signature parameter, return type, dan docstring.
  - Mapper otomatis yang mengonversi relasi simbol kode menjadi format `Triple` (Knowledge Graph).
- [x] **2. Indexing Library Target (`pydantic` v2)**
  - Mengindeks modul inti `pydantic` (`BaseModel`, `Field`, `ConfigDict`, `field_validator`, `model_validator`, `model_dump`, `model_validate`).
  - Menyimpan relasi struktural ke dalam `graph_memory.db` pada namespace `code_symbols`.
- [x] **3. MCP Tools untuk Konsumsi Agent (`symbol_tools.py`)**
  - Tool `symbol_search(query, library)`: Mencari kelas/fungsi beserta signature dan ringkasan.
  - Tool `symbol_get_definition(symbol_name, library)`: Mengambil definisi lengkap, parameter, dan relasi pewarisan.
  - Tool `symbol_index_library(library_name)`: Pemicu on-demand indexing library Python.
- [x] **4. Pengujian & Verifikasi Automasi**
  - Unit test `test_symbol_indexer.py` memvalidasi traversal relasi `BaseModel` -> `model_dump` -> parameters lulus 4/4 (100%).
  - Pendaftaran tool ke `core/mcp-unified/core/bootstrap.py` selesai.
- [x] **5. Manifest & Dokumentasi**
  - Daftarkan `TASK-123` di `tasks_manifest.json` dan perbarui status report.

---

## 🏗️ Rencana Tahapan Eksekusi (Subtasks)

### Tahap 1: Desain Skema Relasi Simbol & Modul Ekstraktor
- [x] **123-A:** Buat folder `core/mcp-unified/memory/symbol_indexer/` dengan `schema.py` dan `extractor.py`.
- [x] **123-B:** Definisikan relasi graf kode: `has_method`, `inherits_from`, `decorated_by`, `has_parameter`, `configures`.

### Tahap 2: Implementasi Indexer Pydantic v2
- [x] **123-C:** Tulis modul indexing `indexer.py` yang memindai package `pydantic` dan mengekspor ke `SQLiteGraphStore`.
- [x] **123-D:** Jalankan indexing awal untuk package `pydantic` dan verifikasi node serta edges yang terbentuk.

### Tahap 3: Expose MCP Tools & Integrasi ke Registry
- [x] **123-E:** Buat `core/mcp-unified/memory/symbol_indexer/tools.py` yang mengekspos `symbol_search`, `symbol_get_definition`, dan `symbol_index_library`.
- [x] **123-F:** Daftarkan tool ke `core/mcp-unified/core/bootstrap.py`.

### Tahap 4: Unit Testing & Verifikasi OpenHands
- [x] **123-G:** Buat test suite `core/mcp-unified/memory/symbol_indexer/tests/test_symbol_indexer.py`.
- [x] **123-H:** Eksekusi pytest dan validasi seluruh acceptance criteria (4/4 Lulus).

---

## 🔗 Dependensi & Relasi Sistem

- **Prasyarat:** `TASK-122` (Graph Memory & Hybrid GraphRAG) ✅ Selesai.
- **Konsumen:** OpenHands Autonomous Coder, App Developer Agent (`TASK-037`), IDE Router (`TASK-120`).

---

## 📝 Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---|---|---|---|
| 2026-08-28 | ACTIVE | Antigravity | Rencana implementasi TASK-123 dibuat & disetujui pengguna |
| 2026-08-28 | COMPLETED | Antigravity | Seluruh modul, indexer Pydantic v2, MCP tools, dan pytest 4/4 lulus 100% |
