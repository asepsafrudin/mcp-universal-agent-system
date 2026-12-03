# TASK-343: Hardening Knowledge Index — Fase 0 (Redaksi Secret, Sandbox Root, Embedding Batch)

**Dibuat:** 2026-12-03
**Status:** ✅ SELESAI (3 Des 2026) — index knowledge kini bebas kredensial, tervalidasi sandbox, dan 100% chunk ter-embed
**Priority:** HIGH (integritas RAG + higiene secret)
**Assignee:** Cline (implementasi + verifikasi)
**Terkait:** `docs/03-development/06-mcp-hardening-guidance.md` (HIGH-C02, MED-C03), TASK-340, TASK-315

---

## 1. Latar

Audit pasca-reload menemukan `knowledge_stats` = **0 chunk** dan, saat diuji, `knowledge_index`
hanya memberi embedding pada **6 dari 25 chunk** tanpa error ke pemanggil (*silent partial
failure*). Penyebab dan risiko terverifikasi:

| # | Temuan | Bukti |
|---|---|---|
| T1 | Chunk 1.000 karakter vs konteks `all-minilm` (512 token) → HTTP 500 `the input length exceeds the context length`; exception ditelan per chunk | uji endpoint: 500 char OK, 1.000 char gagal |
| T2 | `search_chunks` hanya `LIKE`; parameter `mode` kosmetik | `mode=semantic` tetap mengembalikan `has_embedding=0` |
| T3 | `_resolve_root` default `/home/aseps/MCP/{project}` (bukan `workspace/`), tanpa validasi sandbox | `knowledge_index(root="/etc")` dapat menembus | 
| T4 | `discover_files("config")` memilih **14 berkas kredensial** (OAuth token, service account, API key) | `config/credentials/**` |
| T5 | `load_config("ollama.yaml")` mencari di root repo sehingga **konfigurasi tidak pernah terbaca** (`cfg == {}`) | juga memengaruhi `redis.yaml` |
| T6 | `run_index` sinkron di dalam `async def execute` | MED-C03 |

## 2. Perubahan

| Berkas | Perubahan |
|---|---|
| `shared/embedding_client.py` | Endpoint `/api/embed` (batch `input`) + fallback legacy `/api/embeddings` (404), timeout eksplisit, `embedding_model()`, pemotongan bertahap (`800/600/400`) bila konteks model terlampaui, batch ditolak → ulang per teks |
| `shared/config_loader.py` | `_resolve_config_path()`: `CONFIG_ROOT/<file>` lalu `CONFIG_ROOT/config/<file>` (menutup T5) |
| `config/ollama.yaml` | `default_model: nomic-embed-text` (768 dim, konteks 8192) + dokumentasi alasan |
| `servers/knowledge/tools/database.py` | `MANDATORY_EXCLUDE_DIRS` + `is_secret_path()` (cek path absolut), `scrub_sensitive_data()` sebelum INSERT, `_embed_chunks()` batch, `search_chunks` semantic (cosine) + `mode_effective`/`degraded_reason` |
| `servers/knowledge/tools/knowledge_index.py` | `sanitize_project()`, `resolve_root()` via `resolve_safe_path`, `asyncio.to_thread`, `verification` (embedded vs chunk) |
| `servers/knowledge/tools/knowledge_reindex.py` | Validasi project/root **sebelum** `forget_project` (fail-closed) |
| `servers/knowledge/tools/knowledge_search.py` | Deskripsi tool jujur (keyword/semantic/hybrid) |
| `servers/tests/test_knowledge_index_hardening.py` | 25 uji regresi (baru) |
| `shared/tests/test_embedding_client.py`, `shared/tests/test_config_loader.py` | Disesuaikan ke kontrak baru + uji fallback `config/` |

## 3. Bukti verifikasi (3 Des 2026)

```
ruff check shared/ servers/            → All checks passed
pytest shared/tests/ servers/          → 693 passed, 1 skipped
make lint                              → secret-scan: 2901 berkas, 0 temuan baru

Probe integrasi (DB sementara, Ollama nyata, docs/09-proposals, 3 berkas):
  files_indexed=3  errors=0  total_chunks=75
  missing_embed=0  model=nomic-embed-text
  verification={chunk_count:75, embedded_chunks:75, complete:true}
  search hybrid → mode_effective=hybrid, degraded=None, cosine 0.65
  biaya: 0.296 s/chunk
Probe tool (asyncio.to_thread):
  project invalid  → false INVALID_PROJECT
  root "/etc"      → false SYSTEM_PATH
```

## 4. Dampak & kompatibilitas

- **Dimensi vektor berubah** `384 → 768` (all-minilm → nomic). Index lama wajib `knowledge_reindex`
  per project; belum ada data produksi yang bergantung pada dimensi ini (`knowledge_v2.db` kosong).
- Jalur RAG legacy PostgreSQL (`knowledge_documents`, 7.859 dokumen) **tidak disentuh**; ingest-nya
  (`scripts/ingest_docs_pgvector.py`) masih rusak karena impor `core/mcp-unified/knowledge/*`.
- Biaya embedding naik (±0,30 s/chunk). Korpus `docs/` (233 berkas, ±2.331 chunk) ≈ 12 menit;
  seluruh `workspace/` (241 MB, ±252 ribu chunk) **tidak dianjurkan** dalam satu jalan.

## 5. Sisa pekerjaan (fase berikutnya, di luar task ini)

1. **Fase 1**: definisi korpus + namespace project, indeksasi bertahap dengan gate
   `files_errors == 0 && verification.complete == true`.
2. **Fase 2**: putuskan jalur pgvector legacy (revive `ingest_docs_pgvector.py` vs pensiunkan).
3. **Fase 3**: bungkus jadi `scripts/ops/` + health gate (bukan cron liar).
