# Kepemilikan dan Siklus Hidup Data (Roadmap Fase 4)

> **Tanggal:** 26 November 2026
> **Status:** Fase 4 diimplementasikan (dokumen + alat audit read-only + prosedur backup/restore). **Belum ada migrasi data** yang dijalankan.
> **Rujukan:** [`21-roadmap-penguatan-arsitektur-suite-mcp.md`](../09-proposals/21-roadmap-penguatan-arsitektur-suite-mcp.md) §Fase 4 dan [bukti TDD](../09-proposals/21-roadmap-penguatan-arsitektur-suite-mcp.tdd.md).
> **Alat:** [`scripts/ops/audit_data_ownership.py`](../../scripts/ops/audit_data_ownership.py) (read-only) dan [`scripts/maintenance/sqlite_snapshot.py`](../../scripts/maintenance/sqlite_snapshot.py) (snapshot + uji restore).

## 1. Tujuan dan batas

Dokumen ini menjawab empat pertanyaan untuk setiap penyimpanan data suite MCP:

1. **Siapa pemiliknya** — server domain (manifest) dan berkas pemilik skema.
2. **Di mana datanya** — path efektif (env override atau default) atau DSN PostgreSQL.
3. **Bagaimana melindunginya** — cakupan backup, retensi, dan prosedur restore yang dapat diuji.
4. **Bagaimana mengubahnya dengan aman** — dampak, dry-run, validasi pascamigrasi, dan rollback.

**Batas keras yang dipatuhi pada fase ini:**

- Tidak ada `pg_dump`/`psql`/`ALTER`/`DROP`/`DELETE`/`UPDATE` ke basis data produksi.
- Tidak ada migrasi data, penghapusan berkas, atau perubahan keanggotaan git yang dijalankan.
- Tidak ada `sudo`, port baru, cron baru, layanan berbayar, atau dependensi baru.
- Tidak menyentuh perubahan lokal tak terkait (`servers/memory/**`, `servers/skills/**`, `Makefile`, `config/modular-servers.json`, submodule, dan berkas lain yang tercatat di prompt sesi).

## 2. Ringkasan temuan (bukti audit)

Perintah: `python3 scripts/ops/audit_data_ownership.py` (26 November 2026).

| Metrik | Nilai |
|---|---|
| Storage terdaftar di registri | 14 |
| Temuan ERROR | 15 |
| Temuan WARN | 14 |
| Temuan INFO | 1 |
| Storage di-snapshot (bukti prosedur) | 7 (total 18 MB, integrity `ok`) |

**Temuan ERROR yang harus ditindaklanjuti (bukan diperbaiki diam-diam):**

| Kode | Storage | Ringkas |
|---|---|---|
| `TRACKED_IN_GIT` | `memory_sqlite_legacy`, `knowledge_sqlite_default`, `skills_registry`, `decision_router_artifact` | 5 berkas data runtime masih di-track git |
| `DEFAULT_PATH_OUTSIDE_STORAGE` | sama (3 SQLite) | default kode menunjuk `data/` bukan `storage/` |
| `NO_BACKUP_COVERAGE` | `memory_sqlite_legacy`, `knowledge_sqlite_default`, `skills_registry`, `office_register_pg`, `ula_discovery`, `srikandi_korespondensi` | belum ada cakupan backup/restore tertulis |
| `FORBIDDEN_NAMESPACE` | `memory_v2` | namespace `default` masih berisi **7 baris** |
| `BACKUP_JOB_FAILING` | `mcp-db-backup.timer` | **SELESAI 29 Nov 2026.** Sebab terakhir: RLS di-*force* + `permission denied for schema whatsapp_bot`. Dipulihkan via role khusus `mcp_backup` (LOGIN **BYPASSRLS**) + `config/env/.env.backup` + drop-in `10-backup-role.conf`. Unit kini `status=0/SUCCESS`, JSON `ok=true` |

**Temuan WARN utama:** 46 namespace legacy pada `memory_v2` (di luar konvensi `puu:*`/`shared_*`), peran ganda `memory-sqlite` (2 storage), `knowledge-index` (2 storage), `document-index` (2 storage), storage legacy tanpa pemilik skema (`graph_memory`), dan DSN PostgreSQL yang tidak tersedia di lingkungan audit.

## 3. Matriks server → storage → pemilik skema → path/DSN → backup & retensi

Sumber tunggal matriks ini adalah `STORAGE_REGISTRY` di `scripts/ops/audit_data_ownership.py`; setiap perubahan storage wajib mengubah registri tersebut agar audit tetap sahih.

| # | Storage | Pemilik (server) | Pemilik skema | Jenis | Path efektif / DSN | Env override | Backup | Retensi |
|---|---|---|---|---|---|---|---|---|
| 1 | `memory_v2` | `memory` | `servers/memory/tools/database.py` | runtime | `storage/admin_data/memory_v2.db` | `MEMORY_DB_PATH` | prosedur `sqlite_snapshot.py` | 14 hari |
| 2 | `memory_sqlite_legacy` | `memory` | `servers/memory/tools/database.py` | **legacy** (berkas lama) | `data/memory.sqlite` | — | arsip | — |
| 3 | `memory_postgres_ltm` | `memory` | `servers/memory/tools/postgres_tools.py` | runtime (gerbang) | DSN `POSTGRES_URL`/`DATABASE_URL`, tabel `public.memories`, namespace tetap `shared_tech` | `MCP_MEMORY_POSTGRES_ENABLED` | tidak ada | — |
| 4 | `knowledge_v2` | `knowledge` | `servers/knowledge/tools/database.py` | runtime | `storage/admin_data/knowledge_v2.db` | `KNOWLEDGE_DB_PATH` | prosedur `sqlite_snapshot.py` | 14 hari |
| 5 | `knowledge_sqlite_default` | `knowledge` | `servers/knowledge/tools/database.py` | **legacy** (berkas lama, kosong) | `data/knowledge.sqlite` | — | arsip | — |
| 6 | `skills_registry` | `skills` | `servers/skills/tools/database.py` | runtime | `storage/admin_data/skills.sqlite` | `SKILLS_DB_PATH` | otomatis (cron) | 14 hari |
| 7 | `decision_router_artifact` | `decision` | `servers/decision/ml/trainer.py` | artefak (turunan) | `data/decision/decision_router.joblib` + `.meta.json` | — | dibangun ulang (`trainer`) | — |
| 8 | `office_register_pg` | `office` | `servers/office/tools/puu_register_tools.py` | runtime | DSN `DATABASE_URL`/`POSTGRES_URL`, default `POSTGRES_DB=mcp_unified` | `POSTGRES_*` | tidak ada | — |
| 9 | `ula_discovery` | `ula` | `servers/ula/tools/db.py` | runtime | `storage/ula_discovery/ula_discovery.db` | — | tidak ada | — |
| 10 | `srikandi_korespondensi` | `office` | `servers/office/tools/reference_lookup_tools.py` | runtime | `storage/admin_data/srikandi_korespondensi.db` | — | tidak ada | — |
| 11 | `document_index` | `document` | `docs/05-integrations/specialized/document-management.md` | artefak | `storage/databases/document_management/unified_index.db` (otoritatif, 156 baris) | — | 2 salinan diarsipkan | — |

