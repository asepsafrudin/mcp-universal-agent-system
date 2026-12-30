# TASK-348: Portabilitas Sisa, Rekonsiliasi Working-Tree, dan Gate Uji Penuh di Runner

**Dibuat:** 2026-12-04
**Status:** COMPLETED (2026-12-30) — Seluruh fase D, A, C, B1–B5, & E selesai; PR #2 (`ci/task-347-validation`) **MERGED** (`2026-12-08`). Pada `main` (`43c21bb8`+): `make lint`, `make copilot-skills-check`, `make contract-check`, `make test-ci`, dan `make test` penuh (`hub` + `satria-mcp` + `satria-bot` + `ai-orchestrator`) semuanya **hijau (`exit 0`)** setelah perbaikan kebocoran `sys.stdout` modul [stdio_runner.py](file:///home/aseps/MCP/servers/stdio_runner.py), `config/pii-baseline.json`, `bridge` parity, dan sinkronisasi `.github/skills/`.
**Priority:** HIGH (prasyarat menandai PR #2 *ready for review*)
**Assignee:** TBD
**Terkait:** TASK-347 (lingkup CI `make test-ci`), TASK-346 (isolasi uji), TASK-153 (gate validasi workflow), PR #2 (`ci/task-347-validation` → `main`)

---

## 1. Latar

CI kini **hijau** (run 47319009026, 3 job) tetapi hanya pada lingkup `make test-ci` (155 tes,
data-independent). `make test` **penuh** masih akan merah di runner karena tiga kelas utang
yang belum disentuh. PR #2 sengaja dibuka sebagai **draft** sampai task ini selesai.

## 2. Fakta terukur (2026-12-04, `ci/task-347-validation` @ `c7493cf8`)

| Metrik | Nilai | Bukti |
|---|---|---|
| Berkas sumber memakai path absolut `/home/aseps` | **25 berkas** (non-tes) | `grep -rln '/home/aseps' servers/ shared/ --include=*.py` |
| Working tree belum ter-commit | **69 untracked · 45 modified · 10 deleted** | `git status --porcelain` |
| `.coverage` | **tidak** di-gitignore | `grep '^\.coverage$' .gitignore` → 0 |
| Berkas dirujuk gate tapi untracked | `scripts/ops/kependudukan/`, `scripts/ops/lint_naskah_docx.py`, `scripts/ops/sync_copilot_skills.py`, `servers/office/tools/docx_*.py`, `servers/tests/test_office_docx_tools.py`, `servers/tests/test_skills_registry.py` | `git status --porcelain \| grep '^??'` |
| Tes butuh biner OCR | `tests/test_kependudukan_db.py`, `tests/test_universal_extractor.py`, `servers/tests/test_ula_server.py::test_scanned_pdf_auto_ocr_preview_and_archive` | `grep -rln 'pytesseract\|pdf2image\|convert_from_path'` |

**Temuan yang HARUS diverifikasi, bukan diasumsikan:** pada run 47316471497, `tests/test_tasks_manifest.py`
gagal dengan klaim "manifest tanpa berkas" untuk 39 `active_tasks`. Namun pemeriksaan langsung
menunjukkan `git cat-file -e HEAD:tasks/01_active/TASK-109-…md` → **ADA**. Artinya penyebab sebenarnya
belum diketahui (kemungkinan: manifest pada commit itu menunjuk path lama, atau cwd/parent path berbeda
di runner). **Wajib direproduksi di clone bersih** sebelum diperbaiki.

## 3. Rencana fase (diff < 300 baris per fase)

### Fase A — Portabilitas sisa (R3)
- **Triase 25 berkas** menjadi: (i) **default runtime** (harus diportabelkan), (ii) **string dokumentasi/prompt**
  (boleh tetap, mis. teks bantuan di `servers/office/main.py`), (iii) **contoh/arsip** (`shared/examples/`,
  `shared/generate_context_brief.py`).
- Prioritas perbaikan (terbukti memengaruhi uji): `servers/decision/ml/trainer.py` (`ARTIFACT_DIR`),
  `servers/decision/ml/dataset.py`, `servers/memory/tools/database.py`, `servers/ula/tools/{db,path_guard,discovery_tools,intake_tools,pdf_extractor}.py`,
  `servers/document/tools/path_guard.py`, `servers/core/tools/path_security.py`, `servers/legal/tools/bphn_tools.py`,
  `servers/bridge/tools/gmail.py`, `servers/orchestrator/workflows/tool_bindings.py`.
- Pola seragam: default = `Path(__file__).resolve().parents[N]` (atau `os.environ.get(...) or …`),
  **tidak** mengubah perilaku bila env telah diset.
- **Exit criteria:** `grep -rln '/home/aseps' servers/ shared/ --include='*.py'` hanya menyisakan berkas
  kategori (ii)/(iii), dengan tabel keputusan di §6.

### Fase B — Rekonsiliasi working-tree (R4)
Keputusan per kelompok (bukan `git add -A`):
| Kelompok | Jumlah | Keputusan usulan |
|---|---|---|
| `.github/skills/**` (mirror Copilot) | 44 | **commit** (hasil `scripts/ops/sync_copilot_skills.py`; dijaga `copilot-skills-check`) |
| `tests/test_kependudukan_*.py` (10) + `test_lint_naskah_docx.py`, `test_generate_systemd_units.py`, `test_sync_copilot_skills.py` | 13 | **commit** (gate merujuknya) |
| `scripts/ops/{kependudukan/,lint_naskah_docx.py,sync_copilot_skills.py,benchmark_agent_skill_discovery.py}` + `scripts/generate_nd_irh_bundle.py` | 5 | **commit** |
| `servers/office/tools/docx_{audit,tools}.py` + `servers/tests/test_{office_docx_tools,skills_registry}.py` | 4 | **commit** |
| `infrastructure/systemd/*.service` | 10 **deleted** | **commit penghapusan** (unit modul sudah dipangkas generator; kebijakan 1 Des 2026) |
| `45 modified` (`config/*.json`, `.mcp.json`, `servers/office/main.py`, `scripts/ops/*`, `docs/*`, `.agents/skills/**`) | 45 | triase per area, commit atomik bertema |
| `.coverage`, `__pycache__`, artefak | — | **tambahkan ke `.gitignore`** |
- **Exit criteria:** `git status --porcelain` bersih (atau hanya menyisakan berkas yang eksplisit di-ignore),
  dan tidak ada berkas yang dirujuk gate tetapi untracked (`make lint` tanpa `[lint] SKIP`).

### Fase C — `skipif` biner OCR
- `tests/test_kependudukan_db.py`, `tests/test_universal_extractor.py`,
  `servers/tests/test_ula_server.py::test_scanned_pdf_auto_ocr_preview_and_archive`.
- Pola: `@pytest.mark.skipif(shutil.which("tesseract") is None or shutil.which("pdftoppm") is None, reason="butuh tesseract+poppler")`.
- **Exit criteria:** tes melaporkan **SKIP** beralasan di runner, tetap **PASS/FAIL** normal di mesin yang punya biner.

### Fase D — Reproduksi & perbaikan `test_tasks_manifest`
- Reproduksi di **clone bersih** (bukan kerja): `git clone . /tmp/clean && cd /tmp/clean && pytest tests/test_tasks_manifest.py -q`.
- Bandingkan `tasks/tasks_manifest.json` pada commit dengan hasil `sync_tasks_manifest.py`.
- Perbaiki penyebab sebenarnya (manifest basi **atau** perbedaan cwd), lalu jelaskan di §6.
- **Exit criteria:** tes lulus di clone bersih **tanpa** menjalankan sync (artinya manifest memang konsisten di repo).

### Fase E — `make test` penuh di runner
- Tambah job **manual** (`workflow_dispatch` saja) `full-suite` di `ci.yml`: checkout + submodule `core` +
  `make test` (bukan `test-ci`), agar bukti tersedia tanpa memblokir setiap push.
- Setelah hijau: PR #2 ditandai `ready for review`, lalu required check diaktifkan (aksi pemilik).
- **Exit criteria:** ≥1 run `full-suite` hijau dengan URL tercatat di §6.

## 3b. Bukti Fase D (2026-12-04) — `test_tasks_manifest` & `test_modular_manifest` di checkout bersih

Metode: `git worktree add --detach /tmp/wt_manifest HEAD` (checkout **dari commit**, bukan working tree),
lalu menjalankan tes dengan venv kerja.

**1) `tests/test_tasks_manifest.py` — SEBELUM perbaikan: 1 failed**
```
AssertionError: berkas task di manifest tidak ada:
  ['tasks/04_backlog/TASK-342-registry-hunian-mutasi-kependudukan-proposal.md']
```
**Penyebab pasti:** `tasks/tasks_manifest.json` (ter-commit) merujuk TASK-342 yang **tidak terlacak** —
manifest dibuat oleh `sync_tasks_manifest.py` di mesin yang melihat berkas untracked, lalu manifest-nya
ikut di-commit. Bukan masalah cwd/parent path seperti dugaan awal.
**Perbaikan:** lacak berkasnya (bukan menghapus entri) → commit `0bcaef57`.
**SESUDAH:** `3 passed` di checkout bersih pada commit baru. ✅

