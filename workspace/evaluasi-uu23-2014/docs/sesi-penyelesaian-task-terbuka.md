# Sesi Penyelesaian Task Terbuka (Titik Mulai)

> **Baca berkas ini lebih dulu** di sesi baru. Titik serah terima untuk **menuntaskan seluruh task yang dibuka
> pada sesi verifikasi 2026-10-17**. Dibuat: **2026-10-17**. Prinsip: **recon read-only dulu**, tiap fase punya
> gate bukti, dan **jangan memulai mutasi tanpa go-ahead pemilik**.

## 1. Tujuan sesi

Menuntaskan semua task terbuka berikut, **berurutan, bergerbang**, dengan bukti eksekusi per fase — tanpa
mengulang investigasi yang sudah dilakukan.

## 2. Daftar task terbuka (agenda)

| Task | Jenis | Kondisi sekarang | Titik mulai |
| :--- | :--- | :--- | :--- |
| **TASK-211** | Verifikasi manual pelipatan 11 berkas sumber (nol-record) | **COMPLETED** — 11/11 `by-design (folding)`; atestasi `storage/attestations/arsip/TASK-211_folding_11_berkas.jsonl`; keputusan **#26** | `tasks/02_completed/TASK-211-…` + `docs/sesi-verifikasi-folding-11-berkas.md` |
| **TASK-212** | Investigasi & remediasi **record ganda** (KL-17 ×11, KL-26 ×3) | **COMPLETED** — Fase A+B; dedup **839 → 825**; auditor exit 0; keputusan **#27** | `tasks/02_completed/TASK-212-…` + `docs/investigasi-record-ganda.md` |
| **TASK-213** | Perbaikan scanner `task_health.py` (`status_mismatch` palsu 159 task; regex AC tanpa MULTILINE) | **COMPLETED** — `status_mismatch` **162 → 0**; AC terbaca; 6 test baru | `tasks/02_completed/TASK-213-…` |
| **TASK-214** | HTML matriks — render tabel verbatim per dokumen | **COMPLETED** — `--source-tables`; Kulon Progo 3 blok / 39 baris / **116 sel OK**; `GET :8085` **200** | `tasks/02_completed/TASK-214-…` |
| **TASK-215** | Cabang desain “arah pindah” (`RELOKASI` + `pindah_ke`) | **COMPLETED** — Fase A+B+C; 11 record; guard lint; keputusan **#28** | `tasks/02_completed/TASK-215-…` + `docs/pertimbangan-arah-pindah.md` |