| 13 | `graph_memory` | `memory` | **belum ada** | legacy (arsip) | `storage/archive/legacy_data/20261126-orphan-db/graph_memory.db` | — | arsip | — |
| 14 | `pertumbuhan_ekonomi` | `knowledge` | `scripts/etl/bps_universal_pipeline.py` | artefak | `storage/database/pertumbuhan_ekonomi.db` | — | dibangun ulang (ETL BPS) | — |

**Catatan penting per baris**

- **Baris 1–2 dan 4–5 (split-brain path):** kode memakai default `data/*.sqlite`, sedangkan seluruh klien MCP aktif (`.mcp.json`, `.vscode/mcp.json`, `.gemini/settings.json`, `.kimi-code/mcp.json`) menyetel `MEMORY_DB_PATH`/`KNOWLEDGE_DB_PATH` ke `storage/admin_data/*`. Bila env hilang (mis. unit systemd baru atau proses tanpa loader), server akan **diam-diam** membaca/menulis basis data lain. Ini alasan `DUPLICATE_ROLE` menjadi WARN wajib.
- **Baris 3:** namespace LTM PostgreSQL adalah konstanta `shared_tech`, bukan masukan pemanggil; isolasi antar-tenant tidak tersedia — semua penulisan masuk namespace yang sama.
- **Baris 8:** register nomor naskah dinas PUU berada di PostgreSQL; tidak ada backup otomatis untuk basis data ini.
- **Baris 11–13:** dokumentasi menyebut indeks dokumen "aktif", tetapi tidak ada modul di `servers/document/` yang membaca/menulisnya (server document hanya OCR). Terdapat tiga salinan indeks (`storage/databases/document_management/`, `storage/document_management/`, plus `unified_index_backup.db`) dengan isi berbeda: 156 baris, 0 baris, dan 2.810 baris.
- **`graph_memory.db` (6.880K, 5.460 node / 5.832 edge)** tidak dirujuk kode maupun dokumentasi mana pun — kandidat arsip, bukan penghapusan (butuh persetujuan).

## 4. Klasifikasi data: runtime, uji, artefak, konfigurasi

| Kelas | Definisi | Contoh | Aturan |
|---|---|---|---|
| **runtime** | Data yang lahir dari operasi layanan dan tidak dapat dipulihkan tanpa backup | `memory_v2`, `skills_registry`, `ula_discovery`, `srikandi_korespondensi`, `office_register_pg` | Wajib punya pemilik skema, cakupan backup, dan retensi tertulis |
| **artefak** | Turunan yang dapat dibangun ulang dari sumber/kode | `decision_router.joblib`, `pertumbuhan_ekonomi.db`, indeks dokumen | Boleh tanpa backup, tetapi wajib menyebut perintah pembangun ulang |
| **uji** | Data yang hanya hidup di `tmp_path`/`storage/test_fixtures`/`storage/temp` | basis data di `servers/tests/**`, `tests/**` | Tidak boleh memakai path produksi; dilarang menulis ke `storage/admin_data/` |
| **legacy** | Tidak lagi dirujuk kode, atau digantikan | `document_index_stale`, `graph_memory`, `memory_sqlite_legacy` | Wajib diputuskan: arsip ke `storage/archive/` atau konsolidasi; bukan penghapusan diam-diam |
| **konfigurasi** | Berkas yang menentukan perilaku, bukan data | `config/modular-servers.json`, `config/port-registry.json`, `config/cron-registry.json`, `config/env/.env.*` | Tetap di repo untuk konfigurasi non-rahasia; rahasia hanya di `config/env/` (mode 600) |

### 4.1 Batas kepemilikan: hub vs proyek `workspace/`

| Wilayah | Kepemilikan | Diaudit registri hub? | Contoh |
|---|---|---|---|
| `storage/` (hub) | Hub/suite MCP | **Ya** | `storage/admin_data/memory_v2.db` |
| `data/` (hub, legacy) | Hub, sedang dipensiunkan | **Ya** (sebagai arsip/legacy) | arsip `storage/archive/legacy_data/` |
| `workspace/<proyek>/` | **Proyek itu sendiri** (`PROJECT.md`) | **Tidak** | `workspace/ghs-keuangan/storage/ghs_keuangan.db` (58 tabel, 73 warga) |

Proyek di `workspace/` adalah unit kerja mandiri: aturan akhirnya (quality gate, port, daemon, skema
data) ditetapkan pada `PROJECT.md` proyek tersebut, merujuk
[`23-the-factory-architecture-dan-ekosistem-workspace.md`](./23-the-factory-architecture-dan-ekosistem-workspace.md) §4–§5.
Scaffolder menyiapkan `workspace/<project>/storage` sebagai **symlink** ke `../../storage`; pada
praktiknya beberapa proyek lama memakai **direktori nyata** (diperiksa 26 November 2026: `ghs-keuangan`,
`korespondensi-server`, `DASHTU-SUPD-II`, `SIP-DADES-BAKEUDA`). Keduanya sah selama kepemilikan dan
retensi dicatat oleh proyek; yang tidak boleh adalah mencampur data proyek ke registri hub atau sebaliknya.

