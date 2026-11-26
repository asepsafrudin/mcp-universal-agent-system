# TASK-259: Rekomendasi Kebijakan Kab. Bandung (BAGIAN IV) — Seluruh 6 Baris Bagian I ke K2

**Dibuat:** 2026-10-21
**Status:** DONE — seluruh blok BAGIAN IV bersih dari Bagian I; terbit.
**Priority:** HIGH
**Assignee:** TBD
**Inisiatif:** Evaluasi UU 23/2014 — Kualitas Redline Batang Tubuh
**Terkait:** TASK-258 (pola yang sama untuk Sulsel BAGIAN II), TASK-256 (HITL Bagian I)

---

## 1. Temuan

`SARM-DAERAH-13-019` (Pemerintah Kabupaten Bandung) tampil di Bagian I pada `Pasal 13`
dengan teks:

> **Pembagian Urusan Berbasis Karakteristik Daerah:**
> Pembagian urusan konkuren pada Lampiran UU Pemda harus membedakan antara urusan yang
> bersifat seragam nasional dengan urusan tertentu yang spesifik sesuai ciri khas dan
> kapasitas fiskal masing-masing daerah.

Bukti bahwa ini **bukan rumusan pasal/ayat**:

- `halaman_sumber`: **BAGIAN IV: 12 POIN MASUKAN DAN SARAN REKOMENDASI KEBIJAKAN
  KABUPATEN BANDUNG** — blok rekomendasi kebijakan, bukan matriks pasal.
- Ekstraksi bersih menulis `### [SARM-DAERAH-13-019] Batang Tubuh: -` (kosong).
- Substansi menyasar **Lampiran** ("Pembagian urusan konkuren pada Lampiran UU Pemda"),
  bukan `Pasal 13`; `rujukan_pasal: Pasal 13` adalah inferensi pipeline.
- Tidak ada klausul draf, penomoran ayat, atau "Pasal X diubah menjadi…".

## 2. Keputusan

`SARM-DAERAH-13-019`, `13-016`, `13-017`, `13-021`, `13-025`, dan `13-026`:
**I → K2**, `reason`/`alasan` = `REKOMENDASI`, badge
`Arahan kebijakan umum — bukan usulan pasal/ayat (lokus inferensi pipeline)`.
Master tidak diubah.

- `13-016` — *"Pengawasan pemerintah pusat terhadap pemerintah daerah **seharusnya**
  difokuskan pada aspek administratif. UU Pemda **harus** memberikan ruang bagi daerah untuk
  menciptakan kebijakan inovasi lokal…"* → anjuran kebijakan, tanpa klausul draf.
- `13-017` — *"**Perlunya** komitmen konsisten Pemerintah Pusat, Provinsi, dan Kabupaten/Kota
  dalam melakukan pembinaan dan pengawasan secara terukur, konsisten, dan berkelanjutan."*
  → pernyataan kebutuhan, bukan rumusan norma. Ekstraksi sumber menulis
  `### [SARM-DAERAH-13-017] Batang Tubuh: -` (kosong).
  Klasifikator TASK-256 memberi `ambigu` (bukan `normatif`) karena label tebal
  `**Komitmen Pengawasan Berkelanjutan:**` mendahului teks sehingga cue `^perlunya`
  tidak pernah cocok; karenanya baris ini ada di daftar HITL 39.
- `13-021` — *"**Rasionalisasi dan Koordinasi NSPK:** Kementerian/Lembaga **wajib
  berkoordinasi** dengan pemerintah daerah dalam penyusunan, pembahasan, dan penetapan NSPK
  guna mengeliminasi obesitas dan tumpang tindih regulasi teknis."*
  → imbauan tata kelola, bukan klausul. Sumber menulis
  `### [SARM-DAERAH-13-021] Batang Tubuh: -`.
  Klasifikator TASK-256 memberi `normatif` semata karena kata `wajib` (regex `NORM`),
  padahal tidak ada rumusan pasal/ayat; karena itu baris ini tidak masuk HITL 39.
  Kata "wajib" di sini bersifat naratif terhadap pelaksana, bukan norma yang dirumuskan.
