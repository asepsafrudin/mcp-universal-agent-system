# TASK-220 Status

**Task:** [TASK-220: Analisis Gap Bidang/Sub-Urusan Lampiran UU 23/2014 & Katalog Usulan Urusan Baru](../04_backlog/TASK-220-analisis-gap-bidang-urusan-lampiran-uu23.md)
**Last Updated:** 2026-10-18
**Updated By:** Command Code Agent

---

## Current Status: REVIEW OWNER

Fase 1–4 selesai. Laporan gap dan decision paper terbit. **Gate 4 menunggu persetujuan owner**; belum ada mutasi dataset.

## Progress Checklist
- [x] Fase 0 — Inventaris read-only (baseline vs master)
- [x] Fase 1 — Rekonsiliasi tiga sudut pandang
- [x] Fase 2 — Verifikasi gap 164/164
- [x] Fase 3 — Katalog usulan urusan baru
- [x] Fase 4 — Laporan & decision paper (menunggu persetujuan owner)

## Hasil Fase 1 — Rekonsiliasi 274 record

| Metrik | Nilai |
| :--- | ---: |
| Record `LAMPIRAN_URUSAN` | **274** |
| Terpetakan ke sub-urusan baseline | **227** |
| Terklasifikasi tanpa target baseline | **47** (32 `BARU` + 15 `SALAH_SEGMENTASI` tanpa target) |
| `TERPETAKAN` | 166 |
| `KONFLIK_TERSELESAIKAN` | 7 |
| `VARIAN_NOMENKLATUR` | 26 |
| `SALAH_SEGMENTASI` | 43 |
| `BARU` | 32 |
| Record menggantung | **0** |

Tiga sudut pandang: `kelas_lampiran` (181 LAMPIRAN_VALID), pencocokan nama Fase 0 (152 terpetakan), resolver baseline (190 terpetakan). Selisih diselesaikan dengan aturan per-bidang, field eksplisit, dan adjudikasi manual 101 record.

## Hasil Fase 2 — Status 164/164 sub-urusan

| Status | Cakupan | Jumlah |
| :--- | :--- | ---: |
| `ADA_MASUKAN` | SPESIFIK/KOLEKTIF | **145** |
| — bukti record (termasuk multi-sub) | 104 sub | |
| — bukti hulu, belum teratomisasi | 41 sub (28 spesifik + 13 kolektif) | |
| `TANPA_MASUKAN` | — | **19** |
| `TIDAK_RELEVAN` | — | **0** |

**Verifikasi 7 bidang kosong Fase 0:**

| Kode | Bidang | Record | Hulu | Tanpa | Kesimpulan |
| :--- | :--- | ---: | ---: | ---: | :--- |
| E | Ketenteraman & Ketertiban Umum | 1 | 2 | 0 | Record + hulu menutup |
| H | Pemberdayaan Perempuan & Perlindungan Anak | 0 | 6 | 0 | Nol record, bukti hulu kolektif |
| I | Pangan | 0 | 4 | 0 | Nol record, bukti hulu spesifik |
| Q | Koperasi/UKM | 4 | 1 | 3 | Sebagian tertutup |
| R | Penanaman Modal | 0 | 6 | 0 | Nol record, bukti hulu kolektif |
| S | Kepemudaan & Olahraga | 3 | 0 | 0 | Record menutup |
| U | Persandian | 3 | 0 | 0 | Record menutup |

Tidak ada bidang yang benar-benar tanpa masukan di sumber. Tiga bidang nol record (H/I/R) adalah **gap atomisasi**, bukan gap kebijakan.

**19 sub `TANPA_MASUKAN`:** 4 Pendidikan (Kurikulum, Akreditasi, Perizinan Pendidikan, Bahasa dan Sastra); 1 Kesehatan (Pemberdayaan Masyarakat Bidang Kesehatan); 4 Lingkungan Hidup (Kehati, Pendidikan/Pelatihan/Penyuluhan LH, Penghargaan LH, Pengaduan LH); 3 Adminduk (Pendaftaran Penduduk, Pencatatan Sipil, Profile Kependudukan); 3 Koperasi (Badan Hukum Koperasi, Pengawasan dan pemeriksaan, Penilaian Kesehatan KSP/USP); 1 Statistik (Statistik Dasar); 1 Pariwisata (Pemasaran Pariwisata); 1 Pertanian (Karantina Pertanian); 1 Perindustrian (Perizinan).

