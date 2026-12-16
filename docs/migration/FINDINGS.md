# Register Temuan Migrasi (`FINDINGS`) — PRD v3.1 (`TASK-358`)

> Semua temuan di luar cakupan langsung atau ketidaksesuaian asumsi PRD dicatat di sini dalam 24 jam.
> Temuan berstatus `open` **tidak dieksekusi** tanpa persetujuan manusia dan wajib direview sebelum penutupan fase.

---

### FINDING-1: `servers/tests/test_gdrive_direct_update.py` menjalankan mutasi Google Drive API live pada `make test`

- **Fase:** Fase 0
- **Tanggal:** 2026-12-15
- **Ditemukan oleh:** Antigravity Agent (`TASK-358`)
- **Kategori:** Pengujian / Determinisme Gate
- **Deskripsi:** Berkas `servers/tests/test_gdrive_direct_update.py` (ditambahkan pada commit `042107df`, 11 Des 2026) memanggil `generate_tree.py`, `update_readme_tree.py`, dan `run_gdrive_index.py --year 2026` secara langsung ke jaringan Google Drive tanpa marker `@pytest.mark.live`. Saat `make gate` dijalankan, tes ini mengalami *timeout* 120 detik (`returncode == -15` / `SIGTERM`) dan memblokir seluruh sisa target `make gate`.
- **Dampak jika diabaikan:** `make gate` gagal secara non-deterministik bergantung jaringan/kredensial GDrive serta berisiko memutasi `README.md` dan `tree_output.txt` setiap kali suite unit test dijalankan.
- **Rekomendasi:** Karantina secara eksplisit menggunakan `pytest.mark.live` dan gate variabel lingkungan `MCP_RUN_GDRIVE_LIVE_UPDATE=1` (selaras dengan mandat Fase 0 PRD v3.1: *"Yang merah diperbaiki atau dikarantina secara eksplisit sebelum migrasi"*), sementara pengujian unit offline tetap dijaga oleh `test_gdrive_tree_harness.py` dan `test_gdrive_index_tool.py`.
- **Status:** `accepted`
- **Keputusan:** Dikarantina eksplisit pada Fase 0 (2026-12-15) berdasarkan mandat langsung PRD v3.1 §5 Fase 0; eksekusi manual tetap dapat dipicu via `MCP_RUN_GDRIVE_LIVE_UPDATE=1`.

---

### FINDING-2: `vendor/impeccable/` (`20 MB`) masih memiliki konsumen aktif dan berisi biner ELF

- **Fase:** Fase 0
- **Tanggal:** 2026-12-15
- **Ditemukan oleh:** Antigravity Agent (`TASK-358`)
- **Kategori:** Dependensi Aktif / Ukuran Repositori
- **Deskripsi:** PRD v3.1 §5 Fase 1 mencantumkan `vendor/impeccable/` sebagai kandidat pemindahan ke `archive/` (tracked). Audit `git grep` menunjukkan biner `vendor/impeccable/bin/impeccable` (v4.0.0, `20 MB`) masih dipanggil secara aktif oleh `.agents/skills/laporan-rapat-harness/SKILL.md:164`, `.commandcode/skills/frontend-design/SKILL.md:65`, beserta mirror `.github/skills/`.
- **Dampak jika diabaikan:** Memindahkan `vendor/impeccable/` ke `archive/` akan mematahkan alur audit visual pada skill `laporan-rapat-harness` dan `frontend-design`, sekaligus memasukkan biner `20 MB` ke riwayat `archive/` (bertentangan dengan mitigasi risiko pembengkakan repo pada PRD §8).
- **Rekomendasi:** Kecualikan `vendor/impeccable/` dari pemindahan `archive/` pada Fase 1 dan pertahankan di lokasi asal selama skill konsumen masih aktif.
- **Status:** `accepted`
- **Keputusan:** Disetujui pemilik 2026-12-15: `vendor/impeccable/` dikecualikan dari `archive/` Fase 1.

---

### FINDING-3: Direktori `archive/` saat ini masih diabaikan di `.gitignore`

