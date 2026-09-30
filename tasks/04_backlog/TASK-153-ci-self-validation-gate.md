# TASK-153: CI Self-Validation Gate (actionlint + smoke run)

**Dibuat:** 2026-09-29
**Status:** BACKLOG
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

- [ ] Job `actionlint` berjalan pada setiap push/PR ke `main` dan bersifat **required**.
      `actionlint` menangkap: YAML invalid, `needs:` menunjuk job tidak ada,
      referensi matrix yang salah, `uses:` dengan ref tidak valid.
- [ ] Job `workflow-validate` menjalankan `yaml.safe_load` + pengecekan struktur
      (`jobs[*].runs-on` wajib ada) dengan skrip `scripts/validate_workflows.py`.
- [ ] `make lint` (atau target baru `make ci-lint`) menjalankan validasi workflow
      secara lokal, sehingga developer tidak bisa push workflow invalid.
- [ ] (Wajib) Menjalankan `semantic_analyze_file` (Serena) sebelum membaca atau
      memodifikasi file berukuran >100 baris.
- [ ] Gate ini terbukti menangkap error yang pernah terjadi: uji dengan
      memasukkan `": "` ke dalam plain scalar `run:` dan pastikan job gagal.

## Subtasks

- [ ] 153-A: Buat `scripts/validate_workflows.py` (port dari validator sementara
      yang dipakai saat perbaikan TASK-145) + unit test.
- [ ] 153-B: Tambah job `actionlint` di `.github/workflows/ci.yml`.
- [ ] 153-C: Tambah target `make ci-lint` yang menjalankan validator + actionlint.
- [ ] 153-D: Tambah `actionlint` ke `.pre-commit-config.yaml`.
- [ ] 153-E: Dokumentasikan alur "jalankan CI lokal sebelum push" di `DEPLOYMENT.md`.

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