## Hasil Fase 3 — Katalog usulan

| Status | Record | Kelompok/Target |
| :--- | ---: | ---: |
| `BARU` | 32 | 30 kelompok |
| `VARIAN_NOMENKLATUR` | 26 | 20 target baseline |
| `SALAH_SEGMENTASI` bertarget | 28 | — |
| `SALAH_SEGMENTASI` tanpa target | 15 | — |
| Menggantung | **0** | — |

**Disposisi usulan BARU:** 8 `DIUSULKAN_PRIORITAS`, 15 `DIUSULKAN`, 7 `PARKING_LOT`.

## Artefak

- Laporan: `storage/reports/gap_lampiran_uu23.md`
- Decision paper: `storage/reports/decision-paper-gap-lampiran-uu23.md`
- Rekonsiliasi: `storage/reports/rekonsiliasi_gap_lampiran_uu23.{json,csv,md}`
- Status sub: `storage/reports/status_sub_urusan_uu23.{json,csv,md}`
- Katalog: `storage/reports/katalog_usulan_lampiran_uu23.{json,csv,md}`
- Overlay keputusan: `storage/reports/gap_lampiran_uu23_keputusan.json`
- Bukti hulu: `storage/reports/gap_lampiran_uu23_bukti_hulu.json`
- Pemindaian hulu: `storage/reports/verifikasi_gap_lampiran_uu23_hulu.{json,md}`
- Skrip: `workspace/evaluasi-uu23-2014/scripts/{reconcile_gap_lampiran,verify_gap_lampiran,status_sub_urusan,catalog_usulan_lampiran,build_laporan_gap}.py`

## Verification

| Aspek | Status | Detail |
| :--- | :--- | :--- |
| Read-only | ✅ | Nol mutasi master/baseline/matriks/publik |
| 274/274 record | ✅ | 227 terpetakan + 47 terklasifikasi; 0 menggantung |
| 164/164 sub | ✅ | 145 ADA + 19 TANPA + 0 TIDAK_RELEVAN |
| Kutipan verbatim | ✅ | 101/101 entri katalog cocok dengan field asal |
| Audit fragmen `--strict` | ✅ | exit 0; P1 0, P2 2, P3 37 (tidak berubah) |
| Dataset | ✅ | 787 record; 274 lampiran; baseline 33 bidang/164 sub |
| `make tasks-check` | ✅ | 3 passed |
| `make lint` | ✅ | All checks passed |
| Ruff skrip baru | ✅ | All checks passed |
| Reproducible | ✅ | 5 skrip Fase 1–4 dapat dijalankan ulang |

## Keputusan yang menunggu owner

1. Atomisasi bertahap 41 sub yang hanya punya bukti hulu (prioritas C, I, N, H/R, X, F, B, O).
2. Remediasi 43 record `SALAH_SEGMENTASI` (backup + dry-run + `--apply` + persetujuan).
3. Seleksi 30 kelompok usulan `BARU` (8 prioritas, 15 diusulkan, 7 parking lot).
4. Perbaikan aturan resolver generator matriks (batasi sub-global + dukung multi-sub).

## Blockers

Tidak ada. Gate 4 menunggu persetujuan owner.

## Next Steps

1. Owner review laporan dan decision paper.
2. Eksekusi tindak lanjut di sesi terpisah:
   - [TASK-221](../04_backlog/TASK-221-atomisasi-hulu-gap-lampiran-uu23.md) — atomisasi 41 sub dengan bukti hulu.
   - [TASK-222](../04_backlog/TASK-222-remediasi-salah-segmentasi-lampiran-uu23.md) — remediasi 43 record `SALAH_SEGMENTASI`.
   - [TASK-223](../04_backlog/TASK-223-katalog-usulan-baru-dan-resolver-uu23.md) — katalog BARU + perbaikan resolver.
3. Setiap task lanjutan wajib backup + dry-run + persetujuan sebelum mutasi.
