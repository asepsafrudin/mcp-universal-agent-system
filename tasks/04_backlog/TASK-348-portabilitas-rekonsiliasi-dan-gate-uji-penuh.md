# TASK-348: Portabilitas Sisa, Rekonsiliasi Working-Tree, dan Gate Uji Penuh di Runner

**Dibuat:** 2026-12-04
**Status:** BERJALAN — **Fase D SELESAI** (perbaikan + bukti checkout bersih) · **Fase A: triase selesai, implementasi menyusul** · Fase C, B, E menunggu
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

- [~] 348-A: **Triase selesai** (15 runtime / 10 dokumentasi, tabel §6); implementasi portabilitas (buat `servers/paths.py`, ganti 15 berkas) **belum dikerjakan**
- [ ] 348-B: Commit `.github/skills/**` + verifikasi `make copilot-skills-check`
- [ ] 348-C: Commit tes & skrip kependudukan/naskah/docx yang dirujuk gate
- [ ] 348-D: Commit penghapusan 10 unit systemd + regenerasi `--prune` (bila perlu)
- [ ] 348-E: Triase 45 berkas modified → commit bertema (config, servers, scripts, docs)
- [ ] 348-F: `.gitignore` untuk `.coverage` & artefak; buang sisa `__pycache__`
- [x] 348-G: Reproduksi + perbaiki `test_tasks_manifest` di clone bersih (Fase D) — akar: manifest ter-commit merujuk TASK-342 untracked; diperbaiki dengan melacak berkas (`0bcaef57`); **3 passed** di worktree bersih + 5 kegagalan `test_modular_manifest` teridentifikasi
- [ ] 348-H: `skipif` biner OCR (Fase C)
- [ ] 348-I: Job `full-suite` (manual) + bukti hijau + PR ready (Fase E)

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
| `shared/__init__.py:17`, `shared/browser/adapters/lightpanda_adapter.py:26`, `shared/legal/research/vane_connector.py:1386,1642,2053`, `shared/generate_context_brief.py:19` | default runtime | **Perbaiki** | jalur orchestrator/shared, repo root, cache PDF, sys.path |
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
| 2026-12-04 | FASE A (TRIASE) SELESAI | Cline | 25 berkas dengan `/home/aseps` diklasifikasikan: **15 runtime** (path guard/DB/artefak) wajib diportabelkan, **10 dokumentasi/prompt/contoh** dibiarkan. Rekomendasi: satu sumber kebenaran `servers/paths.py` (`REPO_ROOT` dari `MCP_ROOT` atau lokasi berkas) dipakai 15 berkas. Tabel keputusan di §6 |

