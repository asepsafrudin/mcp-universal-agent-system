# TASK-213: Perbaikan Scanner `task_health.py` — `status_mismatch` Palsu & Regex AC Tanpa MULTILINE

**Dibuat:** 2026-10-17
**Status:** BACKLOG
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

### Fase A — Reproduksi (read-only)
- [ ] A.1 Tunjukkan 3 cacat dengan potongan berkas + minimal satu task bersih yang salah dilaporkan.
- [ ] A.2 Tetapkan perilaku benar (status-line satu baris; normalizer tunggal; AC multiline).
- **Gate A:** reproduksi + definisi perilaku benar. **Nol perubahan.**

### Fase B — Perbaikan + kunci dengan test
- [ ] B.1 Satu `normalize_status` kanonik (reuse konstanta `STATUS_*`), buang duplikat lokal.
- [ ] B.2 Regex status dibatasi satu baris (`[ \t]*`), bukan lintas-newline.
- [ ] B.3 Regex AC diberi `re.MULTILINE`.
- [ ] B.4 Tambah `tests/test_task_health.py`: (i) task konsisten → **0** `status_mismatch`; (ii) task mismatch nyata → tetap terdeteksi; (iii) AC terbaca.
- **Gate B:** `pytest tests/test_task_health.py tests/test_tasks_manifest.py` hijau; `task-manager.py audit` tetap **0 temuan**.

---

## 5. Acceptance Criteria (Definisi Selesai, terukur)

- [ ] `status_mismatch` palsu = **0** untuk task yang statusnya konsisten (bukti: hitung ulang sebelum/sesudah; target `159 → 0`).
- [ ] Task dengan mismatch **nyata** tetap terdeteksi (test negatif menggigit).
- [ ] Acceptance Criteria terbaca (task contoh → >0 bullet; `missing_acceptance_criteria` hilang untuk task yang memang punya AC).
- [ ] `make tasks-check` + `tests/test_task_health.py` hijau; `task-manager.py audit` **0 temuan**.
- [ ] Tidak mengubah perilaku gate manifest.

## 6. Subtasks

- [ ] TASK-213-A: Reproduksi 3 cacat + definisi perilaku benar (Fase A).
- [ ] TASK-213-B: Perbaikan scanner + test pengunci (Fase B).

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
