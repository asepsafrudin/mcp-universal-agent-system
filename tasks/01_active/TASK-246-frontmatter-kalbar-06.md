# TASK-246: Front Matter Kalbar (SARM-DAERAH-06-001/002)

**Dibuat:** 2026-10-21
**Status:** WAITING_VERIFICATION 2026-11-26 — terbit 2026-10-21; menunggu verifikasi owner.
**Priority:** LOW
**Assignee:** TBD
**Inisiatif:** Evaluasi UU 23/2014 — Kualitas Data K4
**Terkait:** TASK-244 (preamble K4), TASK-245 (lokus ATR/BPN)

---

## 1. Temuan

Dua record dari dokumen Kalbar (`05_Prov_Kalimantan_Barat_Surat_Sekda_Saran_dan_Masukan.md`)
bukan usulan perubahan, melainkan **bagian pembuka UU**:

| ID | Isi |
| :--- | :--- |
| `SARM-DAERAH-06-001` | Kepala UU: "UNDANG-UNDANG NOMOR 23 TAHUN 2014 TENTANG PEMERINTAHAN DAERAH, DENGAN RAHMAT TUHAN YANG MAHA ESA, PRESIDEN REPUBLIK INDONESIA" |
| `SARM-DAERAH-06-002` | Klausul penetapan: "Menetapkan: UNDANG-UNDANG TENTANG PEMERINTAHAN DAERAH" |

Keduanya tampil sebagai `TETAP_DIPERTAHANKAN` / `TANPA LOKUS` dengan placeholder
`[Tidak ada usulan perubahan]` dan `[Tidak ada catatan permasalahan]`.

## 2. Perbaikan

| Lapisan | Perubahan |
| :--- | :--- |
| `batch_daerah_squad5.jsonl` + master JSON/JSONL | `pokok_masalah`, `bunyi_rekomendasi_saran`, `usulan_norma_baru`, `keterangan` → null |
| `strict-presentasi.jsonl` | `lokus=Preamble`, `level=PREAMBLE`, `lokus_status=FRONTMATTER`, `alasan/reason=BUKAN_USULAN`, badge `Bagian pembuka UU — bukan usulan` |
| Generator | Badge tipe status disembunyikan untuk `reason` `BUKAN_USULAN`/`TANPA_USULAN` |

- C2: `Preamble` + badge `Bagian pembuka UU — bukan usulan` + `FRONTMATTER`.
- C3: konsiderans asli — **Menimbang 5 butir · Mengingat 1 butir**.
- C4: hanya `Catatan sumber` berisi kepala UU/klausul penetapan (placeholder dihapus).
- Seksi tetap K4; jumlah baris tidak berubah (**106**), total **778**.

## 3. Acceptance Criteria

- [x] Placeholder `[Tidak ada usulan perubahan]`/`[Tidak ada catatan permasalahan]` hilang.
- [x] Tidak ada label `TANPA LOKUS`/`Tetap Dipertahankan` pada dua baris tersebut.
- [x] Baseline konsiderans tampil di kolom naskah asli.
- [x] K4 106 baris · 778 ID · PII 0 · pytest 33 passed · ruff bersih.

## 4. Catatan

Dua baris ini bukan "salah OCR"; teksnya memang bagian formal UU. Karena itu ditempatkan di
K4 sebagai **bukan usulan**, bukan dihapus (zero-entity-loss).

## 5. Referensi

- Skrip: `workspace/evaluasi-uu23-2014/scripts/apply_frontmatter_kalbar_06.py`
- Backup data: `storage/backups/task-246-frontmatter-20261021_131007`
- Backup publikasi: `storage/backups/task-246-publish-20261021_131208`

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
| :--- | :--- | :--- | :--- |
| 2026-10-21 | ACTIVE | agent | 06-001/002 ditandai front matter; placeholder dibuang; seksi & total tetap |

<!-- prune-backup-note-20261126 -->
> **Catatan pemangkasan (26 Nov 2026):** sebagian rujukan `storage/backups/...` pada
> dokumen ini sudah dipangkas saat pembersihan backup. Jejak lengkap (nama, ukuran,
> umur) ada di `storage/reports/prune-backups-20261126.txt`; kronologi dan alasannya di
> `storage/reports/INSIDEN-prune-backup-20261126.md`.