- `13-025` — *"**Kepastian Penganggaran APBN untuk Urusan Pemerintahan Umum:**
  **Pengaturan yang lebih komprehensif** terkait pelaksanaan urusan pemerintahan umum di
  kecamatan (Pasal 225 dan 226) serta kepastian penyaluran anggaran operasional dari APBN."*
  → permintaan pengaturan, bukan rumusan norma. **Catatan pembeda:** berbeda dari empat baris
  lain, sumber menulis `### [SARM-DAERAH-13-025] Batang Tubuh: Pasal 225` — jadi Pasal 225
  memang diklaim pengusul. Namun isinya hanya arahan ("lebih komprehensif") tanpa klausul,
  ayat, atau teks perubahan; `Pasal 225 dan 226` muncul sebagai rujukan sasaran. Karenanya
  tetap K2, bukan I.
- `13-026` — *"**Diferensiasi Status Kelurahan pada Daerah Kabupaten:** **Memberikan**
  kedudukan hukum, wewenang, dan pola penganggaran yang berbeda bagi kelurahan yang berada di
  daerah kabupaten yang berdampingan dengan desa…"* → masukan kebijakan, bukan klausul.
  Sumber menulis `### [SARM-DAERAH-13-026] Batang Tubuh: -`; klasifikator memberi `ambigu`
  (karena itu masuk HITL 39).

## 3. Penerapan

- Skrip general: `workspace/evaluasi-uu23-2014/scripts/apply_rekomendasi_kebijakan.py`
  (`--ids --sumber --dasar`; guard pola sumber + status I; default DRY-RUN).
- Ledger:
  - `storage/attestations/task-259-keputusan-bagian-i.jsonl` — 4 baris (`13-019`, `13-016`,
    `13-021`, `13-025`), ID yang tidak termasuk HITL 39.
  - `storage/attestations/task-256-bagian-i-hitl.jsonl` — seluruh 32 baris `PERTAHANKAN_I`
    dari audit diputuskan ulang: **6 tetap `PERTAHANKAN_I`** (draft normatif), **25 → `PINDAH_K2`**,
    plus `04-012` → `PINDAH_K4`. Total 39 baris:
    **32 `PINDAH_K2` · 6 `PERTAHANKAN_I` · 1 `PINDAH_K4`**.

## 4. Hasil

- Seksi: **I 97 · II 224 · K1 75 · K2 182 · K3 99 · K4 101 = 778**.
- K2 header: 153 batang tubuh (106 pasal · 47 BAB) · 29 Lampiran; 30 badge rekomendasi +
  6 badge instruksi draf.
- K4 header: 55 tetap dipertahankan · 21 restrukturisasi · 10 relokasi · 1 tanpa lokus ·
  3 preamble · **8 bukan usulan** · 2 tidak diatur · 1 salvage (lokus 59 batang tubuh / 13 pasal).
- **Seluruh blok BAGIAN IV Kab. Bandung (12 baris) kini di luar Bagian I**: 9 → K2, 3 → K3.
- Halaman `/arsip/` tersaji: Bagian I 97 ID; 30 badge rekomendasi + 6 badge instruksi di K2;
  `04-012` di K4 dengan badge bukan usulan.
- Tes 33 passed; ruff bersih; PII 0.

### 4.1 Tindak lanjut audit 32 HITL