- **Fase:** Fase 0
- **Tanggal:** 2026-12-15
- **Ditemukan oleh:** Antigravity Agent (`TASK-358`)
- **Kategori:** Konfigurasi Git
- **Deskripsi:** Keputusan #2 PRD v3.1 menetapkan `archive/` di-track di git, tetapi `.gitignore` baris 64 saat ini memuat aturan `archive/`.
- **Dampak jika diabaikan:** Berkas yang dipindahkan ke `archive/` pada Fase 1 tidak akan terlacak oleh git kecuali dipaksa (`git add -f`), menyebabkan ketidakkonsistenan status repositori.
- **Rekomendasi:** Hapus entri `archive/` dari `.gitignore` sebagai bagian dari PR Fase 1 setelah daftar kandidat arsip non-biner disetujui.
- **Status:** `accepted`
- **Keputusan:** Disetujui pemilik 2026-12-15; entri `archive/` dicabut dari `.gitignore` pada Fase 1.

---

### FINDING-4: Topologi aktual komponen Satria (`3001`, `8105`, `8107`) dan pemakaian `skills/registry/` oleh `servers/skills`

- **Fase:** Fase 0
- **Tanggal:** 2026-12-15
- **Ditemukan oleh:** Antigravity Agent (`TASK-358`)
- **Kategori:** Batas Layanan / Topologi Direktori
- **Deskripsi:**
  1. `skills/registry/` (`16 KB`) direferensikan langsung oleh stack MCP kanonik `servers/skills/tools/database.py:30` dan `servers/skills/tools/skill_load_registry.py:25`, bukan hanya oleh Satria Bot.
  2. Port `:3001` (`whatsapp-bot-ai`, Node.js Baileys, beserta folder kredensial `auth_info*`) berada di sub-repositori mandiri `services/whatsapp-bot-ai/` (gitignored di hub via `.gitignore:166`; tidak ada direktori `storage/whatsapp/`), dan port `:8107` (`satria-mcp`) berada di `services/satria-mcp/`.
  3. `workspace/satria-bot/` (`2,1 MB`, sudah di-track git melalui `!workspace/satria-bot/` di `.gitignore:24`) adalah layanan Python FastAPI `satria-cognitive-webhook` (`:8105`), murni berkomunikasi via HTTP ke `ai-orchestrator` (`:8001`), namun mengimpor `servers.memory.namespace.BOT_SATRIA` dan `core.secrets.load_runtime_secrets`.
- **Dampak jika diabaikan:** Memindahkan `skills/registry/` pada Fase 4.3 akan merusak `mcp-skills-server`; mengasumsikan `:3001` dan `:8107` berada di `workspace/satria-bot/` akan mengacaukan cakupan PR Fase 4.3.
- **Rekomendasi:** Pertahankan `skills/registry/` di root repo; batasi Fase 4.3 pada relokasi `workspace/satria-bot/` (`:8105`) → `apps/satria-bot/` dengan menjaga `PYTHONPATH` root repo, sementara `services/whatsapp-bot-ai/` (`:3001`) dan `services/satria-mcp/` (`:8107`) tetap di `services/` kecuali diputuskan lain secara eksplisit.
- **Status:** `accepted`
- **Keputusan:** Disetujui pemilik 2026-12-15: `skills/registry/` tetap di root; Fase 4.3 dibatasi pada `workspace/satria-bot/` (`:8105`).

---

### FINDING-5: Modifikasi paralel Srikandi & ULA (`ula.expected_tools`: `9` → `15`) di pohon kerja utama

