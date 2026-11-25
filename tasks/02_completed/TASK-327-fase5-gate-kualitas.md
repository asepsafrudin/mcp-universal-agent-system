# TASK-327: Fase 5 — Sambungkan Gate Kualitas (Kontrak, Drift Dokumen, Audit Storage)

**Dibuat:** 2026-11-26
**Status:** COMPLETED 2026-11-26 — `make gate` memuat `docs-drift-check` + `storage-audit`; lint mencakup 5 skrip baru
**Priority:** HIGH
**Assignee:** Cline
**Terkait:** Fase 5 F5.3, TASK-325 (kontrak), TASK-326 (runbook/smoke)

---

## 1. Tujuan

Perubahan server yang melanggar kontrak, manifest, atau drift dokumentasi harus **gagal pada gate**,
dan audit kepemilikan storage dijalankan otomatis — bukan mengandalkan ingatan operator.

## 2. Perubahan

`Makefile` (disetujui pengguna untuk disentuh):

| Target baru | Isi |
|---|---|
| `contract-check` | 22 tes kontrak (11 server × stdio+HTTP) untuk loop cepat tanpa menjalankan seluruh suite |
| `docs-drift-check` | `tests/test_docs_manifest_drift.py` (4 tes) |
| `storage-audit` | `scripts/ops/audit_data_ownership.py --strict` |
| `dev-smoke` | `scripts/ops/dev_smoke.py --quick` (core + memory) |

- `gate:` kini = `lint test hooks-check tasks-check global-rules-check agents-rules-check copilot-skills-check dual-audit-check test-uu23-parity test-pgvector-retrieval test-bagian-i **docs-drift-check storage-audit**`.
- `MODULAR_SCRIPTS` (cakupan `make lint`) ditambah: `audit_data_ownership.py`, `dev_smoke.py`,
  `sqlite_snapshot.py`, `migrate_memory_namespace.py`, `backup_mcp_knowledge.py`.
- Matriks kontrak tetap dijalankan di dalam `make test` (direktori `servers/`), sehingga gate tidak
  menggandakan ~25 detik; `contract-check` disediakan untuk iterasi cepat.

`tests/test_docs_manifest_drift.py`:

1. setiap server manifest muncul sebagai `` `mcp-<id>-server` `` **dan** dengan `(<expected_tools> tools)`;
2. tidak ada server asing/hilang pada tabel dokumen;
3. klaim `:8000` harus konsisten dengan retirement (registry `deprecated: true`, dokumen menyebut dipensiunkan).

## 3. Gap nyata yang ditangkap (dan diperbaiki)

`docs/generated/mcp-stack.md` masih menyatakan *"retirement daemon `:8000` masih pending"* dan
`mcp-unified.service` pada `auto-restart`, padahal TASK-314 sudah mempensiunkannya. Dokumen
diperbarui menjadi status retired + bukti (`inactive`/`disabled`, tanpa listener `:8000`).
Tes juga mengungkap asumsi skema yang salah pada saya sendiri: registry memakai `deprecated: true`
(boolean), bukan string `status: deprecated` — tes dikoreksi mengikuti skema nyata.

## 4. Bukti

| Perintah | Hasil |
|---|---|
| `make docs-drift-check` | 4 passed |
| `make storage-audit` | 14 storage, **0 error**, 16 peringatan, 1 info (exit 0) |
| `make dev-smoke` | core 12/12, memory 12/12 (stdio + HTTP) |
| `make contract-check` | 22 passed |
| `make lint` | `All checks passed!` (termasuk 5 skrip baru) |
| `make gate` | lihat laporan sesi; exit 0 |

## 5. Temuan tersisa (bukan blocker gate)

- Audit masih menandai namespace skills (`development`, `network`, `workspace_agent_skills`) sebagai
  "legacy" karena aturan konvensi memori diterapkan ke registri skill. Ini celah **TASK-319**
  (guard + kosakata namespace skills), bukan regresi F5.3.
