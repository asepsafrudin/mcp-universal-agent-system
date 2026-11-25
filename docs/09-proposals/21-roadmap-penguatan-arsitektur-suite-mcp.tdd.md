# Bukti TDD — Fase 3: Reliabilitas dan Observabilitas

> **Status: FINAL (25 November 2026).** Semua kriteria fase ini terverifikasi melalui tes, lint, dan pemeriksaan operasional. Residual yang tersisa bersifat pra-Fase 3 dan sudah ditutup melalui TASK-314/315/316.

## Cakupan dan keputusan

User journey: pemanggil mengirim request ke server MCP, request dapat ditelusuri lewat downstream dengan ID yang tervalidasi, readiness hanya bergantung pada dependensi keras, dan operasi gagal tidak diulang kecuali metadata tool secara eksplisit menyatakan idempoten.

Keputusan pengguna: log JSON tanpa endpoint metrics/dependensi baru; readiness mengikuti dependensi keras manifest; retry dan fallback hanya untuk tool yang ditandai idempoten.

## Bukti RED/GREEN

| Perilaku | Bukti RED | Bukti GREEN | Jaminan |
|---|---|---|---|
| Request ID tervalidasi, masuk ke event request/tool, dan diteruskan ke downstream | Checkpoint tes `5701184`; sebelum implementasi, 19 tes Fase 3 gagal pada readiness, metadata, dan korelasi | `python -m pytest servers/tests/test_observability.py servers/orchestrator/tests/test_orchestrator.py servers/tests/security/test_phase1_core_boundary.py -q` — 116 passed | ID invalid diganti UUID; event JSON mencatat status/durasi tanpa payload/error; header ID sampai pada lookup metadata dan pemanggilan tool downstream |
| Liveness dan readiness dibedakan pada semua entrypoint HTTP | Tes route health gagal sebelum helper bersama ditambahkan | Perintah targeted di atas — 116 passed; `make test` — 376 passed | `/health/live` tetap sehat saat dependency gagal; `/health/ready` memberi 503; Orchestrator hanya memeriksa `config.PLANNING_DEPENDENCY` |
| Tool memiliki metadata idempotensi dengan default aman | Tes metadata gagal sebelum field ditambahkan | Perintah targeted di atas — 116 passed | Metadata default `false`; hanya operasi baca file yang ditandai `true` |
| Retry/fallback hanya memutar ulang operasi idempoten | Tes retry-safe gagal sebelum executor menggunakan metadata; checkpoint tes `5701184` | Perintah targeted di atas — 116 passed | Tool non-idempoten dicoba sekali; kegagalan/missing metadata fail-closed; fallback mensyaratkan metadata idempoten pada server fallback |

Checkpoint implementasi GREEN setelah tes dan lint: dicatat pada commit implementasi Fase 3.

## Peninjauan lanjutan — celah yang ditemukan

Peninjauan ulang pada sesi lanjutan membandingkan implementasi dengan kondisi runtime nyata. Empat celah ditemukan; tidak ada fitur Fase 3 yang ditulis ulang.

| Celah | Bukti sebelum perbaikan | Perbaikan |
|---|---|---|
| `mcp_health_check.sh` tidak memakai loader resmi sehingga berhenti sebelum cek health/readiness | Skrip mencetak `FATAL: SYS_DB_USER not set` lalu `exit 1`; `scripts.load_env.load_env()` ternyata menyediakan `SYS_DB_USER`, `SYS_DB_PASS`, `POSTGRES_USER`, `POSTGRES_PASSWORD` (diperiksa sebagai boolean, tanpa mencetak nilai) | Skrip v2.5 menghidrasi environment lewat loader resmi; kredensial yang tidak tersedia menjadi `SKIP` + warning; ditambahkan probe `/health/live` dan `/health/ready` per port manifest |
| `_ready()` tidak menangani exception probe | Exception pada `readiness_check` diteruskan ke framework (HTTP 500 + traceback) | `503 {"status":"not_ready","reason":"readiness_check_failed"}`, detail exception hanya di log |
| Timeout downstream tidak eksplisit | `call_tool`/`health` memetakan semua kegagalan transport ke `network_error` | `httpx.TimeoutException` → `error_code="timeout"` |
| Alat ops resmi tidak membedakan hidup vs siap | `probe_health` hanya memanggil `/health` | `probe_readiness` + kolom `READY` dan field `ready`/`not_ready`/`readiness_unknown`; `n/a` dipakai bila endpoint belum ada |

## Bukti RED/GREEN peninjauan lanjutan

