# TASK-248: Lokus Lampiran Meta untuk SARM-DAERAH-14-034

**Dibuat:** 2026-10-21
**Status:** WAITING_VERIFICATION 2026-11-26 — terbit 2026-10-21; menunggu verifikasi owner.
**Priority:** LOW
**Assignee:** TBD
**Inisiatif:** Evaluasi UU 23/2014 — Kualitas Lokus
**Terkait:** TASK-247 (deskripsi dokumen), TASK-244 (migrasi lokus)

---

## 1. Temuan

`SARM-DAERAH-14-034` (Gunungkidul) mengangkat **inkonsistensi nomenklatur
"SUB URUSAN"/"SUB BIDANG" di seluruh tabel Lampiran UU 23/2014** dan meminta
standardisasi terpadu. Rekomendasi ini berlaku lintas bidang, sehingga tidak punya
bidang/sub-urusan tunggal — sebelumnya masuk K4 `TANPA LOKUS`.

## 2. Keputusan

Diberi **lokus tingkat Lampiran** (bukan bidang tunggal) dan dipindahkan ke **K2**
sebagai kajian permasalahan:

- Lokus: `Lampiran UU 23/2014 — Nomenklatur Sub-Urusan/Sub-Bidang` (jenis `lampiran-meta`).
- Kolom Naskah Asli: **Lampiran UU 23/2014 · 32 bidang · 164 sub-urusan** + daftar bidang
  (A–FF) di `<details>`.
- Reason: `PERLU_KOREKSI_LAMPIRAN`; status lokus `LOKUS_META`.

## 3. Perubahan data

| Lapisan | Perubahan |
| :--- | :--- |
| `batch_daerah_squad5.jsonl` + master JSON/JSONL | `target_uu23=LAMPIRAN_URUSAN` |
| `strict-presentasi.jsonl` | section/presentasi `K2_KAJIAN_PERMASALAHAN`, reason `PERLU_KOREKSI_LAMPIRAN`, lokus meta, level `LAMPIRAN`, `lokus_status=LOKUS_META` |
| Generator | Jenis `lampiran-meta` + `_lampiran_meta_cell`; `lampiran-meta` dihitung dalam komposisi Lampiran |

## 4. Hasil

- Seksi: **I 158 · II 223 · K1 75 · K2 118 · K3 99 · K4 105 = 778**.
- K2: 93 batang tubuh · **24 Lampiran** (20 bidang + 3 lampiran huruf + 1 meta) · 1 tanpa lokus.
- K4 tanpa lokus **14 → 13 baris** (26 sel).
- pytest 33 passed; ruff bersih; PII 0; HTTP 200.

## 5. Referensi

- Skrip: `workspace/evaluasi-uu23-2014/scripts/apply_lokus_lampiran_meta_14_034.py`
- Backup data: `storage/backups/task-248-lampiran-meta-20261021_132545`
- Backup publikasi: `storage/backups/task-248-publish-20261021_132750`

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
| :--- | :--- | :--- | :--- |
| 2026-10-21 | ACTIVE | agent | 14-034 diberi lokus Lampiran meta, pindah K4→K2; pytest 33 |

<!-- prune-backup-note-20261126 -->
> **Catatan pemangkasan (26 Nov 2026):** sebagian rujukan `storage/backups/...` pada
> dokumen ini sudah dipangkas saat pembersihan backup. Jejak lengkap (nama, ukuran,
> umur) ada di `storage/reports/prune-backups-20261126.txt`; kronologi dan alasannya di
> `storage/reports/INSIDEN-prune-backup-20261126.md`.
