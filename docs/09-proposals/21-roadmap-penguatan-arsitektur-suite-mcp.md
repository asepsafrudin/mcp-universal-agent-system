# Roadmap Penguatan Arsitektur Suite MCP untuk Pengembangan Full-Stack

> **Tanggal:** 25 November 2026
> **Status:** **Fase 0–4 SELESAI (25–26 November 2026)**; **Fase 5 (kontrak, DX, gate) SELESAI 26 November 2026** — 22 tes kontrak, smoke 11/11, gate memuat drift dokumen + audit storage. Sisa Fase 4 bersifat kepemilikan data (81 baris namespace domain → A4-3) dan hak DB (`CREATEDB`), tidak memblokir Fase 5.

> **Ruang lingkup:** Suite MCP kanonik di `servers/`, kontrak antarlayanan, operasi, pengujian, dan pengalaman developer.
> **Batas dokumen:** Ini adalah rencana kerja. Tidak mengubah kode, konfigurasi runtime, database, port, atau layanan.

## 1. Ringkasan

Suite MCP telah memiliki 11 server modular, manifest pusat, runner stdio, deployment systemd/Compose, serta tes konsistensi. Peningkatan yang paling penting berikutnya adalah mengurangi ketidaksinkronan antara dokumentasi dan runtime, menetapkan model operasional yang eksplisit, dan menyatukan kontrak serta kebijakan lintas-server.

Roadmap ini mengusulkan fase berurutan dengan keluaran dan kriteria selesai yang dapat diverifikasi. Tidak ada server, port, teknologi, atau UI baru yang ditambahkan hanya untuk memenuhi roadmap.

## 2. Kondisi Awal dan Temuan

| Area | Bukti saat peninjauan | Dampak |
|---|---|---|
| Arsitektur terdokumentasi | Dokumen awal berbeda dalam status retirement, jumlah server, dan mode operasi. Status monolit kini dinyatakan retirement pending; detail historis ditandai sebagai catatan historis. | Onboarding dan keputusan teknis dapat mengikuti arsitektur yang sudah tidak berlaku. |
| Status suite | [Manifest](../../config/modular-servers.json) mendefinisikan 11 server. Pemeriksaan `python3 scripts/ops/mcp_servers.py status` pada 25 November 2026 melaporkan 4/11 sehat dan keluar dengan status gagal. | Belum jelas server mana yang wajib selalu hidup dan mana yang memang dijalankan on-demand melalui stdio. |
| Registry dan kontrak | [servers/base.py](../../servers/base.py) menggunakan registry global proses; [stdio_runner.py](../../servers/stdio_runner.py) menyajikan tool dari registry tersebut dan mengubah definisi internal ke skema MCP. | Batas isolasi dan kontrak tool perlu dibuktikan untuk penggunaan multi-server dalam satu proses serta semua transport. |
| Kebijakan HTTP | Primitif bersama tersedia di [security_primitives.py](../../servers/security_primitives.py), tetapi penerapannya tidak seragam pada entrypoint server. | Autentikasi, CORS, host, dan perilaku error dapat berbeda antar-domain. |
| Pengujian | [test_modular_manifest.py](../../servers/tests/test_modular_manifest.py) memeriksa konsistensi statis lintas manifest, unit, dan Compose; cakupan kontrak protokol belum menjadi gate seragam bagi seluruh server. | Perubahan transport atau kontrak bisa lolos tanpa uji perilaku ujung-ke-ujung. |

Temuan status adalah snapshot, bukan bukti bahwa seluruh 11 server harus selalu aktif. Pada Fase 0 pengguna menyetujui profil **campuran**: stdio untuk IDE/on-demand dan HTTP persisten hanya untuk konsumen service-to-service yang terdaftar. Pengguna juga menetapkan bahwa `:8000` dipensiunkan setelah inventaris dan migrasi konsumen selesai.

Inventaris menunjukkan `.mcp.json` menghubungkan 11 server modular lewat stdio; Satria MCP memiliki default Legal `:8019`; unit Korespondensi yang aktif masih menyatakan dependensi `Wants=mcp-unified.service`; unit Telegram yang diperiksa tidak aktif; sejumlah skrip dan template masih menyebut `:8000`. Pada pemeriksaan 25 November 2026, `mcp-unified.service` berada pada `auto-restart`, tetapi port `:8000` tidak merespons. Decision `:8009` dan Orchestrator `:8010` juga tidak sehat; Orchestrator memerlukan Decision dan server domain melalui HTTP saat dipakai. Referensi legacy harus diklasifikasikan dan ditutup sebelum service dipensiunkan.

**Keputusan dan keluaran Fase 0**