| Perilaku | Bukti RED | Bukti GREEN |
|---|---|---|
| Exception readiness menjadi status eksplisit tanpa kebocoran | `test_readiness_check_exception_is_reported_as_not_ready` gagal (`KeyError: 'reason'`) | Lulus |
| Klien browser dapat membaca `X-Request-ID` | `test_cors_exposes_request_id_header` gagal (header expose kosong) | Lulus |
| Timeout downstream eksplisit | `test_downstream_timeout_is_reported_explicitly` dan `test_health_probe_timeout_is_reported_explicitly` gagal (`network_error`, `KeyError: 'error_code'`) | Lulus |
| Alat ops membedakan readiness | `6` tes `servers/tests/test_ops_status_probe.py` gagal (`probe_readiness` belum ada) | Lulus |

Perintah RED: `.venv/bin/python -m pytest -q servers/tests/test_observability.py servers/tests/test_ops_status_probe.py servers/orchestrator/tests/test_orchestrator.py` → `10 failed, 30 passed`.

## Validasi akhir

- `.venv/bin/python -m pytest -q servers/tests/test_observability.py servers/tests/test_ops_status_probe.py servers/orchestrator/tests/test_orchestrator.py servers/tests/security/test_phase1_core_boundary.py` — `128 passed`.
- `make test` — `388 passed`, 9 warning deprecation dari dependensi/kode yang sudah ada.
- `make lint` — lulus.
- Lint terarah untuk berkas yang disentuh (termasuk `scripts/ops/mcp_servers.py`) — lulus; `bash -n scripts/ops/mcp_health_check.sh` — lulus.
- Coverage terarah pada modul yang disentuh — 70% total; executor 98%, base 79%, client 61%, main 46%, security primitives 68%. Angka modul gabungan dipengaruhi fungsi lama di berkas luas yang tidak menjadi sasaran fase ini; coverage global 80% tidak dibuktikan dan tidak dikejar dengan tes kode lama.

## Verifikasi operasional (hasil aktual)

- `bash scripts/ops/mcp_health_check.sh` — **berjalan sampai selesai** (sebelumnya berhenti fatal). Loader resmi memuat 8 variabel tanpa mencetak nilai; PostgreSQL 5432/5433 menerima koneksi; database `mcp` dan `mcp_knowledge` terhubung; Redis merespons; LTM/pgvector `HEALTHY`.
- Sebelum restart, `4/11` server menjawab `/health` (core, office, ula, legal) tetapi **semua 404** pada `/health/live` dan `/health/ready` karena proses berjalan dimuat sebelum commit `3a985c2`.
- `scripts/ops/restart_mcp_servers.sh` (baru) memilih jalur restart sesuai pengelola: pidfile → `mcp_servers.py restart`; unit `systemd --user` → `systemctl --user restart`; unit system → dilaporkan manual (butuh `sudo`, dilarang di workspace). `mcp_servers.py restart` tidak dipakai untuk proses systemd tanpa pidfile karena menolak dengan "port already in use".
- `bash scripts/ops/restart_mcp_servers.sh office ula legal` → ketiganya **`OK (live 200, ready 200)`**. Setelah unit system `core` di-restart manual oleh pengguna (`sudo systemctl restart mcp-core-server.service`), `core` juga **`live 200, ready 200`**.
- Setelah Decision (`:8009`) dan Orchestrator (`:8010`) dijalankan: `6/11 healthy, 6/11 ready`; `/health/ready` Orchestrator → `200 {"status":"ready","server":"orchestrator"}`.
- **Perbaikan perataan kolom `status`**: padding dilakukan pada teks polos sebelum pewarnaan ANSI. Sebelumnya escape code ikut dihitung sehingga kolom menempel (`ready12/12`, `n/a-`); sesudahnya kolom `HEALTH`/`READY`/`TOOLS` konsisten pada TTY maupun non-TTY. Bukti RED: 2 tes baru gagal; GREEN: `8 passed` pada `test_ops_status_probe.py`, `128 passed` terarah.
- **Uji kegagalan dependensi keras pada layanan berjalan (bukti terakhir)**: `mcp_servers.py stop decision` → `GET :8010/health/ready` menghasilkan **`503 {"status":"not_ready","server":"orchestrator"}`**, sedangkan `/health/live` tetap `200`. Setelah `mcp_servers.py start decision`, readiness kembali `200 {"status":"ready","server":"orchestrator"}`. Ini membuktikan liveness ≠ readiness pada layanan nyata dan dependensi keras diambil dari manifest.
- Status akhir: `python3 scripts/ops/mcp_servers.py status` → `6/11 healthy, 6/11 ready`; `mcp_health_check.sh` → **3 error / 8 warning** (semua error tersisa bersifat pra-Fase 3: SSE `:8000`, workspace hygiene, port registry).
- Propagasi request ID terverifikasi pada **keempat** layanan berjalan: `GET /health/live` dengan `X-Request-ID: phase3-final-<ts>-<port>` mengembalikan header identik di `:8002`, `:8017`, `:8018`, `:8019`, dan journal mencatat event JSON, mis. `{"event":"http_request","request_id":"phase3-final-1795621551-8002","server":"core","method":"GET","path":"/health/live","status_code":200,"duration_ms":3.55}`.
- `python3 scripts/ops/mcp_servers.py status` menandai `core/office/legal/ula` = `ready`; `health` JSON: `ready: 4`, `not_ready: []`, `readiness_unknown: []`.
- Verifikasi in-process (tanpa menyentuh layanan): ke-11 modul `servers.*.main` diimpor dan tabel route-nya diperiksa — semuanya memuat `/health`, `/health/live`, dan `/health/ready`.

