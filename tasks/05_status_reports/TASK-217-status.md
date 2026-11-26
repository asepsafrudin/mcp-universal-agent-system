# TASK-217 Status

**Task:** [TASK-217: Audit & Re-ekstraksi KL-28 (Perumahan) — Fragmen OCR](../02_completed/TASK-217-audit-re-ekstraksi-kl-28-perumahan.md)  
**Last Updated:** 2026-10-17  
**Updated By:** agent

---

## Current Status: COMPLETED (Fase 0–4 selesai; publikasi terbit 2026-10-17)

## Progress Checklist
- [x] Fase 0 — Audit read-only fragmen & sumber
- [x] Fase 1 — Keputusan karantina, ID, dan hotfix kanal
- [x] Fase 2 — Re-ekstraksi PDF 18 halaman + verifikasi tabel
- [x] Fase 3 — Re-atomisasi + guard fragmen + lint/diff
- [x] Fase 4 — Integrasi TASK-216 Fase 5 + verifikasi publikasi

## Keputusan Fase 1 (D1–D3)

| Kode | Keputusan | Eksekusi |
| :--- | :--- | :--- |
| **D1** | Karantina sekarang | 29 record dikeluarkan dari master & batch; status `DEPRECATED` |
| **D2** | ID baru + peta migrasi | ID lama tidak dipakai ulang; `pengganti` diisi di Fase 3 |
| **D3** | Tanpa hotfix kanal arsip | Kanal dibiarkan; publikasi tetap ditahan |

## Hasil Fase 1 — Karantina

| Item | Sebelum | Sesudah |
| :--- | ---: | ---: |
| Master record | 825 | **796** |
| `SARM-KL-28-*` | 30 | **1** (`KL-28-030`) |
| Batch `batch_kl_squad4.jsonl` | 44 | **15** |
| Fragmen (sub kosong + ≤40 char) | 29 | **0** |
| Lint master | — | **796 LOLOS** |
| Lint batch squad4 | — | **15 LOLOS** |

- Arsip bukti: `storage/quarantine/task-217-kl-28-fragmen-20261017/`
  (`fragmen_29_records.jsonl`, `peta_id_kl28.json`, `README.md`).
- Backup: `storage/backups/task-217-quarantine-20261017/`.
- Snapshot `inputs/` disegarkan dengan `stage_inputs.py`.

## Hasil Fase 2 — Re-ekstraksi

**Akar masalah:** halaman 2–18 tersimpan miring 90°; OCR membaca kolom sebagai baris.
Selain itu tabel memiliki **10 kolom** (SUB URUSAN pun punya SEMULA/MENJADI), bukan 9.

| Item | Nilai |
| :--- | :--- |
| Halaman diproses | 18 (matriks: 2–17; narrative: 1, 18) |
| Baris matriks | **6** (NO 1–6) |
| Kolom per baris | **10** |
| Baris fragmen | **0** |
| Verifikasi silang | Tesseract vs docTR, median **0,991–1,000** per baris |

Peta: p2–13 → NO 1; p14 → NO 2,3,4; p15 → NO 4 (lanjutan) + NO 5; p16 → NO 5
(lanjutan); p17 → NO 6; p18 → Lampiran II.

**Lampiran II (halaman 18) = entitas terpisah.** Judul `Tim Penyusun Rekomendasi Arah
Kebijakan ...` dan tabel `No. | Jabatan | Nama Pejabat | Unit Organisasi` (11 baris)
diekstrak sebagai field `lampiran_ii`; bukan bagian dari matriks Lampiran D dan tidak
diatomisasi sebagai record usulan.

**Koreksi batas header (konfirmasi 2026-10-17):** pada halaman 5, 6, 8, 11, 12, dan 15
batas header sempat diambil dari garis pemisah baris data. Setelah dikoreksi ke garis
ke-3, teks lanjutan yang sebelumnya hilang pulih: NO 1 +753 karakter dan NO 4
Keterangan +124 karakter. Frasa `limbah, gas, listrik dan telepon ...` (lanjutan
halaman 14 ke 15) kini ada di **NO 4 / Keterangan** dan terdeteksi docTR + Tesseract.

Artefak:
- `storage/reports/saran_masukan_kl_extracted/28_Kementerian_Perumahan_Bagi_HK0102-Sj_632_-_Penyamp_reextract.md`
- `storage/reports/saran_masukan_kl_extracted/28_Kementerian_Perumahan_Bagi_HK0102-Sj_632_-_Penyamp_reextract.json`
- `scripts/reextract_kl_28_matrix.py`
- Laporan: `workspace/evaluasi-uu23-2014/storage/reports/task-217-fase2-ekstraksi-kl-28.md`

