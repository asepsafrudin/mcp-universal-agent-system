# TASK-318: Perbaikan Cakupan Backup `mcp_knowledge` dan PostgreSQL `:5432`

**Dibuat:** 2026-11-26
**Status:** WAITING_APPROVAL — butuh keputusan konfigurasi rahasia + keputusan desain backup
**Priority:** HIGH
**Assignee:** TBD (manusia)
**Terkait:** TASK-317, `docs/02-architecture/25-kepemilikan-dan-siklus-hidup-data.md` §7.1 & §9 (A1, A2)

---

## 1. Masalah (bukti)

`systemctl list-timers` menunjukkan `mcp-db-backup.timer` aktif (02:00 harian), tetapi log
`logs/mcp_db_backup.log` mencatat kegagalan berulang:

```
2026-11-24 02:00:01 [ERROR] GDRIVE_FOLDER_ID tidak ditemukan di .env
2026-11-25 02:00:02 [ERROR] GDRIVE_FOLDER_ID tidak ditemukan di .env
```

Artinya: **tidak ada backup PostgreSQL yang berhasil selama setidaknya dua hari**, dan
audit `scripts/ops/audit_data_ownership.py` melaporkan `BACKUP_JOB_FAILING`.

Selain itu audit mencatat `NO_BACKUP_COVERAGE` untuk `office_register_pg` (PostgreSQL `:5432`,
register nomor naskah dinas) dan `memory_postgres_ltm` (bila gerbang aktif).

## 2. Langkah (butuh persetujuan)

1. Isi rahasia yang hilang pada `config/env/` (mode 600) — **jangan** menaruh nilai di repo.
2. Jalankan sekali secara manual: `systemctl start mcp-db-backup.service`, lalu verifikasi
   `{"ok": true}` pada log dan objek backup baru di tujuan.
3. Putuskan cakupan backup `:5432`: perluas skrip yang ada atau tambah target — **tanpa**
   menambah cron/unit baru kecuali disetujui.
4. Setelah berhasil, audit ulang: `python3 scripts/ops/audit_data_ownership.py --strict`
   harus tidak lagi memuat `BACKUP_JOB_FAILING` dan `NO_BACKUP_COVERAGE` untuk storage tersebut.

## 3. Kriteria Selesai

- [ ] Backup harian menghasilkan `{"ok": true}` minimal dua hari berturut-turut.
- [ ] Ada minimal satu backup terverifikasi untuk PostgreSQL `:5432`.
- [ ] Prosedur restore PostgreSQL diuji **ke database sementara** (`*_restore_test`).
- [ ] Audit ulang bersih untuk kode `BACKUP_JOB_FAILING`/`NO_BACKUP_COVERAGE`.

## 4. Larangan

- Tidak ada `pg_dump`/`psql` ke produksi tanpa persetujuan eksekusi.
- Tidak ada `sudo` dari agen; langkah unit sistem dijalankan manusia.