## Temuan bind `core` — SELESAI (guard + unit loopback terverifikasi)

- **Akar masalah:** unit `mcp-core-server.service` menjalankan uvicorn dengan `--host 0.0.0.0` tanpa `MCP_BIND_HOST`; helper hardening hanya membaca env (default `127.0.0.1`) sehingga menilai proses sebagai loopback. Bukti lama: `0.0.0.0:8002`; `GET /tools` tanpa token → `200`; `POST /tools/call` tanpa token → `422`.
- **Perbaikan kode:** `effective_bind_host()` membaca `MCP_BIND_HOST` (otoritatif) lalu argumen uvicorn (`--host`/`--host=`), dan mencatat sumbernya. Import `servers.core.main` dengan `--host 0.0.0.0` tanpa token kini gagal keras: `RuntimeError: MCP_API_TOKEN is required when MCP_BIND_HOST is non-loopback`.
- **Perbaikan unit (dijalankan manusia dengan `sudo`):** `--host 0.0.0.0 --port 8002` → `--host 127.0.0.1 --port 8002`, lalu `daemon-reload` + `restart`.
- **Bukti penutupan (25 Nov 2026, 23:04):**
  - `ss -ltnp | grep ':8002'` → `127.0.0.1:8002` (pid 456931); tidak ada listener `0.0.0.0:8002`.
  - `GET /health/live` → `200`, `GET /health/ready` → `200 {"status":"ready","server":"core"}`.
  - `GET /tools` tanpa token → `200` dan `POST /tools/call` tanpa token → `422`: sesuai kebijakan loopback (token tetap opsional pada bind lokal).
  - `X-Request-ID` di-echo identik dan journal mencatat `{"event":"http_request","request_id":"...","server":"core","path":"/health/live","status_code":200}`.
  - Journal startup memuat baris guard: `[core] bind host 127.0.0.1 dibaca dari argumen uvicorn (MCP_BIND_HOST tidak diset)` — membuktikan kode baru termuat pada proses berjalan.
- **Catatan perilaku:** bila kelak unit dikembalikan ke bind jaringan tanpa token/`MCP_ALLOWED_HOSTS`, proses akan menolak start (fail-closed) sampai autentikasi dikonfigurasi.

## Peninjauan lanjutan — A1/A2 (TASK-318, 26 November 2026)

Akar masalah A1 bukan sekadar secret hilang: skrip backup memakai `load_dotenv("<repo>/.env")` padahal tidak ada `.env` di root, sementara `GDRIVE_FOLDER_ID` sudah tersedia di `config/env/.env.integrations`. A2 tidak punya target untuk basis data aplikasi `mcp` (`:5432`).

| Perilaku | Bukti RED | Bukti GREEN | Jaminan |
|---|---|---|---|
| Skrip memakai loader resmi, bukan `.env` root | `pytest servers/tests/test_backup_postgres_targets.py` → **11 failed** (modul belum punya kontrak) | `22 passed` | `test_loader_resmi_dipakai_bukan_dotenv_root` |
| Dua target default (`:5433` host, `:5432` docker) | idem | `22 passed` | `test_dua_target_default_dengan_mode_berbeda` |
| Password tidak pernah di argv | idem | `22 passed` | `test_komando_host_tidak_membawa_password_di_argv` |
| User container dibaca, bukan ditebak | dump `app` gagal `role "root" does not exist` | `22 passed` | `test_user_docker_diambil_dari_env_container` |
| Restore tidak mengirim byte gzip ke psql | `--verify-restore` gagal `invalid byte sequence ... 0x8b` | `22 passed` | `test_ekstraksi_gzip_menghasilkan_sql_teks` |
| Integritas dump dapat diperiksa tanpa DB | idem | `22 passed` | `test_inspect_dump_mendeteksi_kelengkapan_dan_objek` |
| Retensi lokal & nama berkas per-target | idem | `22 passed` | `test_retensi_lokal_menyisakan_n_terbaru`, `test_nama_berkas_memuat_target_agar_retensi_drive_tidak_tumpang_tindih` |

