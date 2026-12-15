# PRD v3.1: Konsolidasi Bertahap MCP Universal Agent System

**Status**: Draft untuk persetujuan\
**Tanggal**: 2026-12-15\
**Menggantikan**: v2.2\
**Repo**: `asepsafrudin/mcp-universal-agent-system`

## 1. Latar Belakang dan Temuan Terverifikasi

PRD v2.2 mengasumsikan perlunya membangun ulang struktur (packages/, Criogen, MMG). Verifikasi terhadap repo menunjukkan kondisi berbeda:

| Temuan | Sumber | Dampak |
| --- | --- | --- |
| `servers/core/main.py` adalah FastAPI dengan registry custom (`@register_tool`, `servers.base`), endpoint `/tools/call` dan JSON-RPC `/messages`, plus `capability_guard`, `install_http_hardening`, `scrub_sensitive_data` | `servers/core/main.py` | Migrasi ke FastMCP harus mempertahankan guard keamanan; bukan sekadar mengganti dekorator |
| `config/modular-servers.json` adalah single source of truth untuk `mcp_servers.py`, generator systemd, compose, dan `servers/tests/test_modular_manifest.py`; tidak ada field `exposed`/SSE/consumers | manifest | Tidak boleh dihapus; test manifest sudah ada |
| `services/ai-orchestrator/` adalah backend MAF 1.19 + FastAPI (port 8001) untuk submodul `satria` dan `hasanah`, Telegram dan WhatsApp, dengan tool RAG/LTM (pgvector, port 5433) dan RBAC persona | README dan requirements orchestrator | Tidak bisa diarsipkan; melayani lebih dari Satria Bot |
| README hub menyebut LangGraph, sedangkan kode memakai MAF | README hub vs README orchestrator | Dokumentasi tidak konsisten |
| Klien IDE terhubung via stdio (`servers.stdio_runner <nama>`) di `.mcp.json` | `.mcp.json` | Tidak perlu gateway untuk saat ini |
| Jumlah tool per server (19/12/5/7/2/17/6/5/26/9/12) sesuai PRD lama | manifest | Baseline valid |

Terverifikasi kemudian: `services/ai-orchestrator/submodules/satria` bukan git submodule (`.gitmodules` hanya memuat `core` dan `deployments`), dan `maf_workflow.py` mengimpor modul orchestrator (`mcp_tools`, `rbac`, `token_callback`, `shared.*`, `submodules.hasanah.prompts`). Belum terverifikasi dan menjadi tugas Fase 0: isi lengkap `services/ai-orchestrator/`, status penghapusan `core/mcp-unified` (hanya dari README), isi `workspace/satria-bot/`, dan konsumen SSE.

## 2. Keputusan yang Berlaku

| # | Keputusan |
| --- | --- |
| 1 | `servers/` dan `config/modular-servers.json` tetap lokasi kanonik; tidak ada direktori `packages/` |
| 2 | `archive/` di-track di git |
| 3 | Criogen dan MMG: tidak ada skenario nyata, dikeluarkan dari PRD ke Backlog Eksplorasi |
| 4 | Spike FastMCP dilanjutkan (Fase 2) dengan keputusan go/no-go |
| 5 | Satria Bot dipindahkan ke `apps/` (hanya bot Node.js dari workspace/satria-bot; Fase 4, urutan paling akhir); submodules/satria tetap di ai-orchestrator |
| 6 | `services/ai-orchestrator/` tidak diarsipkan dalam PRD ini |
| 7 | Port tidak berubah: 3001, 8105, 8107 (Satria), 8001 (orchestrator), 8002-8019 (server MCP) |

## 3. Tujuan dan Non-Tujuan

**Tujuan**

1. Dokumentasi konsisten dengan kode.
2. Baseline perilaku tool (contract test) sebelum perubahan apa pun.
3. Konsolidasi server MCP berdasar bukti penggunaan.
4. Evaluasi FastMCP melalui spike dengan keputusan terdokumentasi.
5. Pemisahan kode bisnis ke `apps/` tanpa mengubah port atau perilaku, termasuk Satria Bot.
6. Legacy terpusat di `archive/` (tracked).

**Non-tujuan**: menulis ulang logika bisnis, migrasi LTM/KB, coding agent, CI/CD baru, mengganti MAF, Criogen, MMG, memindahkan atau mengarsipkan `ai-orchestrator`.

## 4. Struktur Target

