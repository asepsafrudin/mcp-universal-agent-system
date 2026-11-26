# TASK-243: Koreksi Record OCR Rusak SARM-DAERAH-08-066

**Dibuat:** 2026-10-21
**Status:** WAITING_VERIFICATION 2026-11-26 — data dikoreksi & terbit 2026-10-21; menunggu verifikasi owner.
**Priority:** MEDIUM
**Assignee:** TBD
**Inisiatif:** Evaluasi UU 23/2014 — Kualitas Data K4
**Terkait:** TASK-242 (K4 5 kolom)

**Target Komponen:**
- Data: `clean.md`, `batch_daerah_squad1.jsonl`, `sarmak_master_atomik.json/jsonl`, `strict-presentasi.jsonl`
- Peta: `workspace/evaluasi-uu23-2014/scripts/build_strict_final.py` (`SPECIAL_OVERRIDES`)
- Skrip koreksi: `workspace/evaluasi-uu23-2014/scripts/fix_ocr_sulsel_08_066.py`

---

## 1. Temuan

Record `SARM-DAERAH-08-066` (BAB XXVII Ketentuan Penutup) berisi fragmen OCR:

```
Tidak ada<br>ERINTAHAN KONKUREN ANTA<br>PROVINSI DAN DAERAH KABU...
Tidak ada<br>RA PEMERINTAH PUSAT<br>PATEN/KOTA...
```

**Sumber kebenaran:** `storage/reports/review_html_publik/sumber/SARM_DAERAH_08_Sulsel_clean.pdf`
hlm. 73 (cetak 72) menampilkan BAB XXVII dengan **"Tidak ada"** pada kolom Permasalahan,
Rekomendasi/Usulan, dan Keterangan. Fragmen tersebut adalah tumpahan OCR dari tabel Lampiran
multi-sektor pada halaman berikutnya — jadi record ini **tidak benar-benar rusak**, hanya tercemar.

## 2. Koreksi

| Lapisan | Perubahan |
| :--- | :--- |
| `SARM_DAERAH_08_Sulsel_clean.md` | 2 blok garble → `Tidak ada` |
| `batch_daerah_squad1.jsonl` | `pokok_masalah`, `bunyi_rekomendasi_saran`, `usulan_norma_baru`, `keterangan` → `Tidak ada` |
| `sarmak_master_atomik.json` + `.jsonl` | 4 field sama → `Tidak ada` (substansi & rujukan tetap) |
| `strict-presentasi.jsonl` | `alasan`/`reason`: `OCR_RUSAK` → `BUKAN_USULAN`; badge → `BAB tanpa usulan — tidak ada perubahan` |
| `build_strict_final.py` | `SPECIAL_OVERRIDES` 08-066 disesuaikan agar rebuild tidak mengembalikan label lama |

Klasifikasi tetap **K4** (bukan usulan, bukan permasalahan), sehingga rekon 778 tidak berubah.

## 3. Acceptance Criteria

- [x] 0 fragmen `ERINTAHAN KONKUREN ANTA` / `RINTAH PUSAT DAN DAERAH` di sumber maupun halaman.
- [x] Badge `BAB tanpa usulan — tidak ada perubahan` tampil; tidak ada lagi "OCR rusak".
- [x] K4 tetap 124 baris · 778 ID · PII 0.
- [x] pytest 33 passed; ruff bersih.
- [x] Komposisi K4 otomatis berubah: `3 preamble · 2 bukan usulan · 2 salvage` (tanpa OCR).

## 4. Catatan

- Sebelum koreksi, `meaningful()` sudah menganggap "Tidak ada" sebagai placeholder, sehingga
  teks garbled tetap tampil sebagai Substansi. Setelah koreksi, sel menampilkan
  `tidak ada tindak lanjut` + `Catatan sumber: BAB XXVII Ketentuan Penutup`.
- Master hanya boleh diubah lewat koreksi teraudit seperti ini; backup tersedia.

## 5. Referensi

- Backup data: `storage/backups/task-243-ocr-20261021_111835`
- Backup publikasi: `storage/backups/task-243-publish-20261021_122746`
- Laporan: `storage/reports/task-243-ocr-08-066.md`

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
| :--- | :--- | :--- | :--- |
| 2026-10-21 | ACTIVE | agent | Koreksi 08-066 di 5 lapisan data + peta strict; terbit ulang; pytest 33 passed |

<!-- prune-backup-note-20261126 -->
> **Catatan pemangkasan (26 Nov 2026):** sebagian rujukan `storage/backups/...` pada
> dokumen ini sudah dipangkas saat pembersihan backup. Jejak lengkap (nama, ukuran,
> umur) ada di `storage/reports/prune-backups-20261126.txt`; kronologi dan alasannya di
> `storage/reports/INSIDEN-prune-backup-20261126.md`.
