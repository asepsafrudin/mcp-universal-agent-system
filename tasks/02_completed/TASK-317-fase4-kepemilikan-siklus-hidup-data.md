# TASK-317: Fase 4 — Kepemilikan dan Siklus Hidup Data (Inti)

**Dibuat:** 2026-11-26
**Status:** COMPLETED 2026-11-26 — dokumen + audit read-only + prosedur backup/restore teruji; tanpa migrasi data
**Priority:** HIGH
**Assignee:** Cline
**Inisiatif:** [`docs/09-proposals/21-roadmap-penguatan-arsitektur-suite-mcp.md`](../../docs/09-proposals/21-roadmap-penguatan-arsitektur-suite-mcp.md) §Fase 4

**Target Komponen:**
- `docs/02-architecture/25-kepemilikan-dan-siklus-hidup-data.md`
- `scripts/ops/audit_data_ownership.py`
- `scripts/maintenance/sqlite_snapshot.py`
- `servers/tests/test_data_ownership_audit.py`, `servers/tests/test_sqlite_snapshot.py`, `servers/tests/test_namespace_isolation.py`

---

## 1. Ruang Lingkup

1. Matriks server → storage → pemilik skema → path/DSN → backup & retensi (14 storage).
2. Dokumentasi migrasi skema + rollback (SQLite & PostgreSQL) dengan dry-run, validasi pascamigrasi, dan rollback tertulis.
3. Verifikasi isolasi namespace/tenant (memory, knowledge, skills) melalui uji akses.
4. Klasifikasi data runtime / uji / artefak / konfigurasi.

## 2. Checklist

- [x] Registri storage deklaratif (`STORAGE_REGISTRY`) dengan pemilik server + berkas pemilik skema.
- [x] Audit read-only: manifest, git tracking, namespace, cakupan backup, status log backup.
- [x] Prosedur snapshot konsisten (`Connection.backup`) + retensi + uji restore ke `*_restore_test`.
- [x] Tes TDD: 22 + 13 + 6 tes baru (RED lebih dulu untuk audit).
- [x] Pemisahan data runtime/uji/artefak/konfigurasi terdokumentasi.
- [x] Snapshot operasional 7 storage SQLite (18 MB, `integrity: ok`).
- [x] `make lint` exit 0; `make gate` exit 0; `make test` 431 passed + 1 xfailed.
- [x] Tidak ada migrasi data, DDL/DML produksi, `sudo`, port/cron/dependensi baru.

## 3. Temuan yang Didelegasikan

| Temuan | Task |
|---|---|
| Backup harian gagal (`GDRIVE_FOLDER_ID`) dan tidak ada backup PostgreSQL `:5432` | TASK-318 |
| Skills menerima namespace `default` | TASK-319 |
| 7 baris namespace `default` + 46 namespace legacy di `memory_v2` | TASK-320 |
| 3 salinan indeks dokumen + `graph_memory.db` tanpa pemilik | TASK-321 |
| 5 berkas data runtime masih di-track git | §8 dokumen 25 (butuh persetujuan) |

## 4. Bukti

Lihat §10 `docs/02-architecture/25-kepemilikan-dan-siklus-hidup-data.md`.