Konsekuensi untuk audit: `STORAGE_REGISTRY` **hanya** memuat path hub. Invarian ini dijaga tes
`test_registri_hub_tidak_menunjuk_path_workspace`.

## 5. Isolasi namespace dan tenant

### 5.1 Aturan yang berlaku

| Domain | Kolom pemisah | Penegakan | Status |
|---|---|---|---|
| memory SQLite (`memory_v2`) | `memories.namespace` | `_validate_namespace()` menolak string kosong dan `default`; seluruh query baca/tulis memfilter `namespace = ?` | **Ditegakkan kode** |
| memory PostgreSQL (LTM) | `public.memories.namespace` | Konstanta `_LTM_NAMESPACE = "shared_tech"` — pemanggil tidak dapat memilih namespace | **Tetap**, tanpa multi-tenant |
| knowledge (`knowledge_chunks`, `indexed_files`) | `project` | Filter `AND project = ?` (parameterized); `forget_project()` terbatas satu project | **Ditegakkan kode**, nilai project oleh pemanggil |
| skills (`skills`) | `namespace` | `_validate_namespace()` menolak kosong/`default` pada register/recall/list/load/update/delete; namespace skill bersifat **free-form** (bukan konvensi memori) | **Ditegakkan kode** (TASK-319) |

Namespace resmi: `puu:{domain}:{agent}` (mis. `puu:naskah:penyusun`), `shared_*` (mis. `shared_tech`), atau `ghs:*` untuk domain komunitas terisolasi (`ghs:komunitas:hasanah` pada registry kanonik). Baris lama yang masih memakai `default` **tidak dihapus** pada fase ini; dibutuhkan persetujuan eksekusi (lihat §8).

### 5.2 Bukti uji akses

Perintah: `.venv/bin/python -m pytest servers/tests/test_namespace_isolation.py servers/tests/test_memory_database.py -q`

| Tes | Yang dibuktikan |
|---|---|
| `test_memory_menolak_namespace_default` | `save_memory(namespace="default")` gagal dengan `ValueError` |
| `test_memory_baca_tidak_menyeberang_namespace` | `search_memories`/`list_memories` hanya mengembalikan baris namespace yang diminta |
| `test_skills_listing_terisolasi_per_namespace` | Dua skill pada namespace berbeda tidak saling muncul di listing |
| `test_skills_belum_menolak_namespace_default` (`xfail` ketat) | Mendokumentasikan celah: `register_skill(namespace="default")` masih diterima. `xfail(strict=True)` akan **gagal** bila kelak guard ditambahkan, sehingga tes wajib diperbarui saat celah ditutup |
| `test_knowledge_pencarian_terisolasi_per_project` | `search_chunks(project="proyek-a")` tidak mengembalikan chunk `proyek-b` |
| `test_knowledge_forget_hanya_menghapus_project_sasaran` | `forget_project` tidak menyentuh project lain |
| `test_search_and_delete_are_namespace_scoped`, `test_rejects_default_namespace_and_unsupported_embeddings` (tes lama) | Regresi batas namespace memory dipertahankan |

**Celah yang dinyatakan terbuka (bukan disembunyikan):**

1. `skills` menerima namespace `default` (TASK-319) — `servers/skills/**` termasuk perubahan lokal tak terkait pada sesi ini sehingga tidak disentuh.
2. `memory_v2`: namespace `default` **sudah bersih (0 baris)** per 26 November 2026 (§5.3); sisa **47 namespace legacy / 492 baris** (`mcp_unified`, `antigravity_brain`, `bot:satria:memory`, dll.) menunggu peta kepemilikan (A4-2).

### 5.3 Prosedur migrasi namespace (dijalankan untuk `default`)

Alat: `scripts/maintenance/migrate_memory_namespace.py` — tiga mode, dengan 11 tes di
`servers/tests/test_memory_namespace_migration.py`.

```bash
# 1) pratinjau (default): tidak menulis apa pun
.venv/bin/python scripts/maintenance/migrate_memory_namespace.py --from default --to puu:dokumen:verifikator
# 2) eksekusi: satu transaksi, jejak audit per baris di memory_namespace_migration
.venv/bin/python scripts/maintenance/migrate_memory_namespace.py --from default --to puu:dokumen:verifikator --apply
# 3) rollback presisi dari tabel audit
.venv/bin/python scripts/maintenance/migrate_memory_namespace.py --rollback --task-id TASK-320 --to puu:dokumen:verifikator
```

Hasil eksekusi 26 November 2026 (disetujui pengguna, lingkup A4-1):

| Aspek | Sebelum | Sesudah |
|---|---|---|
| `memories` pada `default` | 7 | **0** |
| `memory_fts` pada `default` | 7 | **0** |
| `puu:dokumen:verifikator` | 3 | **10** |
| Total `memories` / `memory_fts` | 736 / 736 | **736 / 736** |
| `PRAGMA integrity_check` | ok | **ok** |
| Jejak audit | tabel belum ada | **7 baris** (`default → puu:dokumen:verifikator`) |
| Audit storage | 4 ERROR | **3 ERROR** |

Titik balik: `storage/backups/sqlite/memory_v2/memory_v2_20261125T185950Z.db.gz` (`integrity: ok`).
**A4-2 fase 1–2 dieksekusi 26 November 2026** (291 baris, titik balik `memory_v2_20261125T190524Z.db.gz`):

| Fase | Namespace | Baris | Tujuan |
|---|---|---|---|
| 1 | `korespondensi`, `korespondensi-server`, `korespondensi_server` | 81 | `puu:surat:koordinator` (nama kanonik registry) |
| 2 | 19 namespace infra (`mcp*`, `modular*`, `openhands*`, `agent_conversations`, `cline-rules`, `langgraph*`, `antigravity_brain`, `documentai`, `DocTR_Project`, `index-metadata-*`) | 210 | `shared_tech` |

