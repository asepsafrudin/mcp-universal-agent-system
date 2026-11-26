# TASK-247: Deskripsi Bagian Dokumen Sulsel (08-121/122/124/125)

**Dibuat:** 2026-10-21
**Status:** WAITING_VERIFICATION 2026-11-26 — terbit 2026-10-21; menunggu verifikasi owner.
**Priority:** LOW
**Assignee:** TBD
**Inisiatif:** Evaluasi UU 23/2014 — Kualitas Data K4
**Terkait:** TASK-246 (front matter Kalbar), TASK-244 (preamble)

---

## 1. Temuan

Empat record Sulawesi Selatan bukan usulan, melainkan **deskripsi bagian dokumen**:

| ID | Isi |
| :--- | :--- |
| `SARM-DAERAH-08-121` | Bagian I: Surat Pengantar Resmi (Hal. 1) |
| `SARM-DAERAH-08-122` | Bagian II: Saran dan Masukan Umum (Hal. 2) |
| `SARM-DAERAH-08-124` | Bagian IV: Lampiran Urusan Pemerintahan Konkuren (Hal. 74–117) |
| `SARM-DAERAH-08-125` | Bagian V: Penutup Resmi & Otentikasi BSrE (Hal. 117) |

Sebelumnya tampil `TANPA LOKUS` dengan substansi yang hanya mengulang deskripsi bagian.
`SARM-DAERAH-08-123` (Bagian III) masih di K3 dan menjadi kandidat berikutnya.

## 2. Perbaikan

| Lapisan | Perubahan |
| :--- | :--- |
| `batch_daerah_squad1.jsonl` + master JSON/JSONL | `pokok_masalah`, `bunyi_rekomendasi_saran`, `usulan_norma_baru`, `keterangan` → null |
| `strict-presentasi.jsonl` | `lokus=Dokumen`, `level/lokus_status=DOKUMEN`, `alasan/reason=BUKAN_USULAN`, badge `Deskripsi bagian dokumen — bukan usulan` |
| Generator | Jenis lokus baru `dokumen`; C3 menampilkan `Deskripsi bagian dokumen — bukan pasal/BAB/bidang` |

- C4 hanya menampilkan `Catatan sumber` berisi deskripsi bagian.
- Seksi tetap K4; jumlah baris **106**, total **778**.
- K4 tanpa lokus turun **18 → 14 baris** (28 sel `TANPA LOKUS`).

## 3. Acceptance Criteria

- [x] Placeholder `[Tidak ada usulan perubahan]`/`[Tidak ada catatan permasalahan]` hilang.
- [x] Empat baris berlabel `Dokumen` + badge deskripsi, bukan `TANPA LOKUS`.
- [x] K4 106 baris · 778 ID · PII 0 · pytest 33 passed · ruff bersih.

## 4. Referensi

- Skrip: `workspace/evaluasi-uu23-2014/scripts/apply_dokumen_sulsel_08.py`
- Backup data: `storage/backups/task-247-dokumen-20261021_131527`
- Backup publikasi: `storage/backups/task-247-publish-20261021_131615`

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
| :--- | :--- | :--- | :--- |
| 2026-10-21 | ACTIVE | agent | 4 deskripsi bagian dokumen ditandai; placeholder dibuang; K4 106 · 778 |

<!-- prune-backup-note-20261126 -->
> **Catatan pemangkasan (26 Nov 2026):** sebagian rujukan `storage/backups/...` pada
> dokumen ini sudah dipangkas saat pembersihan backup. Jejak lengkap (nama, ukuran,
> umur) ada di `storage/reports/prune-backups-20261126.txt`; kronologi dan alasannya di
> `storage/reports/INSIDEN-prune-backup-20261126.md`.
