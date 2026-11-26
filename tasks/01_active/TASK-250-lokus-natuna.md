# TASK-250: Lokus SARM-DAERAH-19-012 (Tenaga Kerja / Pengawasan Ketenagakerjaan)

**Dibuat:** 2026-10-21
**Status:** WAITING_VERIFICATION 2026-11-26 — terbit 2026-10-21; menunggu verifikasi owner.
**Priority:** MEDIUM
**Assignee:** TBD
**Inisiatif:** Evaluasi UU 23/2014 — Kualitas Lokus
**Terkait:** TASK-249 (Bapanas), TASK-244 (migrasi lokus)

---

## 1. Verifikasi

Baseline Lampiran bidang **TENAGA KERJA (kode G)** memiliki sub-urusan
**"Pengawasan Ketenagakerjaan"** — persis isi usulan Natuna: menambah kewenangan
Kabupaten/Kota Kepulauan untuk melaksanakan pengawasan ketenagakerjaan dan membentuk
JF Pengawas Ketenagakerjaan.

Simulasi pipeline: `target=LAMPIRAN_URUSAN` + status **BERSIH** (kategori
`PENAMBAHAN_KLAUSA`, tanpa flag) → **II_REDLINE_LAMPIRAN**.

## 2. Perubahan

| Lapisan | Perubahan |
| :--- | :--- |
| `batch_daerah_squad5.jsonl` + master JSON/JSONL | `bidang_urusan=Tenaga Kerja`, `sub_bidang_urusan=Pengawasan Ketenagakerjaan`, `target_uu23=LAMPIRAN_URUSAN` |
| `strict-presentasi.jsonl` | `section=II_REDLINE_LAMPIRAN`, reason `REDLINE_LAMPIRAN`, `lokus=Tenaga Kerja / Pengawasan Ketenagakerjaan`, `level=LAMPIRAN`, `teks_bersih` diisi |

## 3. Hasil

- Seksi: **I 158 · II 224 · K1 75 · K2 118 · K3 99 · K4 104 = 778**.
- K4 tanpa lokus **9 → 8 baris** (16 sel); K4 kolom asli 6 → 5.
- C3 menampilkan baseline sub-urusan Pengawasan Ketenagakerjaan; pada baseline
  tingkat Provinsi/Kab-Kota tercatat "—", yang justru memperkuat usulan Natuna.
- pytest 33 passed; ruff bersih; PII 0; HTTP 200.

## 4. Referensi

- Skrip: `workspace/evaluasi-uu23-2014/scripts/apply_lokus_natuna_19_012.py`
- Backup data: `storage/backups/task-250-natuna-20261021_134022`
- Backup publikasi: `storage/backups/task-250-publish-20261021_134120`

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
| :--- | :--- | :--- | :--- |
| 2026-10-21 | ACTIVE | agent | Natuna → II lokus Tenaga Kerja/Pengawasan Ketenagakerjaan; II 224 · K4 104 · 778 |

<!-- prune-backup-note-20261126 -->
> **Catatan pemangkasan (26 Nov 2026):** sebagian rujukan `storage/backups/...` pada
> dokumen ini sudah dipangkas saat pembersihan backup. Jejak lengkap (nama, ukuran,
> umur) ada di `storage/reports/prune-backups-20261126.txt`; kronologi dan alasannya di
> `storage/reports/INSIDEN-prune-backup-20261126.md`.
