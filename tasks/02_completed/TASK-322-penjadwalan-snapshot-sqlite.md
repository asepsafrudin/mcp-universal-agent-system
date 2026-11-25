# TASK-322: Penjadwalan Snapshot SQLite Harian (Cron 01:30)

**Dibuat:** 2026-11-26
**Status:** COMPLETED 2026-11-26 — cron terpasang & terdaftar, snapshot terverifikasi tanpa shell env
**Priority:** MEDIUM
**Assignee:** Cline
**Terkait:** TASK-317 (Fase 4), TASK-318 (retensi remote 60 hari), `docs/02-architecture/25-kepemilikan-dan-siklus-hidup-data.md` §7

---

## 1. Latar Belakang

Audit Fase 4 mencatat `NO_BACKUP_COVERAGE` untuk lima storage SQLite runtime
(`knowledge_sqlite_default`, `memory_sqlite_legacy`, `skills_registry`,
`srikandi_korespondensi`, `ula_discovery`). Prosedur `sqlite_snapshot.py` sudah ada dan
teruji, tetapi belum dijadwalkan sehingga titik pemulihan bergantung pada tindakan manual.

**Persetujuan pengguna (26 November 2026):** jadwalkan snapshot SQLite secara otomatis.

## 2. Yang Dikerjakan

1. Entri registry cron `config/cron-registry.json`:
   - jadwal `30 1 * * *` (01:30, sebelum `mcp-db-backup` 02:00),
   - perintah `.venv/bin/python scripts/maintenance/sqlite_snapshot.py --all --keep 14`,
   - log `logs/sqlite_snapshot.log`.
2. Pemasangan baris crontab user (tanpa `sudo`), dideduplikasi; total 9 job.
3. `STORAGE_REGISTRY` diperbarui: tujuh storage SQLite runtime → `backup_coverage="automated"`, `retention_days=14`.
4. Audit diperketat: cakupan `automated`/`procedure` pada SQLite wajib punya snapshot segar
   (`SNAPSHOT_STALE` bila lewat retensi); PostgreSQL tidak diperiksa dengan aturan ini.

## 3. Bukti

| Perintah | Hasil |
|---|---|
| `make check-cron` | 9 job terdaftar & aktif, **100% patuh** |
| `crontab -l \| grep -c sqlite_snapshot` | `1` (tanpa duplikat) |
| `sqlite_snapshot.py --all --keep 14` | 7 storage OK, `integrity: ok` |
| `env -i HOME=/home/aseps PATH=/usr/bin:/bin … --all --keep 14` | exit 0 — tidak bergantung pada environment shell |
| `python -m pytest servers/tests/test_data_ownership_audit.py -q` | 25 passed |
| `python scripts/ops/audit_data_ownership.py` | **8 ERROR** (turun dari 13; lima `NO_BACKUP_COVERAGE` SQLite hilang) |

## 4. Batasan

- Tidak ada `sudo`, tidak ada unit systemd baru, tidak ada port/layanan baru.
- Retensi 14 snapshot per storage (≈0,6 GB untuk 7 storage); dapat diubah lewat `--keep`.
- Snapshot tidak menggantikan backup PostgreSQL; keduanya berjalan berurutan (01:30 lalu 02:00).
