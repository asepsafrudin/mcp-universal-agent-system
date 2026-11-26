# TASK-224: Penerapan Remap PDO & Publikasi Matriks Lampiran UU 23/2014

**Dibuat:** 2026-10-18
**Status:** COMPLETED
**Priority:** HIGH
**Assignee:** Command Code Agent
**Inisiatif:** Evaluasi UU 23/2014 — Tindak Lanjut TASK-223
**Terkait:** [TASK-220](../04_backlog/TASK-220-analisis-gap-bidang-urusan-lampiran-uu23.md), [TASK-221](../04_backlog/TASK-221-atomisasi-hulu-gap-lampiran-uu23.md), [TASK-222](../02_completed/TASK-222-remediasi-salah-segmentasi-lampiran-uu23.md), [TASK-223](../02_completed/TASK-223-katalog-usulan-baru-dan-resolver-uu23.md)

**Target Komponen:**
- Master: `storage/processed/saran_masukan_atomik/json/sarmak_master_atomik.json`
- Katalog TASK-223: `storage/reports/task-223_validasi_katalog.json`
- Regression TASK-223: `storage/reports/task-223_resolver_regression.json`
- Dry-run diff: `storage/reports/task-223_matriks_dryrun_diff.json`
- Generator: `workspace/korespondensi-server/scripts/generate_matriks_komparasi_redline_v4.py`
- Matriks terbit: `workspace/korespondensi-server/docs/matriks-komparasi-perubahan-uu23-redline.md`
- Residu terbit: `storage/reports/matriks_komparasi_residu_v4.json`
- Baseline (READ-ONLY): `storage/reports/matriks_komparasi_lampiran_uu23.json`

---

## 1. Latar Belakang

TASK-223 menyelesaikan validasi katalog, patch resolver, dan dry-run matriks. Dari 10
record `PERLU_DECISION_OWNER`, 9 berdisposisi `DIUSULKAN` dan 1 `TIDAK_DIUSULKAN`.
Namun 9 record itu tidak homogen:

- **7 record remap field-level:** 3 record desa (08-173..175), 3 record multi-sub
  (10-018, 10-020, 14-033), dan 1 record kearsipan (KL-03-001).
- **2 record restrukturisasi:** KL-01-001 (7 subbidang Sosial) dan KL-33-001
  (10 sub PU). Keduanya tidak boleh dimutasi menjadi satu sub; keputusannya adalah
  paket perubahan skema, bukan remap field.

Dry-run TASK-223: 248 tetap, 26 pindah (17 warisan TASK-222 + 9 perbaikan resolver),
0 baru, 0 hilang. Matriks terbit belum diregenerasi dan master belum diubah.

## 2. Tujuan

1. Menyusun paket keputusan: 7 remap + 2 restrukturisasi + 1 tanpa usulan.
2. Menerapkan 7 remap field-level dan representasi multi-sub ke master setelah token.
3. Menerbitkan paket keputusan skema untuk 2 restrukturisasi (tanpa mutasi master).
4. Meregenerasi matriks resmi dengan generator TASK-223.
5. Memverifikasi 0 teks berubah, 0 tabrakan, 787 record, audit P1=0.

## 3. Ruang Lingkup

**Termasuk:**
- 7 record remap: `SARM-DAERAH-08-173`, `08-174`, `08-175`, `10-018`, `10-020`,
  `14-033`, `SARM-KL-03-001`.
- Representasi multi-sub untuk `10-018`, `10-020`, `14-033`.
- Paket keputusan skema untuk `SARM-KL-01-001` dan `SARM-KL-33-001` (read-only).
- `SARM-DAERAH-08-176` tetap `TIDAK_DIUSULKAN` tanpa mutasi.
- Regenerasi matriks terbit + residu terbit setelah token.

**Di luar lingkup:**
- Menambah 30 kelompok `BARU` ke skema Lampiran (tetap bahan keputusan; task terpisah).
- Mengubah baseline 33 bidang/164 sub.
- TASK-221 (atomisasi hulu).
- Membuka kembali TASK-222 (sudah selesai).
- Publikasi tanpa token owner.

## 4. Rencana Kerja Bertahap

### Fase 0 — Paket keputusan (read-only)
- [x] 0.1 Susun paket 7 remap: bidang final, sub target, bukti verbatim, dampak renderer.
- [x] 0.2 Susun opsi representasi multi-sub: `sub_urusan_multi` di master vs overlay resolver.
- [x] 0.3 Susun paket skema 2 restrukturisasi (7 sub Sosial, 10 sub PU), tanpa mutasi.
- [x] 0.4 Konfirmasi 08-176 tetap `TIDAK_DIUSULKAN`.
- **Gate 0:** owner memberikan token persetujuan eksplisit; 0 keputusan menggantung.

### Fase 1 — Dry-run apply ke master (read-only terhadap master asli)
- [x] 1.1 Buat salinan kerja master dan manifest apply 7 record.
- [x] 1.2 Collision check identitas + target baseline; pastikan 0 tabrakan.
- [x] 1.3 Verifikasi hash teks rekomendasi/norma tidak berubah.
- [x] 1.4 Audit `--strict` pada salinan kerja.
- **Gate 1:** 7/7 target valid; 0 collision; 787 record; teks 0 berubah; audit exit 0.

### Fase 2 — Apply ke master (setelah token)
- [x] 2.1 Backup master JSON/JSONL bertimestamp.
- [x] 2.2 Apply 7 remap + representasi multi-sub.
- [x] 2.3 Pastikan KL-01-001 dan KL-33-001 tidak dimutasi (hanya paket keputusan).
- [x] 2.4 Verifikasi 787 record, hash teks, field di luar target tidak berubah.
- [x] 2.5 Hitung delta coverage (record terpetakan, sub tercakup, sub kosong).
- **Gate 2:** 7/7 terpasang; 2 restrukturisasi tidak dimutasi; 0 field tak disengaja.

