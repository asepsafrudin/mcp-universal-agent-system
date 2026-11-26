# TASK-222: Remediasi 43 Record `SALAH_SEGMENTASI` Lampiran UU 23/2014

**Dibuat:** 2026-10-18
**Status:** COMPLETED — Fase 3 apply terverifikasi (2026-10-18)
**Priority:** HIGH
**Assignee:** TBD
**Inisiatif:** Evaluasi UU 23/2014 — Tindak Lanjut TASK-220
**Terkait:** [TASK-220](../04_backlog/TASK-220-analisis-gap-bidang-urusan-lampiran-uu23.md), [TASK-219](../02_completed/TASK-219-remediasi-fragmen-record-master-sarm.md)

**Target Komponen:**
- Katalog: `storage/reports/katalog_usulan_lampiran_uu23.json`
- Overlay keputusan: `storage/reports/gap_lampiran_uu23_keputusan.json`
- Rekonsiliasi: `storage/reports/rekonsiliasi_gap_lampiran_uu23.json`
- Master (READ-ONLY sampai disetujui): `storage/processed/saran_masukan_atomik/json/sarmak_master_atomik.json`

---

## 1. Latar Belakang

TASK-220 mengklasifikasi **43 record** sebagai `SALAH_SEGMENTASI`: **28** dapat dikoreksi ke sub baseline dan **15** tidak dapat dipetakan ke satu sub (field terpotong, label tingkat bidang, atau usulan restrukturisasi). Tanpa koreksi, coverage sub dan matriks terbit berpotensi salah hitung.

## 2. Tujuan

1. Menyusun manifest remediasi per record: field lama → field baru, alasan, kutipan.
2. Menjalankan dry-run diff dan pemeriksaan tabrakan sebelum apply.
3. Menerapkan koreksi **hanya setelah persetujuan eksplisit**, dengan backup dan audit.

## 3. Ruang Lingkup

**Termasuk:** 43 record lampiran; field `bidang_urusan`, `sub_bidang_urusan`, dan bila perlu `naskah_asli_ref`/`sub_urusan_baseline`; manifest, dry-run, apply, audit.

**Di luar lingkup:** menulis ulang teks rekomendasi; mengubah record `BATANG_TUBUH`/`KAJIAN_NARATIF`; membuat sub baru (TASK-223); atomisasi hulu (TASK-221); publikasi.

## 4. Rencana Kerja Bertahap

### Fase 0 — Manifest remediasi (read-only)
- [x] 0.1 Tarik 43 record dari katalog: 28 bertarget + 15 tanpa target.
- [x] 0.2 Untuk 28 bertarget: catat `id_usulan`, field lama, target kode+sub, alasan, kutipan verbatim.
- [x] 0.3 Untuk 15 tanpa target: tetapkan keputusan per record (`BIARKAN`, `REKLASIFIKASI_KAJIAN`, `PERLU_DECISION_OWNER`) tanpa mengubah teks.
- **Gate 0:** 43/43 record punya baris manifest; 0 kosong. **LOLOS.**

### Fase 1 — Dry-run dan pemeriksaan tabrakan
- [x] 1.1 Validasi target sub persis ada di baseline (28/28).
- [x] 1.2 Cek duplikat ID dan konflik target ganda (0 tabrakan identitas).
- [x] 1.3 Hitung delta coverage sub dan dampak matriks (+17 record, +4 sub, −4 sub kosong).
- **Gate 1:** 43/43 tervalidasi; 0 tabrakan; delta dilaporkan. **LOLOS.**

### Fase 2 — Persetujuan owner
- [x] 2.1 Sajikan manifest + dry-run diff + sampel kutipan.
- [x] 2.2 Dapatkan persetujuan tertulis per batch (token `94cc1e1436694c06`).
- **Gate 2:** persetujuan eksplisit diterima. **LOLOS.**

### Fase 3 — Apply + verifikasi
- [x] 3.1 Backup master bertimestamp: `storage/backups/task-222-remediasi-segmentasi-20261018_183931/`.
- [x] 3.2 Apply batch dengan `--apply`: 28 record, 44 field, 56 baris batch.
- [x] 3.3 Audit `--strict` P1=0; rekon 787. Matriks terbit tidak diregenerasi (di luar persetujuan sesi).
- [x] 3.4 Laporan sebelum/sesudah per record: `storage/reports/remediasi_salah_segmentasi_apply_20261018_183931.md`.
- **Gate 3:** 28 koreksi terpasang; 15 record berstatus keputusan; P1=0; nol teks berubah. **LOLOS.**