**2) `servers/tests/test_modular_manifest.py` — 5 failed / 20 passed / 1 skipped** (di checkout bersih)

| Tes gagal | Akar masalah (terukur) | Fase penyelesai |
|---|---|---|
| `test_expected_tools_matches_decorator_count` | manifest **ter-commit** `memory: 6`, `office: 23`; kode `12`/`26`. Selisih ada di `config/modular-servers.json` yang **modified tapi belum di-commit** | **B** |
| `test_non_unit_servers_have_no_stale_unit` | 10 unit `infrastructure/systemd/*.service` sudah dihapus di working tree, **penghapusan belum di-commit** | **B** (348-D) |
| `test_compose_file_is_valid_yaml` | `deployments/modular-mcp/docker-compose.yml` **ada lokal** karena submodule `deployments` ter-init; **tidak ada** di checkout bersih (submodule privat, tidak diambil CI) | **E** (keputusan) |
| `test_compose_declares_every_server_port` | idem | **E** |
| `test_compose_services_have_healthchecks` | idem | **E** |

**Implikasi:** 2 dari 5 kegagalan hilang hanya dengan **commit state yang sudah ada** (Fase B);
3 sisanya butuh keputusan atas submodule privat `deployments`:
(a) checkout dengan PAT/`SUBMODULE_TOKEN`, (b) `skipif` bila compose tidak ada (transparan),
atau (c) pindahkan `compose` ke repo utama (struktural, Proposal 25).