### Fase 3 — Regenerasi matriks resmi
- [x] 3.1 Backup matriks terbit + residu terbit.
- [x] 3.2 Jalankan generator resmi (bukan dry-run) dengan patch TASK-223.
- [x] 3.3 Bandingkan hasil dengan dry-run TASK-223; catat 0 selisih atau selisih yang dijelaskan.
- [x] 3.4 Verifikasi zero-entity-loss 787 dan hash keluaran.
- **Gate 3:** backup tersedia; 787 record; 0 entitas hilang; diff terdokumentasi.

### Fase 4 — Verifikasi & laporan
- [x] 4.1 Audit `--strict`, test resolver, `make tasks-check`, `make lint`.
- [x] 4.2 Laporan sebelum/sesudah + hash + delta coverage.
- [x] 4.3 Perbarui status task dan manifest.
- **Gate 4:** semua gate hijau; laporan tersedia; tidak ada perubahan baseline/skema.

## 5. Acceptance Criteria

- [x] Token persetujuan owner tercatat (hash/token).
- [x] 7/7 remap diterapkan dengan 0 collision dan 0 teks berubah.
- [x] 3 record multi-sub memiliki representasi eksplisit.
- [x] 2 paket restrukturisasi tersedia sebagai keputusan skema; master tidak dimutasi.
- [x] 08-176 tidak berubah.
- [x] Matriks resmi diregenerasi dengan backup; 0 entitas hilang.
- [x] Diff terhadap dry-run TASK-223 terdokumentasi.
- [x] Baseline dan skema Lampiran tidak berubah.
- [x] Audit `--strict` P1=0; test resolver lulus; gate repo hijau.

## 6. Subtasks

- [x] TASK-224-A: Paket keputusan 7 remap + 2 restrukturisasi + 1 tanpa usulan.
- [x] TASK-224-B: Dry-run apply + collision check.
- [x] TASK-224-C: Apply master + audit.
- [x] TASK-224-D: Regenerasi matriks resmi + verifikasi.
- [x] TASK-224-E: Laporan dan sinkronisasi papan task.

## 7. Dependensi

- Depends on: TASK-223 (selesai — katalog, patch resolver, dry-run).
- Depends on: TASK-222 (selesai — 28 remap/44 field).
- Terkait: TASK-221 (atomisasi hulu; tidak dicampur).

## 8. Risiko & Mitigasi

| Risiko | Mitigasi |
| :--- | :--- |
| Apply tanpa persetujuan | Gate token wajib; Fase 1 read-only terhadap master asli |
| Restrukturisasi diperlakukan sebagai remap | Pisahkan 7 remap vs 2 paket skema; larangan mutasi eksplisit |
| Teks/norma berubah | Hash seluruh field teks sebelum/sesudah; 0 toleransi |
| Tabrakan identitas | Collision check 787 record + target baseline |
| Matriks terbit rusak | Backup matriks + residu; verifikasi zero-entity-loss |
| Scope melebar ke 30 BARU | 30 kelompok tetap read-only; task skema terpisah |

## 9. Catatan

- Gunakan `.venv/bin/python`; tanpa `sudo`.
- Generator `workspace/` untracked: backup + patch file, bukan branch/commit.
- Jangan mengubah baseline atau menambah sub BARU ke Lampiran.
- Matriks resmi hanya diregenerasi setelah token owner.
- Semua artefak ke `storage/reports/`; backup ke `storage/backups/`.

---

## 10. Hasil Eksekusi

**Tanggal:** 2026-10-19
**Token:** `SETUJU TASK-224 7f3c9a` (SHA256 `94e98edd3ca7be32a745b3914e4c7e04c8e4523b01379b7e1630e3f6eda3a6ed`)

- 7/7 remap terpasang; 10 field writes; 3 record mendapat `sub_urusan_multi`.
- Master 787 record; SHA256 `47927e63…` → `9dcf195c…`; JSONL `15615a6a…`.
- Matriks resmi `feaddcae…`; residu tetap `22eab2d2…`; baseline tetap `27ea2b4c…`.
- Diff vs dry-run TASK-223: 270 tetap, 4 pindah, 0 baru, 0 hilang.
- Audit `--strict` P1=0; 9 test resolver lulus; `make tasks-check` dan `make lint` lulus.
- Backup: `storage/backups/task-224-master-20261019_070951/`,
  `storage/backups/task-224-matriks-20261019_071024/`.
- Laporan: `storage/reports/task-224_apply_report.md`,
  `workspace/evaluasi-uu23-2014/docs/sesi-224-hasil.md`.

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---------|--------|------|---------|
| 2026-10-18 | BACKLOG | Command Code Agent | Task dibuat dari hasil TASK-223: 7 remap + 2 restrukturisasi + publikasi matriks. |
| 2026-10-19 | COMPLETED | Command Code Agent | 7 remap + 3 multi-sub diterapkan; matriks resmi diregenerasi; audit/lint/test hijau. |

<!-- prune-backup-note-20261126 -->
> **Catatan pemangkasan (26 Nov 2026):** sebagian rujukan `storage/backups/...` pada
> dokumen ini sudah dipangkas saat pembersihan backup. Jejak lengkap (nama, ukuran,
> umur) ada di `storage/reports/prune-backups-20261126.txt`; kronologi dan alasannya di
> `storage/reports/INSIDEN-prune-backup-20261126.md`.