- Profil deployment: `mixed_on_demand` — stdio sebagai jalur IDE/on-demand; HTTP persisten hanya bagi konsumen service-to-service yang terdaftar.
- Kebijakan port `:8000`: `retire_after_migration` — **dieksekusi 25 November 2026 (TASK-314)**: monolit `core/mcp-unified` dihapus, konsumen dikonfigurasi ulang ke suite modular, port ditandai `deprecated` di registry, dan health check melaporkannya sebagai `RETIRED`. Sisa langkah manusia: `sudo systemctl stop/disable mcp-unified.service` dan hapus `Wants=mcp-unified` pada unit terpasang.
- Dokumentasi README, ikhtisar arsitektur, panduan server, dan ikhtisar generated kini menyatakan status dan profil operasi yang sama.
- Pemeriksaan baseline tersimpan sebagai snapshot; daftar konsumen pada dokumen [ikhtisar arsitektur](../02-architecture/01-system-overview.md) tetap harus diverifikasi pemiliknya pada fase migrasi.

## 3. Prinsip dan Batasan

1. `config/modular-servers.json` tetap menjadi sumber kebenaran untuk identitas server, port, modul, dependensi, serta jumlah tool.
2. Dokumentasi dan konfigurasi turunan harus dapat ditelusuri ke sumber kanonik; hindari salinan manual yang menyimpang.
3. Pertahankan transport dan perilaku klien yang sudah digunakan kecuali ada keputusan migrasi dan uji kompatibilitas.
4. Isolasi domain dan data tetap menjadi prioritas; tidak menggabungkan server hanya demi mengurangi jumlah proses.
5. Semua error, status degradasi, dan dependensi yang gagal harus terlihat, bukan disamarkan sebagai sukses.
6. Keamanan lintas-server akan diselaraskan, tetapi audit keamanan mendalam dan perubahan kebijakan akses perlu ruang lingkup serta persetujuan tersendiri.
7. Tidak menambah port, cron, layanan berbayar, ketergantungan baru, atau UI operasional tanpa kebutuhan dan persetujuan yang jelas.
8. Perubahan database memerlukan desain migrasi dan prosedur rollback tersendiri; roadmap ini tidak mengizinkan DDL/DML.

## 4. Arah Target

```mermaid
flowchart LR
    C[IDE / aplikasi / agen] --> T[Profil transport yang terdokumentasi]
    T --> S1[Server MCP per domain]
    T --> S2[Server MCP per domain]
    S1 --> D1[Data dan layanan milik domain]
    S2 --> D2[Data dan layanan milik domain]
    S1 --> O[Kontrak, logging, health, dan kebijakan bersama]
    S2 --> O
    M[Manifest kanonik] --> T
    M --> S1
    M --> S2
    M --> Q[Validasi dan tes kontrak di CI]
```

Targetnya bukan mengganti suite. Targetnya memastikan konfigurasi manifest, transport, tool schema, kebijakan lintas-server, health check, dan tes menggambarkan sistem yang sama.

## 5. Rencana Implementasi Bertahap

Fase berikutnya dimulai setelah keluaran fase sebelumnya ditinjau. Kriteria selesai adalah gate untuk melanjutkan; fase yang belum disetujui tidak otomatis dikerjakan.

### Fase 0 — Baseline, keputusan operasi, dan pembenahan dokumentasi

**Tujuan:** Menetapkan kondisi terukur dan memilih model operasi yang didukung sebelum mengubah runtime.

**Pekerjaan**
- Inventarisasi konsumsi aktual per server: stdio, HTTP persisten, atau keduanya.
- Tandai server yang wajib aktif, on-demand, atau opsional; definisikan arti `healthy`, `degraded`, dan `down`.
- Rekonsiliasi dokumen arsitektur dan runbook dengan manifest serta stack kanonik saat ini.
- Catat baseline health, jumlah tool, transport, dependensi, dan perintah verifikasi.
- Ajukan keputusan eksplisit mengenai profil deployment: lokal stdio, daemon HTTP, Compose, atau kombinasi yang memang didukung.

**Kriteria selesai**
- Matriks server → konsumen → transport → profil deployment tersedia dan telah ditinjau.
- Snapshot health dapat dibedakan antara kegagalan nyata dan server on-demand.
- Dokumen yang menyatakan status monolit, port, dan jumlah server tidak saling bertentangan.
- Tidak ada perubahan pada perilaku runtime atau database.

### Fase 1 — Kontrak MCP dan isolasi registry

**Tujuan:** Menyamakan penemuan dan pemanggilan tool pada seluruh server dan transport.

**Pekerjaan**
- Tetapkan bentuk normatif metadata dan JSON Schema input tool.
- Tentukan registry ber-scope per server agar hanya tool domain terkait yang diekspos.
- Samakan envelope sukses/error dan pemetaan error ke MCP JSON-RPC serta transport lokal.
- Pertahankan kompatibilitas klien; perubahan kontrak yang breaking memerlukan versi atau periode transisi.