**Bukti eksekusi:** dump `knowledge` 51.729.646 B dan `app` 13.383.843 B; `--verify-restore app` → `mcp_restore_test` 24 tabel (sama dengan sumber) lalu dihapus; `--inspect knowledge` → `create_table=96`, `copy_blocks=96`, `complete=true`; audit turun 15 → **14 ERROR** (`NO_BACKUP_COVERAGE` PostgreSQL hilang).

### Unggah remote — diselesaikan lewat backend `rclone`

Google API terblokir kuota/kredensial, tetapi mesin ini memiliki remote `rclone` sehat (`gdrive:`, 4,8 TiB bebas). Backend unggah dibuat dapat dipilih; `rclone` menjadi default saat tersedia.

| Perilaku | Bukti RED | Bukti GREEN |
|---|---|---|
| Backend dipilih otomatis (`rclone` bila ada), dapat dipaksa lewat env/CLI | 6 tes gagal sebelum implementasi | `servers/tests/test_backup_postgres_targets.py` → **28 passed** |
| `rclone copyto` membentuk argv yang benar | idem | `test_upload_rclone_memakai_copyto` |
| Retensi remote memakai `--min-age` + `--include` per target dan aman secara default | idem | `test_prune_rclone_memakai_min_age_dan_include`; `--prune-remote` default mati |
| Tujuan remote dapat dikonfigurasi tanpa rahasia di kode | idem | `test_remote_spec_default_dan_override` |

**Bukti eksekusi:** `--keep 30 --json` → `ok=true`, `upload=ok`, `backend=rclone`; remote berisi `knowledge_mcp_knowledge_20261125T182019Z.sql.gz` (51.730.143 B) dan `app_mcp_20261125T182044Z.sql.gz` (13.383.844 B), ukuran byte identik dengan lokal (`rclone lsf --format ps`).

### Retensi otomatis 60 hari dan penjadwalan snapshot SQLite

| Perilaku | Bukti RED | Bukti GREEN |
|---|---|---|
| Retensi default 60 hari (bukan 30) | 4 tes retensi gagal sebelum implementasi | `servers/tests/test_backup_postgres_targets.py` → 32 passed; `test_retensi_default_60_hari` |
| Prune otomatis setelah unggah berhasil | idem | `test_prune_otomatis_setelah_upload_berhasil` (dipanggil `(60, False)` per target) |
| Dapat dimatikan dan dapat dipratinjau | idem | `test_no_prune_remote_mematikan_prune`, `test_prune_preview_tidak_menghapus` |
| Cakupan `automated` wajib punya snapshot segar (SQLite saja) | `test_cakupan_automated_tanpa_snapshot_hanya_peringatan` gagal | `servers/tests/test_data_ownership_audit.py` → 25 passed |
| Penjadwalan patuh registry | — | `make check-cron` → 9 job, **100% patuh** |

**Bukti operasional:** cron `30 1 * * *` (log `logs/sqlite_snapshot.log`) menjalankan `sqlite_snapshot.py --all --keep 14`; diuji dengan `env -i HOME=/home/aseps PATH=/usr/bin:/bin` (meniru cron tanpa shell env) → 7 storage OK. Audit turun **15 → 14 → 13 → 8 ERROR**; lima `NO_BACKUP_COVERAGE` SQLite hilang.

### A3 — data runtime keluar dari index git (TASK-323)

| Perilaku | Bukti |
|---|---|
| Lima berkas data tidak lagi di-track | `git ls-files data/` → `0`; `git check-ignore -v data/memory.sqlite` → `.gitignore:194:/data/*.sqlite` |
| Berkas kerja tidak dihapus | `ls data/` masih memuat `memory.sqlite`, `knowledge.sqlite`, `skills.sqlite`, `decision/` |
| Clone baru tetap hijau tanpa artefak model | artefak dipindahkan keluar direktori → `pytest servers/decision/tests/test_decision_ml.py` → **30 passed**, artefak dibangun ulang 476 KB |
| Gate tetap lulus | `make gate` exit 0 |
| Error audit turun | **8 → 4** (`TRACKED_IN_GIT` = 0) |