```
mcp-universal-agent-system/
├── servers/            # tetap (kanonik)
├── config/             # tetap (manifest, port-registry)
├── apps/               # baru
│   ├── satria-bot/
│   ├── gdrive-index/
│   ├── bot/            # Telegram, bot non-Satria
│   └── scheduler/
├── services/           # tetap, berisi ai-orchestrator dan layanan yang belum dipindah
├── archive/            # tracked
├── core/, deployments/ # submodule, tetap
├── scripts/, docs/, tasks/, public/, infrastructure/, tests/
└── workspace/, storage/  # data, gitignore
```

Daftar root final disetujui di `docs/migration/ROOT.md`; tidak ada target angka tetap.

## 5. Fase

### Fase 0: Baseline dan Bukti (1-2 minggu)

- Rekonsiliasi dokumen: koreksi README hub (MAF vs LangGraph, status `core/mcp-unified`, stack kanonik), `.agents/AGENTS.md` bila perlu.
- **Rekam kondisi sekarang**: jalankan `make gate` dan `make contract-check`, catat hasil dan durasi. Yang merah diperbaiki atau dikarantina secara eksplisit sebelum migrasi.
- **Bekukan skema tool**: perluas matriks kontrak yang sudah ada (`servers/tests/test_contract_stdio_matrix.py`) agar menyimpan `name`, `description`, dan `inputSchema` tiap tool ke `servers/tests/baselines/<id>.json` lalu membandingkannya. Pastikan `storage/admin_data/memory_v2.db` ada, karena server `memory` di-skip tanpa DB itu.
- **Golden call** untuk tool read-only: mulai dari `document` (target spike), lalu beberapa tool read-only `core`, dengan fixture sementara tanpa jaringan dan kredensial.
- **Pengaman agent**: tetapkan satu agent eksekusi migrasi. Hook di `.commandcode/settings.json` hanya berlaku di Command Code; bila memakai Cline atau Antigravity, pasang pengaman setara. Tinjau `guard_shell.py` agar memblokir `git reset --hard`, `git push --force`, dan penghapusan di luar manifest. Plan mode melewati hook.
- **`make migrate-gate`**: gerbang cepat per PR (`lint`, `typecheck`, `contract-check`, test manifest, `docs-drift-check`, `pii-check`, `hooks-check`). `make gate` penuh dijalankan sebelum merge.
- **Branch per tugas** dengan `git worktree`; `PYTHON` di Makefile dan `venv_python` di manifest meng-hardcode `/home/aseps/MCP/.venv`, sehingga worktree dipakai untuk test saja, bukan untuk menjalankan layanan.
- **Log pemanggilan tool** semua server mulai aktif; observasi minimal 2 minggu untuk keputusan Fase 3.
- **Inventaris dependensi** (`docs/migration/DEPENDENCIES.md`): siapa mengimpor apa untuk `workspace/satria-bot/`, `services/ai-orchestrator/submodules/satria/`, `scripts/run_gdrive_index.py`, `skills/registry/`, `vendor/`, `src/`.
- **Inventaris Satria Bot**: kopling bot ke orchestrator (harus hanya lewat HTTP /api/v1, tanpa impor langsung), ketergantungan impor `maf_workflow.py`, lokasi sesi dan kredensial WhatsApp, data PII.
- **Backup**: git tag; jalankan `scripts/maintenance/backup_mcp_knowledge.py` lalu `verify_pg_restore.py` (restore ke klaster sementara) dan simpan hasilnya; salinan `.mcp.json` dan manifest.
- **Aturan migrasi singkat** di `docs/migration/` (satu server per PR, tanpa menyentuh port atau manifest tanpa persetujuan, urutan gerbang), dirujuk dari AGENTS.md lewat tautan tanpa menggandakan aturan.
- Inisialisasi `docs/migration/FINDINGS.md` (format di Bagian 9).

**Gerbang**: `make gate` hijau; baseline skema tool tersimpan untuk 11 server dan make contract-check hijau; log pemanggilan aktif; restore backup terbukti; inventaris selesai dan direview.

### Fase 1: Pembersihan Aman (1 minggu)

- Pindah ke `archive/` hanya yang terbukti tidak direferensikan (hasil inventaris Fase 0): `services/modular-mcp/`, `src/`, `vendor/impeccable/`.
- Pemindahan lewat manifest + dry-run default + abort bila daftar proteksi kosong (pola `prune_storage_backups.py`), bukan `mv` manual.
- Sebelum commit: cek ukuran (`du -sh`), `make pii-check`, secret scan. Isi `archive/` masuk riwayat git secara permanen.
- `scratch/` pindah ke `workspace/scratch/` (gitignore).
- Perbarui `port-registry.json` bila ada perubahan.

**Gerbang**: `make gate`; `bash scripts/ops/mcp_health_check.sh`; `git grep` path lama menghasilkan nol referensi.

### Fase 2: Spike FastMCP (2 minggu, go/no-go)

