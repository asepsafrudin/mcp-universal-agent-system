# TASK-245: Koreksi Lokus SARM-KL-10-007 (Pertanahan / GTRA)

**Dibuat:** 2026-10-21
**Status:** WAITING_VERIFICATION 2026-11-26 — terbit 2026-10-21; menunggu verifikasi owner.
**Priority:** MEDIUM
**Assignee:** TBD
**Inisiatif:** Evaluasi UU 23/2014 — Kualitas Lokus Lampiran
**Terkait:** TASK-244 (migrasi lokus), TASK-242 (K4)

---

## 1. Temuan

`SARM-KL-10-007` (Kementerian ATR/BPN) memiliki lokus `LAMPIRAN HURUF J. — LAMPIRAN HURUF J.`
sehingga kolom naskah menampilkan `lokus lampiran — tidak ada teks eksisting tunggal`.

Padahal isinya jelas: **Lampiran Huruf J = Pembagian Urusan Pemerintahan Bidang Pertanahan**,
dengan usulan menambah sub-urusan **Gugus Tugas Reforma Agraria (GTRA)** (Provinsi & Kab/Kota).

## 2. Koreksi

| Lapisan | Perubahan |
| :--- | :--- |
| `batch_kl_squad3.jsonl` | `bidang_urusan=Pertanahan`, `sub_bidang_urusan=Gugus Tugas Reforma Agraria (GTRA)`, `target_uu23=LAMPIRAN_URUSAN`, `pokok_masalah=null` |
| `sarmak_master_atomik.json/.jsonl` | sama |
| `strict-presentasi.jsonl` | `lokus=Pertanahan / Gugus Tugas Reforma Agraria (GTRA)`, `level=LAMPIRAN`; seksi tetap K4 `RESTRUKTURISASI_SUBBIDANG` |

`pokok_masalah` dikosongkan karena isinya hanya mengulang header lokus, bukan permasalahan.
`substansi_sumber` dan `rujukan_pasal` dibiarkan sebagai bukti sumber.

## 3. Hasil

- C2: `Pertanahan / Gugus Tugas Reforma Agraria (GTRA)` + badge `🔀 Restrukturisasi Sub-Bidang`.
- C3: baseline Bidang Pertanahan (9 sub-urusan, ringkasan hitungan + `<details>`), bukan lagi
  "lokus lampiran".
- K4 tetap **106 baris**; total **778**; 0 `lokus lampiran` dan 0 `LAMPIRAN HURUF J. —` di K4.
- pytest 33 passed; ruff bersih; PII 0; HTTP 200.

## 4. Catatan lanjutan

Empat record ATR/BPN lain masih memakai pola "LAMPIRAN HURUF ..." dan dapat dinormalkan
dengan pendekatan yang sama:
- `SARM-KL-10-002` (K2) — Lampiran Huruf C, teks mencakup Pekerjaan Umum dan Perumahan.
- `SARM-KL-10-004` (K2) dan `006` (K2) — Lampiran Huruf J, "Diusulkan untuk dihapus".
- `SARM-KL-10-005` (K3) — Lampiran Huruf J, Nomor 2 → kandidat sub-urusan "Pengadaan Tanah
  Untuk Kepentingan Umum".

## 5. Referensi

- Skrip: `workspace/evaluasi-uu23-2014/scripts/apply_lokus_atrbpn_kl10_007.py`
- Backup data: `storage/backups/task-245-atrbpn-20261021_130405`
- Backup publikasi: `storage/backups/task-245-publish-20261021_130450`

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
| :--- | :--- | :--- | :--- |
| 2026-10-21 | ACTIVE | agent | Lokus KL-10-007 dipulihkan ke Pertanahan/GTRA; seksi tetap K4; pytest 33 |

<!-- prune-backup-note-20261126 -->
> **Catatan pemangkasan (26 Nov 2026):** sebagian rujukan `storage/backups/...` pada
> dokumen ini sudah dipangkas saat pembersihan backup. Jejak lengkap (nama, ukuran,
> umur) ada di `storage/reports/prune-backups-20261126.txt`; kronologi dan alasannya di
> `storage/reports/INSIDEN-prune-backup-20261126.md`.