## 3c. Bukti Fase A — implementasi portabilitas (2026-12-04)

**Sumber kebenaran tunggal:**
- `servers/paths.py` (baru): `REPO_ROOT` dari `MCP_ROOT`/`MCP_WORKSPACE_ROOT`, fallback lokasi berkas.
- `shared/paths.py` (baru, di submodule `core`): deteksi berbasis **marker** `config/modular-servers.json`
  karena `shared` adalah symlink ke `core/shared` (sehingga `parents[N]` menghasilkan `<repo>/core`, bukan root).

**Migrasi:**
| Area | Berkas | Literal diganti |
|---|---|---|
| `servers/` | 13 berkas (path guard, DB memory/skills, ULA 5, office path_scope, decision trainer, legal bphn, orchestrator tool_bindings) | **19** |
| `shared/` (submodule) | `config.py`, `__init__.py`, `browser/adapters/lightpanda_adapter.py`, `generate_context_brief.py` | **10** |
| `shared/legal/research/vane_connector.py` | **ditunda** — berkas membawa WIP sesi lain (155 baris); perubahan saya dikembalikan agar tidak mencampur commit | 0 |

**Bukti:**
```
make lint                    → All checks passed!  (termasuk shared/)
ruff check shared servers    → All checks passed!
make test-ci                 → 155 passed
pytest servers/tests         → 708 passed, 1 skipped
python -c "shared.config.Settings().mcp_root"      → /home/aseps/MCP
python -c "lightpanda_adapter.REPO_ROOT"           → /home/aseps/MCP
CI run 47321928691 (4e5c4ab6, 3 job)               → success
```

