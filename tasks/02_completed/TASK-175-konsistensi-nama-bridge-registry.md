# TASK-175: Konsistensi Nama Tool & Bridge Coverage Registry

**Dibuat:** 2026-10-12
**Status:** COMPLETED ✅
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

- [x] Perbaiki ketidakcocokan `semantic_*` di `code_agent.py` → `semantic_analyze_file`, `find_references`, `get_code_context` (selaras registry).
- [x] Test regresi sumber: nama usang tidak ada lagi; nama benar hadir (CI-friendly, tanpa jaringan).
- [x] Verifikasi whitelist terhadap **registry live**: nama `semantic_*` hadir di `tools.base.tool_registry` (in-process) dan kini dijembatani ke `execution.registry`.
- [x] Audit modul bridge (terbatas grup **coding/filesystem**): ditemukan **gap** — `tools/code/semantic_tools.py` (class-based) tak ter-expose ke `execution.registry`; ditutup via `tools/code/semantic_bridge.py` + wiring `bootstrap.py`/`server.py`.
- [x] Bersihkan anomali env-var nama pada `semantic_tools.py` + urutan `import`/docstring.

## Catatan Implementasi (deviasi jujur)

- `execution/discovery.py` hanya memindai `plugins/`, `execution/tools/`, `memory/`, `intelligence/`, `messaging/` — **bukan `tools/`**. Jadi **semua** tool class-based di `tools/**` butuh bridge eksplisit; audit ini menutup grup coding (semantic), grup lain (office/media/admin) menyusul bila perlu.
- `semantic_tools.py`: 5 lint **E402 pra-existing** (import setelah `sys.path.insert`) — sengaja tidak diubah.
- `semantic_bridge.py`: `ai_semantic_analyze` hanya terdaftar bila AI analyzer tersedia (degradasi anggun).

## Subtasks

- [x] 175-A: Inventarisasi nama tool yang dirujuk `code_agent.py` vs registry.
- [x] 175-B: Selaraskan nama `semantic_*` di `code_agent.py`.
- [x] 175-C: Audit & lengkapi coverage bridge (grup coding) — `tools/code/semantic_bridge.py` + wiring bootstrap/server.
- [x] 175-D: Test konsistensi nama (regresi sumber).
- [x] 175-E: Rapikan anomali env-var nama & docstring/import `semantic_tools.py`.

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
| 2026-10-12 | COMPLETED | Command Code Agent | Selaraskan 3 nama `semantic_*` di `code_agent.py` + test regresi sumber (7 test gabungan TASK-175/176). Item lanjutan (audit bridge, docstring semantic_tools) dicatat. Bukti: `tasks/05_status_reports/TASK-175-status.md` |
| 2026-10-13 | COMPLETED | Command Code Agent | 175-C: temukan & tutup gap bridge semantic (`tools/code/semantic_bridge.py` + wiring bootstrap/server). 175-E: rapikan env-var nama & docstring/import `semantic_tools.py`. 175-C/175-E tuntas. |