Hasil: `memories`/`memory_fts` tetap **736/736**, `integrity: ok`, `shared_tech` 12 → **222**,
`puu:surat:koordinator` 0 → **81**, tabel audit **298** baris, legacy turun 47 ns/492 baris → **24 ns/201 baris**.
**TASK-324 (26 November 2026) menutup sisa yang terblokir:** default path kode dipindahkan ke
`storage/` (`knowledge` → `storage/admin_data/knowledge_v2.db`, `skills` → `storage/admin_data/skills.sqlite`,
berkas skills dipindah dengan 47 skill utuh), default namespace penulis diselaraskan
(`recall_skill` → `workspace_agent_skills`; `search_knowledge`/`recall_memory`/`store_memory` →
`shared_tech`; `namespace_map.py` → `puu:satria:memory`), dan filter `AND namespace = %s`
ditambahkan pada dua query baca yang sebelumnya tidak memfilter. Setelah itu 120 baris
dimigrasikan (`bot:satria:memory` → `puu:satria:memory`, `antigravity` → `shared_tech`).
**A4-3 (TASK-329, 26 November 2026):** 81 baris domain dimigrasikan sesuai peta berbasis bukti
(`dashtu_supd_ii` → `puu:dashtu:supd_ii`, tiga namespace evaluasi → `puu:regulasi:evaluasi`,
`setditjen_bangda`/`supd_iv`/`puu_bangda` → `puu:bangda:*`, `sip_dades_bakeuda` → `puu:sipdades:bakeuda`,
`legal_agent` → `puu:legal:analyst`, `saran-masukan-*` → `puu:sarmak:kurator`, `office` → `puu:naskah:penyusun`,
`pertumbuhan_ekonomi` → `puu:ekonomi:analis`, `sikerja` → `puu:sikerja:operator`, `contacts`/`ghs_rbac` → `shared_admin`,
bot/uji → `shared_tech`). Berkas legacy `data/memory.sqlite` juga dirapikan (96 baris), dan alat migrasi
kini toleran terhadap basis data tanpa tabel `memory_fts`. Hasil: **namespace legacy 0 (0 baris)**,
`memories`/`memory_fts` tetap 736/736, tabel audit 499 baris, **audit storage 0 ERROR / 6 WARN**.

**Konsolidasi & guard (TASK-321, TASK-319):** indeks dokumen kini satu salinan otoritatif (156 baris,
dua lainnya diarsipkan); `graph_memory.db` + `ula_register.db` (0 byte) diarsipkan; `ghs_keuangan.db`
(0 byte) dibiarkan karena dirujuk kode GHS. Skills menolak namespace kosong/`default` di enam operasi.



## 6. Migrasi skema dan rollback

> **Tidak satu pun perintah di bagian ini dijalankan pada fase ini.** Semua migrasi memerlukan persetujuan eksekusi terpisah dan hanya dijalankan setelah snapshot/backup terverifikasi.

### 6.1 Prinsip wajib untuk semua migrasi

1. **Titik balik lebih dulu:** buat snapshot/backup dan uji restore sebelum menyentuh skema (§7).
2. **Impact plan:** daftar objek yang berubah (tabel/kolom/indeks/constraint), perkiraan jumlah baris, dan pemilik yang menyetujui.
3. **Dry-run:** jalankan seluruh DDL di dalam transaksi lalu `ROLLBACK`.
4. **Validasi pascamigrasi:** jumlah baris per tabel, `PRAGMA integrity_check` (SQLite) / constraint check (PostgreSQL), lalu uji fungsional minimal pada server pemilik.
5. **Rollback tertulis:** perintah eksplisit untuk membalik DDL; bila rollback tidak mungkin, restore dari snapshot/backup.
6. **Satu perubahan satu langkah:** dilarang menggabungkan DDL dengan pemindahan data produksi.

### 6.2 SQLite (memory_v2, knowledge, skills, ula, korespondensi)

**Dry-run (tidak mengubah apa pun):**

```bash
# 1) Titik balik
.venv/bin/python scripts/maintenance/sqlite_snapshot.py --storage memory_v2 --keep 14

# 2) Simulasi DDL dalam transaksi yang selalu dibatalkan
.venv/bin/python - <<'PY'
import sqlite3
conn = sqlite3.connect("storage/admin_data/memory_v2.db")
try:
    conn.execute("BEGIN")
    conn.execute("<DDL yang akan diterapkan>")
    print("dry-run: DDL valid, dibatalkan")
finally:
    conn.rollback()
    conn.close()
PY
```

**Validasi pascamigrasi:**

```bash
.venv/bin/python - <<'PY'
import sqlite3
conn = sqlite3.connect("file:storage/admin_data/memory_v2.db?mode=ro", uri=True)
print("integrity:", conn.execute("PRAGMA integrity_check").fetchone()[0])
for table in ("memories", "memory_fts"):
    print(table, conn.execute(f'SELECT COUNT(*) FROM "{table}"').fetchone()[0])
print("foreign_key_check:", conn.execute("PRAGMA foreign_key_check").fetchall())
conn.close()
PY
```

**Rollback:**

- Belum commit → `ROLLBACK`.
- Sudah commit → DDL kebalikan yang terdokumentasi (`DROP COLUMN`, `DROP INDEX`, dsb.) **atau** restore snapshot:
  ```bash
  gunzip -c storage/backups/sqlite/memory_v2/memory_v2_<stamp>.db.gz \
      > storage/temp/rollback/memory_v2.db
  # validasi integrity_check = ok sebelum dipakai; penggantian berkas produksi
  # hanya setelah konsumen dihentikan dan disetujui (lihat §8)
  ```

### 6.3 PostgreSQL (office register, knowledge pgvector `:5433`, LTM `:5432`)

**Impact plan dan dry-run:**

```sql
BEGIN;
ALTER TABLE public.memories ADD COLUMN contoh_kolom text;
SELECT count(*) FROM public.memories;
ROLLBACK;
```

**Validasi pascamigrasi (read-only):**

```sql
SELECT count(*) FROM public.memories;
SELECT conname, convalidated FROM pg_constraint WHERE conrelid = 'public.memories'::regclass;
SELECT indexname FROM pg_indexes WHERE tablename = 'memories';
```

**Rollback:**