**Temuan selama implementasi (dipelajari, bukan disembunyikan):**
1. `shared` = symlink ke `core/shared` → semua `Path(__file__).resolve().parents[N]` di `shared/`
   menunjuk `core/`, bukan root repo. Karena itu dipakai deteksi marker.
2. Impor yang diletakkan di tengah berkas memicu **E402** di lint CI (`lightpanda_adapter.py`,
   `generate_context_brief.py`). Lokal lolos karena saya sempat hanya menjalankan ruff pada `servers/`;
   `make lint` penuh (yang mencakup `shared/`) menemukannya.

## 3d. Bukti Fase C — `skipif` biner OCR (2026-12-04)

**Koreksi rencana berbasis bukti** (2 dari 3 berkas ternyata tidak perlu diubah):

| Berkas | Temuan | Tindakan |
|---|---|---|
| `tests/test_kependudukan_db.py` | hanya menyebut string `ocr_tesseract` pada data uji; **tidak** memanggil biner OCR | **tidak diubah** |
| `tests/test_universal_extractor.py` | **sudah** punya `_tesseract_has_osd()` + `skipif` (baris 195–205) | **tidak diubah** |
| `servers/tests/test_ula_server.py::test_scanned_pdf_auto_ocr_preview_and_archive` | memakai `pytesseract` dengan `lang="ind+eng"` (`servers/ula/tools/pdf_extractor.py:190-194`); rendering pakai PyMuPDF (bukan poppler) | **ditambah `skipif`** |

**Implementasi:** helper `_tesseract_ind_eng_ready()` — cek `shutil.which("tesseract")` **dan** `tesseract --list-langs`
memuat `ind` + `eng`, lalu `@pytest.mark.skipif(..., reason="butuh tesseract + data bahasa ind & eng …")`.

**Bukti dua arah:**
```
pytest …::test_scanned_pdf_auto_ocr_preview_and_archive            → 1 passed   (host: tesseract 5.3.4 + eng/ind/osd)
PATH=/nonexistent pytest …::test_scanned_pdf_auto_ocr_preview… -rs → 1 skipped  (alasan tercetak)
ruff check servers/tests/test_ula_server.py                        → All checks passed!
```

## 3e. Bukti Fase B1 — manifest & unit systemd (2026-12-04)

**Yang di-commit:**
| Commit | Isi |
|---|---|
| `5cfa6071` | `config/modular-servers.json` diselaraskan dengan kode: `memory 6→12`, `office 23→26`, plus `ops_mode` untuk 11 server (WIP sesi lain yang koheren dengan kebijakan runner, di-disclose) |
| `2695d7c8` | **10 unit** `infrastructure/systemd/*.service` dihapus + `mcp-modular.target` & `README.md` disegarkan |
| `92e84750` | `servers/office/tools/docx_tools.py` (+3 tool) & `docx_audit.py` + 2 tes **dilacak** |

**Temuan penting:** `servers/office/tools/docx_tools.py` **tidak terlacak** padahal sudah dirujuk
`TOOL_MODULES` di `servers/office/main.py:34` — artinya checkout bersih **gagal mengimpor** office server.
Ini breakage laten yang hanya terlihat di checkout bersih, bukan di mesin kerja.

**Dampak terukur (checkout bersih `92e84750`):**
```
pytest servers/tests/test_modular_manifest.py tests/test_tasks_manifest.py
  SEBELUM B1 : 5 failed, 20 passed, 1 skipped
  SESUDAH B1 : 3 failed, 25 passed, 1 skipped
```
Sisa 3 kegagalan semuanya `TestComposeFile` → `deployments/modular-mcp/docker-compose.yml`
berada di **submodule privat** yang tidak di-checkout CI → keputusan Fase E
(a: token/`SUBMODULE_TOKEN`, b: `skipif` transparan, c: pindahkan compose ke repo utama).


## 3f. Bukti Fase E (2026-12-04) — E-b selesai, full-suite BELUM hijau

### E-b — `skipif` compose (dipilih pemilik) ✅
`servers/tests/test_modular_manifest.py`: `TestComposeFile` diberi
`@pytest.mark.skipif(not COMPOSE_PATH.is_file(), reason="butuh submodule privat `deployments` …")`.