- **Fase:** Fase 0
- **Tanggal:** 2026-12-15
- **Ditemukan oleh:** Antigravity Agent (`TASK-358`)
- **Kategori:** Isolasi Pohon Kerja / Baseline Kontrak
- **Deskripsi:** Saat Fase 0 dimulai, pohon kerja `/home/aseps/MCP` (`HEAD: 57b1a529`) memiliki perubahan belum di-commit dari sesi Srikandi/ULA yang menambah 6 tool baru pada `servers/ula` (`expected_tools` di `config/modular-servers.json` dan `docs/generated/mcp-stack.md` menjadi `15`, dibanding `9` pada `HEAD` dan teks PRD v3.1 §1).
- **Dampak jika diabaikan:** Jika perubahan Srikandi/ULA dibatalkan atau diubah sebelum di-commit, berkas baseline `servers/tests/baselines/ula.json` (`15` tool) akan mendeteksi drift kontrak.
- **Rekomendasi:** Biarkan perubahan Srikandi/ULA di-commit terlebih dahulu dalam PR terpisahnya sendiri tanpa ditimpa (Invariant #8); apabila cakupan tool `ula` berubah saat finalisasi PR tersebut, regenerasi `baselines/ula.json` secara eksplisit dalam PR ULA.
- **Status:** `accepted`
- **Keputusan:** Disetujui 2026-12-15. `servers/tests/baselines/ula.json` (15 tool) ikut di-commit Fase 0 dan baru koheren setelah perubahan ULA di-commit pemilik; sampai saat itu `make contract-check` pada commit Fase 0 saja gagal untuk `ula`.

---

### FINDING-6: Drift penyebutan `LangGraph` pada sub-repositori mandiri `services/whatsapp-bot-ai/README.md`

- **Fase:** Fase 0
- **Tanggal:** 2026-12-15
- **Ditemukan oleh:** Antigravity Agent (`TASK-358`)
- **Kategori:** Dokumentasi Lintas-Repositori
- **Deskripsi:** `services/whatsapp-bot-ai/README.md:6` masih menyebut *"ai-orchestrator (FastAPI + LangGraph)"*, sedangkan `services/ai-orchestrator/` telah bermigrasi ke MAF v1.19.0. Karena `services/whatsapp-bot-ai/` adalah sub-repositori git mandiri (`main...origin/main [ahead 22]`, di-gitignore oleh hub pada `.gitignore:166`), perubahan tidak dilakukan langsung dari commit hub sesuai tata kelola lintas-repo (`28-tata-kelola-perubahan-arsitektur-mcp.md` §4.3).
- **Dampak jika diabaikan:** Pembaca README sub-repo `whatsapp-bot-ai` memperoleh informasi framework orkestrasi yang usang, meskipun kontrak HTTP `/api/v1/chat` tidak terdampak.
- **Rekomendasi:** Perbarui `README.md` melalui commit terpisah di dalam repositori `services/whatsapp-bot-ai` atas persetujuan pemilik.
- **Status:** `accepted`
- **Keputusan:** Disetujui 2026-12-15; perubahan README dilakukan lewat commit terpisah di dalam repo `services/whatsapp-bot-ai` (belum dieksekusi, di luar commit hub).

---

### FINDING-7: Rujukan basi ke `/home/aseps/MCP/src/...` dan teks historis `scratch/` yang sudah rusak sebelum Fase 1

- **Fase:** Fase 1
- **Tanggal:** 2026-12-15
- **Ditemukan oleh:** Antigravity Agent (`TASK-358`)
- **Kategori:** Referensi mati / Skrip legacy
- **Deskripsi:**
  1. `scripts/ops/fast_track.py:8` menjalankan `/home/aseps/MCP/src/scripts/finalize_to_unified_db.py` — path itu tidak pernah ada di `src/` root (berkas aslinya ada di `workspace/korespondensi-server/src/scripts/`), sehingga profil `db-sync` sudah rusak sebelum `src/` diarsipkan.
  2. Dua dokumen lama menyebut path `src/document_management/...` yang sudah tidak ada sebelumnya: `docs/03-development/backlogs/backlog-telegram-bot.md:46` (`/home/aseps/MCP/src/document_management/telegram/bot.py`) dan `docs/05-integrations/specialized/document-management.md:273` (`/home/aseps/MCP/src/document_management/core/schema.sql`).
  3. `scripts/archive/save_supabase_verification_ltm.py:20` hanya berisi teks historis yang menyebut `scratch/test_supabase_conn.py` (bukan rujukan eksekusi). Satu rujukan nyata yang terdampak pemindahan (`scripts/generate_ocr_notebook.py`) sudah diperbarui ke `workspace/scratch/` dalam PR Fase 1 ini.
- **Dampak jika diabaikan:** `fast_track.py db-sync` tetap gagal; gerbang `git grep` path lama tidak bisa mencapai nol literal (masih tersisa 4 hasil).
- **Rekomendasi:** Arahkan `fast_track.py` ke `workspace/korespondensi-server/src/scripts/finalize_to_unified_db.py` setelah verifikasi pemilik; beri penanda historis atau perbaiki 2 dokumen `document-management` bila masih relevan; biarkan teks historis di `scripts/archive/` apa adanya.
- **Status:** `accepted`
- **Keputusan:** Ditutup 2026-12-15: `scripts/ops/fast_track.py:8` diarahkan ke `workspace/korespondensi-server/src/scripts/finalize_to_unified_db.py`, dan `backlog-telegram-bot.md` serta `document-management.md` diberi banner status historis/superseded.

---

### FINDING-8: Cakupan `find_references()` di `scripts/ops/archive_paths.py` tidak menangkap sub-path non-eksis / mention dokumen

- **Fase:** Fase 1
- **Tanggal:** 2026-12-15
- **Ditemukan oleh:** Antigravity Agent (`TASK-358`)
- **Kategori:** Pengaman / Tooling Migrasi
- **Deskripsi:** Fungsi `find_references()` pada `scripts/ops/archive_paths.py` membentuk pola `git grep` berdasarkan daftar berkas/direktori aktual di dalam `source` (mengabaikan `__pycache__`). Akibatnya, rujukan ke sub-path yang sudah tidak ada atau mention di dokumen seperti `/home/aseps/MCP/src/document_management/...` dan `src/scripts/finalize_to_unified_db.py` tidak tertangkap saat dry-run `archive_paths.py`.
- **Dampak jika diabaikan:** Pemindahan direktori lain di masa depan bisa lolos validasi `archive_paths.py` padahal masih ada rujukan ke sub-path yang hilang atau disebut di dokumentasi/skrip lama.
- **Rekomendasi:** Pertahankan perilaku konservatif untuk mencegah false-positive pada `src` kosong, atau tambahkan mode peringatan (*warning*) untuk pola `<source>/` di luar daftar pengecualian agar selalu terlihat saat dry-run.
- **Status:** `accepted`
- **Keputusan:** Ditutup 2026-12-15: ditambahkan `find_prefix_warnings()` dan field `warnings` di `scripts/ops/archive_paths.py` beserta unit test di `tests/test_archive_paths.py`.

---

### FINDING-9: Daemon HTTP systemd `core` (`:8002`) dan `office` (`:8017`) belum me-reload log pemanggilan tool HTTP

- **Fase:** Fase 0 / Fase 1
- **Tanggal:** 2026-12-15
- **Ditemukan oleh:** Antigravity Agent (`TASK-358`)
- **Kategori:** Runtime / Observabilitas (Batas `sudo`)
- **Deskripsi:** Pada Fase 0.5, 9 server MCP non-sudo (`knowledge`, `memory`, `skills`, `bridge`, `document`, `legal`, `ula`, `decision`, `orchestrator`) telah di-restart melalui `scripts/ops/mcp_servers.py` sehingga pencatatan `logs/mcp-tool-calls.jsonl` aktif di transport HTTP maupun stdio. Namun, `core` (`:8002`) dan `office` (`:8017`) berjalan sebagai unit systemd sistem yang memerlukan `sudo` untuk restart (dilarang bagi agen oleh Invariant #4), sehingga proses HTTP/SSE yang sedang berjalan sejak sebelum Fase 0 belum memuat kode telemetri terbaru (jalur `stdio` keduanya sudah aktif mencatat log).
- **Dampak jika diabaikan:** Data observasi 2 minggu menuju Fase 3 tidak mencatat panggilan HTTP/SSE ke `office` (`:8017/sse` dari LibreChat) dan `core` (`:8002`) sampai daemon tersebut di-restart oleh manusia.
- **Rekomendasi:** Pemilik menjalankan `sudo systemctl restart mcp-core-server mcp-office-server` di terminal lokal agar telemetri HTTP/SSE `office` dan `core` ikut terekam selama masa observasi 2 minggu.
- **Status:** `accepted`
- **Keputusan:** Ditutup 2026-12-15: `mcp-core-server` (`:8002`) telah di-restart oleh pemilik pada `15:46 WIB` dan terverifikasi menulis log HTTP ke `logs/mcp-tool-calls.jsonl`; `mcp-office-server` (`:8017`, unit `--user`) telah di-restart tanpa `sudo` pada `15:48 WIB` (`26` tools `ok`). Seluruh 11/11 server kini aktif mencatat telemetri.

---

### FINDING-10: Evaluasi Spike FastMCP (`mcp-document-server`) — Usulan Keputusan `No-Go`

- **Fase:** Fase 2
- **Tanggal:** 2026-12-15
- **Ditemukan oleh:** Antigravity Agent (`TASK-358`)
- **Kategori:** Keputusan Arsitektur (Go / No-Go FastMCP)
- **Deskripsi:** Spike `servers/document/fastmcp_spike.py` (2 tool) telah diimplementasikan dan lulus seluruh uji paritas (`servers/tests/test_fastmcp_document_spike.py`, `6/6 passed`) baik di `.venv.staging` (`mcp==1.30.0`, `fastmcp==3.4.15`) maupun `.venv` (`mcp==1.29.0`, `fastmcp==3.4.7`), serta uji *live* Streamable HTTP `127.0.0.1:8027/mcp`. Namun bukti empiris menunjukkan 4 biaya struktural:
  1. **Drift skema bawaan:** `@mcp.tool()` FastMCP menyuntikkan `additionalProperties: false` dan `anyOf/null` yang mematahkan `servers/tests/baselines/*.json`, kecuali atribut internal `mcp.local_provider._components[...].parameters` ditimpa manual.
  2. **Penambahan boilerplate, bukan pengurangan:** Guard `install_http_hardening`, `enforce_capability`, `scrub_sensitive_data`, proteksi Bearer pada `/mcp`, serta endpoint REST `/health`, `/tools`, `/tools/call` tidak tersedia native di FastMCP sehingga ukuran modul server naik dari `201` baris (`main.py`) menjadi `400` baris (`fastmcp_spike.py`).
  3. **Tidak ada konsumen Streamable HTTP `/mcp`:** Seluruh konsumen aktif memakai `stdio` (`.mcp.json`) atau legacy SSE `/sse` (`LibreChat`, `satria-mcp`).
  4. **Beban dependensi:** `fastmcp` menarik 21+ paket transitif tambahan dan memaksa `starlette>=1.0.1` (`StarletteDeprecationWarning: httpx2`). Laporan lengkap: `storage/reports/migration_phase2/fastmcp_spike_evaluation_20261215.md`.
- **Dampak jika diabaikan:** Memigrasikan 10 server tersisa (128 tool) ke FastMCP diperkirakan memakan 15–25 hari-orang, menggandakan boilerplate wrapper HTTP/keamanan, dan mengikat suite kanonik pada atribut privat `_components` tanpa manfaat fungsional baru.
- **Rekomendasi:** Tetapkan keputusan **`No-Go`** untuk migrasi FastMCP lintas-server (tetap gunakan registry kanonik `servers.base` + `servers.stdio_runner`), sesuai ketentuan PRD v3.1 §5 Fase 2 (*"No-go: tetap pada registry custom; spike dicatat sebagai keputusan, bukan kegagalan"*).
- **Status:** `accepted`
- **Keputusan:** Disetujui pemilik 2026-12-15: Keputusan resmi **`No-Go`** untuk migrasi FastMCP lintas-server (tetap pada registry kanonik `servers.base` + `servers.stdio_runner`); `fastmcp_spike.py` dan `test_fastmcp_document_spike.py` dipindahkan ke `archive/fastmcp_spike/` via `archive_paths.py`, port `8027` ditandai `deprecated`, dan `.venv.staging` dibersihkan.

---

### FINDING-11: `services/telegram-bot/` tidak aktif di runtime dan suite tesnya gagal collection karena impor legacy `integrations.telegram`

- **Fase:** Fase 4.2 (Audit Pra-Pemindahan)
- **Tanggal:** 2026-12-15
- **Ditemukan oleh:** Antigravity Agent (`TASK-358`)
- **Kategori:** Konsistensi Kode / Pengujian Legacy
- **Deskripsi:** Audit pra-pemindahan Fase 4.2 terhadap `services/telegram-bot/` (`1,9 MB`) menemukan:
  1. Tidak ada proses maupun unit systemd aktif (`0` proses, `0` unit aktif; `infrastructure/systemd/README.md:53` mencatat `mcp-telegram-bot.service` berstatus `inactive / disabled`).
  2. Direktori mencampur dua generasi kode: `main.py` (`65` baris, *dumb client* `python-telegram-bot` → `POST http://localhost:8001/api/v1/chat`) dan artefak lama pindahan `core/mcp-unified/integrations/telegram/` (`__init__.py:28`, `run.py:18`, `run_sql_bot.sh`, `bot_server_old.py`, serta 3 berkas `*.pid.stale-*`).
  3. Koleksi `pytest services/telegram-bot/tests` gagal dengan **3–5 collection errors** (`ImportError: attempted relative import beyond top-level package` & `ModuleNotFoundError: No module named 'integrations'`).
- **Dampak jika diabaikan:** Memindahkan `services/telegram-bot/` secara mentah ke `apps/bot/` akan memindahkan berkas mati/rusak ke struktur `apps/` baru tanpa tes hijau yang memverifikasi kontrak Telegram.
- **Rekomendasi:** Pilih salah satu sebelum eksekusi `apps/bot/`:
  - **Opsi A:** Pindahkan `services/telegram-bot/` ke `apps/bot/` apa adanya, hapus 3 berkas `*.pid.stale-*`, perbaiki impor relatif/paket agar `pytest apps/bot/tests` hijau, dan lengkapi uji fungsional sintetis jalur `platform="telegram"`.
  - **Opsi B (Disarankan):** Pindahkan hanya klien aktif `main.py` (+ utilitas/konfigurasi/uji fungsional Telegram yang bersih) ke `apps/bot/`, sedangkan artefak monolitik lama yang bergantung pada `integrations.telegram` & `core/mcp-unified` diarsipkan ke `archive/telegram-bot-legacy/` melalui `archive_paths.py`.
- **Status:** `accepted`
- **Keputusan:** Disetujui pemilik 2026-12-15 (**Opsi B**): klien aktif `main.py` dipisah ke `apps/bot/` lengkap dengan unit test offline (`apps/bot/tests/test_telegram_bot_client.py`), sedangkan sisa artefak monolitik lama `services/telegram-bot/` diarsipkan ke `archive/telegram-bot-legacy/` melalui `archive_paths.py`.

---

### FINDING-12: `services/task-scheduler/` berjalan aktif sebagai unit systemd sistem (`root`) `/etc/systemd/system/mcp-scheduler.service`

- **Fase:** Fase 4.2 (Audit Pra-Pemindahan)
- **Tanggal:** 2026-12-15
- **Ditemukan oleh:** Antigravity Agent (`TASK-358`)
- **Kategori:** Runtime / Batas `sudo` Systemd
- **Deskripsi:** `services/task-scheduler/` (`548 KB`, `4/4` tes lulus di `services/task-scheduler/tests/test_scheduler.py`) sedang berjalan **aktif** di produksi (`PID 1601`) lewat `/etc/systemd/system/mcp-scheduler.service` (dimiliki `root:root`). Unit tersebut mengikat:
  - `WorkingDirectory=/home/aseps/MCP/services/task-scheduler`
  - `Environment="PYTHONPATH=/home/aseps/MCP/services/task-scheduler"`
  - `ExecStart=/home/aseps/MCP/.venv/bin/python3 /home/aseps/MCP/services/task-scheduler/daemon.py`
  - `ExecStop=/home/aseps/MCP/.venv/bin/python3 /home/aseps/MCP/services/task-scheduler/daemon.py --stop`
  Selain itu, `enable_legal_agent_scheduler.sh`, `legal_agent_implementation.sh`, dan sebagian template di `templates.py` masih menyebut path pensiun `mcp-unified/...`.
- **Dampak jika diabaikan:** Memindahkan direktori `services/task-scheduler/` langsung tanpa pembaruan `/etc/systemd/system/mcp-scheduler.service` akan membuat `ExecStop` dan restart unit `mcp-scheduler.service` gagal (`exit status` file tidak ditemukan). Karena modifikasi `/etc/systemd/system/` dan `systemctl restart` membutuhkan `sudo` (dilarang bagi agen oleh Invariant #4), cutover tidak dapat dilakukan sepihak oleh agen.
- **Rekomendasi:** Eksekusi pemindahan `apps/scheduler/` dalam dua langkah terkoordinasi:
  1. Agen memindahkan kode ke `apps/scheduler/`, memperbarui `infrastructure/systemd/mcp-scheduler.service` serta skrip/dokumen terkait, memastikan tes lulus, dan mempertahankan symlink transisi sementara `services/task-scheduler -> ../apps/scheduler` (bila disetujui) atau menyiapkan instruksi rollback.
  2. Pemilik menyalin unit baru ke `/etc/systemd/system/mcp-scheduler.service` dan menjalankan `sudo systemctl daemon-reload && sudo systemctl restart mcp-scheduler`, baru setelah daemon aktif dari `apps/scheduler/` symlink transisi dapat dihapus.
- **Status:** `accepted`
- **Keputusan:** Disetujui pemilik 2026-12-15: langsung dipindah ke `apps/scheduler/` tanpa symlink transisi (`infrastructure/systemd/mcp-scheduler.service` & `apps/scheduler/` diperbarui; pemilik akan menjalankan cutover `sudo cp /home/aseps/MCP/infrastructure/systemd/mcp-scheduler.service /etc/systemd/system/mcp-scheduler.service && sudo systemctl daemon-reload && sudo systemctl restart mcp-scheduler`).

---

### FINDING-13: 16 berkas `workspace/satria-bot/` tercatat di `config/pii-baseline.json` sehingga `git mv` ke `apps/satria-bot/` akan memicu gagal `make pii-check`

- **Fase:** Fase 4.3 (Audit Pra-Pemindahan)
- **Tanggal:** 2026-12-15
- **Ditemukan oleh:** Antigravity Agent (`TASK-358`)
- **Kategori:** Gerbang PII / Baseline
- **Deskripsi:** `config/pii-baseline.json:511-574` mencatat 16 berkas di `workspace/satria-bot/` (`12` berkas tes `scripts/test_*.py` + `4` berkas `src/{access/service,memory_manager,sandbox_executor,whatsapp_client}.py`). Skrip `scripts/ops/scan_pii.py` melakukan pencocokan *exact path key* di baseline sehingga pemindahan berkas ke `apps/satria-bot/` akan dianggap sebagai 16 berkas baru mengandung PII dan mematahkan `make pii-check` / `make gate`.
- **Dampak jika diabaikan:** PR Fase 4.3 pasti gagal di `make pii-check` dan `make migrate-gate`.
- **Rekomendasi:** Pada PR Fase 4.3, relokasikan tepat 16 key path `workspace/satria-bot/...` → `apps/satria-bot/...` di `config/pii-baseline.json` dengan menjaga jumlah hitungan PII (`phone`, `nip`, `email`, `jid`) **identik (0 penambahan PII baru)** sesuai persetujuan pemilik, serta pastikan `make pii-check` dan `make secret-scan` keluar dengan `exit 0`.
- **Status:** `accepted`
- **Keputusan:** Disetujui pemilik 2026-12-16 dan dieksekusi pada Fase 4.3: tepat 16 key path direlokasi ke `apps/satria-bot/...` di `config/pii-baseline.json` dengan hitungan PII identik (`make pii-check` exit 0: 158 berkas, 0 pelanggaran baru; `make secret-scan` exit 0).

---

### FINDING-14: `workspace/satria-bot/` melayani dua daemon aktif (`:8105` unit root systemd & `:8106` `evaluasi-uu23-access` user unit) serta diimpor oleh skill aktif

- **Fase:** Fase 4.3 (Audit Pra-Pemindahan)
- **Tanggal:** 2026-12-15
- **Ditemukan oleh:** Antigravity Agent (`TASK-358`)
- **Kategori:** Runtime / Cutover Systemd & Konsumen Lintas-Skill
- **Deskripsi:** Audit Fase 4.3 menemukan bahwa selain `satria-cognitive-webhook` (`:8105`, unit root `/etc/systemd/system/satria-cognitive-webhook.service` + drop-in `20-ula-discovery.conf`), direktori `workspace/satria-bot/src/` juga menjalankan layanan aktif `:8106` (`evaluasi-uu23-access`, `access_app.py`) melalui unit systemd **user** `~/.config/systemd/user/evaluasi-uu23-access.service`, dan diimpor oleh `.agents/skills/laporan-rapat-harness/scripts/send_whatsapp.py:22`, `.agents/skills/notulensi-moderator/SKILL.md:449,471` (+ mirror `.github/skills/`), serta `servers/tests/security/test_ocr_pdf_hardening.py:37,58`.
- **Dampak jika diabaikan:** Pemindahan ke `apps/satria-bot/` tanpa memperbarui unit user `:8106`, script `send_whatsapp.py`, dan unit root `:8105` akan mematahkan pengiriman dokumen WhatsApp pada skill rapat serta menggagalkan restart `:8105` dan `:8106`.
- **Rekomendasi:** Laksanakan Fase 4.3 pada jendela pemeliharaan dalam urutan terkontrol:
  1. Buat git tag pra-Fase 4.3 (`pre-migration-phase4-3-20261215`) untuk rollback instan.
  2. Pindahkan `workspace/satria-bot/` → `apps/satria-bot/` (`git mv`), perbarui seluruh referensi repo (`Makefile`, `config/port-registry.json`, `config/knowledge-namespaces.json`, `config/pii-baseline.json`, `tests/test_requirements_ci_coverage.py`, `servers/tests/security/test_ocr_pdf_hardening.py`, `.gitignore`, skill `laporan-rapat-harness` & `notulensi-moderator` + sync Copilot mirror, serta `infrastructure/systemd/satria-cognitive-webhook.service` & `workspace/evaluasi-uu23-2014/deploy/systemd/evaluasi-uu23-access*.service`).
  3. Agen memperbarui & me-restart unit user `:8106` (`~/.config/systemd/user/evaluasi-uu23-access*.service`) tanpa `sudo`, lalu pemilik mengeksekusi cutover unit root `:8105` dengan `sudo cp ... && sudo systemctl daemon-reload && sudo systemctl restart satria-cognitive-webhook`.
  4. Jalankan uji gerbang penuh + verifikasi health `:3001`, `:8105`, `:8106`, `:8107`, `:8001` serta uji fungsional sintetis jalur Satria, Hasanah, dan Telegram.
- **Status:** `accepted`
- **Keputusan:** Disetujui pemilik 2026-12-16 dan dieksekusi pada Fase 4.3: `workspace/satria-bot/` dipindah ke `apps/satria-bot/`, skill `laporan-rapat-harness` & `notulensi-moderator` + mirror Copilot & seluruh referensi/skrip/test diperbarui, unit user `:8106` (`evaluasi-uu23-access`) sudah di-restart dari `apps/satria-bot/src`, dan unit root `:8105` (`infrastructure/systemd/satria-cognitive-webhook.service`) siap dieksekusi pemilik via `sudo cp /home/aseps/MCP/infrastructure/systemd/satria-cognitive-webhook.service /etc/systemd/system/satria-cognitive-webhook.service && sudo systemctl daemon-reload && sudo systemctl restart satria-cognitive-webhook`.
