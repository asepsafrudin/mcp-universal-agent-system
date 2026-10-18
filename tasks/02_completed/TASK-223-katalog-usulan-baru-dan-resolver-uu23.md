# TASK-223: Katalog Usulan BARU & Perbaikan Resolver Lampiran UU 23/2014

**Dibuat:** 2026-10-18
**Status:** COMPLETED
**Priority:** MEDIUM
**Assignee:** TBD
**Inisiatif:** Evaluasi UU 23/2014 — Tindak Lanjut TASK-220
**Terkait:** [TASK-220](../04_backlog/TASK-220-analisis-gap-bidang-urusan-lampiran-uu23.md), [TASK-221](../04_backlog/TASK-221-atomisasi-hulu-gap-lampiran-uu23.md)

**Target Komponen:**
- Katalog: `storage/reports/katalog_usulan_lampiran_uu23.json`
- Rekonsiliasi: `storage/reports/rekonsiliasi_gap_lampiran_uu23.json`
- Generator: `workspace/korespondensi-server/scripts/generate_matriks_komparasi_redline_v4.py`
- Baseline (READ-ONLY): `storage/reports/matriks_komparasi_lampiran_uu23.json`

---

## 1. Latar Belakang

TASK-220 menghasilkan **30 kelompok usulan `BARU`** (32 record) dan menemukan tiga kelemahan resolver: sub-global dapat berpindah bidang, sub nama duplikat lintas bidang, dan belum mendukung satu record multi-sub. Katalog usulan adalah bahan keputusan read-only; perbaikan resolver harus diuji tanpa mengubah matriks terbit.

## 2. Tujuan

1. Memvalidasi 30 kelompok usulan baru dan menetapkan disposisi final.
2. Menyiapkan ringkasan usulan prioritas untuk pengambil keputusan.
3. Memperbaiki aturan resolver di branch terpisah dan menguji regresinya pada 274 record.

## 3. Ruang Lingkup

**Termasuk:** 30 kelompok `BARU`; 8 prioritas; patch resolver; regression test; dry-run diff matriks.

**Di luar lingkup:** mengubah baseline; menambah sub ke Lampiran; publikasi; atomisasi hulu (TASK-221); remediasi segmentasi (TASK-222).

## 4. Rencana Kerja Bertahap

### Fase 0 — Validasi katalog (read-only)
- [x] 0.1 Validasi 30 kelompok: bidang induk, instansi, kutipan verbatim, tumpang tindih dengan sub existing.
- [x] 0.2 Tetapkan disposisi final: `DIUSULKAN_PRIORITAS`, `DIUSULKAN`, `PARKING_LOT`, atau `TIDAK_DIUSULKAN`.
- **Gate 0:** 30/30 kelompok berdisposisi; 0 menggantung.

### Fase 1 — Ringkasan usulan prioritas
- [x] 1.1 Susun ringkasan 1 halaman untuk 8 kelompok `DIUSULKAN_PRIORITAS`.
- [x] 1.2 Cantumkan dasar regulasi, instansi, kutipan, dan risiko tumpang tindih.
- **Gate 1:** 8/8 ringkasan tersedia.

### Fase 2 — Patch resolver (terisolasi: backup + patch file)
- [x] 2.1 Batasi `sub-global` hanya bila bidang record tidak dapat diresolusi.
- [x] 2.2 Tangani sub nama duplikat lintas bidang.
- [x] 2.3 Dukung multi-sub untuk record yang secara eksplisit mencakup beberapa sub.
- [x] 2.4 Tambahkan regression test pada 274 record + kasus konflik TASK-220.
- **Gate 2:** test lulus; tidak ada perubahan tak terduga pada target record yang sudah benar.

### Fase 3 — Dry-run matriks
- [x] 3.1 Jalankan generator di mode dry-run/output terpisah.
- [x] 3.2 Diff terhadap matriks terbit: record berpindah, record tetap, record baru.
- [x] 3.3 Sajikan diff + rekomendasi ke owner.
- **Gate 3:** diff terdokumentasi; publikasi/penimpaan matriks hanya setelah persetujuan.

## 5. Acceptance Criteria

- [x] 30/30 kelompok BARU berdisposisi final + alasan.
- [x] 8/8 ringkasan prioritas tersedia.
- [x] Patch resolver lulus regression test dan tidak mengubah record yang sudah benar.
- [x] Dry-run diff matriks terdokumentasi; nol penimpaan tanpa persetujuan.
- [x] Nol perubahan skema Lampiran pada sesi ini.

## 6. Subtasks

- [x] TASK-223-A: Validasi 30 kelompok BARU.
- [x] TASK-223-B: Ringkasan 8 usulan prioritas.
- [x] TASK-223-C: Patch resolver + regression test.
- [x] TASK-223-D: Dry-run diff matriks + paket keputusan.

## 7. Dependensi

- Depends on: TASK-220 (selesai — katalog 101 record).
- Terkait: TASK-221 (intake hulu) dan TASK-222 (remediasi) untuk regenerasi matriks final.

## 8. Risiko & Mitigasi

| Risiko | Mitigasi |
| :--- | :--- |
| Over-fitting resolver | Regression test pada 274 record + kasus konflik |
| Matriks terbit berubah tanpa approval | Dry-run ke output terpisah; diff wajib |
| Usulan tunggal dianggap prioritas | Disposisi berbasis dasar regulasi + jumlah instansi |
| Tumpang tindih sub existing | Uji silang dengan 164 sub baseline |
| Scope melebar ke perubahan UU | Katalog tetap read-only; nol perubahan skema |

## 9. Catatan

- Gunakan `.venv/bin/python`; tanpa `sudo`.
- Patch generator terisolasi: backup bertimestamp + patch file; `workspace/` di-ignore git sehingga branch terpisah tidak berlaku.
- Katalog `BARU` tetap read-only sampai keputusan perubahan skema.

---

## 10. Hasil Eksekusi (2026-10-18)

| Fase | Gate | Bukti |
| :--- | :--- | :--- |
| 0 | 30/30 grup + 10/10 PDO berdisposisi; 0 menggantung | `storage/reports/task-223_validasi_katalog.json` |
| 1 | 8/8 ringkasan prioritas | `storage/reports/task-223_ringkasan_prioritas.md` |
| 2 | 274 record: 265 tetap, 9 berubah disengaja, 0 tak disengaja; 9 test lulus | `task-223_resolver_baseline.json`, `task-223_resolver_regression.json`, `task-223_resolver.patch` |
| 3 | 274 record: 248 tetap, 26 pindah, 0 baru/hilang, 0 tak terklasifikasi | `task-223_matriks_dryrun_diff.{json,md}` |

- Disposisi final grup: 8 `DIUSULKAN_PRIORITAS`, 14 `DIUSULKAN`, 8 `PARKING_LOT`; PDO: 9 `DIUSULKAN`, 1 `TIDAK_DIUSULKAN`.
- Matriks terbit, baseline, dan master tidak berubah (hash terverifikasi).
- Publikasi/regenerasi matriks resmi tetap di luar sesi ini dan menunggu persetujuan owner.

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---------|--------|------|---------|
| 2026-10-18 | BACKLOG | Command Code Agent | Task dibuat dari rekomendasi TASK-220: katalog BARU + perbaikan resolver. |
| 2026-10-18 | COMPLETED | Command Code Agent | Fase 0–3 selesai; patch resolver + test; dry-run diff; tanpa perubahan master/baseline/matriks terbit. |