### A4-1 — namespace `default` dimigrasikan (TASK-320)

| Perilaku | Bukti RED | Bukti GREEN |
|---|---|---|
| Migrasi punya dry-run yang tidak menulis | 11 tes gagal sebelum modul ada | `servers/tests/test_memory_namespace_migration.py` → **11 passed** |
| `memories` dan `memory_fts` diperbarui bersama | idem | `test_apply_memindahkan_memories_dan_fts` |
| Jejak audit per baris | idem | `test_apply_mencatat_audit_per_baris` |
| Rollback presisi | idem | `test_rollback_mengembalikan_namespace_dan_fts` |
| Namespace tujuan tidak sah ditolak | idem | `test_target_terlarang_tidak_boleh_dijadikan_tujuan`, parameterisasi pasangan tidak sah |

**Eksekusi produksi (disetujui, lingkup A4-1):** dry-run `eligible=7`, `fts_rows=7`, total 736; `--apply` → `moved=7`, `fts_moved=7`, `remaining_source=0`, `target_after=10`, total `736→736`, `integrity=ok`, audit 7 baris. Verifikasi independen: `memories.default=0`, `memory_fts.default=0`, `list_memories("puu:dokumen:verifikator")=10`, `default` ditolak modul. **Audit 4 → 3 ERROR**.

### A4-2 fase 1–2 — korespondensi & infra (TASK-320)

Dasar: registry kanonik `services/ai-orchestrator/memory/namespace_map.py` (korespondensi/koordinator → `puu:surat:koordinator`) dan pemindaian rujukan kode per namespace (33 ns dirujuk kode, 14 ns tanpa rujukan).

| Grup | Namespace | Baris | Tujuan | Hasil |
|---|---|---|---|---|
| Korespondensi | 3 | 81 | `puu:surat:koordinator` | `total=736`, `integrity=ok` |
| Infra | 19 | 210 | `shared_tech` | `total=736`, `integrity=ok` |

Bukti akhir: `memories`/`memory_fts` **736/736**; `shared_tech` 12 → **222**; `puu:surat:koordinator` 0 → **81**; audit **298** baris; legacy 47 ns/492 baris → **24 ns/201 baris**; audit tetap **3 ERROR** (semua `DEFAULT_PATH_OUTSIDE_STORAGE`).

Dua namespace **tidak** dimigrasikan karena masih ditulis kode hidup — `bot:satria:memory` (90) lewat `namespace_map.py` dan `antigravity` (30) lewat default parameter `tool_bindings.py`; migrasi tanpa mengubah penulis akan memecah data (TASK-324). Sisa 81 baris domain menunggu peta kepemilikan (A4-3).

Temuan tambahan: registry kanonik memakai prefiks ketiga `ghs:` (`ghs:komunitas:hasanah`) sehingga audit diperluas dan diberi tes regresi (`test_namespace_ghs_diakui_sebagai_konvensi`).


**Penghalang tersisa:** menulis ke folder lama `2026` milik `puu.bangda@gmail.com` (OAuth `invalid_grant`, SA tanpa kuota, Supabase `Invalid Compact JWS`) dan `CREATEDB` untuk restore penuh `:5433`. Salinan lokal + remote `gdrive:MCP-Backups/postgres` + snapshot SQLite harian adalah titik pemulihan yang sah dan sudah diuji.

## Batas dan tindak lanjut

- Tidak ada endpoint metrics atau dependency observability baru; tidak ada perubahan database, port, atau deployment.
- Tidak ada pengujian dengan layanan downstream production; retry/fallback dan metadata idempotensi tetap diuji dengan test doubles.
- **Semua kriteria readiness Fase 3 sudah terverifikasi**, termasuk pembedaan liveness vs readiness saat dependensi keras mati (`503` dari Orchestrator ketika Decision dihentikan, kembali `200` setelah Decision hidup).
- Catatan runtime yang tersisa (bukan cacat Fase 3): bila `SYS_DB_*`/`POSTGRES_*` tidak tersedia, biarkan `SKIP` + warning tampil; jangan mengisi nilai karangan atau mengubah berkas rahasia.
- Tiga kegagalan pra-Fase 3 sudah **ditutup** melalui `TASK-314` (SSE `:8000` RETIRED), `TASK-315` (symlink + klaim stale), dan `TASK-316` (port registry) — ketiganya berstatus COMPLETED.
- Sisa pembersihan unit terpasang **selesai** (25 Nov 2026): `whatsapp-briefing.service` identik dengan repo, `mcp-telegram-bot.service` dan `extractor-scheduler.service` diarsipkan ke `storage/archive/systemd/`, `mcp-reembed.service` memakai `PYTHONPATH=/home/aseps/MCP` dengan timer `disabled`. Tidak ada direktif unit yang menunjuk `mcp-unified` selain unit legacy itu sendiri.
- Bind `core` sudah ditutup: guard `effective_bind_host` aktif dan unit kini `127.0.0.1:8002` (tanpa listener `0.0.0.0`).