**Kriteria selesai**
- Tes memastikan setiap server hanya menampilkan tool miliknya, termasuk ketika beberapa server dimuat dalam satu proses.
- Tes skema tool mencakup parameter wajib, opsional, default, array, dan input tidak valid.
- Perilaku error konsisten dan tidak membocorkan detail sensitif.
- Tidak ada perubahan nama tool atau payload publik tanpa rencana kompatibilitas.

**Hasil Fase 1 — 25 November 2026**

- Runner stdio kini memfilter daftar dan pemanggilan tool berdasarkan paket domain pemiliknya; startup juga melakukan discovery bila registry global hanya berisi tool domain lain.
- Bukti RED isolasi: `/home/aseps/MCP/.venv/bin/python -m pytest -q servers/tests/test_stdio_runner.py -k 'lists_only_tools_owned or rejects_call_to_tool_owned'` menghasilkan `2 failed` karena daftar tool tercampur dan tool lintas-domain dapat dipanggil.
- Bukti RED error: tes kontrak error gagal karena respons tool gagal memiliki `isError=False` dan exception sensitif tercatat mentah pada log.
- Bukti GREEN akhir: `/home/aseps/MCP/.venv/bin/python -m pytest -q servers/tests/test_stdio_runner.py` menghasilkan `8 passed`; `.venv/bin/ruff check servers/stdio_runner.py servers/tests/test_stdio_runner.py` dan pemeriksaan whitespace terarah lulus.
- Tes mencakup daftar dan pemanggilan core/memory, skema wajib/opsional/default/array, penolakan input wajib yang hilang, `isError=True` pada kegagalan, serta redaksi data sensitif dari respons dan log exception.
- Checkpoint TDD: `ef1cfc6`, `7b857a4`, `6e51f1a`, `9e0f7ec`, dan `838dcd3`.
- Batas yang disepakati: perubahan kontrak pada fase ini untuk stdio. Layanan HTTP berjalan terpisah per domain; konsistensi kebijakan HTTP ditangani pada Fase 2, bukan diubah dalam fase ini.

### Fase 2 — Kebijakan lintas-server dan middleware bersama

**Tujuan:** Mengurangi perbedaan perilaku HTTP yang tidak disengaja.

**Pekerjaan**
- Dokumentasikan dan terapkan profil bersama untuk bind host, autentikasi, CORS, trusted host, validasi request, serta redaksi error.
- Bedakan konfigurasi lokal-only dari deployment jaringan/container; jangan mengasumsikan nilai aman dari konfigurasi developer berlaku di semua lingkungan.
- Standarkan konfigurasi melalui loader dan manifest yang ada, bukan salinan nilai tersebar.

**Kriteria selesai**
- Setiap entrypoint mengikuti profil yang disetujui dan memiliki tes konfigurasi.
- Permintaan yang tidak memenuhi kebijakan ditolak dengan status serta error code yang konsisten.
- Tes memastikan endpoint baca yang memang publik dan endpoint aksi mengikuti aturan akses yang terdokumentasi.

**Keputusan pengguna dan hasil Fase 2 — 25 November 2026**

- Profil **local-first**: loopback tetap menjadi bind default; bind non-loopback mensyaratkan token dan `MCP_ALLOWED_HOSTS` eksplisit.
- Semua 11 entrypoint HTTP kini memakai trusted-host dan CORS bersama. Wildcard host/origin ditolak; credentials CORS dimatikan. `/health` dan preflight tetap publik; pada bind jaringan semua route lain mensyaratkan bearer token.
- Token Legal/Office/ULA tetap memakai nama variabel yang sudah ada; server lain memakai `MCP_API_TOKEN`. Origin eksplisit per-domain dipertahankan untuk Legal/Office/ULA, sedangkan server lain tidak mengizinkan origin browser sebelum dikonfigurasi.
- Validasi: `make test` menghasilkan `363 passed`; lint Ruff pada helper, seluruh entrypoint, dan tes Fase 2 lulus.
- Batas verifikasi: variabel deployment aktual dan konsumen HTTP eksternal tidak diubah atau diuji terhadap layanan berjalan; perubahan ini tidak membuka bind jaringan secara otomatis.

### Fase 3 — Reliabilitas dan observabilitas

**Tujuan:** Membuat alur permintaan lintas-server dapat ditelusuri dan kegagalan dependensi dapat didiagnosis.

**Pekerjaan**
- Standarkan log terstruktur dan request/correlation ID dari pemanggil hingga downstream.
- Bedakan liveness dari readiness; readiness memeriksa dependensi yang benar-benar diperlukan oleh server tersebut.
- Catat latensi, error, timeout, retry, dan status degradasi pada tingkat tool/server.
- Tetapkan timeout dan retry per jenis operasi; operasi tulis perlu perilaku retry/idempotensi yang jelas.
- Retry dan fallback hanya boleh memutar ulang tool yang secara eksplisit menandai metadata `idempotent: true`; metadata yang hilang atau gagal dibaca berarti tidak boleh retry/fallback.
- Gunakan log JSON terstruktur tanpa menambah endpoint metrics atau dependensi observabilitas baru.

