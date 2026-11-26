# TASK-249: Lokus Badan Pangan Nasional (09-002 s.d. 09-005)

**Dibuat:** 2026-10-21
**Status:** WAITING_VERIFICATION 2026-11-26 — terbit 2026-10-21; menunggu verifikasi owner.
**Priority:** MEDIUM
**Assignee:** TBD
**Inisiatif:** Evaluasi UU 23/2014 — Kualitas Lokus
**Terkait:** TASK-244 (migrasi lokus), TASK-248 (lampiran meta)

---

## 1. Verifikasi Kebenaran

Baseline Lampiran UU 23/2014 bidang **PANGAN (kode I)** memiliki tepat 4 sub-urusan:

1. Penyelenggaraan Pangan Berdasarkan Kedaulatan Dan Kemandirian
2. Penyelenggaraan Ketahanan Pangan
3. Penanganan Kerawanan Pangan
4. Keamanan Pangan

Keempat record Bapanas mencantumkan sub-urusan asal pada `pokok_masalah`, lalu
mengusulkan penggabungan/peningkatan menjadi **"Sub Bidang 1: Peningkatan Ketahanan
Pangan Berlandaskan Kedaulatan Dan Kemandirian Pangan"**. Jadi benar: record ini
**memiliki lokus asal** dan merupakan usulan **pergeseran level sub-urusan → bidang/urusan**
pada Lampiran.

## 2. Pemetaan

| ID | Lokus asal | Usulan |
| :--- | :--- | :--- |
| `SARM-KL-09-002` | Pangan / Penyelenggaraan Pangan Berdasarkan Kedaulatan Dan Kemandirian | Menjadi Sub Bidang 1 (rename + naik level) |
| `SARM-KL-09-003` | Pangan / Penyelenggaraan Ketahanan Pangan | Diserap ke Sub Bidang 1 |
| `SARM-KL-09-004` | Pangan / Penanganan Kerawanan Pangan | Diserap ke Sub Bidang 1 |
| `SARM-KL-09-005` | Pangan / Keamanan Pangan | Diserap ke Sub Bidang 1 |

## 3. Perubahan

| Lapisan | Perubahan |
| :--- | :--- |
| `batch_kl_squad3.jsonl` + master JSON/JSONL | `bidang_urusan=Pangan`, `sub_bidang_urusan=<sub-urusan asal>`, `target_uu23=LAMPIRAN_URUSAN` |
| `strict-presentasi.jsonl` | `lokus=Pangan / <sub-urusan>`, `level=LAMPIRAN`; seksi tetap K4 (`RESTRUKTURISASI_SUBBIDANG`/`RELOKASI`) |

- C3 kini menampilkan baseline sub-urusan terkait (Pusat/Provinsi/Kab-Kota + butir).
- K4 tetap **105 baris** · total **778**.
- K4 tanpa lokus turun **13 → 9 baris** (18 sel).

## 4. Acceptance Criteria

- [x] Keempat record berlabel lokus Pangan/<sub-urusan>, bukan TANPA LOKUS.
- [x] Seksi tetap K4 (status restrukturisasi/relokasi).
- [x] pytest 33 passed; ruff bersih; PII 0.

## 5. Referensi

- Skrip: `workspace/evaluasi-uu23-2014/scripts/apply_lokus_bapanas_kl09.py`
- Backup data: `storage/backups/task-249-bapanas-20261021_133600`
- Backup publikasi: `storage/backups/task-249-publish-20261021_133657`
- Sumber: `storage/raw_documents/gdrive_data/Badan Pangan Nasional/…FINAL.pdf` + baseline Lampiran

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
| :--- | :--- | :--- | :--- |
| 2026-10-21 | ACTIVE | agent | 4 record Bapanas diberi lokus Pangan; K4 105 · 778 · pytest 33 |

<!-- prune-backup-note-20261126 -->
> **Catatan pemangkasan (26 Nov 2026):** sebagian rujukan `storage/backups/...` pada
> dokumen ini sudah dipangkas saat pembersihan backup. Jejak lengkap (nama, ukuran,
> umur) ada di `storage/reports/prune-backups-20261126.txt`; kronologi dan alasannya di
> `storage/reports/INSIDEN-prune-backup-20261126.md`.
