# TASK-174: Bootstrap Fail-Fast + Registry Health (Anti Silent Degradation)

**Dibuat:** 2026-10-12
**Status:** BACKLOG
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

- [ ] Tersedia mekanisme **fail-fast** opsional: bila `ENFORCE_REGISTRY=1` (atau `ORCH_REQUIRE_DEPS=true`), grup tool inti yang gagal dimuat **menggagalkan start** dengan pesan jelas (bukan hanya warning).
- [ ] Tool/laporan **registry health** baru, mis. `registry_health` (kategori `ops`), mengembalikan: grup yang terdaftar, grup yang gagal, jumlah tool per kategori, dan daftar tool hilang beserta alasan.
- [ ] Health endpoint SSE/HTTP menyertakan ringkasan ini.
- [ ] Test: mensimulasikan import yang gagal → memastikan (a) mode default mencatat degradasi, (b) mode enforce menggagalkan start.
- [ ] Konsisten dengan pola fail-fast TASK-143; tidak memakai mock/dummy.

## Subtasks

- [ ] 174-A: Inventarisasi seluruh blok `try/except` di `core/bootstrap.py` + kategorikan grup inti vs opsional.
- [ ] 174-B: Implementasi pelacakan kegagalan (struct `RegistryHealthRecorder`).
- [ ] 174-C: Implementasi tool `registry_health` + integrasi ke `/health`.
- [ ] 174-D: Rancang flag `ENFORCE_REGISTRY`/`ORCH_REQUIRE_DEPS` & dokumentasi.
- [ ] 174-E: Test unit & integrasi.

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
