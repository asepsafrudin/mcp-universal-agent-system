# TASK-254: Lokus Lampiran Lintas Bidang — SARM-KL-17-002

**Dibuat:** 2026-10-21
**Status:** WAITING_VERIFICATION 2026-11-26 — terbit 2026-10-21; menunggu verifikasi owner.
**Priority:** MEDIUM
**Assignee:** TBD
**Inisiatif:** Evaluasi UU 23/2014 — Kualitas Lokus
**Terkait:** TASK-253 (Ekonomi Digital), TASK-248 (lampiran meta)

---

## 1. Temuan

`SARM-KL-17-002` (Bappenas) memuat usulan perubahan Lampiran UU 23/2014 yang
menyentuh **20 urusan** — 16 bidang baseline disebut eksplisit (Pendidikan, Kesehatan,
Sosial, Tenaga Kerja, Pangan, Pertanahan, Lingkungan Hidup, Adminduk, KB, Koperasi/UMKM,
Kepemudaan, Kelautan, Pertanian, Kehutanan, ESDM, Transmigrasi) plus PUPR,
Ketertiban/Bencana, Pemberdayaan Perempuan, dan usulan penambahan urusan ke SPM.

Panjang teks 8.122 karakter; kategori `PENAMBAHAN_KLAUSA`; flag `REKOMENDASI` + `PANJANG`
→ status pipeline `PERLU_KOREKSI`.

Tidak ada satu bidang/sub-urusan yang dapat mewakili seluruh isi.

## 2. Keputusan

Lokus **tingkat Lampiran (meta)**:

`Lampiran UU 23/2014 — Pembagian Urusan Pemerintahan (Lintas Bidang)`

Karena isinya kumpulan rekomendasi, record dipindahkan **K4 → K2** dengan reason
`REKOMENDASI_LAMPIRAN` dan `lokus_status=LOKUS_META`.

## 3. Perubahan

| Lapisan | Perubahan |
| :--- | :--- |
| `batch_kl_squad4.jsonl` + master JSON/JSONL | `target_uu23=LAMPIRAN_URUSAN` |
| `strict-presentasi.jsonl` | section/presentasi K2, reason `REKOMENDASI_LAMPIRAN`, lokus meta, level `LAMPIRAN`, `lokus_status=LOKUS_META` |

## 4. Hasil

- Seksi: **I 158 · II 224 · K1 75 · K2 122 · K3 99 · K4 100 = 778**.
- C3 menampilkan **Lampiran UU 23/2014 · 32 bidang · 164 sub-urusan** + daftar bidang A–FF.
- K4 tanpa lokus **3 → 2 baris** (4 sel).
- pytest 33 passed; ruff bersih; PII 0.

## 5. Catatan

Opsi memecah record menjadi 20 sub-usulan per urusan tidak diambil pada tahap ini
(mengubah ID/zero-loss); dapat dipertimbangkan pada task pemecahan atomik terpisah.

## 6. Referensi

- Skrip: `workspace/evaluasi-uu23-2014/scripts/apply_lokus_lampiran_meta_17_002.py`
- Backup data: `storage/backups/task-254-lampiran-meta-20261021_160443`
- Backup publikasi: `storage/backups/task-254-publish-20261021_160555`

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
| :--- | :--- | :--- | :--- |
| 2026-10-21 | ACTIVE | agent | 17-002 → K2 lokus Lampiran lintas bidang; K2 122 · K4 100 · 778 |

<!-- prune-backup-note-20261126 -->
> **Catatan pemangkasan (26 Nov 2026):** sebagian rujukan `storage/backups/...` pada
> dokumen ini sudah dipangkas saat pembersihan backup. Jejak lengkap (nama, ukuran,
> umur) ada di `storage/reports/prune-backups-20261126.txt`; kronologi dan alasannya di
> `storage/reports/INSIDEN-prune-backup-20261126.md`.