**Kriteria selesai**
- Satu pemanggilan orchestrator dapat ditelusuri sepanjang server yang terlibat tanpa mencatat secret.
- Health check membedakan proses hidup dari layanan siap menerima operasi.
- Uji kegagalan dependensi, timeout, retry, serta respons parsial menghasilkan status yang eksplisit.

**Keputusan pengguna dan hasil implementasi Fase 3**

- Request ID dari `X-Request-ID` divalidasi (maksimum 128 karakter); ID tidak valid diganti UUID. ID yang sama muncul di header respons, event log, dan header downstream.
- Middleware bersama mencatat event JSON untuk request HTTP dan pemanggilan tool, termasuk status/hasil dan durasi. Payload maupun isi error tidak dimasukkan ke event observabilitas.
- Semua entrypoint HTTP menyediakan `/health/live` dan `/health/ready`. Readiness Orchestrator hanya memeriksa Decision, satu-satunya dependensi keras yang tercantum untuknya pada manifest; server lain tanpa dependensi keras dinyatakan siap jika proses hidup.
- Metadata tool menambahkan `idempotent` dengan default `false`. `list_dir` dan `read_file` menandai operasi baca aman; retry/fallback membutuhkan metadata eksplisit pada server primer dan server fallback.
- Endpoint metrics dan dependensi baru tidak ditambahkan.
- Bukti RED awal: 19 tes observabilitas, readiness, korelasi request ID, dan retry-safe gagal sebelum implementasi; checkpoint tes `5701184`.
- Bukti GREEN: `make test` menghasilkan `376 passed`; `make lint` lulus. Tes terarah untuk Fase 3 menghasilkan `116 passed`.
- Pemeriksaan operasional `python3 scripts/ops/mcp_servers.py status` melaporkan 4/11 server hidup. `bash scripts/ops/mcp_health_check.sh` terhenti karena `SYS_DB_USER` tidak tersedia pada lingkungan; endpoint readiness pada layanan yang sedang hidup belum diverifikasi secara operasional.
- Rincian perilaku, perintah, batas verifikasi, dan matriks tes ada di [bukti TDD Fase 3](./21-roadmap-penguatan-arsitektur-suite-mcp.tdd.md).

**Penyempurnaan Fase 3 — 25 November 2026 (peninjauan lanjutan)**

Peninjauan ulang menemukan celah nyata pada jalur verifikasi operasional dan beberapa detail kontrak; tidak ada fitur Fase 3 yang ditulis ulang dan tidak ada perubahan database/deployment.

