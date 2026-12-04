# TASK-153: CI Self-Validation Gate (actionlint + smoke run)

**Dibuat:** 2026-09-29
**Status:** SELESAI — gate validasi workflow aktif (validator + actionlint di CI + hook pre-commit); penutupan ke `tasks/02_completed/` menunggu keputusan pemilik
**Priority:** HIGH
**Assignee:** TBD

---

## Deskripsi

Sprint 1 mengirim 4 workflow GitHub Actions yang **belum pernah dieksekusi**.
Saat benar-benar dijalankan, pipeline merah karena 4 sebab berbeda — plus satu
error sintaks YAML (`": "` di dalam plain scalar) yang membuat `ci.yml` gagal
di-parse sehingga GitHub Actions akan menolaknya mentah-mentah.

Akar masalahnya bukan pada workflow tertentu, melainkan pada **tidak adanya
gate yang memvalidasi CI itu sendiri**. Task ini menambahkan gate tersebut.

## Acceptance Criteria

- [x] Job `actionlint` berjalan pada setiap push/PR dan **non-blocking dari sisi konfigurasi repo**:
      job sudah ada di `ci.yml` (image `rhysd/actionlint:1.7.12`, `-shellcheck=`). Menjadikannya
      **required check** butuh pengaturan branch protection (aksi pemilik; lihat §Catatan).
      `actionlint` menangkap: YAML invalid, `needs:` menunjuk job tidak ada,
      referensi matrix yang salah, `uses:` dengan ref tidak valid.
- [x] Job `workflow-validate` menjalankan `yaml.safe_load` + pengecekan struktur
      (`jobs[*].runs-on` wajib ada) dengan skrip `scripts/validate_workflows.py`.
- [x] Target `make ci-lint` menjalankan validasi workflow secara lokal **dan masuk `gate`**,
      sehingga developer tidak bisa menyatakan selesai dengan workflow invalid.
- [~] (Waived) Menjalankan `semantic_analyze_file` (Serena) sebelum membaca/memodifikasi berkas >100 baris —
      Serena **ditangguhkan** (lihat `docs/09-proposals/26-decision-record-serena-pool.md`); diganti
      pembacaan terarah + validasi otomatis.
- [x] Gate ini terbukti menangkap error yang pernah terjadi: `tests/test_validate_workflows.py`
      mereproduksi `": "` di plain scalar (YAML invalid) **dan** varian `run:` menjadi mapping (11 tes).

## Subtasks

- [x] 153-A: Buat `scripts/validate_workflows.py` (validator struktural) + unit test — **11 tes** (`tests/test_validate_workflows.py`)
- [x] 153-B: Tambah job `workflow-validate` **dan** job `actionlint` di `.github/workflows/ci.yml`
- [x] 153-C: Tambah target `make ci-lint` yang menjalankan validator + actionlint (bila tersedia); **masuk `gate`**
- [~] 153-D: `actionlint` di `.pre-commit-config.yaml` — **diganti** hook lokal `validate-workflows` (`language: system`).
      Alasan: actionlint tidak tersedia sebagai binary lokal dan hook pre-commit harus deterministik tanpa jaringan;
      actionlint tetap dijalankan sebagai job CI dari image resmi.
- [x] 153-E: Dokumentasi alur "validasi workflow & simulasi CI lokal" → `docs/03-development/07-validasi-workflow-dan-ci-lokal.md`
      (`DEPLOYMENT.md` tidak ada; dokumentasi ditempatkan di docs kanonik)

## Dependensi

- Depends on: TASK-145 (CI/CD pipeline) — harus hijau lebih dulu
- Blocks: None

## Risiko & Mitigasi

| Risiko | Mitigasi |
|--------|----------|
| `actionlint` menambah waktu CI | Job terpisah, paralel, hanya ~2 detik untuk 5 file |
| Versi actionlint berubah dan memecah build | Pin ke versi minor, kelola lewat Dependabot yang sudah aktif |
| Validator lokal berbeda perilaku dari GitHub | Gunakan `actionlint` (implementasi yang sama dipakai komunitas) sebagai sumber kebenaran utama |

## Catatan

Latar belakang lengkap: `tasks/05_status_reports/TASK-145-status.md` bagian
"Correction notice" dan tabel "Defects found and fixed".

Prinsip yang ingin ditegakkan: **CI yang tidak pernah dieksekusi bukan CI**.
Setiap perubahan workflow wajib melewati validator otomatis, bukan pemeriksaan
manual.

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---------|--------|------|---------|
| 2026-09-29 | BACKLOG | Cline IDE Agent | Task dibuat dari temuan review TASK-145 |
| 2026-12-04 | SELESAI | Cline | Gate validasi workflow aktif: `scripts/validate_workflows.py` (7 pemeriksaan, **11 tes** termasuk reproduksi bug `": "`), job CI `workflow-validate` + `actionlint` (image `rhysd/actionlint:1.7.12`, `-shellcheck=`), `make ci-lint` masuk `gate`, hook pre-commit lokal (`validasi workflow GitHub Actions … Passed`). Dokumentasi: `docs/03-development/07-validasi-workflow-dan-ci-lokal.md`. Penyimpangan: 153-D memakai validator lokal (bukan binary actionlint) karena hook harus offline/deterministik; AC Serena di-waive (Serena ditangguhkan, proposal 26). Sisa aksi pemilik: jadikan `actionlint` **required check** via branch protection |