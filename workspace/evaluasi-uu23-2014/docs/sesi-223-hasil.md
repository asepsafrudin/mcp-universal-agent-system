# Sesi TASK-223 — Hasil Eksekusi

**Tanggal:** 2026-10-18
**Task:** `tasks/02_completed/TASK-223-katalog-usulan-baru-dan-resolver-uu23.md`
**Status:** COMPLETED (publikasi matriks tetap menunggu persetujuan owner)
**Sifat:** katalog READ-ONLY; patch resolver terisolasi; dry-run tanpa penimpaan.

---

## 1. Ringkasan Gate

| Fase | Hasil | Gate |
| :--- | :--- | :--- |
| 0 | 30/30 grup + 10/10 PDO berdisposisi; 0 menggantung | LULUS |
| 1 | 8/8 ringkasan prioritas | LULUS |
| 2 | 274 record: 265 tetap, 9 berubah disengaja, 0 tak disengaja; 7/7 konflik stabil; 9 test lulus | LULUS |
| 3 | 248 tetap, 26 pindah, 0 baru, 0 hilang, 0 tak terklasifikasi; hash terbit tidak berubah | LULUS |

Gate repo: `make tasks-check` 3 passed · `make lint` All checks passed ·
`audit_fragmen_lanjutan.py --strict` P1 0 · P2 2 · P3 37 · exit 0 ·
`pytest workspace/evaluasi-uu23-2014/tests -q` 9 passed.

Hash yang tidak berubah: master `47927e63…dc195`, baseline
`27ea2b4c…e913b1`, matriks terbit `1f9386c9…e4338`, residu terbit `22eab2d2…647e45`.

---

## 2. Rekonsiliasi Brief vs Repo

Klaim brief yang terverifikasi: 787 record (444 batang tubuh, 274 lampiran, 69 kajian);
baseline 33 bidang (32 + LINTAS_BIDANG)/164 sub; katalog 101 (32 BARU/30 grup, 26 varian,
43 salah segmentasi); disposisi awal 8/15/7; TASK-222 28 remap/44 field; coverage
206/274, 98/164, 66 kosong; metode 185/60/17/5/7; 5 sub-global; 7 konflik; audit strict;
master hash.

Selisih/gap yang ditemukan dan ditangani:

- `workspace/evaluasi-uu23-2014/tests/` belum ada; perintah pytest di brief akan gagal.
  Test suite dibuat di Fase 2.
- `rekonsiliasi_gap_lampiran_uu23.json` adalah snapshot pra-apply (metode 157/77/16),
  bukan kondisi terkini; master dipakai sebagai acuan.
- `workspace/` di-ignore git; generator untracked. Branch terpisah tidak berlaku;
  dipakai backup bertimestamp + patch file.
- Contoh duplikat di brief tidak akurat. Duplikat exact aktual: `Persampahan` C/K,
  `Akreditasi dan Sertifikasi` U/X, `Perizinan` EE/X. "Akreditasi A/F" bukan exact
  (A `Akreditasi` vs F `Sertifikasi dan Akreditasi`); "Penataan Ruang C/Y" bukan exact
  (Y `Penataan Ruang Laut`).
- Cacat ke-4 di luar brief: `lookup_sub()` masih fallback global saat bidang diketahui.
  Owner menyetujui fix ke-4; dampak aktual 1 record (`SARM-KL-18-007`).
- `status_sub` 104 sub ber-record vs coverage 98 distinct sub = beda definisi metrik.

---

## 3. Fase 0 — Validasi Katalog

Artefak: `storage/reports/task-223_validasi_katalog.json`.

| Disposisi | Grup BARU | PDO |
| :--- | ---: | ---: |
| `DIUSULKAN_PRIORITAS` | 8 | 0 |
| `DIUSULKAN` | 14 | 9 |
| `PARKING_LOT` | 8 | 0 |
| `TIDAK_DIUSULKAN` | 0 | 1 |

Perubahan dari disposisi awal: `SARM-KL-03-003` (`DIUSULKAN` → `PARKING_LOT`) karena
tumpang tindih dengan `X/Akreditasi dan Sertifikasi` dan `X/Formasi Arsiparis`.
PDO `SARM-DAERAH-08-176` → `TIDAK_DIUSULKAN` karena teks menyatakan
"Tidak Ada Usulan Khusus" dan tipe `TETAP_DIPERTAHANKAN`.