- `scripts/ops/mcp_health_check.sh` (v2.5) memuat konfigurasi lewat loader resmi `scripts/load_env.py`; nilai kredensial dialirkan lewat pipe dan tidak pernah dicetak. Kredensial DB yang tidak tersedia menjadi `SKIP` eksplisit + warning, bukan `exit 1` sebelum pemeriksaan lain. Skrip kini juga memeriksa `/health/live` dan `/health/ready` untuk setiap port di manifest (koneksi loopback, tanpa membuka port).
- Readiness yang gagal karena exception probe dilaporkan sebagai `503 {"status":"not_ready","reason":"readiness_check_failed"}` tanpa membocorkan detail exception.
- Timeout downstream dipetakan eksplisit menjadi `error_code="timeout"` (sebelumnya `network_error`) pada `call_tool` dan `health`.
- Header `X-Request-ID` di-expose melalui CORS agar klien browser dapat membaca ID korelasi.
- `scripts/ops/mcp_servers.py` memisahkan `READY` dari `HEALTH`: `probe_readiness` mengembalikan `ready`/`not-ready`/`n/a` (endpoint belum ada), dan ringkasan JSON menambahkan `ready`, `not_ready`, serta `readiness_unknown`. Exit code `status`/`health` menjadi bukan nol bila ada server `not-ready`.
- Bukti RED: 10 tes baru gagal sebelum implementasi (`2` observabilitas, `2` orchestrator, `6` probe ops). Bukti GREEN: `126 passed` pada tes terarah Fase 3; `make test` `386 passed`; `make lint` lulus.
- Verifikasi operasional: `bash scripts/ops/mcp_health_check.sh` kini berjalan sampai selesai. Loader memuat 8 variabel; PostgreSQL 5432 dan 5433 menerima koneksi; database `mcp` dan `mcp_knowledge` terhubung.
- Skrip baru `scripts/ops/restart_mcp_servers.sh` dipakai untuk restart sesuai pengelola sebenarnya: pidfile (`mcp_servers.py`), unit `systemd --user`, atau unit system (dilaporkan manual karena butuh `sudo`, yang dilarang di workspace). Perintah `mcp_servers.py restart` **tidak** dipakai untuk proses systemd tanpa pidfile karena akan menolak dengan "port already in use".
- Setelah `bash scripts/ops/restart_mcp_servers.sh office ula legal` dan restart manual unit system `core` oleh pengguna: **keempat server hidup** (`core`, `office`, `ula`, `legal`) menjawab `live 200 + ready 200`. Setelah Decision (`:8009`) dan Orchestrator (`:8010`) dijalankan: **`6/11 healthy, 6/11 ready`** dan `mcp_health_check.sh` turun dari 7 menjadi **3 error/10 warning** (sisa error semuanya pra-Fase 3).
- Kolom `READY` pada `mcp_servers.py status` diperbaiki: padding dihitung pada teks polos sebelum pewarnaan ANSI, sehingga `HEALTH`/`READY`/`TOOLS` tidak lagi menempel (`ready12/12`) baik pada TTY maupun non-TTY.
- Propagasi request ID terverifikasi live pada keempat layanan: header `X-Request-ID: phase3-final-...` dikembalikan identik dan tercatat sebagai event JSON `{"event":"http_request","request_id":"phase3-final-...","server":"core",...}` pada journal unit.
- **Bukti kegagalan dependensi keras pada layanan berjalan:** dengan Decision dihentikan (`mcp_servers.py stop decision`), Orchestrator menjawab `503 {"status":"not_ready","server":"orchestrator"}` pada `/health/ready` sementara `/health/live` tetap `200`; setelah Decision dijalankan kembali, readiness kembali `200`. Status akhir `6/11 healthy, 6/11 ready`, `mcp_health_check.sh` `3 error/8 warning`.
- **Temuan keamanan bind `core` — SELESAI & terverifikasi:** `effective_bind_host()` membaca `MCP_BIND_HOST` lalu argumen uvicorn sehingga bind jaringan tanpa token gagal keras (fail-closed). Unit `/etc/systemd/system/mcp-core-server.service` sudah diubah manusia ke `--host 127.0.0.1` (dijalankan dengan `sudo`). Bukti: `ss -ltnp` → `127.0.0.1:8002` (tanpa listener `0.0.0.0`), `/health/live` & `/health/ready` `200`, `X-Request-ID` di-echo, dan journal memuat `[core] bind host 127.0.0.1 dibaca dari argumen uvicorn`.
- Tiga kegagalan operasional pra-Fase 3 **dieksekusi 25 November 2026**: `TASK-314` (SSE `:8000` → RETIRED + konsumen dimigrasikan), `TASK-315` (7 symlink systemd rusak dihapus, klaim stale ditutup, audit hygiene `exit 0`), `TASK-316` (3 port tak terdaftar diregistrasi, audit port `exit 0`). Hasil akhir: `mcp_health_check.sh` **`✅ SEMUA CHECK LULUS (7 warning)`**.

**Status akhir Fase 3 — FINAL (25 November 2026)**

| Aspek | Bukti penutupan |
|---|---|
| Implementasi | `/health/live` + `/health/ready` pada 11 entrypoint; middleware log JSON `mcp.observability`; `X-Request-ID` tervalidasi + diteruskan downstream; metadata `idempotent` fail-closed; `effective_bind_host` (guard non-loopback); retry/fallback hanya untuk tool idempoten |
| Tes | `make test` **391 passed**; `make lint` lulus; `make tasks-check` 3 passed; tes terarah Fase 3 **128 passed** |
| Verifikasi operasional | `mcp_health_check.sh` **exit 0** (`✅ SEMUA CHECK LULUS`, 7 warning opsional); `mcp_servers.py status` **6/11 healthy, 6/11 ready**; `request_id` terekam di journal; `503 not_ready` Orchestrator saat Decision dimatikan lalu `200` setelah dihidupkan |
| Keputusan yang dipertahankan | Log JSON tanpa endpoint metrics/dependensi baru (diverifikasi: tidak ada `/metrics`, prometheus, opentelemetry, statsd); readiness hanya dependensi keras manifest; retry hanya tool `idempotent: true` |
| Batas | Tidak ada perubahan database/port/deployment dari agen; langkah `sudo` (restart unit, edit unit, disable timer) dijalankan manusia dan terverifikasi |
| Residual (di luar Fase 3, tidak memblokir) | **Tidak ada lagi.** Pembersihan unit terpasang selesai 25 Nov 2026: `whatsapp-briefing.service` identik dengan repo, `mcp-telegram-bot.service` & `extractor-scheduler.service` diarsipkan ke `storage/archive/systemd/`, `mcp-reembed.service` memakai `PYTHONPATH=/home/aseps/MCP` (timer `disabled`). Tidak ada direktif unit lain yang menunjuk `mcp-unified`. |

### Fase 4 — Kepemilikan dan siklus hidup data

