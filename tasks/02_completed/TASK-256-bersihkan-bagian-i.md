# TASK-256: Pembersihan Bagian I — Verbatim Pasal/Ayat (Hibrida + HITL)

**Dibuat:** 2026-10-21
**Status:** DONE — 39 HITL diputuskan (33 K2 · 5 I · 1 K4); Bagian I 158 → 83.
**Priority:** HIGH
**Assignee:** TBD
**Inisiatif:** Evaluasi UU 23/2014 — Kualitas Redline Batang Tubuh
**Terkait:** TASK-238 (renderer strict), TASK-253/254 (lokus)

---

## 1. Audit 158 baris Bagian I

| Kategori | Jumlah |
| :--- | ---: |
| Memenuhi syarat normatif (pasal/ayat, kata kerja draf, atau predikat normatif) | 96 |
| — berlabel pembuka ("Pasal X ayat Y diubah menjadi…", "Disisipkan…") | 49 |
| Rekomendasi murni ("Perlu penguatan…") | 14 |
| Meta-deskriptif ("Perubahan Urusan…", "Lebih mempertegas…") | 9 |
| Ambigu (perlu telaah manusia) | 39 |

Catatan: seluruh 158 sudah memiliki `rujukan_pasal`; masalahnya ada pada body text.

## 2. Penerapan (hibrida)

- **48 baris** dibersihkan: label pembuka dibuang, klausul verbatim disimpan di
  `teks_bersih` peta strict (master tidak diubah).
- **23 baris** non-normatif (14 rekomendasi + 9 deskriptif) dipindah **I → K2**
  dengan reason `REKOMENDASI`.
- **39 baris ambigu** tidak diubah; diekspor ke decision sheet HITL.

Skrip: `workspace/evaluasi-uu23-2014/scripts/clean_bagian_i.py`.

## 3. Hasil

- Seksi: **I 135 · II 224 · K1 75 · K2 145 · K3 99 · K4 100 = 778**.
- `stats.kualitas.i_ii_cue_rekomendasi`: **9 → 0**.
- K2 kini memuat 69 teks pasal (46 + 23 pindahan) dan 46 konteks BAB.
- Label "diubah menjadi:" di Bagian I: **0**; sisa 1 frasa "Disisipkan…" yang bersifat
  tujuan (masuk kategori HITL, bukan label murni).
- pytest 33 passed; ruff bersih; PII 0.

## 4. HITL

- Decision sheet: `storage/reports/task-256-hitl-bagian-i.md` (39 baris, opsi I/K2).
- Peta keputusan: `storage/reports/task-256-bagian-i-map.json`
  (`moved` 23 · `cleaned` 48 · `hitl` 39).
- **Ledger lokal:** `storage/attestations/task-256-bagian-i-hitl.jsonl` (39 baris, status `MENUNGGU`).
  Dibuat oleh `scripts/build_hitl_ledger_bagian_i.py`; memakai `sha256_master` master aktif dan
  `sha256_sumber` berkas bersih manifest.
- **Validator:** `review/validate_keputusan_manual.py` (MASTER diselaraskan ke master aktif).
  Hasil: **gate LULUS · 0 error · 39 peringatan** (verifikator=validator=owner; lokal, tanpa dua orang).
- **Applier aman:** `scripts/apply_hitl_bagian_i.py` — hanya mengubah 39 ID di ledger,
  **tidak** memanggil `build_strict_final` (agar kurasi lokus/OCR/Bagian I tidak tertimpa).
  Keputusan didukung: `PERTAHANKAN_I` / `PINDAH_K2` / `BERSIHKAN`; default DRY-RUN.
- **Status keputusan (final 2026-10-22):** seluruh 39 baris diputuskan —
  **33 `PINDAH_K2` · 5 `PERTAHANKAN_I` · 1 `PINDAH_K4`**. Rincian lanjutan ada di
  `storage/reports/task-260-review-owner-batch{1,2,3}.md` dan
  `storage/reports/task-259-audit-32-hitl.md`.
- Gate final (validator I menolak teks non-normatif) **masih backlog**: klasifikator
  menandai sebagian draft sah sebagai `ambigu`, sehingga gate ketat akan false positive.
  Butuh gate bertingkat (warn/fail) atau heuristik tambahan.

## 5. Acceptance Criteria

- [x] 23 baris non-normatif keluar dari I; 48 label dibersihkan.
- [x] Rekonsiliasi 778 tetap; cue rekomendasi I/II = 0.
- [x] HITL sheet + peta keputusan tersedia.
- [x] 39 baris HITL diputuskan final: 33 `PINDAH_K2` · 5 `PERTAHANKAN_I` · 1 `PINDAH_K4`
  di `storage/attestations/task-256-bagian-i-hitl.jsonl`; validator LULUS.
- [ ] Gate validator I — **backlog** (butuh gate bertingkat; lihat §4).

## 6. Referensi

- Backup data: `storage/backups/task-256-bagian-i-20261021_163554` (sebelum) dan
  `storage/backups/task-256-bagian-i-20261021_163751` (pola label lanjutan).
- Backup publikasi: `storage/backups/task-256-publish-20261021_163645`.

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
| :--- | :--- | :--- | :--- |
| 2026-10-21 | ACTIVE | agent | Hibrida diterapkan: I 135 · K2 145 · 48 label bersih · 39 HITL; pytest 33 |
| 2026-10-21 | ACTIVE | agent | 39 HITL default `PERTAHANKAN_I`; hash ledger disegarkan ke master aktif `ac1e7079…`; validator LULUS (0 error, 39 warning same-person); applier no-op. Setelah TASK-257: I 134 · K2 146 |
| 2026-10-21 | ACTIVE | agent | TASK-258: 5 baris saran umum Sulsel (08-128..132) I → K2 `REKOMENDASI` + badge; I 129 · K2 151 · 778; tes 33 |
| 2026-10-22 | DONE | agent | Final: 39 HITL (33 K2 · 5 I · 1 K4) + review manual 8 → K2; I 86 · K2 193 · 778; 50 tes; gate validator I backlog |

<!-- prune-backup-note-20261126 -->
> **Catatan pemangkasan (26 Nov 2026):** sebagian rujukan `storage/backups/...` pada
> dokumen ini sudah dipangkas saat pembersihan backup. Jejak lengkap (nama, ukuran,
> umur) ada di `storage/reports/prune-backups-20261126.txt`; kronologi dan alasannya di
> `storage/reports/INSIDEN-prune-backup-20261126.md`.
