# TASK-213: Perbaikan Scanner `task_health.py` — `status_mismatch` Palsu & Regex AC Tanpa MULTILINE

**Dibuat:** 2026-10-17
**Status:** COMPLETED
**Priority:** LOW (higiene tooling — tidak memfailkan gate, tetapi mengotori laporan kesehatan 159 task)
**Assignee:** (agent)

**Target Komponen:**
- `scripts/task_health.py` (`Task._check_status_file`, `Task.get_health_issues`, `Task._parse_task_file`)
- Konsumen: `scripts/task-manager.py` (`audit`/`report`), `scripts/sync_tasks_manifest.py`, `tests/test_tasks_manifest.py`
- Test baru: `tests/test_task_health.py`

---

## 1. Latar Belakang & Justifikasi

Saat registrasi `TASK-212`, `task_health.py` melaporkan `status_mismatch` untuk **TASK-212** — padahal status berkas task (`BACKLOG`) dan status report (`BACKLOG`) **konsisten**. Scan seluruh papan menemukan **159 task** kena peringatan yang sama (termasuk TASK-208/209/211) → **sistemik**, bukan kasus satu task.

**Akar (terverifikasi):**
1. `_check_status_file()` memakai `re.search(r"## Current Status:\s*(.+)", ...)` — `\s*` **melintasi newline**, sehingga nilai yang tertangkap = baris **berikutnya** (mis. `## Progress Checklist`), bukan status.
2. `get_health_issues()` mendefinisikan `normalize_status` **lokal yang naive** (hanya `.strip().upper()`), tidak memetakan ke konstanta `STATUS_*` → perbandingan ikut meleset.
3. `_parse_task_file()` memakai `re.findall(r"^- \[[ x]\] (.+)", self.content)` **tanpa `re.MULTILINE`** → Acceptance Criteria **selalu 0** (memunculkan `missing_acceptance_criteria` di semua task).

Dampak: laporan kesehatan papan **menyesatkan** (159 false positive) dan AC tak pernah terbaca. `task-manager.py audit` sendiri bilang "No issues", jadi inkonsistensi antar-tool.

## 2. Tujuan

Memperbaiki scanner agar (a) **tidak** melaporkan `status_mismatch` palsu, (b) **tetap** mendeteksi mismatch yang nyata, (c) membaca Acceptance Criteria; tanpa mengubah perilaku gate (`tests/test_tasks_manifest.py`).

## 3. Ruang Lingkup

**Termasuk:** perbaikan regex/normalizer + **test unit** yang mengunci perilaku (agar fix terjaga).
**Non-goals:** mengubah skema task; mengubah gate/manifest; menyentuh berkas task individual.

## 4. Fase Kerja (bergate)

### Fase A — Reproduksi (read-only) — SELESAI 2026-10-17
- [x] A.1 Tunjukkan 3 cacat dengan potongan berkas + minimal satu task bersih yang salah dilaporkan.
- [x] A.2 Tetapkan perilaku benar (status-line satu baris; normalizer tunggal; AC multiline).
- **Gate A:** reproduksi + definisi perilaku benar. **Nol perubahan.**

### Fase B — Perbaikan + kunci dengan test — SELESAI 2026-10-17
- [x] B.1 Satu `normalize_status` kanonik (reuse konstanta `STATUS_*`), buang duplikat lokal.
- [x] B.2 Regex status dibatasi satu baris (`[ \t]*`), bukan lintas-newline.
- [x] B.3 Regex AC diberi `re.MULTILINE`.
- [x] B.4 Tambah `tests/test_task_health.py`: (i) task konsisten → **0** `status_mismatch`; (ii) task mismatch nyata → tetap terdeteksi; (iii) AC terbaca.
- **Gate B:** `pytest tests/test_task_health.py tests/test_tasks_manifest.py` hijau; `task-manager.py audit` tetap **0 temuan**.

---

## 5. Acceptance Criteria (Definisi Selesai, terukur)

- [x] `status_mismatch` palsu = **0** untuk task yang statusnya konsisten (bukti: hitung ulang sebelum/sesudah; target `159 → 0`).
- [x] Task dengan mismatch **nyata** tetap terdeteksi (test negatif menggigit).
- [x] Acceptance Criteria terbaca (task contoh → >0 bullet; `missing_acceptance_criteria` hilang untuk task yang memang punya AC).
- [x] `make tasks-check` + `tests/test_task_health.py` hijau; `task-manager.py audit` **0 temuan**.
- [x] Tidak mengubah perilaku gate manifest.

## 6. Subtasks

- [x] TASK-213-A: Reproduksi 3 cacat + definisi perilaku benar (Fase A).
- [x] TASK-213-B: Perbaikan scanner + test pengunci (Fase B).

## 7. Dependensi

- Depends on: None. Terkait: TASK-212 (temuan muncul saat registrasinya).

## 8. Risiko & Mitigasi

| Risiko | Mitigasi |
|--------|----------|
| Perbaikan menyembunyikan mismatch nyata | Test negatif eksplisit (mismatch asli harus tetap muncul) |
| Regresi pada konsumen (`audit`/`report`) | Jalankan `task-manager.py audit` sebelum/sesudah + test |
| Perubahan util berdampak 159 task | Perubahan murni koreksi-deteksi; tidak menyentuh berkas task |

## 9. Catatan

- Jalankan lewat `/home/aseps/MCP/.venv/bin/python` (tanpa `sudo`).
- Perbaikan bersifat **deteksi** (bukan mutasi data task) — blast radius rendah, tapi tetap diverifikasi sebelum/sesudah.

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---------|--------|------|---------|
| 2026-10-17 | BACKLOG | Command Code Agent | Dibuat dari temuan pre-existing saat registrasi TASK-212: `status_mismatch` palsu pada 159 task (`\s*` lintas-newline + normalizer naive) & regex AC tanpa `re.MULTILINE` |
| 2026-10-17 | COMPLETED | Command Code Agent | Fase A+B selesai. `_check_status_file` kini mendukung `## Current Status:`, `## Status`, dan format legacy `**Status:**` dengan regex satu-baris `[ \t]*`; `get_health_issues` memakai `normalize_status` kanonik; AC memakai `re.MULTILINE`. Bukti: `status_mismatch` **162 → 0**, `missing_acceptance_criteria` **162 → 5** (5 task memang tanpa AC), 6 test baru hijau, `make tasks-check` 3 passed, `task-manager.py audit` 0 temuan |