### 2.1 Status verifikasi manual TASK-211 (per berkas)
**11/11 terverifikasi `by-design (folding)`** (keputusan **#26**):
`08_Bapanas`, `14_Kemenhub` (nol-butir sah, lampiran di berkas 15), `15_Kulon_Progo`, `16_Bappenas`,
`20/21/22_Kemenpora` (20 = duplikat hulu B19), `25_Kemenekraf` (duplikat hulu B26), `32_BPOM`,
`34/36_Kemenhub(BKKBN)` (34 = narrative kajian 230 hal).
> Catatan: saat memeriksa `16_Bappenas` ditemukan cacat record ganda → **TASK-212** (Fase A selesai, Fase B tertahan).

## 3. Item parkir → **kini terdaftar sebagai task**

1. **TASK-214** (MEDIUM) — **HTML matriks**: render tabel per-dokumen (contoh Kulon Progo); sumber = tabel markdown **berkas sumber** (bukan record). **COMPLETED 2026-10-17** — flag `--source-tables`; 3 blok / 39 baris / **116 sel OK**; `GET :8085` **200**.
2. **TASK-215** (MEDIUM) — **cabang desain "arah pindah"**: enum `RELOKASI` + field `pindah_ke` (dalam ruang UU 23; instrumen luar → `keterangan`). Inventaris 40 kandidat siap (`scripts/audit_arah_pindah.py`); **Fase A SELESAI** (`docs/pertimbangan-arah-pindah.md`, checklist D1–D6); **Fase B menunggu keputusan pemilik**; Fase C = implementasi bergerbang.

## 4. Mulai dari mana (start from X)

1. **Recon read-only dulu** — jangan percaya klaim, verifikasi live:
   ```bash
   cd /home/aseps/MCP
   python3 scripts/task-manager.py audit            # harus 0 temuan
   python3 -m pytest tests/test_tasks_manifest.py -q
   git status -sb | head -1                          # induk + submodules
   ```
2. **Sisa pekerjaan:** **TASK-207 Fase 2–3** (Fase 1 selesai — definisi: [`definisi-metrik-gerbang-3-kelas.md`](definisi-metrik-gerbang-3-kelas.md); handoff: [`sesi-task-207-redefinisi-metrik.md`](sesi-task-207-redefinisi-metrik.md)) dan **tier B arah pindah** (24 unik, tinjauan manual). TASK-212/215 sudah dieksekusi (#27/#28).
3. **Jangan** menjalankan ulang mutasi dataset tanpa `.bak` + dry-run + `--apply` (protokol tetap berlaku).

## 5. Bacaan wajib

1. `docs/lanjutan.md` — status & konvensi proyek.
2. `docs/sesi-verifikasi-folding-11-berkas.md` — konteks TASK-211.
3. `docs/keputusan.md` — **#23/#24** (pola nol-record/registry `NOL_BUTIR`).
4. `README.md` §4 (taksonomi) & §6 (temuan terbuka).
5. `.agents/workflows/task-management-system.md` — protokol verifikasi task.

## 6. Protokol & guardrail

- Interpreter: `/home/aseps/MCP/.venv/bin/python` (**tanpa `sudo`**).
- **Proyek `workspace/evaluasi-uu23-2014` tidak dilacak git** — integritas via hash `inputs/SOURCES.json`.
- Dataset kanonik = `storage/processed/saran_masukan_atomik/json/sarmak_master_atomik.{json,jsonl}` (di hub).
- Setiap mutasi dataset/DB: **`.bak` + dry-run default + `--apply` + persetujuan pemilik**.
- Gate lokal: `make tasks-check` + `make lint`; untuk mutasi dataset → **lint kanonik hijau** (`scripts/lint_sarmak_atomik.py`).
- Regenerasi manifest task: `python3 scripts/sync_tasks_manifest.py`.

## 7. Definisi "selesai" (sesi) — status 2026-10-17

- **TASK-211**: ✅ **SELESAI** — 11/11 `by-design`; atestasi `storage/attestations/arsip/TASK-211_folding_11_berkas.jsonl`.
- **TASK-212**: ✅ **SELESAI** — Fase A (akar deterministik) + Fase B (dedup **839 → 825**, lint/PG/manifest hijau) · keputusan **#27**.
- **TASK-213**: ✅ **SELESAI** — `status_mismatch` **162 → 0**; mismatch nyata tetap terdeteksi; 6 test hijau.
- **Parkir §3**: ✅ TASK-214 selesai; TASK-215 **selesai** (`RELOKASI` + `pindah_ke`, 11 record, guard lint) · keputusan **#28**.

## 8. Angka/rujukan cepat

- Master: **825 record** (pasca dedup #27); manifest **44 dok**; `nol_butir: 1` (`KL-14`).
- Duplikat: **0** (KL-17 ×11 & KL-26 ×3 dihapus; sumber 11 heading → 11 record, 3 → 3).
- Arah pindah: **`RELOKASI` 11** (A=5, D=6); tier B=24 unik belum direlabel.
- Skrip bukti: `scripts/audit_folding_sumber.py` (TASK-211) · `scripts/audit_record_ganda.py` (TASK-212) · `scripts/audit_arah_pindah.py` (TASK-215).
- Kandidat arah pindah: **A=5** (eksplisit) · **B=24 unik** (tipe bergerak tanpa tujuan, pasca-dedup) · **D=6** (perubahan status dasar/non-dasar) · **C=3** (verba tanpa alamat).