### Pemetaan final 10 PDO (belum di-apply)

| ID | Bidang final | Pemetaan | Disposisi |
| :--- | :--- | :--- | :--- |
| SARM-DAERAH-08-173 | M | Penyediaan Anggaran Sarana dan Prasarana Desa | DIUSULKAN |
| SARM-DAERAH-08-174 | M | Peningkatan Kapasitas dan Penyuluhan Pemerintahan Desa | DIUSULKAN |
| SARM-DAERAH-08-175 | M | Pengembangan Kelembagaan Usaha Ekonomi Desa | DIUSULKAN |
| SARM-DAERAH-08-176 | M | — | TIDAK_DIUSULKAN |
| SARM-DAERAH-10-018 | O | LLAJ + Pelayaran + Penerbangan | DIUSULKAN |
| SARM-DAERAH-10-020 | AA+Y | Sarana Pertanian + Pengembangan SDM Kelautan/Perikanan | DIUSULKAN |
| SARM-DAERAH-14-033 | CC | Mineral dan Batubara + Energi Baru Terbarukan | DIUSULKAN |
| SARM-KL-01-001 | F | Restrukturisasi 7 subbidang Sosial | DIUSULKAN |
| SARM-KL-03-001 | X | Pengelolaan Arsip (pembinaan/pengawasan berjenjang) | DIUSULKAN |
| SARM-KL-33-001 | C | Restrukturisasi 10 sub PU | DIUSULKAN |

Irisan ID 10 PDO dengan 30 grup BARU = 0. Irisan substantif yang dicatat:
KL-01-001 menjadi payung BARU #07 dan #08; #21/#22 keamanan siber saling melengkapi;
#15 M beririsan dengan PDO 08-173..176; #04, #13, #23, #24/#27/#28/#29 berisiko
tumpang tindih dan sudah diberi tindakan di `peta_irisan`.

---

## 4. Fase 1 — Ringkasan Prioritas

Artefak: `storage/reports/task-223_ringkasan_prioritas.md` (8/8).

1. AA — Pelindungan Tanaman dan Biosekuriti (`SARM-KL-11-005`)
2. AA — Penyuluhan Pertanian (`SARM-DAERAH-16-021`, `SARM-KL-11-006`)
3. F — Pengelolaan Pendidikan Sekolah Rakyat (`SARM-KL-01-004`, `SARM-KL-01-022`)
4. G — Pelindungan Pekerja Migran Indonesia (`SARM-KL-18-005`)
5. G — Perencanaan dan Pengembangan Ketenagakerjaan (`SARM-KL-07-001`)
6. N — Pembangunan Keluarga (`SARM-KL-35-003`)
7. U — Keamanan Siber (`SARM-DAERAH-02-084`)
8. U — Penanganan Insiden Siber/CSIRT (`SARM-KL-06-004`)

Setiap ringkasan memuat dasar regulasi, instansi, kutipan verbatim + dokumen/halaman,
dan risiko tumpang tindih. #21/#22 disarankan diputuskan sebagai satu paket.

---

## 5. Fase 2 — Patch Resolver + Regression

### Perbaikan

1. `resolve_bidang()`: `sub-global` hanya dipakai bila bidang record tidak dapat
   diresolusi (`bk is None`).
2. Ambiguitas eksplisit: `_global_sub_match_detail()` mengembalikan `UNIK`, `AMBIGU`,
   atau `TIDAK_ADA`; `resolve_bidang()` mengembalikan metode `AMBIGU` tanpa memilih
   kandidat pertama.
3. Multi-sub non-breaking: `resolve_multi_sub()` membaca `sub_urusan_multi`,
   `naskah_asli_ref.sub_urusan_list`, atau registry tervalidasi; renderer menampilkan
   beberapa sub dalam satu sel. Perilaku single-target tidak berubah.
4. `lookup_sub()`: fallback global dihapus saat bidang sudah diketahui.

### Regression

| Metrik | Sebelum | Sesudah |
| :--- | ---: | ---: |
| Pair valid | 206 | 201 |
| `bidang+sub` | 185 | 185 |
| `bidang` | 60 | 65 |
| `naskah_asli_ref` | 17 | 17 |
| `sub-global` | 5 | 0 |
| `doc-override` | 7 | 7 |

Klasifikasi: 265 tetap, 9 berubah disengaja (5 fix 1, 3 fix 3, 1 fix 4),
0 tak disengaja, 0 pelanggaran klasifikasi, 7/7 kasus konflik tetap stabil.