**Tujuan:** Menjelaskan lokasi, pemilik, retensi, backup, serta pemulihan data untuk tiap domain.

**Pekerjaan**
- Buat matriks server → storage → pemilik skema → konfigurasi path/DSN → backup dan retensi.
- Dokumentasikan migrasi skema dan rollback untuk SQLite dan PostgreSQL yang dipakai suite.
- Verifikasi isolasi namespace/tenant pada operasi baca dan tulis yang relevan.
- Bedakan data runtime, data uji, artefak, dan konfigurasi; jangan memindahkan data produksi sebagai bagian dari refactor kontrak.

**Kriteria selesai**
- Setiap storage aktif memiliki pemilik dan prosedur backup/restore yang dapat diuji.
- Migrasi memiliki dry-run/impact plan bila berlaku, validasi pascamigrasi, dan rollback.
- Uji akses membuktikan batas namespace yang didokumentasikan.
- Fase ini tidak melakukan migrasi data tanpa persetujuan eksekusi terpisah.

**Hasil Fase 4 — 26 November 2026**

- Dokumen kepemilikan: [25-kepemilikan-dan-siklus-hidup-data.md](../02-architecture/25-kepemilikan-dan-siklus-hidup-data.md) — matriks 14 storage (server → pemilik skema → path/DSN → backup & retensi), klasifikasi runtime/uji/artefak/konfigurasi, isolasi namespace, serta prosedur migrasi + rollback SQLite dan PostgreSQL.
- Alat baru: `scripts/ops/audit_data_ownership.py` (read-only; registri deklaratif `STORAGE_REGISTRY`, gerbang `--strict` dengan kode `OWNER_NOT_IN_MANIFEST`, `SCHEMA_OWNER_MISSING`, `DEFAULT_PATH_OUTSIDE_STORAGE`, `TRACKED_IN_GIT`, `FORBIDDEN_NAMESPACE`, `NO_BACKUP_COVERAGE`, `BACKUP_JOB_FAILING`) dan `scripts/maintenance/sqlite_snapshot.py` (snapshot konsisten `Connection.backup` + retensi + `--restore-verify` ke `*_restore_test`).
- Bukti GREEN: `make test` **466 passed, 1 xfailed** (baseline 391); `make lint` exit 0; tes baru 23 (audit) + 13 (snapshot) + 6 (isolasi namespace, 1 xfail ketat) + 32 (backup PostgreSQL, termasuk backend rclone dan retensi otomatis).
- Bukti operasional: 7 snapshot SQLite runtime (18 MB, `integrity: ok`, 2,0 detik) tanpa menghentikan layanan; setelah snapshot, temuan `SNAPSHOT_STALE` hilang (16 → 14 peringatan).
- Temuan nyata yang **tidak** diperbaiki diam-diam dan didelegasikan: backup harian gagal karena `GDRIVE_FOLDER_ID` tidak tersedia (TASK-318); tidak ada backup PostgreSQL `:5432` (TASK-318); skills menerima namespace `default` (TASK-319); 7 baris `default` + 46 namespace legacy di `memory_v2` (TASK-320); tiga salinan indeks dokumen dan `graph_memory.db` tanpa pemilik skema (TASK-321); 5 berkas data runtime masih di-track git (rencana + rollback di §8 dokumen 25, menunggu persetujuan).
- Tidak ada migrasi data, DDL/DML produksi, `pg_dump`/`psql`, `sudo`, port, cron, layanan, atau dependensi baru pada fase ini.

**Hasil lanjutan A1/A2 — 26 November 2026 (TASK-318)**