Seluruh rekomendasi audit `storage/reports/task-259-audit-32-hitl.md` **diterapkan**:
`04-012` → **K4 `BUKAN_USULAN`** (restatement Pasal 250 ayat (1)), 19 baris rekomendasi →
**K2** (badge arahan kebijakan), 6 baris instruksi draf → **K2** (badge "Instruksi penyusunan
tanpa klausul"), dan 6 baris draft normatif **tetap di I**
(`08-007`, `08-015`, `10-001`, `KL-05-001`, `KL-05-002`, `KL-05-003`).

## 5. Status blok (audit akhir)

```
BAGIAN IV — 12 poin Bandung
  K2 : 13-016, 13-017, 13-019, 13-020, 13-021, 13-023, 13-024, 13-025, 13-026  (9)
  K3 : 13-018, 13-022, 13-027                                                  (3)
  I  : — tidak ada sisa —
```

## 6. Acceptance Criteria

- [x] Keenam baris Bagian I dari blok BAGIAN IV keluar dari I dan tampil di K2 dengan badge.
- [x] Ledger keputusan tercatat (task-259 + task-256 HITL) secara konsisten.
- [x] Rekonsiliasi 778; tes 33; ruff; PII 0.
- [x] HTML, publik, arsip dirender ulang; manifest disegarkan.
- [x] Tidak ada sisa baris blok BAGIAN IV di Bagian I.

## 7. Referensi

- Backup: `storage/backups/task-259-bagian-iv-bandung-20261021_181553`,
  `storage/backups/task-259-apply-20261021_182335`,
  `storage/backups/task-259-13-016-20261021_182925`,
  `storage/backups/task-259-13-017-20261021_183532`,
  `storage/backups/task-259-13-021-20261021_183951`,
  `storage/backups/task-259-13-025-20261021_184439`,
  `storage/backups/task-259-13-026-20261021_185036`
- Laporan gate: `storage/reports/task-259-gate-bagian-iv-bandung.md`
- Audit 32 baris HITL: `storage/reports/task-259-audit-32-hitl.md`
- Sumber: `storage/processed/saran_masukan_atomik/markdown/daerah/SARM_DAERAH_13_Kab_Bandung_clean.md:393`

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
| :--- | :--- | :--- | :--- |
| 2026-10-21 | DONE | agent | 13-019 I → K2 REKOMENDASI; I 128 · K2 152 · 778; tes 33; terbit |
| 2026-10-21 | DONE | agent | 13-016 I → K2 REKOMENDASI; I 127 · K2 153 · 778; tes 33; terbit |
| 2026-10-21 | DONE | agent | 13-017 I → K2 REKOMENDASI (HITL 256: PERTAHANKAN_I → PINDAH_K2); I 126 · K2 154 · 778; tes 33; terbit |
| 2026-10-21 | DONE | agent | 13-021 I → K2 REKOMENDASI; I 125 · K2 155 · 778; tes 33; terbit |
| 2026-10-21 | DONE | agent | 13-025 I → K2 REKOMENDASI (sumber klaim `Batang Tubuh: Pasal 225` tapi tanpa rumusan); I 124 · K2 156 · 778; tes 33; terbit |
| 2026-10-21 | DONE | agent | 13-026 I → K2 REKOMENDASI (HITL 256: PERTAHANKAN_I → PINDAH_K2); I 123 · K2 157 · 778; blok BAGIAN IV bersih dari I; tes 33; terbit |
| 2026-10-21 | DONE | agent | Audit 32 HITL: 26 usul keluar (19 K2-R · 6 K2-I · 1 K4-BU), 6 tetap I |
| 2026-10-21 | DONE | agent | 04-012 (Bali) I → K4 `BUKAN_USULAN` (restatement Pasal 250 ayat (1)); I 122 · K4 101 · 778; tes 33; terbit |
| 2026-10-21 | DONE | agent | Batch audit: 25 baris I → K2 (19 rekomendasi + 6 instruksi draf); 6 draft normatif tetap I; I 97 · K2 182 · 778; tes 33; terbit |

<!-- prune-backup-note-20261126 -->
> **Catatan pemangkasan (26 Nov 2026):** sebagian rujukan `storage/backups/...` pada
> dokumen ini sudah dipangkas saat pembersihan backup. Jejak lengkap (nama, ukuran,
> umur) ada di `storage/reports/prune-backups-20261126.txt`; kronologi dan alasannya di
> `storage/reports/INSIDEN-prune-backup-20261126.md`.
