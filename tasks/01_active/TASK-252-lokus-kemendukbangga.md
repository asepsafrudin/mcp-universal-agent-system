# TASK-252: Lokus Kemendukbangga/BKKBN (SARM-KL-35-001/002)

**Dibuat:** 2026-10-21
**Status:** WAITING_VERIFICATION 2026-11-26 — terbit 2026-10-21; menunggu verifikasi owner.
**Priority:** MEDIUM
**Assignee:** TBD
**Inisiatif:** Evaluasi UU 23/2014 — Kualitas Lokus
**Terkait:** TASK-251 (Bappenas), TASK-249 (Bapanas)

---

## 1. Verifikasi

Baseline Lampiran memiliki bidang **kode N — PENGENDALIAN PENDUDUK DAN KELUARGA BERENCANA**
dengan 4 sub-urusan: Pengendalian Penduduk; Keluarga Berencana (KB); Keluarga Sejahtera;
Standardisasi dan Sertifikasi.

- `SARM-KL-35-001` mengusulkan **perubahan nama bidang** menjadi
  "Kependudukan dan Pembangunan Keluarga" (rujukan: Perpres 180/2024 vs 181/2024).
- `SARM-KL-35-002` mengusulkan **restrukturisasi sub-urusan** menjadi 5 sub-urusan baru
  (Pembangunan Keluarga; Pengendalian Kuantitas Penduduk dan KB; Peningkatan Kualitas Penduduk;
  Pengarahan Mobilitas/Distribusi Penduduk; Data dan Informasi Kependudukan).

Keduanya berlokus pada **bidang N**, bukan sub-urusan tunggal.

## 2. Perubahan

| Lapisan | Perubahan |
| :--- | :--- |
| `batch_kl_squad2.jsonl` + master JSON/JSONL | `bidang_urusan=Pengendalian Penduduk dan Keluarga Berencana`, `sub_bidang_urusan=null`, `target_uu23=LAMPIRAN_URUSAN` |
| `strict-presentasi.jsonl` | `lokus=Pengendalian Penduduk dan Keluarga Berencana`, `level=LAMPIRAN`; seksi tetap K4 `RESTRUKTURISASI_SUBBIDANG` |

- C3 menampilkan seluruh baseline bidang N (4 sub-urusan × 3 tingkat, ringkasan + details).
- K4 tetap **103 baris** · total **778**.
- K4 tanpa lokus **7 → 5 baris** (10 sel).

## 3. Acceptance Criteria

- [x] Kedua record berlabel lokus bidang N, bukan TANPA LOKUS.
- [x] Seksi tetap K4; tidak ada perubahan jumlah baris.
- [x] pytest 33 passed; ruff bersih; PII 0.

## 4. Referensi

- Skrip: `workspace/evaluasi-uu23-2014/scripts/apply_lokus_kemendukbangga_kl35.py`
- Backup data: `storage/backups/task-252-kemendukbangga-20261021_135252`
- Backup publikasi: `storage/backups/task-252-publish-20261021_135355`

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
| :--- | :--- | :--- | :--- |
| 2026-10-21 | ACTIVE | agent | 35-001/002 diberi lokus bidang N; K4 103 · 778 · pytest 33 |

<!-- prune-backup-note-20261126 -->
> **Catatan pemangkasan (26 Nov 2026):** sebagian rujukan `storage/backups/...` pada
> dokumen ini sudah dipangkas saat pembersihan backup. Jejak lengkap (nama, ukuran,
> umur) ada di `storage/reports/prune-backups-20261126.txt`; kronologi dan alasannya di
> `storage/reports/INSIDEN-prune-backup-20261126.md`.