---

# Bukti TDD — Fase 4: Kepemilikan dan Siklus Hidup Data

> **Status: SELESAI untuk lingkup dokumen + alat + prosedur (26 November 2026).** Tidak ada migrasi data, DDL/DML produksi, atau perubahan runtime layanan. Temuan basi data didelegasikan ke TASK-318…321 dan menunggu persetujuan eksekusi terpisah.

## Cakupan dan keputusan

User journey: operator/agen dapat membuktikan siapa pemilik setiap storage, di mana datanya berada, bagaimana melindunginya, dan bagaimana mengubah skemanya tanpa kehilangan kemampuan rollback.

Keputusan yang diambil:

- Matriks kepemilikan dinyatakan sebagai **data terstruktur** (`STORAGE_REGISTRY` di `scripts/ops/audit_data_ownership.py`), bukan tabel prosa, agar dapat diverifikasi mesin dan tidak bisa basi diam-diam.
- Audit bersifat **read-only** dan punya mode `--strict`; gerbang sengaja dibiarkan **merah** selama temuan nyata belum diperbaiki (tidak ada pelunakan severity untuk membuat gate hijau).
- Backup SQLite dibuat sebagai **prosedur on-demand** memakai `sqlite3.Connection.backup`, tanpa cron/unit baru (batas keras fase).
- Uji restore selalu ke berkas `*_restore_test`; uji restore atas data nyata tetap menunggu persetujuan (A6).

## Bukti RED/GREEN

| Perilaku | Bukti RED | Bukti GREEN | Jaminan |
|---|---|---|---|
| Setiap storage punya pemilik server yang ada di manifest dan pemilik skema yang benar-benar ada | `pytest servers/tests/test_data_ownership_audit.py -q` → **19 failed** (modul belum ada) | `22 passed` | `OWNER_NOT_IN_MANIFEST` dan `SCHEMA_OWNER_MISSING` (ERROR untuk runtime) |
| Path default runtime tidak boleh di luar `storage/` | idem (RED) | `21 passed` | `DEFAULT_PATH_OUTSIDE_STORAGE` |
| Data runtime yang di-track git terdeteksi | idem (RED) | `21 passed` | `TRACKED_IN_GIT` (runtime/artefak/legacy) |
| Namespace `default` = ERROR, namespace legacy = WARN | idem (RED) | `21 passed` | `FORBIDDEN_NAMESPACE` vs `LEGACY_NAMESPACE` |
| Storage runtime tanpa cakupan backup = ERROR; prosedur tanpa snapshot = WARN | idem (RED) | `21 passed` | `NO_BACKUP_COVERAGE`, `SNAPSHOT_STALE` |
| Nilai env/DSN tidak pernah tercetak | idem (RED) | `21 passed` (`test_nilai_env_tidak_pernah_dicetak`) | Laporan hanya memuat boolean `env_configured` |
| Snapshot konsisten + manifest SHA-256 tanpa mengubah sumber | `pytest servers/tests/test_sqlite_snapshot.py -q` → **13 failed** (modul belum ada) | `13 passed` | `test_snapshot_tidak_mengubah_sumber`, `test_snapshot_menghasilkan_gzip_dan_manifest` |
| Retensi snapshot deterministik | idem (RED) | `13 passed` | `test_retensi_menyisakan_n_snapshot_terbaru`; `keep <= 0` → `ValueError` |
| Uji restore menolak gzip rusak/bukan SQLite dan hanya menulis `*_restore_test` | idem (RED) | `13 passed` | `gzip_atau_io_gagal`, `sqlite_tidak_terbaca`, `snapshot_tidak_ada` |
| Batas namespace/tenant terbukti lewat uji akses | modul tes baru, 3 tes gagal pada bentuk respons (`total` vs `count`) sebelum disesuaikan ke kontrak nyata | `5 passed, 1 xfailed` | Memory menolak `default`; knowledge terisolasi per `project`; celah skills didokumentasikan |

## Bukti operasional (26 November 2026)