- Target: `mcp-document-server` (2 tool) diimplementasikan ulang dengan FastMCP, tetap di dalam `servers/`.
- Lingkungan staging: venv terpisah (`.venv.staging`) dan port terdaftar di `port-registry.json`. **`.venv` aktif tidak dipindah**, karena manifest meng-hardcode `venv_python`.
- Verifikasi yang wajib ada: kesetaraan kontrak (contract test), paritas `capability_guard`, `scrub_sensitive_data`, dan HTTP hardening; kompatibilitas transport stdio dan HTTP; upaya migrasi per tool; pemeliharaan versi FastMCP dan MCP SDK.
- **Keputusan go/no-go** ditulis di FINDINGS dan dibawa ke persetujuan manusia.
  - *Go*: migrasi server lain satu per PR, urutan risiko naik (skills, knowledge, ula, legal, office, bridge, memory, core). Setiap PR lulus contract test.
  - *No-go*: tetap pada registry custom; spike dicatat sebagai keputusan, bukan kegagalan.

**Gerbang spike**: kontrak identik, guard keamanan terbukti setara, `make gate` hijau.

### Fase 3: Konsolidasi Server (2 minggu, berbasis bukti)

- Keputusan memakai log pemanggilan Fase 0 (minimal 2 minggu) dan hasil `ss -tlnp`/log untuk SSE:
  - `document` digabung ke `office` bila tidak ada pemanggil berbeda.
  - `decision` dan `orchestrator` (yang `depends_on` decision) diarsipkan hanya bila nol pemanggilan dan nol konsumen.
  - `bridge` dievaluasi per tool dari log.
  - `legal` dipertahankan sampai ada bukti sebaliknya (konsumen CORS terdaftar).
  - SSE Office dan ULA dihapus hanya bila terbukti tanpa konsumen.
- Perubahan lewat `config/modular-servers.json`, generator systemd (`generate_systemd_units.py`), dan `port-registry.json`; lalu `test_modular_manifest.py`.
- Jumlah server yang diekspos ke klien ditentukan dari data penggunaan; tidak ada target angka tetap.

**Gerbang**: contract test hijau untuk server yang dipertahankan; test manifest hijau; health check.

### Fase 4: Pemisahan `apps/` (2-3 minggu)

Urutan risiko naik. Setiap langkah satu PR dengan rollback jelas.

1. **`apps/gdrive-index/`**: pindahkan `scripts/run_gdrive_index.py` dan `build_index_readme.py`. Perbarui allowlist `scripts/`, profil `gdrive-index` di `core/agent-framework/mcp_registry.py`, dan skill `.commandcode`/`.agents/skills/gdrive-index`. Pertahankan wrapper lama di `scripts/` yang memanggil lokasi baru selama transisi.
2. **`apps/bot/` dan `apps/scheduler/`**: bot Telegram (selain Satria) dan scheduler.
3. **`apps/satria-bot/`** (terakhir): hanya `workspace/satria-bot/` (bot Node.js Baileys port 3001, webhook FastAPI port 8105, MCP facade port 8107) dan `skills/registry/` bila Fase 0 membuktikan hanya dipakai bot ini.

**Ketentuan khusus Satria Bot**

- `services/ai-orchestrator/submodules/satria/` **tidak dipindah**. Folder ini bukan git submodule, dan `maf_workflow.py` mengimpor `mcp_tools`, `rbac`, `token_callback`, `shared.*`, serta `submodules.hasanah.prompts` dari orchestrator. Memindahkannya memutus impor dan memengaruhi hasanah.
- Kopling bot ke orchestrator hanya lewat HTTP (`/api/v1`, header `X-Webhook-Secret`). Fase 0 memastikan tidak ada impor langsung dari bot ke kode orchestrator; bila ada, ia dicatat sebagai temuan dan diputuskan sebelum pindah.
- `workspace/` di-gitignore sedangkan `apps/` di-track: sebelum commit pertama jalankan `make pii-check`, secret scan, dan periksa `.gitignore` untuk sesi dan kredensial WhatsApp. `storage/whatsapp/` tetap di lokasi asal.
- Port 3001, 8105, 8107, dan 8001 tidak berubah. Perbarui path di unit systemd, skrip start, dan `port-registry.json` bila ada.
- Invarian PDP (nomor telepon dan identitas dimasking di log) dipertahankan dan diuji.
- Pindah dilakukan di jendela pemeliharaan; versi lama dapat dipulihkan dari git tag.

