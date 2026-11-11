---
name: memforge-memory
description: Panduan operasional MemForge Native Memory, Long Term Memory (LTM), taksonomi isolasi namespace zero-leakage Ditjen Bangda/PUU, kuantisasi semantik JSON, dan sinkronisasi embedding pgvector. Gunakan saat mengelola memori jangka panjang agent, menyimpan observasi, memanggil ingatan episodik, atau melakukan snapshot memori.
---

# MemForge Native Memory & LTM Management Guide

Panduan operasional pengelolaan memori jangka panjang (Long Term Memory - LTM) berbasis MemForge Native dan database PostgreSQL 16 + pgvector (`mcp_knowledge`) serta SQLite lokal (`memory_v2.db`).

## 1. Standar Tools Agentic Memory (MemForge Native)
Operasi memori tingkat agen wajib menggunakan suite tools berikut:
- `agent_remember`: Menyimpan observasi dengan kuantisasi otomatis JSON padat, scoring `importance` (0.0–1.0), dan embedding vector 384-dim (`all-minilm`).
- `agent_recall`: Mengambil memori relevan menggunakan strategi pencarian hybrid (cosine similarity + heuristic importance + keyword fallback) dengan batasan `token_budget`.
- `agent_forget`: Menghapus memori spesifik berdasarkan `memory_id` sekaligus membersihkan entitas graf terkait.
- `agent_memory_stats`: Memantau agregasi jumlah memori, rata-rata importance, dan distribusi tipe memori per namespace.

Untuk kode di dalam `services/ai-orchestrator`:
```python
from memory.native_memory_client import NativeMemoryClient
from memory.hooks import recall_context_sync, remember_result_background
```

## 2. Isolasi Namespace & Taksonomi Resmi (Zero-Leakage Policy)
- **DILARANG KERAS** menggunakan namespace `default`.
- **Taksonomi Namespace Agen Resmi (`puu:{domain}:{agent}`):**
  - `puu:regulasi:pencari` — Agen Pencari & Analisis Regulasi (UU 23/2014, Permendagri).
  - `puu:dokumen:verifikator` — Agen Verifikasi & Uji Sahih Dokumen.
  - `puu:naskah:penyusun` — Agen Perancang Naskah Dinas & Legal Drafter.
  - `puu:korespondensi:koordinator` — Agen Tata Persuratan & Srikandi Bridge.
  - `puu:legal:analyst` — Agen Ahli Hukum Madya (6 Dimensi BPHN & 7 Pilar DIM).
  - `puu:system:orchestrator` — AI Orchestrator Supervisor (akses supervisi lintas namespace).
- **Shared Namespaces (Lintas Agen):**
  - `shared_tech` — Agen pengembang kode, refactoring, infrastruktur, bug fixing.
  - `shared_legal` — Tim analis hukum dan DIM.
  - `shared_admin` — Administrasi dan pelaporan dinas.
  - `shared_general` — Informasi umum lintas domain.
- **Aturan Zero-Leakage (Isolasi Ketat):** Agen domain regulasi dilarang mengakses namespace korespondensi atau verifikator dokumen tanpa hak akses eksplisit.

## 3. Konsistensi Dimensi Vektor (Embedding Models)
- **PostgreSQL (`mcp_knowledge` via pgvector)**:
  - Tabel `memories` (MemForge LTM): Menggunakan model `all-minilm` (**384 dimensi**).
  - Tabel `knowledge_documents` (RAG Dokumen): Menggunakan model `nomic-embed-text` (**768 dimensi**).
- **SQLite + sqlite-vec (Active IDE Native Stdio)**:
  - Tabel `memories` & `knowledge`: Menggunakan model `nomic-embed-text` (**768 dimensi**) via Ollama.
- **Jembatan Sinkronisasi Hybrid**:
  Untuk menyelaraskan memori dari PostgreSQL (384-dim) ke SQLite lokal (768-dim), jalankan:
  `python3 /home/aseps/MCP/services/modular-mcp/scripts/sync_postgres_to_sqlite.py`

## 4. Skema Kuantisasi Semantik (Noise Filtering)
Sebelum menyimpan memori, teks mentah dikompresi menjadi struktur JSON padat:
```json
{
    "dense_content": "Ringkasan padat tentang apa yang terjadi dan pembelajaran penting.",
    "entities": ["daftar", "entitas", "kunci"],
    "facts": ["fakta 1", "fakta 2"],
    "outcome": "success|fail|in_progress"
}
```
- **Sanitasi Masukan**: Karakter null/non-printable dibersihkan dan dipotong maksimal 2.000 karakter sebelum embedding guna mencegah error HTTP 400.

## 5. Lokasi Penyimpanan Snapshot LTM (Storage Isolation)
- Direktori cadangan resmi: `storage/admin_data/ltm_snapshots/`
- Konvensi penamaan: `{namespace}_{timestamp}.json.gz`
- Rotasi otomatis: Snapshot > 30 hari otomatis dirotasi.
- Skrip ekspor berkala: `/home/aseps/MCP/.venv/bin/python scripts/export_ltm_snapshots.py`