- `make lint` → `All checks passed!` (exit 0).
- `make test` → **466 passed, 1 xfailed** (exit 0); baseline sebelum fase 391 passed. Penambahan: 23 tes audit + 13 tes snapshot + 6 tes isolasi (1 `xfail` ketat) + 28 tes backup PostgreSQL (A1/A2).
- `python3 scripts/ops/audit_data_ownership.py` → 14 storage, **15 ERROR**, 14 WARN, 1 INFO. Temuan ERROR: 4× `TRACKED_IN_GIT`, 3× `DEFAULT_PATH_OUTSIDE_STORAGE`, 6× `NO_BACKUP_COVERAGE`, 1× `FORBIDDEN_NAMESPACE` (`memory_v2`, `default`=7), 1× `BACKUP_JOB_FAILING`.
- `python3 scripts/maintenance/sqlite_snapshot.py --all --keep 14` → 7 snapshot (18 MB) dalam 2,0 detik; manifest `memory_v2`: `integrity: "ok"`, `tables: 12`, `sha256: cd9687bf…aaa`.
- Audit ulang setelah snapshot: `SNAPSHOT_STALE` hilang untuk `memory_v2` dan `knowledge_v2` (16 → 14 peringatan).
- `git check-ignore -v storage/backups/sqlite/...` → `.gitignore:38:storage/` (artefak tidak mengotori repo).

## Temuan nyata yang didelegasikan (tidak diperbaiki diam-diam)

| Temuan | Bukti | Tindak lanjut |
|---|---|---|
| Backup harian gagal | `logs/mcp_db_backup.log` 24–25 Nov: `GDRIVE_FOLDER_ID tidak ditemukan di .env` | TASK-318 (butuh pengisian rahasia oleh manusia) |
| Tidak ada backup PostgreSQL `:5432` | `NO_BACKUP_COVERAGE` pada `office_register_pg` | TASK-318 |
| Skills menerima namespace `default` | `xfail(strict=True)` pada `test_skills_belum_menolak_namespace_default` | TASK-319 (menyentuh `servers/skills/**`) |
| 7 baris `default` + 46 namespace legacy | audit `memory_v2` | TASK-320 (DML produksi, butuh persetujuan) |
| 3 salinan indeks dokumen, `graph_memory.db` tanpa pemilik | audit `document_index_*`, `graph_memory` | TASK-321 |
| 5 berkas data runtime di-track git | `TRACKED_IN_GIT` | §8 dokumen 25 (rencana + rollback, butuh persetujuan) |

## Batas dan tindak lanjut

- **Tidak ada** migrasi data, `pg_dump`/`psql`, `ALTER`/`DROP`/`DELETE`/`UPDATE` ke produksi, `sudo`, port baru, cron baru, layanan berbayar, atau dependensi baru.
- Uji restore atas snapshot data nyata **belum** dijalankan (batas keras A6); jalur restore sudah terbukti lewat tes dengan basis data sintetis.
- Gerbang `--strict` sengaja keluar dengan kode 1 sampai temuan A1–A5 ditutup dan dibuktikan dengan audit ulang.
- Perubahan storage baru wajib memperbarui `STORAGE_REGISTRY`; tanpa itu alat verifikasi Fase 4 tidak lagi sahih.

---

# Bukti TDD — Fase 5: Developer Experience dan Gate Kualitas

> **Status: SELESAI (26 November 2026).** Kontrak 11 server teruji pada dua transport, smoke satu jalur tersedia, dan gate memuat drift dokumen + audit storage.

## F5.1 — Matriks kontrak

| Perilaku | Bukti |
|---|---|
| `initialize` + `tools/list` sesuai manifest pada stdio | `pytest servers/tests/test_contract_stdio_matrix.py -q` → **11 passed** |
| `initialize` + `/tools` sesuai manifest pada HTTP/ASGI | `pytest servers/tests/test_contract_http_matrix.py -q` → **11 passed** |
| Tool lintas domain ditolak pada kedua transport | asersi `isError` (stdio) dan `success=false`/4xx (HTTP) di berkas yang sama |
| Gap nyata: `/tools` 0 tanpa lifespan | probe diperbaiki ke `with TestClient(app) as client:`, bukan asersi dilonggarkan |

## F5.2 — Alur developer

| Perilaku | Bukti |
|---|---|
| Rencana dari manifest (bukan daftar hardcoded) | `pytest servers/tests/test_dev_smoke.py -q` → **8 passed** |
| Smoke 11/11 pada stdio + HTTP | `python3 scripts/ops/dev_smoke.py --json` → `ok=true`, total 11 |
| Gap nyata: host `testserver` ditolak (400) | probe menyuntik `MCP_ALLOWED_HOSTS` dan mem-parse body defensif |

## F5.3 — Gate kualitas

