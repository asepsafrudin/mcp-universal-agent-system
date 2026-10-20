# TASK-233 Status

**Task:** [TASK-233: Sinkronisasi Baseline Relasional 9 Atom Lampiran UU 23/2014](../02_completed/TASK-233-sinkronisasi-baseline-relasional-lampiran-uu23.md)
**Last Updated:** 2026-10-20
**Updated By:** Antigravity Agent

---

## Current Status: COMPLETED

Seluruh fase (Fase 0 hingga Fase 3) selesai pada 2026-10-20. **9/9 atom target** tersinkronkan 100% dengan baseline JSON kanonik. Total butir bertambah tepat +14 (565 → 579), teks terpotong dipulihkan, status kosong disesuaikan, dan gate repo hijau. Audit independen menemukan **8 residual pra-eksisting** di luar scope (D/3, D/4, O/1, Y/2, FF/3) yang tetap berbeda dari JSON dan sudah didokumentasikan di §Residual — jadi paritas penuh 492 atom bukan 100%.

## Progress Checklist
- [x] Fase 0 — Inventaris 9 atom + manifest per-record (SELESAI 2026-10-20)
- [x] Fase 1 — Loader dry-run + backup + uji jalur negatif (SELESAI 2026-10-20)
- [x] Fase 2 — Apply + rekonsiliasi 492/164/32 + 579 butir (SELESAI 2026-10-20)
- [x] Fase 3 — Drift-test paritas + integrasi gate + dokumentasi (SELESAI 2026-10-20)

## Basis Data Pasca-Apply (2026-10-20)

- Baseline kanonik: `storage/reports/matriks_komparasi_lampiran_uu23.json` (SHA256: `3276e03c...d1fe`)
- Tabel relasional:
  - `uu23_lampiran_bidang`: 32
  - `uu23_lampiran_sub_urusan`: 164
  - `uu23_lampiran_kewenangan`: 492
  - `uu23_lampiran_kewenangan_butir`: 579 (+14 butir)
- Token Persetujuan Owner: `SETUJU TASK-233 <token_bebas>` (SHA256: `83c62d3371646494f91124f53e66824405dc4b3524c4dc564d09edd813ac941d`)
- Drift pada 9 atom target: **0** (idempoten terverifikasi)
- Drift pra-eksisting di luar scope: **8 atom** (lihat §Residual)

## Artefak & Laporan

- Laporan Akhir: [`storage/reports/task-233_report.md`](../../storage/reports/task-233_report.md)
- Dokumentasi Hasil Sesi: [`workspace/evaluasi-uu23-2014/docs/sesi-233-hasil.md`](../../workspace/evaluasi-uu23-2014/docs/sesi-233-hasil.md)
- Manifest Apply: `storage/reports/task-233_apply_manifest.json`
- Idempotence Report: `storage/reports/task-233_idempotence.json`
- Drift Test: `tests/uu23_relational_parity_test.py` (5 test, termasuk guard paritas 492 atom)
- Manifest apply terakhir (`task-233_apply_manifest.json`) adalah run residual (0 kewenangan / 2 butir);
  manifest per-record lengkap ada di `storage/reports/task-233_inventory.json`.

## Residual Pra-Eksisting (di luar scope TASK-233)

| Atom | ID | Sifat |
| :--- | ---: | :--- |
| D/3/pemerintah_pusat | 70 | JSON placeholder `---` vs DB kosong |
| D/3/daerah_provinsi | 71 | JSON placeholder `---` vs DB kosong |
| D/4/pemerintah_pusat | 73 | DB menumpuk 3 kolom di `teks_umum`; JSON memisah per tingkat |
| D/4/daerah_provinsi | 74 | Teks ada di JSON, kosong di DB |
| D/4/daerah_kabupaten_kota | 75 | Teks ada di JSON, kosong di DB |
| O/1/daerah_kabupaten_kota | 243 | Multiset butir sama; hanya urutan berbeda |
| Y/2/daerah_kabupaten_kota | 378 | Multiset butir sama; hanya urutan berbeda |
| FF/3/daerah_kabupaten_kota | 492 | Multiset butir sama; hanya urutan berbeda |

Audit forensik juga melaporkan **10 mismatch presence** karena flag `kosong` basi (2 overlap dengan
D/4, 8 atom tambahan: L/Pencatatan Sipil, BB/Perencanaan Hutan, BB/Pendidikan…, Y/Pengolahan,
U/Akreditasi, R/Kerja Sama, L/Pendaftaran Penduduk, Y/Pengembangan SDM). Total atom residual unik: **16**.
Perbaikan flag/representasi ini di luar scope TASK-233 dan perlu task terpisah.

## Next Steps

Tidak ada. Task selesai penuh dan telah teruji di gate repo (`make gate` lulus).

## Blockers

Tidak ada. Selesai.