## 5. Acceptance Criteria

- [x] 43/43 record memiliki keputusan dan bukti.
- [x] 28/28 koreksi target cocok dengan baseline dan tidak menabrak sub lain.
- [x] 15/15 record tanpa target memiliki keputusan eksplisit (bukan menggantung).
- [x] Tidak ada perubahan teks rekomendasi/norma; hanya field segmentasi (0 teks berubah; 0 field di luar segmentasi).
- [x] Backup tersedia; audit `--strict` P1=0; rekon 787.
- [x] Nol mutasi tanpa persetujuan eksplisit (apply hanya setelah token disetujui).

## 6. Subtasks

- [x] TASK-222-A: Manifest remediasi 43 record.
- [x] TASK-222-B: Dry-run + collision check.
- [x] TASK-222-C: Paket persetujuan owner.
- [x] TASK-222-D: Apply + audit + laporan.

## 6a. Artefak Fase 0–2

- Manifest: `storage/reports/remediasi_salah_segmentasi_manifest.json`
- Dry-run: `storage/reports/remediasi_salah_segmentasi_dryrun.json`
- Laporan + paket persetujuan: `storage/reports/remediasi_salah_segmentasi_laporan.md`
- Skrip: `workspace/evaluasi-uu23-2014/scripts/remediate_salah_segmentasi.py`
- Token persetujuan: `94cc1e1436694c06` (SHA256 master pra-apply `c814ecd0…bbd5f5`)
- Apply log: `storage/reports/remediasi_salah_segmentasi_apply_20261018_183931.json`
- Laporan sebelum/sesudah: `storage/reports/remediasi_salah_segmentasi_apply_20261018_183931.md`
- Backup: `storage/backups/task-222-remediasi-segmentasi-20261018_183931/`
- Status: Fase 3 selesai; master pasca-apply SHA256 `47927e63…dc195`.

## 7. Dependensi

- Depends on: TASK-220 (selesai — katalog 101 record).
- Blocks: regenerasi matriks dan metrik coverage final.

## 8. Risiko & Mitigasi

| Risiko | Mitigasi |
| :--- | :--- |
| Salah remap ke sub duplikat | Validasi per-bidang + dry-run + sampel manual |
| Teks ikut berubah | Patch hanya field segmentasi; diff wajib field-level |
| Kehilangan record | Backup + hitung 787 sebelum/sesudah |
| 15 record tanpa target dipaksakan | Keputusan eksplisit `BIARKAN`/`REKLASIFIKASI`/`PERLU_DECISION_OWNER` |
| Matriks terbit berubah tak terduga | Regen hanya setelah approval; diff matriks wajib dilaporkan |

## 9. Catatan

- Gunakan `.venv/bin/python`; tanpa `sudo`.
- Mutasi wajib: backup → dry-run → `--apply` → persetujuan.
- Jangan mencampur batch ini dengan atomisasi TASK-221.

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---------|--------|------|---------|
| 2026-10-18 | BACKLOG | Command Code Agent | Task dibuat dari rekomendasi TASK-220: remediasi 43 record `SALAH_SEGMENTASI`. |
| 2026-10-18 | IN_PROGRESS | Command Code Agent | Fase 0–2 selesai: manifest 43/43, 28/28 target valid, 15/15 keputusan eksplisit, delta coverage +17 record/+4 sub. Nol mutasi; menunggu persetujuan token `94cc1e1436694c06`. |
| 2026-10-18 | COMPLETED | Command Code Agent | Owner menyetujui paket lengkap. Apply 28 remap/44 field dengan backup `20261018_183931`; 787 record, 0 teks berubah, 0 field di luar segmentasi, target 28/28, audit P1=0. Catatan: percobaan pertama sempat menulis 46 field (2 kapitalisasi); dipulihkan dari backup lalu di-apply ulang sesuai manifest. |

<!-- prune-backup-note-20261126 -->
> **Catatan pemangkasan (26 Nov 2026):** sebagian rujukan `storage/backups/...` pada
> dokumen ini sudah dipangkas saat pembersihan backup. Jejak lengkap (nama, ukuran,
> umur) ada di `storage/reports/prune-backups-20261126.txt`; kronologi dan alasannya di
> `storage/reports/INSIDEN-prune-backup-20261126.md`.
