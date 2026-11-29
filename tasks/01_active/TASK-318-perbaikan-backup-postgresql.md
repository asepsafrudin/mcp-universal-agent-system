# TASK-318: Perbaikan Cakupan Backup `mcp_knowledge` dan PostgreSQL `:5432`

**Dibuat:** 2026-11-26
**Status:** PARTIAL 2026-11-26 — cakupan lokal `:5433` + `:5432`, unggah remote `rclone`, dan **retensi otomatis 60 hari** SELESAI & terverifikasi; sisa: hak `CREATEDB` untuk restore penuh `:5433` Sisa: observasi dua malam backup terjadwal. Kebutuhan `CREATEDB` **tidak lagi berlaku** karena verifikasi restore kini memakai klaster PG sementara (TASK-331). **Update 29 Nov 2026:** blocker baru (RLS `FORCE` + `permission denied for schema whatsapp_bot`) membuat dump `knowledge` gagal 27–29 Nov; **teratasi** via role khusus `mcp_backup` (BYPASSRLS) + `.env.backup` — lihat TASK-339; unit kini `status=0/SUCCESS`. Observasi terjadwal dilanjutkan untuk **30 Nov & 1 Des 2026 02:00**.
**Priority:** HIGH
**Assignee:** Cline (kode) + manusia (kredensial/hak DB)
**Terkait:** TASK-317, `docs/02-architecture/25-kepemilikan-dan-siklus-hidup-data.md` §7.1, §7.6, §9 (A1, A2)

---

## 1. Masalah awal (bukti)

`mcp-db-backup.timer` aktif (02:00 harian) tetapi log mencatat kegagalan berulang:

```
2026-11-24 02:00:01 [ERROR] GDRIVE_FOLDER_ID tidak ditemukan di .env
2026-11-25 02:00:02 [ERROR] GDRIVE_FOLDER_ID tidak ditemukan di .env
```

**Akar masalah A1:** skrip memakai `load_dotenv(PROJECT_ROOT/.env)` padahal tidak ada `.env` di root;
`GDRIVE_FOLDER_ID` sebenarnya sudah ada di `config/env/.env.integrations` dan hanya terbaca oleh
loader resmi `scripts.load_env`.

**Akar masalah A2:** target backup hanya satu (`mcp_knowledge` `:5433`), sehingga basis data
aplikasi `mcp` (`:5432`, 24 tabel termasuk `memories`, `ltm_memory`, `korespondensi_*`) tidak tercakup.

## 2. Yang sudah diselesaikan

- [x] Skrip memakai loader resmi `scripts.load_env`; kredensial Drive diresolusi lewat `GDRIVE_CREDENTIALS_PATH`.
- [x] Dua target: `knowledge` (`:5433`, mode host) dan `app` (`:5432`, `docker exec mcp-postgres`); user container dibaca dari `POSTGRES_USER` container.
- [x] Dump disimpan lokal `storage/backups/postgres/<target>/` + retensi `--keep` (default 30) dan pola nama ber-prefix target agar retensi Drive tidak tumpang tindih.
- [x] `--dry-run`, `--list`, `--inspect`, `--verify-restore`, `--skip-upload`, verdict JSON ke stderr agar terbaca dari log unit.
- [x] Higiene: password hanya via `PGPASSWORD`, tidak pernah di `argv`/log (dijaga tes).
- [x] Tes: `servers/tests/test_backup_postgres_targets.py` — **28 passed** (termasuk 6 tes backend rclone).
- [x] Unggah remote `rclone` + retensi otomatis **60 hari** (opt-out `--no-prune-remote`, pratinjau `--prune-preview`).
- [x] Bukti: dump `knowledge` 49,3 MB & `app` 12,8 MB; restore-verify `app` → `mcp_restore_test` 24 tabel; `--inspect` knowledge → 96 tabel, penanda lengkap.
- [x] Audit ulang: `NO_BACKUP_COVERAGE` untuk PostgreSQL hilang; total ERROR 15 → **14**.

## 3. Blocker yang menunggu manusia

1. ~~**Unggah remote.**~~ **SELESAI** lewat backend `rclone` (remote `gdrive:` sehat, 4,8 TiB bebas) ke `gdrive:MCP-Backups/postgres`; `ok=true`, ukuran byte terverifikasi di remote. Google API tetap tersedia via `--upload-backend google` setelah OAuth diperbarui. Folder lama `2026` (`puu.bangda@gmail.com`) belum bisa ditulisi lagi (OAuth `invalid_grant`, SA tanpa kuota, Supabase key tidak sah) — arsipnya tidak dihapus.
2. **Uji restore penuh `:5433`.** `mcp_user` tidak punya `CREATEDB`; dump berasal dari PG 16.15 sedangkan container PG 15.16. Perlu grant `ALTER ROLE mcp_user CREATEDB` (keputusan DBA) atau instance verifikasi PG 16.
3. **Arsip lama di folder `2026`** (pola `mcp_knowledge_backup_*`, ±100 objek) tidak termasuk tujuan remote baru sehingga tidak tersentuh oleh retensi otomatis 60 hari; tinjau manual bila kredensial OAuth pulih.

## 4. Kriteria Selesai

- [x] Dua target PostgreSQL ter-dump dan tersimpan lokal dengan retensi eksplisit.
- [x] Uji restore penuh terbukti untuk `:5432` (DB sementara `mcp_restore_test`, 24 tabel).
- [x] Integritas dump `:5433` terbukti tanpa DB (gzip + penanda lengkap + jumlah objek).
- [x] Unggah remote berhasil (`rclone` → `gdrive:MCP-Backups/postgres`, `ok=true`, byte identik).
- [ ] Uji restore penuh `:5433` (menunggu hak `CREATEDB`).
- [ ] Backup harian `{"ok": true}` dua hari berturut-turut (setelah blocker 1 selesai).

## 5. Larangan yang tetap berlaku

- Tidak ada `sudo` dari agen; tidak ada unit/cron baru (`ExecStart` unit tidak diubah).
- Tidak ada perubahan hak akses database tanpa keputusan manusia.

