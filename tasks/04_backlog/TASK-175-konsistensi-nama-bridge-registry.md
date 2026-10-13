# TASK-175: Konsistensi Nama Tool & Bridge Coverage Registry

**Dibuat:** 2026-10-12
**Status:** BACKLOG
**Priority:** MEDIUM
**Assignee:** TBD
**Parent Epic:** [TASK-164](./TASK-164-fullstack-agentic-coding-readiness-epic.md)

---

## Deskripsi

Ada ketidakcocokan antara nama tool yang diharapkan kode dan nama yang benar-benar terdaftar. Contoh: `agents/profiles/code_agent.py` me-whitelist `semantic_analyze`, `semantic_find_references`, `semantic_get_context`, sedangkan `tools/code/semantic_tools.py` mendaftarkan `semantic_analyze_file`, `find_references`, `get_code_context`. Selain itu ada **dua registry paralel** (`execution.registry` vs `tools.base.tool_registry`/`servers.base.tool_registry`) yang butuh modul jembatan manual (`registry_bridge.py`) — tool class tanpa jembatan menjadi **tak terlihat** bagi MCP.

## Dampak

- ❌ Agent memanggil nama tool yang tidak ada → error runtime.
- ❌ Tool class tanpa bridge tidak ter-expose → fitur hilang senyap.

## Acceptance Criteria

- [ ] Nama tool **satu sumber kebenaran**: whitelist agent harus diverifikasi terhadap registry nyata (test yang gagal bila ada nama tidak dikenal).
- [ ] Perbaiki ketidakcocokan `semantic_*` di `code_agent.py` (samakan dengan hasil registrasi, atau tambahkan alias yang terdaftar resmi).
- [ ] Audit seluruh modul bridge (`registry_bridge.py` dan sejenis): pastikan setiap grup tool class punya jembatan ke `execution.registry`.
- [ ] Test: (a) setiap nama di whitelist agent ada di registry; (b) hitung tool class vs tool yang ter-bridge, laporkan yang hilang.
- [ ] Bersihkan anomali registrasi (mis. nama dari env var yang tak deterministik pada `semantic_tools.py`).
- [ ] Perbaiki urutan `import os` yang mendahului docstring modul pada `semantic_tools.py`.

## Subtasks

- [ ] 175-A: Inventarisasi semua nama tool yang dirujuk kode (whitelist/agent/prompt) vs registry.
- [ ] 175-B: Selaraskan nama (`semantic_*`) dan/atau tambah alias terdaftar.
- [ ] 175-C: Audit & lengkapi coverage bridge registry.
- [ ] 175-D: Test konsistensi nama (CI-friendly).
- [ ] 175-E: Rapikan anomali registrasi & docstring.

## Dependensi

- Depends on: None
- Related: TASK-106 (refaktor registry), TASK-174 (registry health)
- Blocks: TASK-172 (workflow memanggil tool berdasarkan nama)

## Risiko & Mitigasi

| Risiko | Mitigasi |
|--------|----------|
| Mengganti nama memutus pemanggil lama | Sediakan alias selama migrasi; catat di log perubahan |
| Audit bridge melebar | Batasi ke grup tool yang relevan coding/filesystem dulu |

## Catatan untuk Agent

- File target: `core/mcp-unified/agents/profiles/code_agent.py`, `tools/code/semantic_tools.py`, `tools/browser/registry_bridge.py`, `execution/registry.py`.
- Test konsistensi sebaiknya cepat & tanpa jaringan agar bisa masuk CI.

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---------|--------|------|---------|
| 2026-10-12 | BACKLOG | Command Code Agent | Task dibuat dari audit Epic TASK-164 (temuan G10) |
