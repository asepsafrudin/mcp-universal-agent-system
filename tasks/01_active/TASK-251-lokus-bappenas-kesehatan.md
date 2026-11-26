# TASK-251: Lokus Bappenas — SARM-KL-17-004 (Kesehatan / SDM)

**Dibuat:** 2026-10-21
**Status:** WAITING_VERIFICATION 2026-11-26 — terbit 2026-10-21; menunggu verifikasi owner.
**Priority:** MEDIUM
**Assignee:** TBD
**Inisiatif:** Evaluasi UU 23/2014 — Kualitas Lokus
**Terkait:** TASK-250 (Natuna), TASK-249 (Bapanas)

---

## 1. Verifikasi

Baseline Lampiran bidang **KESEHATAN (kode B)** memiliki sub-urusan
**"Sumber Daya Manusia (SDM) Kesehatan"** dengan kewenangan eksisting:

| Tingkat | Isi baseline |
| :--- | :--- |
| Pusat | 1 butir: standardisasi/registrasi tenaga kesehatan, TK-WNA, RPTKA/IMTA, perencanaan & pengembangan SDM untuk UKM/UKP provinsi |
| Provinsi | 2 butir: izin praktik/izin kerja; perencanaan & pengembangan SDM untuk UKM/UKP kab/kota |
| Kab/Kota | **— (belum diatur)** |

Isi `SARM-KL-17-004` adalah rekomendasi "pemberian kewenangan kembali kepada pemerintah
pusat untuk rekrutmen, distribusi, dan penempatan tenaga kesehatan". Jadi sub-urusan
yang berkaitan jelas: **SDM Kesehatan**; dan baseline Kab/Kota yang kosong justru
mendukung usulan tersebut.

## 2. Klasifikasi

Pipeline mentah menilai status **BERSIH** (kategori `PEMBAGIAN_KEWENANGAN`), yang akan
menempatkannya di II. Namun isinya **rekomendasi kebijakan**, bukan rumusan pasal/ayat,
sehingga diberi quality gate: **K2** dengan reason `REKOMENDASI_LAMPIRAN`.

## 3. Perubahan

| Lapisan | Perubahan |
| :--- | :--- |
| `batch_kl_squad4.jsonl` + master JSON/JSONL | `bidang_urusan=Kesehatan`, `sub_bidang_urusan=Sumber Daya Manusia (SDM) Kesehatan`, `target_uu23=LAMPIRAN_URUSAN` |
| `strict-presentasi.jsonl` | `section=K2`, reason `REKOMENDASI_LAMPIRAN`, `lokus=Kesehatan / Sumber Daya Manusia (SDM) Kesehatan`, `level=LAMPIRAN` |

## 4. Hasil

- Seksi: **I 158 · II 224 · K1 75 · K2 119 · K3 99 · K4 103 = 778**.
- K4 tanpa lokus **8 → 7 baris** (14 sel).
- C3 menampilkan baseline SDM Kesehatan: Pusat 1 butir · Provinsi 2 butir · Kab/Kota belum diatur.
- pytest 33 passed; ruff bersih; PII 0.

## 5. Referensi

- Skrip: `workspace/evaluasi-uu23-2014/scripts/apply_lokus_bappenas_kl17_004.py`
- Backup data: `storage/backups/task-251-bappenas-20261021_134858`
- Backup publikasi: `storage/backups/task-251-publish-20261021_134957`

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
| :--- | :--- | :--- | :--- |
| 2026-10-21 | ACTIVE | agent | 17-004 → K2 lokus Kesehatan/SDM; K2 119 · K4 103 · 778 |

<!-- prune-backup-note-20261126 -->
> **Catatan pemangkasan (26 Nov 2026):** sebagian rujukan `storage/backups/...` pada
> dokumen ini sudah dipangkas saat pembersihan backup. Jejak lengkap (nama, ukuran,
> umur) ada di `storage/reports/prune-backups-20261126.txt`; kronologi dan alasannya di
> `storage/reports/INSIDEN-prune-backup-20261126.md`.
