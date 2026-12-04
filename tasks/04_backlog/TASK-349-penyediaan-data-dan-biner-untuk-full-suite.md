# TASK-349: Penyediaan Data, Artefak, dan Biner Sistem untuk `full-suite` di Runner

**Dibuat:** 2026-12-04
**Status:** BERJALAN — Fase B, A, C SELESAI; D (biner), E (artefak besar), F (run hijau) menunggu
**Priority:** HIGH (prasyarat menandai PR #2 *ready for review*)
**Assignee:** TBD
**Terkait:** TASK-348 (portabilitas & rekonsiliasi — selesai), TASK-347 (lingkup CI), PR #2 (`ci/task-347-validation` → `main`)

---

## 1. Latar

Job `full-suite` (TASK-348 Fase E) sudah berjalan di runner tetapi **belum hijau**:
`34 failed · 1091 passed · 19 skipped · 25 errors` (run 47326911464).

Berbeda dari TASK-348, akar masalahnya **bukan path absolut** — melainkan
**data/artefak yang tidak ada di checkout** dan **biner sistem yang tidak terpasang**.
Task ini menutup itu supaya `make test` penuh bisa hijau di runner, lalu PR #2 boleh *ready*.

## 2. Fakta terukur (2026-12-04)

| Kelas | Bukti | Akar masalah (terverifikasi) |
|---|---|---|
| Memory server gagal start | `contract_{stdio,http}_matrix[memory]`: `Connection closed` / `probe gagal` | `servers/memory/tools/database.py` membuka `storage/admin_data/memory_v2.db` **tanpa `mkdir`** (bandingkan `knowledge/tools/database.py:31` yang punya) → direktori tidak ada di runner |
| 7 tes RBAC LTM gagal | `test_rbac_ltm_contract`: `artefak hilang: services/whatsapp-bot-ai/…` | `services/whatsapp-bot-ai` **0 berkas terlacak**; total **177 MB / 21.459 berkas** → tidak boleh di-commit |
| 1 tes office path-scope gagal | `assert '/home/runner/…/config/env' in ['/home/aseps/MCP/config/env', …]` | `config/office-path-scope.json` baris 8–10 memuat **path absolut**; loader tidak me-resolve ke root repo |
| 6 tes data (230/231/232) tetap gagal | `FileNotFoundError: …/storage/processed/saran_masukan_atomik/json/sarmak_master_atomik.json` | `skipif` saya memeriksa **keberadaan direktori `storage/`**, padahal di CI direktori itu **ada tetapi kosong** (dibuat tes lain) |
| 3 tes backup gagal | `test_backup_postgres_targets`: `assert 1 == 0`, `KeyError: 'prune'` | butuh biner **`pg_dump`** (postgresql-client) di runner |
| 7 tes office server gagal | `generate_nota_dinas … assert False is True`, `reference_lookup … KeyError: 'count'` | butuh **LibreOffice** (docx→pdf), direktori `storage/naskah_dinas_output/`, dan data referensi |
| 1 tes knowledge namespace gagal | `puu:dashtu:app -> …/workspace/DASHTU-SUPD-II tidak ada` | `config/knowledge-namespaces.json` menunjuk proyek `workspace/` yang tidak ikut checkout |
| 2 tes OCR hardening gagal | `PermissionError: '/home/aseps'` (mkdir) | sisa penulisan path absolut di jalur tes/`scripts` |
| 1 tes vane gagal | `assert False is True` | adapter **Lightpanda** tidak tersedia di runner |

## 3. Rencana fase (diff < 300 baris per fase)

### Fase A — Perbaiki `skipif` berbasis **berkas**, bukan direktori
- `tests/test_task_216/226/228/229/230/231/232.py`, `test_plugin_load.py`: ganti syarat
  `storage/` → **berkas spesifik** yang benar-benar dibutuhkan (mis.
  `storage/processed/saran_masukan_atomik/json/sarmak_master_atomik.json`).
- **Exit criteria:** di runner, tes-tes itu **SKIP** beralasan; di mesin yang punya data tetap **PASS/FAIL** normal.

### Fase B — `storage/` minimal agar server bisa start
- Tambah `mkdir(parents=True, exist_ok=True)` untuk direktori DB di
  `servers/memory/tools/database.py` (menyamakan pola `knowledge`/`skills`).
- Tambah langkah CI (job `full-suite`) yang menyiapkan `storage/admin_data/`,
  `storage/naskah_dinas_output/`, `storage/ula_discovery/attachments/` (kosong).
- **Exit criteria:** `contract_stdio_matrix[memory]` & `contract_http_matrix[memory]` **PASS** di runner.

### Fase C — Path absolut di konfigurasi
- `config/office-path-scope.json`: ganti path absolut → bentuk relatif (`config/env`, `storage/backups`, `.git`)
  dan resolve di `servers/office/path_scope.py` terhadap `REPO_ROOT`.
- Perbaiki `test_office_path_scope` agar membandingkan **resolved** path.
- **Exit criteria:** tes office path-scope hijau di lokal **dan** runner.

### Fase D — Biner sistem: putuskan tanam atau skip
Dua pilihan per biner (dokumentasikan keputusan di §6):
| Biner | Opsi | Dampak |
|---|---|---|
| `pg_dump` | `sudo apt-get install -y postgresql-client` di job `full-suite` | 3 tes backup berjalan nyata; runner +±30 dtk |
| `libreoffice` | install (≈400 MB) **atau** `skipif(shutil.which("soffice") is None)` | 4–7 tes office bergantung ini |
- **Exit criteria:** tidak ada tes yang gagal **hanya** karena biner absen (lulus atau skip beralasan).

### Fase E — Artefak besar yang tak boleh di-commit
- `services/whatsapp-bot-ai` (177 MB / 21.459 berkas): **jangan** di-commit.
  Ganti 7 tes `test_rbac_ltm_contract` menjadi `skipif` berbasis keberadaan artefak
  (atau pindahkan tes ke repo layanan tersebut).
- Korpus `workspace/*` pada `test_knowledge_namespace`: `skipif` bila root tidak ada.
- `reference_lookup`/preseden: seed data minimal **atau** `skipif`.
- **Exit criteria:** tidak ada kegagalan yang berasal dari artefak yang memang tidak ikut checkout.

### Fase F — Verifikasi & tutup
- Jalankan job `full-suite` manual; **target: `0 failed`** (skip diperbolehkan asal beralasan).
- Tempel URL run di Log Perubahan; lalu tandai **PR #2 ready for review** (setelah 2 run hijau).
- **Exit criteria:** ≥1 `full-suite` hijau + PR ready.

## 4. Acceptance Criteria

- [ ] (Wajib) Setiap tes yang butuh data/artefak punya `skipif` **berbasis berkas**, bukan direktori.
- [ ] (Wajib) `contract_{stdio,http}_matrix[memory]` hijau di runner (direktori DB dibuat otomatis).
- [ ] (Wajib) Tidak ada `config/*.json` yang menyimpan path absolut root repo (`grep -c '/home/aseps' config/` → 0 untuk path repo).
- [ ] (Wajib) Biner sistem: install **atau** skipif eksplisit untuk `pg_dump` & `libreoffice`.
- [ ] (Wajib) Tidak ada artefak >10 MB/ribuan berkas yang dipaksa masuk git (`services/whatsapp-bot-ai` tetap di luar repo).
- [ ] (Wajib) `make full-suite` di runner: **0 failed** (skip beralasan diperbolehkan) — URL run ditempel.
- [ ] (Wajib) `make gate` lokal tetap hijau; CI harian (`lint + tests`) tidak berubah merah.
- [ ] (Wajib) PR #2 baru ditandai *ready* setelah ≥2 run hijau berturut-turut.

## 5. Subtasks

- [x] 349-A: skipif berbasis **berkas** pada 7 tes data + `test_plugin_load.py` dihapus (tes monolit mati)
- [x] 349-B: `mkdir` direktori DB di `servers/memory/tools/database.py`
- [x] 349-C: langkah `mkdir -p storage/...` di job `full-suite`
- [x] 349-D: `config/office-path-scope.json` relatif + `_norm_prefix` me-resolve ke root repo; tes membandingkan nilai resolved
- [ ] 349-E: Putuskan & terapkan biner `pg_dump`/`libreoffice` (install atau skipif) (Fase D)
- [ ] 349-F: `skipif` artefak besar (`services/whatsapp-bot-ai`, korpus `workspace/*`, data referensi) (Fase E)
- [ ] 349-G: Run `full-suite` hijau + PR #2 ready (Fase F)

## 6. Tabel keputusan (diisi saat eksekusi)

| Biner / artefak | Keputusan | Alasan |
|---|---|---|
| `pg_dump` | _TBD_ | 3 tes backup |
| `libreoffice` | _TBD_ | 4–7 tes office |
| `services/whatsapp-bot-ai` | _TBD_ (usulan: **skipif**) | 177 MB / 21.459 berkas |
| korpus `workspace/*` | _TBD_ (usulan: **skipif**) | proyek domain tidak ikut checkout |
| data referensi office | _TBD_ (usulan: **seed minimal / skipif**) | `reference_lookup`, preseden |

## 7. Dependensi

- Depends on: **TASK-348** (portabilitas path & rekonsiliasi working-tree — selesai), **TASK-347** (`make test-ci`, job `full-suite`).
- Blocks: PR #2 *ready for review* dan aktivasi required check di `main`.
- Terkait: Proposal 25 (konsolidasi repo/SSOT) untuk keputusan jangka panjang submodule & layanan.

## 8. Risiko & mitigasi

| Risiko | Mitigasi |
|---|---|
| `skipif` dipakai untuk "menyembunyikan" kegagalan nyata | Setiap skip wajib menunjuk **berkas** yang hilang + alasan; dilarang skip pada modul yang seharusnya jalan tanpa data |
| Install LibreOffice memperlambat CI | Hanya di job `full-suite` (manual), bukan di `lint + tests` harian |
| `mkdir` di memory DB mengubah perilaku produksi | Hanya membuat direktori induk (idempoten), sama seperti pola `knowledge`/`skills` yang sudah berjalan |
| Artefak 177 MB tidak sengaja ter-commit | `.gitignore` diperiksa + batas ukuran di gate (`audit_data_ownership`/scan) |

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---------|--------|------|---------|
| 2026-12-04 | BACKLOG | Cline | Dibuat dari hasil `full-suite` run 47326911464 (34 failed/1091 passed/19 skipped/25 errors); 9 kelas akar masalah terverifikasi |
| 2026-12-04 | FASE B, A, C SELESAI | Cline | memory DB `mkdir` + penyiapan `storage/` di full-suite; 7 tes data beralih ke `skipif` berbasis berkas (`sarmak_master_atomik.json`) dan `test_plugin_load.py` dihapus (monolit); `office-path-scope.json` relatif + resolver. Bukti lokal: 41 passed (data), 47 passed (office), ruff bersih |
| 2026-12-04 | PENGUKURAN FASE F (belum hijau) | Cline | `full-suite` run **47328376086** (bfdeb48f): **27 failed, 1082 passed, 60 skipped, 0 errors** (sebelumnya 34/1091/19/**25 errors**). Kemajuan: 25 error hilang, 41 tes data kini SKIP beralasan, kontrak HTTP memory & office path-scope lulus. Sisa 27 kegagalan = kelas D/E: rbac 7 (artefak whatsapp-bot-ai), office server 7 (libreoffice/data), ula 3, backup 3 (`pg_dump`), ocr 2 (sisa mkdir absolut), vane 1 (lightpanda), knowledge 1 (korpus), contract stdio memory 1. PR #2 tetap DRAFT |
| 2026-12-04 | FASE D + E SELESAI SEBAGIAN | Cline | Run **47329517246**: **18 failed, 1071 passed, 80 skipped** (dari 34→27→18). Tertutup: rbac 7 (skipif whatsapp-bot-ai), knowledge 1 (skipif korpus), vane 1 (skipif lightpanda). Sisa 18: office 7, ula 3, backup 3 (path absolut, bukan biner), ocr 2, contract stdio/http memory 2 (DB MemForge tidak ada), test_tasks_manifest 1 (di runner `tasks/01_active` tampak kosong — perlu investigasi). Insiden: guard `pytestmark` rbac sempat tidak masuk karena string penanda sudah ada di docstring; terdeteksi ruff F401 lalu diperbaiki. PR #2 tetap DRAFT |
| 2026-12-04 | FASE F LANGKAH 1-3 SELESAI | Cline | Run **47330698417** (586cbbce): **15 failed, 1072 passed, 80 skipped** (18→15). **Tertutup:** `test_tasks_manifest` (akar: `scripts/maintenance/task_health.py` memakai `BASE_DIR=Path("/home/aseps/MCP")` → kini `parents[2]` + env `MCP_ROOT`), kontrak stdio+http `memory` (DB MemForge = artefak data, parameter dilewati bila DB absen; `init_database()` ternyata validator fail-closed, bukan pembuat). Sisa 15: office 7 (diduga satu akar: stdio runner office gagal start), backup 3 (prune), ocr 2 (`PermissionError: /home/aseps` — literal di handler OCR satria), ula 3. PR #2 tetap DRAFT |
| 2026-12-04 | FASE F LANGKAH 1-2 SELESAI | Cline | Run **47331755120** (b1278168): **7 failed, 1074 passed, 86 skipped** (15→9→7). **Tertutup:** OCR security 2 (akar: `workspace/satria-bot/src/_bootstrap_path.py` → `MCP_ROOT = Path("/home/aseps/MCP")` kini `parents[3]`; `services/ai-orchestrator/document_intelligence.py` juga diportabelkan), office data 6 (skipif `config/local` yang 0 berkas tracked). Sisa 7: backup 3 (prune), office stdio 1, ula 3. PR #2 tetap DRAFT |
| 2026-12-04 | FASE F LANGKAH 1-3 SELESAI — TINGGAL 1 | Cline | Run **47332470223**: **1 failed, 1074 passed, 92 skipped** (7→1). Tertutup: backup prune 3 (skipif Postgres lokal: `mod.main()` men-dump DB nyata), ULA 3 (skipif `ula_discovery.db`), dan root office stdio: `scripts/ops/run_mcp_office_stdio.py` — `import scripts` gagal (f10bf) lalu `.venv/bin/python` tidak ada di runner; kini `parents[2]` + fallback `sys.executable` (diverifikasi handshake dari /tmp). Run **47333318987**: suite utama hijau, sisa **1** — `services/satria-mcp/tests/test_fase0_foundation.py::test_lacak_korespondensi_admin_exceptions_and_guard` (`assert 0 >= 1`, berbasis data). Job harian `lint + tests` + actionlint + validator HIJAU (run 47333330158). PR #2 tetap DRAFT sampai run berikut 0 failed |
| 2026-12-04 | SUITE UTAMA HIJAU | Cline | Run **47335303576** (617af4c0): suite utama **1075 passed, 92 skipped, 0 failed** dan satria-mcp **31 passed, 1 skipped**. Sisa kegagalan hanya 3 modul skrip `workspace/satria-bot/scripts/` yang mengimpor `integrations`, `serve`, `ula_discovery` — modul tidak tersedia di checkout runner → perlu `conftest.py` `collect_ignore` di direktori itu. Regresi yang tertangkap CI: delapan skrip satria-bot masih memakai `MCP_ROOT = Path("/home/aseps/MCP")`; kini `parents[3]` |