| Konteks | Hasil |
|---|---|
| Lokal (submodule ada) | 25 passed, 1 skipped |
| Checkout bersih (submodule absen) | **22 passed, 4 skipped** — 3 alasan compose tercetak, **0 gagal** |

### Job `full-suite` (manual) ✅ ditambahkan, ❌ belum hijau
`.github/workflows/ci.yml`: job `full-suite` dengan `if: github.event_name == 'workflow_dispatch'`,
checkout + submodule `core` + `make test` (timeout 45 mnt). Run: **47326911464**.

**Hasil:** `34 failed, 1091 passed, 19 skipped, 25 errors` (47,7 dtk).
Job lain pada run yang sama: `lint+tests` ✅, `validator workflow` ✅, `actionlint` ✅.

**Kelas kegagalan (untuk kerja lanjutan):**
| Berkas | Jumlah | Dugaan akar |
|---|---:|---|
| `servers/tests/test_rbac_ltm_contract.py` | 7 | artefak `services/whatsapp-bot-ai/**` tidak ter-checkout |
| `servers/tests/test_office_server.py` | 7 | butuh storage/template + LibreOffice; `reference_lookup` butuh data |
| `servers/tests/test_ula_server.py` | 3 | data/berkas ULA |
| `servers/tests/test_backup_postgres_targets.py` | 3 | butuh `pg_dump`/env |
| `servers/tests/security/test_ocr_pdf_hardening.py` | 2 | sisa path absolut `/home/aseps` (mkdir) |
| `tests/test_task_230/231/232` | 6 | `skipif` storage terlalu lemah: `storage/` **ada** di CI (dibuat tes lain) tetapi isinya kosong |
| `servers/tests/test_office_path_scope.py` | 1 | daftar deny masih memuat `/home/aseps/MCP/...` (dari config) |
| `servers/tests/test_knowledge_namespace.py` | 1 | korpora `workspace/DASHTU-SUPD-II` tidak ter-checkout |
| `contract_{stdio,http}_matrix[memory]` | 2 | memory server butuh `storage/` DB |
| `tests/unit/test_vane_connector_async.py` | 1 | Lightpanda tidak tersedia |

**Keputusan:** AC "≥1 full-suite hijau" **belum terpenuhi** → **PR #2 tetap DRAFT**;
work lanjutan disarankan sebagai task terpisah (data/artefak & biner sistem, bukan portabilitas path lagi).

## 4. Acceptance Criteria

- [ ] (Wajib) Tabel triase 25 berkas path absolut terisi; hanya kategori dokumentasi/contoh yang dibiarkan.
- [ ] (Wajib) `git status --porcelain` bersih (atau hanya artefak yang di-ignore); `.coverage` masuk `.gitignore`.
- [ ] (Wajib) Tidak ada lagi berkas yang dirujuk gate tetapi untracked → `make lint` tanpa baris `[lint] SKIP`.
- [ ] (Wajib) `test_tasks_manifest` & `test_modular_manifest` lulus di **clone bersih** (bukan hanya mesin kerja).
- [ ] (Wajib) Tes OCR memakai `skipif` biner (SKIP beralasan di runner, tetap uji nyata bila biner ada).
- [ ] (Wajib) `make test` penuh `pass`/`skip` di runner lewat job `full-suite` (bukti URL ditempel).
- [ ] (Wajib) `make gate` lokal tetap hijau sepanjang fase; tidak ada `sudo`, tidak ada operasi Git destruktif.
- [ ] (Wajib) Commit atomik per kelompok berkas; PR #2 diperbarui dengan ringkasan fase.

## 5. Subtasks