## Hasil Fase 3 — Re-atomisasi & guard

| Item | Nilai |
| :--- | ---: |
| Record baru | **6** (`SARM-KL-28-031…036`) |
| ID lama | 29 `DEPRECATED` (17 → 031, 12 → 036) |
| Master | **796 → 802** |
| Batch squad4 | **15 → 21** |
| Diff non-KL-28 | **0 berubah** |
| Mapping TASK-216 | **12/12 aman** |
| Scan fragmen master | **0** |
| Lint master / batch | **802 / 21 LOLOS** |
| Guard unit test | **7/7 lulus** |
| Manifest | 44 dok / 802 record / 274 lampiran; tak terpetakan **0** |

- Record baru: 031 (p2–13), 032–034 (p14), 035 (p15–16), 036 (p17).
- Kanonik: `storage/processed/saran_masukan_atomik/markdown/kl/SARM_KL_28_Perumahan_Suplemen_clean.md`
- Skrip: `scripts/atomize_kl_28_matrix.py` · guard: `scripts/atomize_saran_kl_squad2.py`
- Laporan: `workspace/evaluasi-uu23-2014/storage/reports/task-217-fase3-atomisasi-kl-28.md`
- Refinement: 031–035 dipetakan ke baseline Lampiran D; **036 sengaja ⚠**
  (tidak ada padanan resmi). Master tetap **802**.

## Hasil Fase 4 — Integrasi & publikasi

| Item | Nilai |
| :--- | ---: |
| ID matriks | **802** (rekon 802 = 802) |
| KL-28 di matriks | **7** (030–036); fragmen lama **0** |
| Delta vs preview TASK-216 | 29 dihapus, 6 ditambah, **796 ID lain identik** |
| 99 ID Jatim | **99/99** · **147** kemunculan |
| PII | **0** (public + arsip) |
| Base vs public | **identik** (`af0d3b44…`) |
| `<main>` arsip vs base | **identik** |
| HTTP arsip | **200** |
| Manifest | **802 butir**, `sha256`, versi **1.0.1** |
| Checklist Jatim | **69** `html_line` bergeser; CSV lama dibackup |

- Laporan: `workspace/evaluasi-uu23-2014/storage/reports/task-217-fase4-integrasi-publikasi.md`
- Publikasi TASK-216 Fase 5: `storage/reports/task-216-fase5-publikasi-20261017.md`

## Verification

| Aspek | Status | Detail |
|-------|--------|--------|
| Code | ✅ | `scripts/reextract_kl_28_matrix.py`; tanpa `sudo` |
| Tests | ✅ | Verifikasi silang sel Tesseract; 6/6 baris lolos |
| Teks lanjutan p14→p15 | ✅ | Frasa `limbah, gas, listrik ...` terdeteksi di NO 4 / Keterangan |
| Docs | ✅ | Laporan Fase 1–4, task, status, `lanjutan.md` §9 |
| Dataset/HTML | ✅ | Master **802**; matriks **802**; KL-28 **7 record**; publikasi **terbit** |
| Diff | ✅ | vs preview: hanya KL-28 berubah (29 hapus, 6 tambah, 796 identik) |
| Gate 4 | ✅ | 99/99 Jatim, PII 0, KL-28 bersih, arsip `<main>` = publik, HTTP 200 |
| Manifest | ✅ | 44 dok / 802 record / 274 lampiran; tak terpetakan **0** |

## Blockers

Tidak ada. **TASK-217 selesai.**

## Next Steps

1. Verifikasi visual pemilik untuk `SARM-DAERAH-02-088` (status tetap `TEMUAN`).
2. Verifikasi manual 99 record Jatim dengan `html_line` baru.
3. Higiene data lanjutan TASK-206 (placeholder/drift/PG).

<!-- prune-backup-note-20261126 -->
> **Catatan pemangkasan (26 Nov 2026):** sebagian rujukan `storage/backups/...` pada
> dokumen ini sudah dipangkas saat pembersihan backup. Jejak lengkap (nama, ukuran,
> umur) ada di `storage/reports/prune-backups-20261126.txt`; kronologi dan alasannya di
> `storage/reports/INSIDEN-prune-backup-20261126.md`.