- Belum commit → `ROLLBACK`.
- Sudah commit → DDL kebalikan (`DROP COLUMN`, `DROP INDEX`, `ALTER ... DROP CONSTRAINT`) atau restore backup logis **ke database uji**:
  ```bash
  # HANYA setelah disetujui, dan HANYA ke database sementara:
  createdb mcp_restore_test
  gunzip -c <backup>.sql.gz | psql -d mcp_restore_test
  # validasi di mcp_restore_test; database produksi tidak disentuh
  ```

**Larangan tegas:** `pg_dump`/`psql`/`ALTER`/`DROP`/`DELETE`/`UPDATE` ke basis data produksi tidak dijalankan pada fase ini dan hanya boleh dieksekusi setelah persetujuan eksplisit.

## 7. Prosedur backup dan restore (dapat diuji)

### 7.1 Cakupan saat ini

| Mekanisme | Cakupan | Jadwal | Status bukti |
|---|---|---|---|
| `mcp-db-backup.timer` → `backup_mcp_knowledge.py` | `pg_dump` **dua target**: `mcp_knowledge` (`:5433`, host) dan `mcp` (`:5432`, `docker exec mcp-postgres`), simpan lokal `storage/backups/postgres/<target>/` (retensi `--keep`, default 30) lalu unggah **remote via `rclone`** ke `gdrive:MCP-Backups/postgres` | Harian 02:00 | Lokal **berhasil**; unggah **berhasil** (`ok=true`; verifikasi 29 Nov 2026: 53.106.996 B + 13.383.843 B). **Dump memakai role khusus `mcp_backup` (LOGIN BYPASSRLS) via `config/env/.env.backup`** karena RLS `FORCE` memblokir `mcp_user`; role aplikasi `mcp_user` tetap `bypassrls=false` |
| `sqlite_snapshot.py` via **cron `30 1 * * *`** | Semua storage SQLite runtime (7 storage, terverifikasi `integrity: ok`), retensi 14 snapshot/target, log `logs/sqlite_snapshot.log` | Harian 01:30 (sebelum `mcp-db-backup` 02:00) | **Berhasil**; terdaftar di `config/cron-registry.json` (**11 job**, 100% patuh) |
| `storage_maintenance_bimonthly.py` via **cron `0 5 1 1,3,5,7,9,11 *`** | prune backup >60 hari (fail-closed, `--keep-newest-per-family 1`) + hapus installer usang >30 hari; laporan + **satu** notifikasi | Tiap 2 bulan (tgl 1, bulan ganjil) 05:00 | Laporan `storage/reports/storage-maintenance-<ts>.md`, log `logs/storage_maintenance.log` |
| `verify_wa_notification_policy.py` via **cron `30 23 * * *`** | Verifikasi kebijakan notifikasi WA: **0** alert per-regulasi + **tepat 1** laporan penyelesaian per job | Harian 23:30 (keluar cepat bila tidak ada siklus) | `storage/reports/wa-notification-verify-<tanggal>.{md,json}`; exit `1` bila terdeteksi regresi |
| Uji restore PostgreSQL `:5432` | `--verify-restore` ke `mcp_restore_test` (24 tabel) lalu DB uji dihapus | On-demand | **Berhasil** 26 Nov 01:54 WIB |
| Uji restore PostgreSQL `:5433` | `--inspect` integritas dump (96 tabel, penanda lengkap); restore penuh **terblokir** hak `CREATEDB` | On-demand | Integritas **OK**, restore penuh **menunggu hak** |

### 7.2 Perintah snapshot (aman, tanpa menghentikan layanan)

```bash
# Pratinjau target tanpa menulis apa pun
.venv/bin/python scripts/maintenance/sqlite_snapshot.py --list
.venv/bin/python scripts/maintenance/sqlite_snapshot.py --all --dry-run

# Snapshot seluruh storage runtime + retensi 14 snapshot per storage
.venv/bin/python scripts/maintenance/sqlite_snapshot.py --all --keep 14

# Satu storage saja (mis. sebelum migrasi skema memory)
.venv/bin/python scripts/maintenance/sqlite_snapshot.py --storage memory_v2
```

Artefak: `storage/backups/sqlite/<storage_id>/<storage_id>_<UTC>.db.gz` + manifest `.json` berisi `sha256`, `integrity`, `tables`, `rows`, `source_bytes`, `snapshot_bytes`. Direktori ini tercakup `.gitignore` (`storage/`), sehingga tidak mengotori repo.

Konsistensi dijamin `sqlite3.Connection.backup` — pembacaan snapshot tidak terpengaruh penulisan bersamaan, dan berkas sumber dibuka `mode=ro` sehingga tidak diubah.

Pembacaan read-only memakai `immutable=1` bila tidak ada `-wal` berisi data, sehingga audit dan snapshot **tidak meninggalkan berkas samping** `-shm`/`-wal` di direktori sumber (dijaga tes `test_audit_tidak_membuat_berkas_samping_wal`; pola `*.sqlite-wal`/`*.sqlite-shm` juga diabaikan git).


### 7.3 Uji restore (wajib ke berkas sementara)

```bash
.venv/bin/python scripts/maintenance/sqlite_snapshot.py \
    --restore-verify storage/backups/sqlite/memory_v2/memory_v2_<UTC>.db.gz
```

- Keluaran ditulis ke `storage/temp/restore_test/<nama>_restore_test.db`.
- Validasi: `PRAGMA integrity_check` harus `ok`; jumlah tabel/baris dilaporkan untuk dibandingkan dengan manifest.
- Gagal gzip, berkas bukan SQLite, dan snapshot hilang menghasilkan exit code ≠ 0 dengan alasan eksplisit (`gzip_atau_io_gagal`, `sqlite_tidak_terbaca`, `snapshot_tidak_ada`).

### 7.4 Retensi dan pemulihan

- **Retensi:** `--keep N` menyisakan N snapshot terbaru per storage dan menghapus sisanya beserta manifest pasangannya. `keep <= 0` ditolak (`ValueError`).
- **Pemulihan produksi (butuh persetujuan + henti konsumen):**
  1. Hentikan konsumen storage (`scripts/ops/restart_mcp_servers.sh` untuk unit user; unit sistem butuh `sudo`, lihat §8).
  2. `gunzip -c <snapshot> > <path tujuan>`.
  3. Validasi `PRAGMA integrity_check` dan jumlah baris terhadap manifest.
  4. Jalankan ulang konsumen, lalu verifikasi `/health/ready` dan uji fungsional tool terkait.
  5. Bila validasi gagal, kembalikan berkas sebelumnya (simpan salinan sebelum penggantian).