| Perilaku | Bukti |
|---|---|
| Drift dokumen vs manifest | `pytest tests/test_docs_manifest_drift.py -q` → **5 passed** (identitas server, jumlah tool, klaim `:8000`) |
| Drift URL orchestrator vs manifest | `test_registry_url_orchestrator_mencakup_semua_server_manifest` (menemukan 4 server hilang dari `_DEFAULTS`) |
| Gate menjalankan drift + audit storage | `make gate` → `Gate OK: ... + docs-drift + storage-audit passed` (exit 0) |
| Lint mengawasi skrip baru | `make lint` → `All checks passed!` termasuk 5 skrip maintenance/ops |

## Integrasi lintas-server

`pytest servers/orchestrator/tests/test_cross_server_wire.py -q` → **6 passed**: jalur `decision (:8009) → office (:8017)` memakai kode klien asli dengan router httpx lokal; metadata idempotensi dibaca dari `GET /tools/<tool>`; server mati → `network_error` (bukan sukses palsu).

**Batas:** seluruh tes Fase 5 berjalan lokal tanpa kredensial; uji jaringan nyata tetap pada `make health`/`mcp_servers.py status`.

---

# Bukti TDD — Penutupan Temuan Fase 4 (TASK-319, TASK-321, TASK-329)

> **Status: SELESAI (26 November 2026).** Tiga temuan yang tersisa ditutup: guard namespace skills, konsolidasi indeks dokumen + arsip data legacy, dan migrasi 81 baris namespace domain.

| Perilaku | Bukti RED | Bukti GREEN |
|---|---|---|
| Skills menolak `default`/kosong pada 6 operasi | `test_skills_menolak_namespace_default`, `..._kosong`, 5 kasus operasi gagal sebelum guard | `pytest servers/tests/test_namespace_isolation.py -q` → **14 passed** |
| Namespace skill diperlakukan free-form, `default` tetap ERROR | 2 tes free-form gagal sebelum field `namespace_free_form` | `pytest servers/tests/test_data_ownership_audit.py -q` → **29 passed** |
| Alat migrasi toleran DB tanpa `memory_fts` | — (berkas legacy `data/memory.sqlite` gagal `no such table: memory_fts`) | `test_apply_bekerja_tanpa_tabel_fts`; migrasi legacy 96 baris berhasil |
| Indeks dokumen satu salinan otoritatif | audit menandai `DUPLICATE_ROLE document-index` | record tunggal `document_index`; audit **13 storage, 0 error**; `mcp_health_check.sh` lulus |
| 81 baris namespace domain berkas aktif | 22 ns / 81 baris legacy | migrasi 22 pasangan; **legacy 0 (0 baris)**; `memories`/`memory_fts` 736/736; audit 499 baris |
| Registry agen konvensi penuh | `satria` → `bot:satria:memory` (sebelumnya) | 30 entri / 14 namespace unik, seluruhnya `puu:*`/`shared_*`/`ghs:*` |

**Bukti agregat:** `audit --strict` exit 0 (13 storage, 0 error, 6 warn, 1 info); `make check-cron` 9 job patuh; health check exit 0; `make test` lihat laporan sesi.

## Penutupan terakhir — verifikasi restore & higiene audit (TASK-331)

| Perilaku | Bukti |
|---|---|
| Dump PostgreSQL 16 dapat direstore penuh | `verify_pg_restore.py --dump knowledge_mcp_knowledge_20261125T190001Z.sql.gz --expect-tables 96` → `ok=true`, **119 tabel**, `mode=temporary_pg16_socket_only` |
| Isolasi ketat | klaster di `storage/temp/pg_restore_verify/`, `initdb --auth=trust`, `-h ''` (tanpa TCP), dihentikan + dihapus pada `finally` |
| Data terarsip tidak lagi menghasilkan warning palsu | `kind="archive"` + tes `test_storage_archive_tidak_memunculkan_warning_siklus_hidup` (30 tes audit GREEN) |
| `DSN_UNCONFIGURED` palsu hilang | `sys.path` root disisipkan sebelum impor `scripts.load_env` |
| Audit bersih | **13 storage, 0 error, 0 peringatan, 4 info**; `--strict` exit 0 |

Diagnosis yang dikoreksi: `storage/databases/ghs_keuangan.db` (0 byte) bukan DB kanonik — `ghs_data.py`
memakai `workspace/ghs-keuangan/storage/ghs_keuangan.db` (58 tabel, 73 warga, 76 users). Salinan orphan
diarsipkan; tidak ada dataset GHS yang hilang (TASK-330 dikoreksi).
