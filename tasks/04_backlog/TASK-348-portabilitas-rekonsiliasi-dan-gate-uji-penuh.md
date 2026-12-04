# TASK-348: Portabilitas Sisa, Rekonsiliasi Working-Tree, dan Gate Uji Penuh di Runner

**Dibuat:** 2026-12-04
**Status:** BACKLOG — menunggu go-ahead pemilik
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

- [ ] 348-A: Triase & portabilitas Fase A (+ tabel keputusan §6)
- [ ] 348-B: Commit `.github/skills/**` + verifikasi `make copilot-skills-check`
- [ ] 348-C: Commit tes & skrip kependudukan/naskah/docx yang dirujuk gate
- [ ] 348-D: Commit penghapusan 10 unit systemd + regenerasi `--prune` (bila perlu)
- [ ] 348-E: Triase 45 berkas modified → commit bertema (config, servers, scripts, docs)
- [ ] 348-F: `.gitignore` untuk `.coverage` & artefak; buang sisa `__pycache__`
- [ ] 348-G: Reproduksi + perbaiki `test_tasks_manifest` di clone bersih (Fase D)
- [ ] 348-H: `skipif` biner OCR (Fase C)
- [ ] 348-I: Job `full-suite` (manual) + bukti hijau + PR ready (Fase E)

## 6. Tabel keputusan (diisi saat eksekusi)

| Berkas / kelompok | Kategori | Keputusan | Alasan |
|---|---|---|---|
| `servers/decision/ml/trainer.py` | default runtime | _TBD_ | `ARTIFACT_DIR` absolut memblokir uji di runner |
| `servers/office/main.py`, `stdio_server.py` | teks prompt/dokumentasi | _TBD_ | kemungkinan hanya contoh path pada instruksi tool |
| `shared/examples/quickstart.py` | contoh | _TBD_ | bukan jalur produksi |
| `test_tasks_manifest` di runner | bug/regresi tak diketahui | _TBD_ | wajib direproduksi di clone bersih dulu |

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