- `backup_mcp_knowledge.py` (unit `mcp-db-backup.service`, `ExecStart` tidak diubah) kini memakai loader resmi `scripts.load_env`, sehingga `GDRIVE_FOLDER_ID` terbaca; akar kegagalan lama (`load_dotenv` pada `.env` root yang tidak ada) hilang.
- Cakupan diperluas ke **dua target**: `knowledge` (`:5433`, host) dan `app` (`:5432`, `docker exec mcp-postgres`). Dump disimpan lokal `storage/backups/postgres/<target>/` dengan retensi `--keep`.
- Bukti: 22 tes baru GREEN; dump 49,3 MB + 12,8 MB; restore-verify `:5432` ke `mcp_restore_test` (24 tabel, lalu dihapus); `--inspect` dump `:5433` (96 tabel, penanda lengkap). Audit turun dari 15 → **14 ERROR** (NO_BACKUP_COVERAGE PostgreSQL hilang).
- **Unggah remote SELESAI** tanpa interaksi manusia melalui backend `rclone` (remote `gdrive:` sehat, 4,8 TiB bebas) ke `gdrive:MCP-Backups/postgres`; `ok=true` dan ukuran byte terverifikasi di remote. Google API tetap tersedia via `--upload-backend google`.
- **Retensi remote otomatis 60 hari** (disetujui 26 November 2026): prune berjalan setelah unggah berhasil; opt-out `--no-prune-remote`, pratinjau `--prune-preview`, override `BACKUP_RETENTION_DAYS`.
- **Snapshot SQLite dijadwalkan** (disetujui 26 November 2026): cron `30 1 * * *` menjalankan `sqlite_snapshot.py --all --keep 14`, terdaftar di `config/cron-registry.json` (`make check-cron` 9 job, 100% patuh). Dampak: `NO_BACKUP_COVERAGE` untuk seluruh storage SQLite runtime hilang; audit **8 ERROR** (dari 15).
- **A3 SELESAI (TASK-323, commit `75f03b5`)**: lima berkas data runtime keluar dari index git (`git ls-files data/` = 0) dengan pola `.gitignore`; artefak decision dibangun ulang lewat fixture `trainer.ensure_model()`. Audit turun **8 → 4 ERROR** (`TRACKED_IN_GIT` habis).
- **A4-1 SELESAI (TASK-320)**: 7 baris namespace `default` dipindahkan ke `puu:dokumen:verifikator` (memories + FTS) memakai alat migrasi dengan dry-run, tabel audit, validasi integritas, dan rollback; total baris tetap 736. Audit turun **4 → 3 ERROR** (`FORBIDDEN_NAMESPACE` hilang). A4-2 fase 1–2 SELESAI: 291 baris tambahan (81 korespondensi → `puu:surat:koordinator` sesuai registry kanonik; 210 infra → `shared_tech`), total `memories`/`memory_fts` tetap 736/736 dan `integrity: ok`. **TASK-324 SELESAI**: default path kode dipindah ke `storage/`, default namespace penulis diselaraskan, filter `AND namespace = %s` ditambahkan pada dua query baca, lalu 120 baris dimigrasikan; audit storage **0 ERROR**. **A4-3 SELESAI (TASK-329)**: 81 baris domain dipetakan ke `puu:*`/`shared_*` berbasis bukti; berkas legacy `data/memory.sqlite` ikut dirapikan; **namespace legacy 0**. **TASK-321** (indeks dokumen + arsip `graph_memory`) dan **TASK-319** (guard `default` skills) juga selesai. Audit storage akhir: **13 storage, 0 ERROR, 0 WARN**, `--strict` exit 0. **TASK-331** menutup sisa: restore dump PG 16 dibuktikan pada klaster sementara socket-only (119 tabel, tanpa menyentuh produksi/mengubah peran), berkas legacy diarsipkan dengan klasifikasi `archive`, dan `DSN_UNCONFIGURED` palsu diperbaiki. Prefiks `ghs:` diakui sebagai konvensi kanonik.
- Tidak menambah unit, cron, port, atau dependensi; tidak ada `sudo` maupun perubahan hak akses database.


### Fase 5 — Developer experience dan gate kualitas

**Tujuan:** Membuat pengembangan satu server maupun alur lintas-server dapat direproduksi.

**Pekerjaan**
- Sediakan panduan satu alur dari setup lingkungan, menjalankan server terpilih, handshake, tes, hingga pemeriksaan health.
- Tambahkan tes kontrak `initialize`, `tools/list`, dan `tools/call` untuk semua server/transport yang didukung.
- Tambahkan tes integrasi lintas-server pada jalur utama orchestrator dan dependensinya.
- Hubungkan validasi manifest, drift dokumentasi yang dapat diuji, lint, serta tes relevan ke gate CI yang sudah ada.
- Definisikan fixture dan mock lokal agar tes tidak bergantung pada credential atau layanan berbayar.

**Kriteria selesai**
- Developer baru dapat mengikuti runbook dan menjalankan tes representatif tanpa mengubah konfigurasi global.
- Perubahan server yang melanggar kontrak, manifest, atau tes protokol gagal pada gate.
- Tes eksternal/berbayar terpisah dari gate lokal default dan statusnya dilaporkan jelas.

**Hasil Fase 5 — 26 November 2026**