- [x] 348-A: **SELESAI** — triase (15 runtime/10 dokumentasi) + implementasi: `servers/paths.py` & `shared/paths.py`, 13 berkas server (19 literal), 4 berkas shared (10 literal); `vane_connector.py` ditunda (WIP sesi lain)
- [x] 348-B: `.github/copilot-instructions.md` + `.github/skills/**` (116 berkas) **dilacak**, beserta `scripts/ops/sync_copilot_skills.py` & `tests/test_sync_copilot_skills.py` sebagai generator/penjaga (`40dd5e8a`). `make copilot-skills-check` → 6 passed, `missing=0 changed=0 stale=0`
- [x] 348-C: Commit tes & skrip yang dirujuk gate — `docx_tools/docx_audit` (`92e84750`), kependudukan toolkit + 10 tes (`24d0a76c`), linter DOCX + tes (`71f9a586`), tes systemd (`9343074a`), 2 skrip (`a3c14c10`), 2 proposal (`c351fdfa`)
- [x] 348-D: Commit penghapusan 10 unit systemd + `mcp-modular.target`/`README` — `2695d7c8`
- [x] 348-B1: Selaraskan `config/modular-servers.json` (`memory 12`, `office 26`, `ops_mode`) — `5cfa6071`
- [ ] 348-E: Triase 45 berkas modified → commit bertema (config, servers, scripts, docs)
- [x] 348-F: `.gitignore` untuk `.coverage`/`coverage.xml`/`htmlcov` (`2a86894a`); `__pycache__`, `.pytest_cache`, `*.pyc` sudah diabaikan sejak awal (baris 86–88)
- [x] 348-G: Reproduksi + perbaiki `test_tasks_manifest` di clone bersih (Fase D) — akar: manifest ter-commit merujuk TASK-342 untracked; diperbaiki dengan melacak berkas (`0bcaef57`); **3 passed** di worktree bersih + 5 kegagalan `test_modular_manifest` teridentifikasi
- [x] 348-H: `skipif` biner OCR (Fase C) — hanya `test_ula_server` yang perlu; 2 berkas lain tidak memakai biner OCR (lihat §3d)
- [~] 348-I: Job `full-suite` (manual) **sudah ada & dijalankan** (run 47326911464); hasil 34 failed/1091 passed/19 skipped/25 errors → **belum hijau**, PR tetap DRAFT

## 6. Tabel keputusan (diisi saat eksekusi)

| Berkas / kelompok | Kategori | Keputusan | Alasan |
|---|---|---|---|
| `tasks/04_backlog/TASK-342-…md` | berkas dirujuk manifest tetapi untracked | **Dilacak** (commit `0bcaef57`) | manifest ter-commit menunjuk berkas ini → checkout bersih gagal |
| `config/modular-servers.json` (M) | state belum di-commit | **Commit di Fase B** | manifest stale (`memory 6→12`, `office 23→26`) memicu 1 tes gagal di checkout bersih |
| `infrastructure/systemd/*.service` (10 D) | state belum di-commit | **Commit penghapusan di Fase B** | 1 tes "unit basi" gagal di checkout bersih |
| `deployments/modular-mcp/docker-compose.yml` | isi submodule privat | **Keputusan di Fase E** | ada lokal, absen di checkout bersih → 3 tes compose gagal |
| `servers/decision/ml/trainer.py` | default runtime | **Perbaiki** | `ARTIFACT_DIR = Path("/home/aseps/MCP/data/decision")` |
| `servers/decision/ml/dataset.py:17` | contoh data latih | **Biarkan** | string sample training (`"baca isi file /home/aseps/MCP/README.md"`) |
| `servers/memory/tools/database.py:21` | default runtime | **Perbaiki** | default `MEMORY_DB_PATH` |
| `servers/ula/tools/db.py:17`, `discovery_tools.py:18`, `pdf_extractor.py:33`, `intake_tools.py:42-43` | default runtime | **Perbaiki** | DB + direktori arsip/upload ULA |
| `servers/ula/tools/path_guard.py:16,29,30` | kebijakan path | **Perbaiki** | allowed roots + always-denied (`config/env`, `.git`) |
| `servers/office/path_scope.py:37,51,52,53` | kebijakan path | **Perbaiki** | allowed roots + always-denied |
| `servers/document/tools/path_guard.py:16`, `servers/core/tools/path_security.py:14` | kebijakan path | **Perbaiki** | allowed roots |
| `servers/skills/tools/database.py:29` | default runtime | **Perbaiki** | `SKILLS_REGISTRY_DIR` default |
| `servers/legal/tools/bphn_tools.py:25` | default runtime | **Perbaiki** | `_REPO_ROOT` |
| `servers/orchestrator/workflows/tool_bindings.py:26` | default runtime | **Perbaiki** | `_WORKSPACE_ROOT` |
| `shared/config.py:29,31,49,93` | default runtime (dataclass) | **Perbaiki** | `mcp_root`, `allowed_directories`, binary & DB default |
| `shared/__init__.py:17`, `shared/browser/adapters/lightpanda_adapter.py:26`, `shared/legal/research/vane_connector.py:1386,1642,2053`, `shared/generate_context_brief.py:19` | default runtime | **Selesai** untuk `config.py`, `__init__.py`, `lightpanda_adapter.py`, `generate_context_brief.py`; `vane_connector.py` **ditunda** | `shared` symlink → butuh `shared/paths.py` (marker); `vane_connector.py` membawa WIP sesi lain (155 baris) sehingga tidak dicampur |
| `servers/office/main.py:328`, `stdlib_server.py:60` (stdio_server) | teks instruksi tool | **Biarkan** | contoh path pada prompt yang dibaca LLM |
| `servers/bridge/tools/gmail.py:43`, `servers/knowledge/tools/database.py:45-46`, `shared/prompt_tiers.py:130`, `shared/generate_context_brief.py:9-11,39` | dokumentasi/docstring | **Biarkan** | bukan jalur eksekusi |
| `shared/examples/quickstart.py` | contoh | **Biarkan** | bukan jalur produksi |

