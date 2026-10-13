# TASK-174: Bootstrap Fail-Fast + Registry Health (Anti Silent Degradation)

**Dibuat:** 2026-10-12
**Status:** COMPLETED ✅
**Priority:** HIGH
**Assignee:** TBD
**Parent Epic:** [TASK-164](./TASK-164-fullstack-agentic-coding-readiness-epic.md)

---

## Deskripsi

`core/bootstrap.py` membungkus hampir setiap grup tool dengan `try/except → logger.warning(...)`. Bila sebuah dependensi hilang, tool terkait **tidak terdaftar** namun hub tetap tampak sehat — hanya ada satu baris peringatan di log. Ditambah `ORCH_REQUIRE_DEPS` yang default **off** (`servers/orchestrator/config.py`), degradasi menjadi **senyap**. Task ini menambahkan jalur fail-fast + laporan kesehatan registry yang dapat dilihat klien MCP.

## Dampak

- ❌ Tool hilang tanpa terdeteksi → "kenapa run_tests tidak ada?" tanpa petunjuk.
- ❌ Klaim "±145 tool / 16 domain" tak pernah diverifikasi terhadap registrasi nyata.

## Acceptance Criteria

- [x] Fail-fast **opt-in**: `ENFORCE_REGISTRY=1` atau `ORCH_REQUIRE_DEPS=true` → `verify_after_bootstrap` raise `RuntimeError` bila tool inti hilang; default permisif (hanya log).
- [x] Tool `registry_health` (kategori `ops`) mengembalikan: total tool, jumlah per kategori, daftar tool inti yang hilang, dan flag enforce.
- [x] Health endpoint SSE/HTTP menyertakan ringkasan registry (`safe_snapshot()`) pada `/health`.
- [x] Test: default tidak raise; enforce raise; semua-ada tidak raise (4/4).
- [x] Fail-fast konsisten TASK-143 (fail loud, tanpa mock).

## Catatan Implementasi (deviasi jujur)

- Verifikasi dijalankan **pasca-bootstrap** (bandingkan tool terdaftar vs `EXPECTED_CORE_TOOLS`), **bukan** instrumentasi 30 blok `try/except` di `bootstrap.py` (terlalu invasif).
- `bootstrap.py` memiliki **13 F401 pra-existing** (import *side-effect* untuk registrasi) — **sengaja tidak** di-auto-fix (menghapusnya akan mematikan registrasi). Blok yang ditambahkan bersih.

## Subtasks

- [x] 174-A: Inventarisasi blok `try/except` di `core/bootstrap.py`.
- [x] 174-B: Implementasi pelacakan/snapshot kesehatan (`execution/registry_health.py`).
- [x] 174-C: Implementasi tool `registry_health` + integrasi ringkasan ke `/health`.
- [x] 174-D: Rancang flag `ENFORCE_REGISTRY`/`ORCH_REQUIRE_DEPS` + wiring pasca-bootstrap.
- [x] 174-E: Test unit.

## Dependensi

- Depends on: None
- Related: TASK-106 (refaktor registry & discovery), TASK-150 (circuit breaker), TASK-143 (fail-fast)
- Blocks: Kepercayaan pada daftar tool yang di-advertise (TASK-176)

## Risiko & Mitigasi

| Risiko | Mitigasi |
|--------|----------|
| Fail-fast mematikan hub karena dep opsional | Default tetap permisif; enforce hanya untuk grup **inti** dan lewat flag eksplisit |
| Laporan health bocor info internal | Jangan tampilkan path/secret; hanya nama grup & alasan ringkas |

## Catatan untuk Agent

- File target: `core/mcp-unified/core/bootstrap.py`, `core/mcp-unified/execution/registry.py`, `servers/orchestrator/config.py`.
- **WAJIB** baca via `semantic_analyze_file` sebelum memodifikasi berkas besar ini.

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---------|--------|------|---------|
| 2026-10-12 | BACKLOG | Command Code Agent | Task dibuat dari audit Epic TASK-164 (temuan G9) |
| 2026-10-12 | COMPLETED | Command Code Agent | `execution/registry_health.py` + tool `registry_health` + wiring pasca-bootstrap (fail-fast opt-in). 4/4 test pass. Integrasi `/health` & F401 pra-existing dicatat. Bukti: `tasks/05_status_reports/TASK-174-status.md` |
| 2026-10-13 | COMPLETED | Command Code Agent | Integrasi ringkasan registry ke `/health` via `safe_snapshot()`; 6/6 test pass (2 baru). |