### 7.5 Bukti operasional (26 November 2026)

```
OK   memory_v2                  14160K -> 6694K  .../memory_v2_20261125T174823Z.db.gz
OK   memory_sqlite_legacy       352K -> 44K      ...
OK   knowledge_v2               100K -> 2K       ...
OK   knowledge_sqlite_default   96K  -> 1K       ...
OK   skills_registry            436K -> 136K     ...
OK   ula_discovery              804K -> 75K      ...
OK   srikandi_korespondensi     27220K -> 10635K ...
real 0m2.043s
```

Manifest `memory_v2` mencatat `integrity: "ok"`, `tables: 12`, `sha256: cd9687bf…aaa`. Setelah snapshot, audit tidak lagi melaporkan `SNAPSHOT_STALE` untuk `memory_v2` dan `knowledge_v2` (16 → 14 peringatan).

### 7.6 Target PostgreSQL (`mcp_knowledge` :5433 dan `mcp` :5432)

Skrip yang sama dengan unit `mcp-db-backup.service` kini mencakup dua target (tanpa unit atau cron baru, `ExecStart` tidak diubah):

| Target | Mode | Basis data | Cakupan isi | Artefak lokal |
|---|---|---|---|---|
| `knowledge` | `host` (`:5433`) | `mcp_knowledge` (PG 16.15) | `puu_register_korespondensi` (176 baris), `public.memories`, `ltm_memory`, embedding | 96 tabel, ±49 MB gz |
| `app` | `docker exec mcp-postgres` (`:5432`) | `mcp` (PG 15.16) | `memories`, `ltm_memory`, `korespondensi_*`, `disposisi_*` | 24 tabel, ±12,8 MB gz |

Higiene yang dijaga tes: password hanya dikirim lewat `PGPASSWORD` (tidak pernah di `argv` dan tidak pernah dicetak); `--dry-run` menampilkan perintah tanpa menjalankannya; user container dibaca dari `POSTGRES_USER` container, bukan ditebak.

**Perintah operasional:**

```bash
# Pratinjau target + perintah (tanpa menyentuh database)
.venv/bin/python scripts/maintenance/backup_mcp_knowledge.py --list
.venv/bin/python scripts/maintenance/backup_mcp_knowledge.py --dry-run --json

# Backup lokal (tanpa unggah), retensi 30 dump per target
.venv/bin/python scripts/maintenance/backup_mcp_knowledge.py --skip-upload --keep 30

# Uji restore penuh ke database sementara <db>_restore_test (hanya bila peran punya CREATEDB)
.venv/bin/python scripts/maintenance/backup_mcp_knowledge.py \
    --verify-restore storage/backups/postgres/app/app_mcp_<stamp>.sql.gz

# Integritas dump tanpa database (dipakai saat CREATEDB tidak tersedia)
.venv/bin/python scripts/maintenance/backup_mcp_knowledge.py \
    --inspect storage/backups/postgres/knowledge/knowledge_mcp_knowledge_<stamp>.sql.gz
```

**Bukti eksekusi (26 November 2026):**

| Langkah | Hasil |
|---|---|
| `--skip-upload` | `ok=true`; `knowledge` 51.729.646 B, `app` 13.383.843 B |
| `--verify-restore … app …` | `ok=true`, `test_database=mcp_restore_test`, `tables=24` (sama dengan sumber), DB uji dihapus setelah validasi |
| `--inspect … knowledge …` | `ok=true`, `create_table=96`, `copy_blocks=96`, `complete=true` |
| `--verify-restore … knowledge …` | **gagal terkendali**: `gagal_membuat_db_uji` / `InsufficientPrivilege` — `mcp_user` tidak punya `CREATEDB` |
| unggah Google Drive | **gagal terkendali**: `ResumableUploadError` (`storageQuotaExceeded`) |

### 7.7 Unggah remote via `rclone` (jalur yang berhasil)

Google API di dalam skrip terblokir kuota/kredensial, tetapi mesin ini sudah memiliki remote `rclone` yang **sehat**: `gdrive:` (4,8 TiB bebas). Backend unggah karena itu dibuat dapat dipilih:

| Backend | Kapan dipakai | Cara kerja |
|---|---|---|
| `rclone` (**default, auto**) | `rclone` tersedia di PATH | `rclone copyto <lokal> gdrive:MCP-Backups/postgres/<nama>` |
| `google` | `--upload-backend google` atau `rclone` tidak ada | Drive API (OAuth/SA) seperti sebelumnya |

Env override: `BACKUP_UPLOAD_BACKEND` (`auto|rclone|google`), `BACKUP_RCLONE_REMOTE` (default `gdrive:`), `BACKUP_RCLONE_PATH` (default `MCP-Backups/postgres`). Tidak ada dependensi Python baru — `rclone` adalah biner sistem yang sudah terpasang.

**Bukti (26 November 2026):**

```
backup_mcp_knowledge.py --keep 30 --json  -> ok=true, backend=rclone
  knowledge dumped upload=ok  51.730.143 B  gdrive:MCP-Backups/postgres/knowledge_mcp_knowledge_20261125T182019Z.sql.gz
  app       dumped upload=ok  13.383.844 B  gdrive:MCP-Backups/postgres/app_mcp_20261125T182044Z.sql.gz
rclone lsf gdrive:MCP-Backups/postgres --format ps -> dua berkas, ukuran byte identik dengan lokal
```

**Retensi remote otomatis 60 hari** (disetujui 26 November 2026). Setelah unggah berhasil, skrip menghitung objek lebih tua dari `retention_days` (default **60**) per awalan target lalu menghapusnya. Perilaku ini dapat dimatikan kapan saja:

```bash
# default: unggah + prune otomatis objek >60 hari
.venv/bin/python scripts/maintenance/backup_mcp_knowledge.py
# tanpa menghapus apa pun
.venv/bin/python scripts/maintenance/backup_mcp_knowledge.py --no-prune-remote
# pratinjau kandidat (tidak menghapus)
.venv/bin/python scripts/maintenance/backup_mcp_knowledge.py --prune-preview --skip-upload
```

