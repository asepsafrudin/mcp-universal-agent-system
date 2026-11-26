# TASK-235 Status Report

**Task:** [TASK-235: Normalisasi 16 Residual Baseline Relasional UU 23/2014](../02_completed/TASK-235-normalisasi-residual-baseline-relasional-uu23.md)  
**Last Updated:** 2026-10-20  
**Updated By:** Antigravity Agent  
**Status:** COMPLETED  

---

## 1. Ringkasan Eksekutif

TASK-235 telah **selesai 100% (COMPLETED)**. Seluruh 16 residual relasional baseline UU 23/2014 berhasil dinormalisasi dan direkonsiliasi secara penuh:
- Paritas **konten** baseline relasional UU 23/2014 menjadi **492/492 atom (100%)** tanpa whitelist `SECONDARY_RESIDUALS` (teks_umum + multiset butir).
- Audit presence mismatch pada `audit_atom_lampiran_uu23.py --phase 3` turun dari 10 menjadi **0** (`mismatch presence=0`).
- Total count tabel relasional PostgreSQL tetap konstan dan utuh: **32 bidang, 164 sub-urusan, 492 kewenangan, 579 butir** (0 ins/del butir).
- Sebanyak **11 update DB** dieksekusi di dalam transaksi terproteksi token owner. Token yang tercatat di
  `task-235_apply_manifest.json`: `<token_bebas>` (SHA256 `88f030d1…c4f9a`). Catatan: string prefixed
  `SETUJU TASK-235 <token_bebas>` memiliki SHA256 `38e7dc1c…e324e`; yang benar-benar dipakai apply adalah
  token di manifest.
- Sebanyak **162 flag `kosong`** di luar inventaris tetap dipertahankan (tidak disentuh) sesuai batas blast radius arahan D3.
- `make gate` hijau 100% (lint + unit tests + hooks + tasks + global-rules + uu23-parity + pgvector-retrieval).
- Idempotensi: `scripts/sync_uu23_residual_baseline.py --check-idempotence` → **0 pending DB / 0 pending JSON**, exit 0
  (`storage/reports/task-235_idempotence.json`).

---

## 2. Realisasi Eksekusi (D1–D5)

1. **D1 — Normalisasi JSON Kanonik (2 atom D/3):**
   - File: `storage/reports/matriks_komparasi_lampiran_uu23.json`
   - D/sub_3/pusat & D/sub_3/provinsi: placeholder `"---"` dinormalisasi ke `""`.
   - New SHA256: `85ca0e867fe1a63146f3966520bbf65e9433fe299ae377df432639c33f2cf703`.
2. **D2 — Pemisahan Teks D/4 di Database (3 atom D/4):**
   - ID 73 (`D/sub_4/pemerintah_pusat`): `teks_umum = 'Penyelenggaraan PSU di lingkungan hunian dan kawasan permukiman.'`, `kosong = False`.
   - ID 74 (`D/sub_4/daerah_provinsi`): `teks_umum = 'Penyelenggaraan PSU permukiman.'`, `kosong = False`.
   - ID 75 (`D/sub_4/daerah_kabupaten_kota`): `teks_umum = 'Penyelenggaraan PSU perumahan.'`, `kosong = False`.
3. **D3 — Pemulihan 8 Stale Flag `kosong`:**
   - ID 211, 214, 289, 322, 385, 391, 427, 437: diperbarui dari `kosong = True` menjadi `kosong = False` (memulihkan flag basi karena atom memiliki butir).
4. **D4 — Order-Only Butir (3 atom):**
   - ID 243 (`O/sub_1/daerah_kabupaten_kota`), ID 378 (`Y/sub_2/daerah_kabupaten_kota`), ID 492 (`FF/sub_3/daerah_kabupaten_kota`): diverifikasi multiset butir identik 100%, NO_OP (0 update DB).
5. **D5 — Token Persetujuan Mutasi:**
   - Token valid: `<token_bebas>`.
   - Manifest mutasi: `storage/reports/task-235_apply_manifest.json`.
   - Backup snapshot: `storage/backups/task-235-relational-20261020_091253/` (DB 11 records pra-apply).
   - Backup JSON pra-normalisasi lengkap: `..._091047/` atau `..._091138/` (SHA256 lama `3276e03c…d1fe`).
     JSON di `..._091253/` sudah berhash baru `85ca0e86…c703`; gunakan `091047/091138` untuk restore JSON.

---

## 3. Hasil Verifikasi & Quality Gates

- `tests/uu23_relational_parity_test.py`: **6 passed** (termasuk `test_uu23_all_492_atoms_perfect_parity` 0 diffs, whitelist dihapus, dan guard flag `kosong` 16 atom inventory TASK-235).
- `tests/pgvector_filtered_retrieval_test.py`: **5 passed** (recall stabilitas 97.5%, index hygiene, isolation).
- `scripts/audit_atom_lampiran_uu23.py --phase 3`:
  - `Cross-check PG: OK | mismatch presence=0`
  - `GATE FASE 1: LULUS (492 atom)`
  - `GATE FASE 2: LULUS`
  - `GATE FASE 3: LULUS`
- `make tasks-check`: **3 passed**.
- `make lint`: All checks passed.
- `make gate`: **All checks passed (OK)**.

---

## 4. Catatan Verifikasi Independen (2026-10-20)

- Distribusi flag pasca-apply: `(False,False)=296`, `(False,Empty)=162`, `(True,Empty)=34`;
  tidak ada lagi `(True,NotEmpy)` — 8 stale True sudah pulih.
- **162 flag `(False,Empty)` sengaja dipertahankan** sesuai scope A; jadi frasa “492/492 sempurna”
  hanya berlaku untuk **konten**, bukan konsistensi formula `kosong`.
- Count tetap 32/164/492/579; butir **0 berubah**.
- Apply manifest final mencatat `json_normalization: []` karena JSON sudah dinormalisasi pada run
  sebelumnya; normalisasi 2 atom D/3 terdokumentasi di §2 dan hash baru `85ca0e86…c703`.

## 5. Checklist Progres Akhir

- [x] **Fase 0 — Reproduksi 16 atom + manifest per-record + D1–D5** (SELESAI)
- [x] **Fase 1 — Loader residual dry-run + backup + uji jalur negatif** (SELESAI: `scripts/sync_uu23_residual_baseline.py`)
- [x] **Fase 2 — Apply + rekonsiliasi 16 atom + idempotensi** (SELESAI: 11 update DB + 2 JSON)
- [x] **Fase 3 — Hapus whitelist + test 492 atom + cross-check audit** (SELESAI: whitelist dihapus, 0 presence mismatch)
- [x] **Fase 4 — Finalisasi dokumentasi & gate repo** (SELESAI)

<!-- prune-backup-note-20261126 -->
> **Catatan pemangkasan (26 Nov 2026):** sebagian rujukan `storage/backups/...` pada
> dokumen ini sudah dipangkas saat pembersihan backup. Jejak lengkap (nama, ukuran,
> umur) ada di `storage/reports/prune-backups-20261126.txt`; kronologi dan alasannya di
> `storage/reports/INSIDEN-prune-backup-20261126.md`.