- **F5.1 matriks kontrak**: `servers/tests/test_contract_stdio_matrix.py` (SDK `stdio_client`, proses per server) dan `test_contract_http_matrix.py` (TestClient + lifespan). Setiap server: `initialize` (protocolVersion, serverInfo), `tools/list` == `expected_tools` manifest dengan `inputSchema` objek, `tools/call` lintas domain ditolak; HTTP: `/health` 200, `/tools` == manifest, lintas domain ditolak tanpa traceback. **22 tes GREEN.**
- **F5.2 alur developer**: `scripts/ops/dev_smoke.py` (`--plan/--quick/--server/--json`) + runbook `docs/02-architecture/26-alur-developer-satu-jalur.md`. Smoke **11/11 server lulus** pada stdio dan HTTP.
- **F5.3 gate kualitas**: `make gate` kini menjalankan `docs-drift-check` dan `storage-audit`; target baru `contract-check`, `docs-drift-check`, `storage-audit`, `dev-smoke`; `MODULAR_SCRIPTS` mencakup lima skrip baru sehingga `make lint` mengawasinya.
- **Integrasi lintas-server**: `servers/orchestrator/tests/test_cross_server_wire.py` menguji jalur `decision → domain` memakai kode klien asli dengan router httpx lokal (tanpa port/kredensial). Menemukan drift nyata: `config._DEFAULTS` hanya memuat 7 dari 11 server → diperbaiki dan dijaga drift test.
- Drift dokumentasi ikut tertangkap: `docs/generated/mcp-stack.md` masih menyebut retirement `:8000` pending → diperbarui ke status retired (TASK-314).
- **Gate lokal tanpa layanan eksternal**: seluruh tes Fase 5 memakai proses lokal/double; tes yang butuh kredensial (OCR berbayar, WhatsApp, Gmail, Mikrotik) tetap di luar `make gate` dan dijalankan manual.


## 6. Dependensi Fase

```text
Fase 0: baseline dan keputusan
    ├── Fase 1: kontrak dan isolasi registry
    │       └── Fase 5: tes kontrak dan gate
    ├── Fase 2: kebijakan bersama
    │       └── Fase 3: observabilitas dan reliabilitas
    └── Fase 4: kepemilikan dan siklus hidup data
```

Fase 1, 2, dan 4 memerlukan baseline Fase 0, tetapi dapat dijadwalkan terpisah setelah disetujui. Fase 5 mengunci kontrak yang disepakati pada Fase 1–3.

## 7. Di Luar Ruang Lingkup

- Menambah produk, server domain, tool bisnis, atau frontend/admin console.
- Mengganti FastAPI, SDK MCP, database, orchestrator, atau transport tanpa bukti kebutuhan dan ADR.
- Membuka port publik, menambah cron, menjalankan migrasi data, atau mengaktifkan layanan berbayar.
- Memensiunkan endpoint atau mengubah kontrak klien tanpa inventaris konsumen dan rencana transisi.
- Menganggap semua server harus hidup terus-menerus hanya karena tercantum di manifest.

## 8. Risiko dan Mitigasi

| Risiko | Mitigasi |
|---|---|
| Perubahan kontrak memutus klien yang ada | Inventarisasi konsumen di Fase 0; uji kompatibilitas dan lakukan transisi eksplisit. |
| Registry per-server mengubah perilaku saat pengujian atau startup | Tambahkan tes isolasi sebelum migrasi implementasi; pertahankan registry lama sampai hasil setara terverifikasi. |
| Penerapan middleware seragam mengganggu klien lokal | Profilkan akses berdasarkan transport dan lingkungan; uji konfigurasi klien yang didukung. |
| Health gate menandai server on-demand sebagai gagal | Definisikan ekspektasi per mode; jangan menyamakan tidak berjalan dengan tidak sehat. |
| Perubahan observabilitas mencatat data sensitif | Redaksi pada batas logging dan tes output log dengan fixture sensitif. |
| Roadmap berkembang menjadi refactor luas | Tiap fase dibatasi oleh keluaran dan kriteria selesai; perubahan tambahan memerlukan keputusan baru. |

## 9. Definition of Done Roadmap

- [ ] Fase 0 menghasilkan matriks operasi dan baseline yang disetujui.
- [x] Kontrak tool dan isolasi registry memiliki tes lintas server pada runner stdio.
- [x] Kebijakan HTTP dan transport konsisten serta terdokumentasi.
- [x] Health dan log terstruktur dapat menelusuri kegagalan lintas-server; tidak ada endpoint metrics pada Fase 3. (Terverifikasi operasional: `/health/live` vs `/health/ready` terbedakan, termasuk `503` Orchestrator saat Decision mati.)
- [ ] Kepemilikan data, backup/restore, migrasi, dan rollback terdokumentasi dan teruji.
- [ ] Gate developer menjalankan tes kontrak dan integrasi yang relevan.
- [ ] Tidak ada perubahan kompatibilitas, database, port, atau deployment tanpa persetujuan dan verifikasi masing-masing.

## 10. Referensi Implementasi Saat Ini

- [Suite dan runbook server](../../servers/README.md)
- [Manifest server modular](../../config/modular-servers.json)
- [Runner stdio](../../servers/stdio_runner.py)
- [Registry dan definisi tool](../../servers/base.py)
- [Primitif keamanan HTTP bersama](../../servers/security_primitives.py)
- [Tes konsistensi manifest](../../servers/tests/test_modular_manifest.py)
- [Dokumentasi arsitektur sistem](../02-architecture/01-system-overview.md)
- [Evaluasi migrasi dari monolit ke suite modular](../02-architecture/24-evaluasi-arsitektur-mcp-unified-dan-rencana-migrasi.md)