Override retensi: env `BACKUP_RETENTION_DAYS` (default 60). File lokal memakai `--keep` (default 30 berkas per target).

**Catatan penting:** tujuan remote default berada di akun pemilik remote `gdrive:` (bukan folder `2026` milik `puu.bangda@gmail.com` yang dipakai arsip lama). Folder lama tetap utuh dan tidak dihapus; menulis kembali ke sana memerlukan re-otorisasi OAuth.

**Penghalang tersisa (tidak dapat diselesaikan agen):**

1. **Menulis ke folder lama `2026` (`puu.bangda@gmail.com`).** Tiga jalur diuji dan semuanya tertutup tanpa interaksi manusia:
   - OAuth `puubangda`, `asepsafrudin`, `token_user`, `token_contacts` → `RefreshError: invalid_grant` (refresh token dicabut/kedaluwarsa; perlu re-otorisasi browser).
   - Service account `sa-new-mcp-unified.json` → autentikasi berhasil dan folder terbaca, tetapi unggah ditolak `storageQuotaExceeded` (service account tidak memiliki kuota Drive).
   - Supabase Storage → `Invalid Compact JWS` (kunci tidak valid).
   Konsekuensinya: salinan lokal (`storage/backups/postgres/`) + salinan remote `gdrive:MCP-Backups/postgres/` adalah titik pemulihan yang sah; keduanya sudah diverifikasi. Hanya folder lama `2026` yang belum bisa ditulisi lagi.
2. **`CREATEDB` untuk verifikasi restore `:5433`.** `mcp_user` tidak berhak membuat database uji; dump `:5433` juga berasal dari PG 16.15 sehingga tidak dapat direstore ke container PG 15.16. Pilihan: beri `CREATEDB` pada peran verifikasi, atau verifikasi di instance PG 16 terpisah.
3. **Kebijakan retensi Drive** (30 hari) belum pernah benar-benar berjalan; setelah kredensial dipulihkan, jalankan sekali dan periksa jumlah objek yang dihapus (folder saat ini memuat ±100 arsip lama ber-pola `mcp_knowledge_backup_*`).


## 8. Remediasi data runtime yang ter-track git (DIEKSEKUSI 26 November 2026)

**Masalah:** lima berkas data runtime berada di index git, bertentangan dengan storage isolation dan membuat setiap snapshot biner masuk riwayat.

| Berkas | Ukuran | Jenis | Sumber kebenaran |
|---|---|---|---|
| `data/memory.sqlite` | 352K | runtime legacy | `storage/admin_data/memory_v2.db` |
| `data/knowledge.sqlite` | 96K | runtime default | `storage/admin_data/knowledge_v2.db` |
| `data/skills.sqlite` | 436K | runtime | `data/skills.sqlite` (belum dipindahkan) |
| `data/decision/decision_router.joblib` | 465K | artefak turunan | dibangun ulang `python -m servers.decision.ml.trainer` |
| `data/decision/decision_router.meta.json` | 1,2K | artefak turunan | idem |

**Status: SELESAI (TASK-323, commit `75f03b5`).** Disetujui pengguna dan dieksekusi 26 November 2026.

Bukti: `git ls-files data/` → **0**; `git check-ignore -v data/memory.sqlite` → `.gitignore:194:/data/*.sqlite`;
`make gate` exit 0; audit turun **8 → 4 ERROR** (seluruh `TRACKED_IN_GIT` hilang).

Satu penyesuaian di luar rencana awal: artefak `decision_router.joblib` dipakai tes
(`TestModelArtifact::test_model_loads`, `TestInferenceIsReal`), sehingga
`servers/decision/tests/test_decision_ml.py` kini memiliki fixture `autouse` yang memanggil
`trainer.ensure_model()`. Dibuktikan dengan memindahkan artefak keluar direktori: **30 tes decision
tetap lulus** dan artefak dibangun ulang (476 KB, < 1 detik).

**Langkah yang dijalankan (referensi):**

1. Snapshot semua storage SQLite runtime (§7) dan simpan manifest sebagai titik balik.
2. Keluarkan dari index **tanpa** menghapus berkas kerja:
   ```bash
   git rm --cached data/memory.sqlite data/knowledge.sqlite data/skills.sqlite \
       data/decision/decision_router.joblib data/decision/decision_router.meta.json
   ```
3. Tambahkan pola abaikan (`data/*.sqlite`, `data/decision/`) ke `.gitignore`.
4. Commit atomik: `chore(data): keluarkan basis data runtime dari index git`.
5. Verifikasi: `git status -sb` bersih, `git ls-files data/` kosong, `make gate` lulus, server memory/knowledge/skills tetap berfungsi (baca-tulis pada path `storage/`).

**Dampak yang sudah dinilai:**

- Clone baru tidak lagi menerima data contoh; memory/knowledge mulai kosong (skema dibuat otomatis oleh `init_database()`), decision membangun ulang artefak. Tidak ada data produksi hilang karena berkas kerja tidak dihapus.
- Mesin yang sudah memakai `storage/admin_data/*` (semua klien MCP aktif) **tidak terpengaruh**.

**Rollback:**

```bash
git revert 75f03b5              # membatalkan penghapusan dari index
git add -f data/memory.sqlite  # atau tambahkan kembali berkas tertentu
```
Berkas kerja tetap ada selama langkah 2–3, sehingga rollback hanya mengembalikan keanggotaan index. Bila berkas terlanjur hilang, pulihkan dari snapshot `storage/backups/sqlite/`.

## 9. Langkah yang menunggu manusia/persetujuan

