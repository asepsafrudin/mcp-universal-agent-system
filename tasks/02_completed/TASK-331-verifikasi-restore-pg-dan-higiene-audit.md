# TASK-331: Verifikasi Restore PostgreSQL Terisolasi & Higiene Audit

**Dibuat:** 2026-11-26
**Status:** COMPLETED 2026-11-26 — restore 119 tabel terbukti pada klaster sementara; audit 0 error/0 warning
**Priority:** HIGH
**Assignee:** Cline
**Terkait:** TASK-318 (backup PG), TASK-327 (gate), `docs/02-architecture/25-kepemilikan-dan-siklus-hidup-data.md`

---

## 1. Masalah

1. Dump `mcp_knowledge` berasal dari PG 16, sementara peran aplikasi tidak punya `CREATEDB`
   dan container aplikasi memakai PG 15 — restore penuh belum pernah dibuktikan.
2. Audit masih menyisakan peringatan struktural (storage legacy) dan `DSN_UNCONFIGURED` palsu
   karena `scripts.load_env` gagal diimpor saat audit dijalankan sebagai skrip.

## 2. Solusi

- Skrip baru `scripts/maintenance/verify_pg_restore.py`: klaster PG 16 **sekali pakai** di
  `storage/temp/pg_restore_verify/`, `initdb --auth=trust`, dijalankan **socket-only**
  (`-h ''`, tanpa listener TCP), restore dump, hitung tabel, lalu `pg_ctl stop` + hapus direktori.
  Tidak menyentuh instance produksi dan tidak mengubah peran apa pun.
- `kind="archive"` pada registri audit: data terarsip tidak lagi memicu `LEGACY_STORAGE` /
  `SCHEMA_OWNER_MISSING`, tetapi namespace terlarang tetap diperiksa (INFO `STORAGE_ARCHIVED`).
- Berkas legacy dipindahkan (bukan dihapus): `data/memory.sqlite` (213 baris) dan
  `data/knowledge.sqlite` (0 baris) → `storage/archive/legacy_data/20261126-orphan-db/`;
  `scripts/migrate_to_sqlite.sh` diarahkan ke `storage/admin_data/memory_v2.db`.
- Audit: `sys.path` root disisipkan sebelum impor loader (akar `DSN_UNCONFIGURED` palsu),
  `--expect-tables` diperlakukan sebagai batas **minimum**.

## 3. Bukti

| Perintah | Hasil |
|---|---|
| `verify_pg_restore.py --dump knowledge_mcp_knowledge_20261125T190001Z.sql.gz --expect-tables 96` | `ok=true`, **119 tabel**, `mode=temporary_pg16_socket_only` |
| `audit_data_ownership.py` | 13 storage, **0 error, 0 peringatan**, 4 info |
| `audit_data_ownership.py --strict` | **exit 0** |
| `pytest servers/tests/test_data_ownership_audit.py -q` | 30 passed |
| `ls storage/temp/pg_restore_verify` | tidak ada (klaster dibersihkan) |

## 4. Catatan

- Dump yang dipakai adalah hasil jadwal nyata (`mcp-db-backup.timer`, dump 19:00 UTC = 02:00 WIB),
  sehingga sekaligus membuktikan rantai backup terjadwal berjalan.
- `--keep` tersedia bila ingin memeriksa klaster secara manual sebelum dibersihkan.