Test: `workspace/evaluasi-uu23-2014/tests/test_resolver_regression.py` — 9 passed,
termasuk render 787 record (316 batang + 128 residu + 274 lampiran + 69 kajian) dan
sel multi-sub untuk 10-018, 10-020, 14-033.

Patch: `storage/reports/task-223_resolver.patch`. Diverifikasi dengan menerapkannya
ke backup asli; hasilnya identik dengan hash generator saat ini.

---

## 6. Fase 3 — Dry-Run Matriks

Perintah yang dipakai:

```bash
.venv/bin/python workspace/korespondensi-server/scripts/generate_matriks_komparasi_redline_v4.py \
  --dry-run --output-dir storage/reports/task-223-dryrun
```

Mode `--dry-run` menolak berjalan tanpa `--output-dir` dan menolak direktori terbit.
Keluaran: `storage/reports/task-223-dryrun/`.

| Kategori | Jumlah |
| :--- | ---: |
| Tetap | 248 |
| Pindah | 26 |
| Baru | 0 |
| Hilang | 0 |
| Tak terklasifikasi | 0 |

Penyebab perpindahan: `TASK-222_REMAP` 17, `TASK-223_FIX1_SUB_GLOBAL` 5,
`TASK-223_FIX3_MULTI_SUB` 3, `TASK-223_FIX4_LOOKUP_SUB` 1.

Catatan penting: 11 remap TASK-222 tidak mengubah sel matriks karena resolver lama
sudah memindahkannya lewat sub-global (02-093..099, 06-125, KL-24-009/010/014).
Setelah fix 1, penempatan yang sama berasal dari bidang record sendiri, bukan fallback
lintas bidang.

Hash matriks terbit, baseline, dan residu terbit diverifikasi sama sebelum/sesudah
dry-run. Tidak ada penimpaan.

---

## 7. Kepatuhan Batasan

- Tanpa `sudo`; Python lewat `.venv/bin/python`.
- Master, baseline, dan matriks terbit tidak diubah.
- Katalog BARU tetap READ-ONLY; tidak ada sub baru ditambahkan ke Lampiran.
- Tidak mencampur TASK-221/TASK-222.
- Patch generator: backup bertimestamp + patch file; tidak ada reset/checkout paksa.
- Dry-run ke direktori terpisah; `main()` default tidak dijalankan.
- Setiap disposisi menyertakan kutipan verbatim, dokumen, halaman (atau catatan bila
  tidak tercantum), instansi, dan bidang induk.
- Artefak laporan di `storage/reports/`; skrip di `workspace/evaluasi-uu23-2014/scripts/`;
  backup di `storage/backups/`.

---

## 8. Artefak

- `storage/reports/task-223_validasi_katalog.json`
- `storage/reports/task-223_ringkasan_prioritas.md`
- `storage/reports/task-223_resolver_baseline.json`
- `storage/reports/task-223_resolver_regression.json`
- `storage/reports/task-223_resolver.patch`
- `storage/reports/task-223_outputdir.patch`
- `storage/reports/task-223-dryrun/`
- `storage/reports/task-223_matriks_dryrun_diff.json`
- `storage/reports/task-223_matriks_dryrun_diff.md`
- `storage/backups/task-223-generator-20261018_192441/`
- `storage/backups/task-223-generator-cli-20261018_192921/`
- `workspace/evaluasi-uu23-2014/scripts/validate_katalog_223.py`
- `workspace/evaluasi-uu23-2014/scripts/build_ringkasan_prioritas_223.py`
- `workspace/evaluasi-uu23-2014/scripts/resolver_snapshot_223.py`
- `workspace/evaluasi-uu23-2014/scripts/compare_resolver_223.py`
- `workspace/evaluasi-uu23-2014/scripts/diff_matriks_dryrun_223.py`
- `workspace/evaluasi-uu23-2014/tests/`
- `workspace/evaluasi-uu23-2014/docs/sesi-223-hasil.md`

---

## 9. Keputusan Owner Berikutnya

1. Publikasi/regenerasi matriks resmi setelah dry-run ini disetujui.
2. Keputusan skema untuk 9 PDO `DIUSULKAN` dan representasi multi-sub.
3. Penerapan remap PDO ke master (belum dilakukan; sesi ini read-only).
