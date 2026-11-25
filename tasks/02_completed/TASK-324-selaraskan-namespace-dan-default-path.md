# TASK-324: Selaraskan Penulis/Baca Namespace dan Default Path Storage

**Dibuat:** 2026-11-26
**Status:** COMPLETED 2026-11-26 — default path ke `storage/`, filter namespace ditambahkan, 120 baris dimigrasikan, audit 0 ERROR
**Priority:** HIGH
**Assignee:** Cline
**Terkait:** TASK-317 (Fase 4), TASK-320 (A4), `docs/02-architecture/25-kepemilikan-dan-siklus-hidup-data.md`

---

## 1. Masalah

1. **Default path kode di luar `storage/`** (3 error audit): `servers/knowledge/tools/database.py` → `data/knowledge.sqlite`; `servers/skills/tools/database.py` → `data/skills.sqlite`. Registri audit juga masih menandai dua berkas `data/*` sebagai `runtime`.
2. **Namespace menyimpang pada kode hidup**:
   - `servers/orchestrator/workflows/tool_bindings.py`: `recall_skill`/`search_knowledge` default `"default"`; `recall_memory`/`store_memory` default `"antigravity"`.
   - `recall_memory` dan `search_knowledge` **tidak memfilter** `namespace` di SQL (padahal kolomnya ada) → celah isolasi.
   - `services/ai-orchestrator/memory/namespace_map.py`: `satria` → `bot:satria:memory` (legacy).

## 2. Tindakan

- [x] `knowledge`: default `storage/admin_data/knowledge_v2.db` (sama dengan `KNOWLEDGE_DB_PATH` klien).
- [x] `skills`: default `storage/admin_data/skills.sqlite`; berkas dipindah `data/skills.sqlite` → `storage/admin_data/skills.sqlite` (47 skill utuh, snapshot lebih dulu).
- [x] `tool_bindings.py`: `recall_skill` → `workspace_agent_skills` (namespace agen skill), `search_knowledge`/`recall_memory`/`store_memory` → `shared_tech`; filter `AND namespace = %s` ditambahkan pada dua query baca.
- [x] `namespace_map.py`: `satria`/`satria_bot` → `puu:satria:memory`.
- [x] Registri audit: `skills_registry` → path `storage/`; `memory_sqlite_legacy` & `knowledge_sqlite_default` → `kind="legacy"`.
- [x] Migrasi 120 baris yang sebelumnya terblokir: `bot:satria:memory` (90) → `puu:satria:memory`; `antigravity` (30) → `shared_tech`.

## 3. Bukti

| Pemeriksaan | Hasil |
|---|---|
| `pytest servers/tests/test_storage_defaults.py` | 4 passed (impor proses terpisah, env override dibuang) |
| `pytest servers/tests/test_orchestrator_namespace_defaults.py` | 9 passed |
| Skills setelah pindah | 47 baris; `sqlite_snapshot.py --storage skills_registry` memakai path baru |
| Migrasi | `memories`/`memory_fts` **736/736**; `puu:satria:memory` 90; `shared_tech` 252; `integrity: ok` |
| Legacy | 24 ns/201 baris → **22 ns/81 baris** (seluruhnya domain, menunggu peta A4-3) |
| Audit storage | **0 ERROR**, 16 WARN, 1 INFO (sebelumnya 3 ERROR) |

Titik balik: `memory_v2_20261125T191516Z.db.gz`. Rollback per target:
`migrate_memory_namespace.py --rollback --task-id TASK-324 --to <tujuan>`.

## 4. Catatan

- `search_knowledge`/`recall_memory` kini benar-benar memfilter namespace; perilaku ini
  **memperketat** isolasi (sebelumnya mengembalikan baris lintas namespace).
- Orchestrator/Smolagents memerlukan restart agar default baru dipakai proses berjalan
  (unit `inactive` saat perbaikan; tidak ada layanan yang dihentikan).
- Menjadikan `audit_data_ownership.py --strict` sebagai gate `make` sengaja **tidak** dilakukan
  di sini: Makefile termasuk berkas yang tidak disentuh sesi ini, dan Fase 5 memiliki pekerjaan
  eksplisit "hubungkan validasi ke gate CI".