**Gerbang**: `make gate`; health check 3001, 8105, 8107, 8001; **test fungsional**: kirim pesan uji (data sintetis) melalui jalur Satria, hasanah, dan Telegram, lalu bandingkan perilaku dengan baseline Fase 0; run nyata GDrive index menghasilkan README identik dengan baseline (bukan hanya `--dry-run`).

## 6. Kriteria Keberhasilan

| Metrik | Verifikasi |
| --- | --- |
| Kontrak tool tidak berubah | `make contract-check` |
| Manifest konsisten | `pytest servers/tests/test_modular_manifest.py` |
| Gate repo | `make gate` (lint, test, pii-check) |
| Kesehatan layanan | `bash scripts/ops/mcp_health_check.sh` |
| Tidak ada referensi mati | `git grep` path lama = 0 hasil |
| Port tidak berubah | `ss -tlnp` cocok dengan `config/port-registry.json` |
| Satria, hasanah, Telegram berfungsi | test fungsional dan health check |
| GDrive index identik | run nyata dibandingkan baseline |
| Dokumentasi konsisten | README hub, AGENTS, port-registry, manifest selaras (review manual) |
| FINDINGS bersih | tidak ada `Status: open` di akhir fase |

## 7. Tata Kelola Perubahan

**Persetujuan manusia wajib**: ubah `.mcp.json`; ubah manifest atau hapus/arsipkan server; ubah konfigurasi global agent (lewat `config/global/*` dan `sync_global_agent_config.py`, bukan edit manual); pemindahan Satria Bot; penghapusan permanen; eksekusi temuan out-of-scope.

**Otomatis**: penambahan test; pemindahan ke `archive/` via manifest dengan dry-run yang lolos pii-check.

Norma AGENTS.md tetap berlaku: rencana disetujui sebelum implementasi, tanpa `sudo`, konsultasi `port-registry.json` dan `cron-registry.json`, bukti eksekusi sebelum menyatakan selesai.

## 8. Risiko

| Risiko | Dampak | Mitigasi |
| --- | --- | --- |
| Guard keamanan hilang saat FastMCP | Tinggi | Spike dengan test paritas; no-go bila tidak setara |
| Kontrak tool berubah diam-diam | Tinggi | Golden call, bukan hanya nama/signature |
| Data LTM rusak | Tinggi | `backup_mcp_knowledge + verify_pg_restore di` Fase 0 |
| Orchestrator atau hasanah terputus saat bot Satria dipindah | Tinggi | submodules/satria dan orchestrator tidak dipindah; kopling HTTP diverifikasi; test fungsional |
| PII/secret masuk git (apps/, archive/) | Tinggi | pii-check, secret scan, tinjau `.gitignore` sebelum commit |
| Repo membengkak oleh archive tracked | Sedang | Cek ukuran sebelum commit; pindah berkas biner besar keluar |
| Referensi path tertinggal (allowlist, skill, registry) | Sedang | Inventaris Fase 0; `git grep` sebagai gerbang |
| Estimasi meleset (±9-12 minggu, eksekutor tunggal) | Sedang | Satu perubahan per PR; setiap fase dapat dihentikan dengan sistem utuh |

Backup dan pemulihan Postgres di luar `mcp_knowledge` tidak dicakup PRD ini.

## 9. Register Temuan (FINDINGS)

Temuan di luar scope dicatat di `docs/migration/FINDINGS.md` dalam 24 jam, tidak dieksekusi tanpa persetujuan manusia, direview di akhir tiap fase.

Format: `FINDING-<n>: judul`, Fase, Tanggal, Ditemukan oleh, Kategori, Deskripsi, Dampak jika diabaikan, Rekomendasi, Status (`open`/`accepted`/`rejected`/`deferred`), Keputusan.

## 10. Backlog Eksplorasi (di luar PRD)

Item hanya masuk pekerjaan bila memenuhi syarat: **skenario tertulis, metrik sukses, dan rencana kegagalan**.

| Kandidat | Catatan |
| --- | --- |
| Criogen (agent framework) | Belum ada skenario; MAF tetap sebagai orkestrasi |
| MMG (gateway MCP) | Belum ada masalah terdokumentasi yang diselesaikan; perubahan config Antigravity wajib lewat `config/global/*` |
| Pemindahan atau penggantian `ai-orchestrator` | Perlu inventaris konsumen sendiri (satria, hasanah, Telegram, RAG/LTM) |
| Coding agent, integrasi LTM/KB ke framework baru, JEV, multi-tenant | Pekerjaan baru, bukan migrasi |

## 11. Pertanyaan Terbuka

Tidak ada yang memblokir Fase 0. Hasil Fase 0 menentukan apakah `workspace/satria-bot/` punya impor langsung ke kode orchestrator dan apakah `skills/registry/` hanya dipakai Satria Bot.
