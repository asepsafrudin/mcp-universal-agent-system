# TASK-242: Matriks K4 5 Kolom (Status & Tindak Lanjut)

**Dibuat:** 2026-10-21
**Status:** WAITING_VERIFICATION 2026-11-26 — terbit 2026-10-21; menunggu verifikasi visual owner.
**Priority:** MEDIUM
**Assignee:** TBD
**Inisiatif:** Evaluasi UU 23/2014 — Penyeragaman Format K1–K4
**Terkait:** TASK-239 (K1), TASK-240 (K2), TASK-241 (K3)

**Target Komponen:**
- Generator: `workspace/korespondensi-server/scripts/generate_matriks_komparasi_redline_v4.py`
- Renderer: `scripts/render_matriks_html.py`

---

## 1. Latar Belakang

K4 adalah satu-satunya bagian yang masih memakai tabel per-lokus (53 heading).
Penyeragaman ke format 5 kolom membuat K1–K4 konsisten dan memberi naskah eksisting
pada 76 baris.

**Profil data (124 baris):**

| Aspek | Angka |
| :--- | ---: |
| Lokus | 12 Pasal · 46 BAB · 20 bidang · 1 lampiran · 45 tanpa lokus |
| Alasan | 57 `TETAP_DIPERTAHANKAN` · 23 `RESTRUKTURISASI_SUBBIDANG` · 27 `TANPA_LOKUS` · 10 `RELOKASI` · 3 `PREAMBLE` · 1 `OCR_RUSAK` · 1 `BUKAN_USULAN` · 2 salvage |
| Field | substansi 102 · pokok 113 · keterangan 24 · kolom tambahan 11 |
| Eksisting | 12 teks pasal · 46 konteks BAB · 17 baseline bidang · 1 lampiran |

## 2. Perubahan

- Tabel datar 5 kolom via `kajian_table()`: `No · Lokus Usulan · Naskah Asli Eksisting ·
  Tindak Lanjut & Substansi · Pengusul & Sumber`.
- Status (Tetap Dipertahankan/Restrukturisasi/Relokasi) tampil sebagai badge di C2.
- Dedup isi: Tindak lanjut 24→20 · Pokok masalah 113→92 · Catatan sumber 102→74.
- **Perbaikan label:** `RELOKASI` sebelumnya tidak ada di `TIPE_AKSI` sehingga tampil
  sebagai "Modifikasi"; kini `↔️ Relokasi`.
- Anchor `bagian-k4-status-tindak-lanjut` dipertahankan.
- Kode mati dibersihkan: `group_by_lokus`, `_lokus_sort_key`, `badge_cell`, `kajian_cell`,
  `_labeled`; `K_INTRO` disederhanakan ke dua elemen.
- `norm_plain`/`strip_html` kini juga membuang backtick markdown.

## 3. Acceptance Criteria

- [x] 124 baris × 5 sel; 0 heading lokus (seluruh K1–K4 datar).
- [x] 12 teks pasal · 46 konteks BAB · 17 baseline bidang · 1 lampiran; 48 void eksplisit.
- [x] 0 `**`/backtick/placeholder; 778 ID; PII 0.
- [x] Layout tanpa overflow desktop/mobile; anchor top = 0.
- [x] pytest 33 passed; ruff bersih.

## 4. Referensi

- Gate: `workspace/evaluasi-uu23-2014/storage/reports/task-242-gate-k4.md`
- Snapshot: `storage/backups/task-242-k4table-20261021_110425`

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
| :--- | :--- | :--- | :--- |
| 2026-10-21 | ACTIVE | agent | K4 diseragamkan ke 5 kolom; label RELOKASI diperbaiki; kode mati dibersihkan; pytest 33 passed |

<!-- prune-backup-note-20261126 -->
> **Catatan pemangkasan (26 Nov 2026):** sebagian rujukan `storage/backups/...` pada
> dokumen ini sudah dipangkas saat pembersihan backup. Jejak lengkap (nama, ukuran,
> umur) ada di `storage/reports/prune-backups-20261126.txt`; kronologi dan alasannya di
> `storage/reports/INSIDEN-prune-backup-20261126.md`.