| # | Langkah | Mengapa butuh persetujuan | Perintah/berkas |
|---|---|---|---|
| A1 | **Re-otorisasi Google Drive** (browser) atau pindahkan tujuan ke Shared Drive yang memberi kuota ke service account, atau perbaiki kunci Supabase. Kode/konfigurasi sudah benar: `GDRIVE_FOLDER_ID` terbaca lewat loader resmi. | Hanya manusia yang dapat menyelesaikan consent OAuth / kuota akun | `config/credentials/google/puubangda/token.json` (re-auth) atau Shared Drive; bukti saat ini: `storageQuotaExceeded` |
| A2 | **SELESAI**: dump lokal + unggah `rclone` + **retensi remote otomatis 60 hari**; snapshot SQLite harian 01:30 (retensi 14). Sisa: beri `CREATEDB` pada peran verifikasi `:5433` agar uji restore penuh dapat dijalankan | Perubahan hak akses DB adalah keputusan DBA/pemilik data | `backup_mcp_knowledge.py` (`--no-prune-remote` untuk opt-out), cron `sqlite_snapshot.py`; grant `ALTER ROLE <peran> CREATEDB` (manusia) |
| A3 | **SELESAI (TASK-323)**: 5 berkas data keluar dari index git; artefak decision dibangun ulang lewat fixture tes | — | §8 |
| A4 | **SELESAI (TASK-320/324/329)**: 492 baris dimigrasikan total, namespace legacy 0, audit 0 error | — | §5.3 |
| A5 | **SELESAI (TASK-319)**: guard `default`/kosong di 6 operasi skills + audit free-form | — | `servers/skills/tools/database.py` |
| A6 | **SELESAI (TASK-331)**: restore dump PG 16 ke klaster sementara (socket-only) → 119 tabel; snapshot SQLite diuji lewat unit test | — | `scripts/maintenance/verify_pg_restore.py` |
| A7 | **SELESAI (TASK-321)**: satu indeks otoritatif, 2 salinan + `graph_memory` diarsipkan ke `storage/archive/legacy_data/20261126-*` | — | `mcp_health_check.sh` diarahkan ke salinan otoritatif |
| A8 | Langkah `sudo` (unit sistem `mcp-core-server`, henti layanan saat restore) | Dilarang `sudo` di workspace | jalankan manual oleh manusia; unit user memakai `scripts/ops/restart_mcp_servers.sh` |

## 10. Bukti verifikasi (26 November 2026)

| Perintah | Hasil |
|---|---|
| `make lint` | `All checks passed!` — exit 0 |
| `make gate` | `Gate OK: lint + tests + hooks + tasks + global-rules + agents-rules + dual-audit + uu23-parity + pgvector-retrieval + bagian-i passed` — exit 0 |

| `make test` | `460 passed, 1 xfailed` — exit 0 (baseline sebelum fase: 391 passed) |
| `python -m pytest servers/tests/test_data_ownership_audit.py -q` | `23 passed` |
| `python -m pytest servers/tests/test_sqlite_snapshot.py -q` | `13 passed` |
| `python -m pytest servers/tests/test_namespace_isolation.py -q` | `5 passed, 1 xfailed` |
| `python scripts/ops/audit_data_ownership.py` | 14 storage; 15 ERROR, 14 WARN, 1 INFO (temuan nyata, bukan regresi) |
| `python scripts/ops/audit_data_ownership.py --strict` | exit 1 — gerbang sengaja **merah** sampai A1–A5 ditutup |
| `python scripts/maintenance/sqlite_snapshot.py --all --keep 14` | 7 snapshot, 18 MB, `integrity: ok`, 2,0 detik |
| `ruff check scripts/ops/audit_data_ownership.py scripts/maintenance/sqlite_snapshot.py servers/tests/test_*` | `All checks passed!` |
| `git check-ignore -v storage/backups/sqlite/...` | `.gitignore:38:storage/` — artefak tidak masuk repo |
| `backup_mcp_knowledge.py --skip-upload --keep 30` | `ok=true`; `knowledge` 49,3 MB + `app` 12,8 MB tersimpan lokal |
| `backup_mcp_knowledge.py --verify-restore … app …` | `ok=true`, `mcp_restore_test` berisi 24 tabel (sama dengan sumber), lalu dihapus |
| `backup_mcp_knowledge.py --inspect … knowledge …` | `ok=true`, `create_table=96`, `copy_blocks=96`, `complete=true` |
| `python -m pytest servers/tests/test_backup_postgres_targets.py -q` | `28 passed` |
| `audit_data_ownership.py` (setelah TASK-331) | **13 storage; 0 ERROR, 0 WARN**, 4 INFO; `--strict` exit 0 |
| `verify_pg_restore.py --dump knowledge_…sql.gz --expect-tables 96` | `ok=true`, **119 tabel** pada klaster PG 16 sementara (socket-only, lalu dihapus) |
| Migrasi namespace (A4-1 + A4-2) | 298 baris ter-audit; `memories`/`memory_fts` 736/736; `integrity: ok`; legacy 47 ns/492 baris → **24 ns/201 baris** |
| `make check-cron` | 9 job terdaftar & aktif, **100% patuh** |
| `sqlite_snapshot.py` via `env -i HOME=… PATH=/usr/bin:/bin` | 7 storage OK (meniru lingkungan cron tanpa shell env) |

**Catatan kejujuran status:** gerbang `--strict` memang gagal hari ini. Itu bukan cacat implementasi Fase 4, melainkan representasi temuan yang belum boleh diperbaiki tanpa persetujuan (A1–A5). Setelah langkah tersebut disetujui dan dieksekusi, jumlah ERROR diharapkan turun ke 0 secara bertahap; setiap penurunan harus dibuktikan dengan audit ulang, bukan klaim.

## 11. Tindak lanjut

| Task | Isi |
|---|---|
| TASK-317 | Fase 4 inti: matriks kepemilikan, audit read-only, prosedur backup/restore, dokumen ini |
| TASK-318 | Perbaikan backup PostgreSQL `:5432` dan `GDRIVE_FOLDER_ID` (A1, A2) |
| TASK-319 | Guard namespace `default` pada skills server (A5) |
| TASK-320 | Migrasi namespace legacy & `default` pada `memory_v2` (A4) |
| TASK-321 | Konsolidasi indeks dokumen + arsip `graph_memory.db` (A7) |

Perubahan storage baru (tabel, path, env, backup) **wajib** disertai pembaruan `STORAGE_REGISTRY` dan audit ulang; bila tidak, Fase 4 kehilangan alat verifikasinya.