**Rekomendasi implementasi (belum dikerjakan):** buat satu sumber kebenaran `servers/paths.py`
(`REPO_ROOT` dari `MCP_ROOT` env atau lokasi berkas) lalu ganti 15 berkas runtime agar mengimpornya;
berkas kebijakan path (`*_guard.py`, `path_scope.py`, `path_security.py`) memakai `str(REPO_ROOT)` pada
daftar allow/deny agar semantiknya tetap sama di mesin mana pun.

## 7. Dependensi

- Depends on: **TASK-347** (lingkup `make test-ci`), **TASK-346** (isolasi uji & `tests/` di gate), **TASK-153** (gate workflow).
- Blocks: penandaan PR #2 sebagai *ready for review* dan aktivasi required check di `main`.
- Terkait: Proposal 25 (konsolidasi repo & SSOT) — khususnya keputusan jangka panjang soal submodule `core`/`deployments`.

## 8. Risiko & mitigasi

| Risiko | Mitigasi |
|---|---|
| Mass-commit working tree mencampur pekerjaan sesi lain tanpa review | Commit per kelompok + tabel keputusan; tidak memakai `git add -A` |
| Portabilitas mengubah perilaku produksi (path DB/artefak) | Default hanya berubah bila env **tidak** diset; uji `make test` + `dev-smoke` setelah fase |
| `full-suite` merah berulang lalu dimatikan | Job manual (tidak memblokir push), satu penyebab per commit, bukti URL wajib |
| Menghapus tes monolit berlebih | Fase B hanya **commit penghapusan unit systemd**; penghapusan tes sudah selesai di TASK-346 |

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---------|--------|------|---------|
| 2026-12-04 | BACKLOG | Cline | Task dibuat dari sisa utang TASK-347 §3c + PR #2 draft; 25 berkas path absolut, 69 untracked/45 modified/10 deleted, `.coverage` belum di-ignore, penyebab `test_tasks_manifest` belum diketahui |
| 2026-12-04 | FASE D SELESAI | Cline | Direproduksi di `git worktree` bersih: `test_tasks_manifest` gagal karena manifest ter-commit merujuk **TASK-342 yang untracked** → dilacak (`0bcaef57`), kini **3 passed**. `test_modular_manifest` di checkout bersih: **5 failed** — 2 sebab sudah pasti (manifest stale `memory 6→12`/`office 23→26`, 10 unit systemd terhapus belum di-commit) → Fase B; 3 sebab = compose di submodule privat `deployments` → keputusan Fase E. Detail §3b |
| 2026-12-04 | FASE A SELESAI (IMPLEMENTASI) | Cline | `servers/paths.py` + `shared/paths.py` (marker); 13 berkas server (19 literal) & 4 berkas shared (10 literal) dimigrasikan. Submodule `core` dua commit (`95a3235`, `af21a89`) + bump pointer di parent. Bukti: `make lint` hijau (termasuk `shared/`), `make test-ci` 155, `servers/tests` 708, CI `4e5c4ab6` success. Temuan: `shared` symlink→`core/shared` butuh marker; E402 tertangkap di CI karena lokal hanya `servers/` yang di-ruff. `vane_connector.py` ditunda (WIP sesi lain) |
| 2026-12-04 | FASE C SELESAI | Cline | Koreksi berbasis bukti: hanya `test_ula_server` yang perlu `skipif` (2 berkas lain tidak memakai biner OCR / sudah punya). Helper `_tesseract_ind_eng_ready()` cek biner + lang ind&eng. Bukti dua arah: 1 passed (host) dan 1 skipped beralasan (`PATH=/nonexistent`). Detail §3d |
| 2026-12-04 | FASE B1 SELESAI | Cline | Commit manifest (`5cfa6071`), 10 unit systemd (`2695d7c8`), dan `docx_tools/docx_audit`+2 tes (`92e84750`) yang ternyata **untracked padahal dirujuk TOOL_MODULES**. Checkout bersih: kegagalan manifest **5 → 3** (sisa 3 = compose/submodule). Detail §3e |
| 2026-12-04 | B1 lanjutan: drift dokumen | Cline | CI menangkap `test_docs_manifest_drift` (office 26 vs doc 23). `docs/generated/mcp-stack.md` di disk sudah benar tetapi **belum di-commit** -> commit `3b9320e6`. Pelajaran: setelah mengubah manifest, jalankan `make docs-drift-check` (gate lokal) sebelum push |
| 2026-12-04 | FASE B2 SELESAI | Cline | `.coverage`, `.coverage.*`, `coverage.xml`, `htmlcov/` ditambahkan ke `.gitignore` (`2a86894a`); `git check-ignore` membuktikan `.coverage` terabaikan dan tidak lagi muncul di `git status`. Working tree turun: **69→63 untracked**, **45→41 modified**, **10→0 deleted**. Sisa: `.github/skills` 44, `tests` 12, `scripts` 5, `docs` 2 |
| 2026-12-04 | FASE B3 SELESAI | Cline | Mirror Copilot (146 berkas, 1,6 MB, semua teks) + generator & tesnya dilacak (`40dd5e8a`). `.github` bersih; `make copilot-skills-check` 6 passed, `missing=0 changed=0 stale=0`. Working tree: **63→17 untracked**, 41 modified. Sisa: `tests` 12 + `scripts` 5 (B4) |
| 2026-12-04 | FASE B4 SELESAI | Cline | 17 entri untracked terakhir di-commit dalam 5 kelompok atomik (`24d0a76c` kependudukan toolkit+10 tes, `71f9a586` linter DOCX+tes, `9343074a` tes systemd, `a3c14c10` 2 skrip, `c351fdfa` 2 proposal). Tes terkait: **54 passed**; ruff bersih; working tree kini **0 untracked / 41 modified / 0 deleted**. Insiden kecil: `index.lock` tertinggal dari rantai perintah yang berhenti — sudah hilang sendiri sebelum retry (tidak ada proses git aktif) |
| 2026-12-04 | FASE B5 SELESAI | Cline | 41 berkas modified di-commit dalam 5 tema (`4c0fcce1`, `c167d147`, `891fd676`, `cc3f878c`, `aa9a5eb4`). Gate lokal: lint OK, `test-ci` 155, `docs-drift` 5, `tasks-check` 3; CI **47326095096** (`aa9a5eb4`) success. Working tree bersih kecuali `core` (submodule WIP sesi lain). Rekonsiliasi selesai: **69 ?? / 45 M / 10 D → 0 / 0 / 0** |
| 2026-12-04 | FASE E (SEBAGIAN) | Cline | E-b `skipif` compose selesai (checkout bersih: 22 passed/4 skipped). Job `full-suite` manual ditambahkan & dijalankan (47326911464): `lint+tests`/`validator`/`actionlint` hijau, tetapi `make test` penuh **34 failed/1091 passed/19 skipped/25 errors** (kelas kegagalan di §3f). AC full-suite hijau **belum** terpenuhi → PR #2 tetap DRAFT |
