# TASK-217: Audit & Re-ekstraksi KL-28 (Perumahan) — Fragmen OCR

**Dibuat:** 2026-10-17  
**Status:** COMPLETED (Fase 0–4 selesai; publikasi terbit 2026-10-17)  
**Priority:** HIGH  
**Assignee:** TBD  
**Inisiatif:** Evaluasi UU 23/2014 — Kualitas Data Atomik & Kanal Baca

**Target Komponen:**
- PDF sumber: `storage/raw_documents/gdrive_data/Kementerian Perumahan/Masukan 2025/BAGIHK~1.PDF`; `storage/raw_documents/gdrive_data/kemendagri_perumahan/Bagi HK0102-Sj.632 - Penyampaian Rekomendasi Arah Kebijakan...pdf`
- Markdown sumber: `storage/reports/saran_masukan_kl_extracted/28_Kementerian_Perumahan_Bagi_HK0102-Sj_632_-_Penyamp.md`
- Atomizer: `scripts/atomize_saran_kl_squad2.py`
- Master/skema: `storage/processed/saran_masukan_atomik/json/sarmak_master_atomik.{json,jsonl}`, `config/schemas/sarmak_atomik.schema.json`
- Matriks: generator/renderer + TASK-216 Fase 5
- Laporan audit: `workspace/evaluasi-uu23-2014/storage/reports/temuan-ekstraksi-kl-28-perumahan.md`

---

## 1. Latar Belakang

Audit 2026-10-17 menemukan **29 dari 30** record `SARM-KL-28-*` adalah fragmen kata dari tabel OCR dokumen 28 (18 halaman scanned OCR), bukan usulan utuh:

- `sub_bidang_urusan` kosong; `kewenangan_*` kosong.
- `pokok_masalah`/`usulan_norma_baru` hanya potongan kata: `PERUMAHAN`, `DAN`, `PERMUKIMAN`, `rumah bagi`, `masyarakat`, `(DJKP) tingkat provinsi`.
- Tabel sumber pecah per kata: `| PERUMAHAN | PERUMAHAN | Penyediaan | …` (L91–L97), pola sama di halaman 17 (L673–L690).
- Atomizer `atomize=[H28, H29]` memperlakukan setiap baris tabel sebagai record; `merge_continuations()` tidak menggabung karena setiap kata berada di kolom label. Tidak ada guard fragmen.
- Hanya `SARM-KL-28-030` (dokumen 29) yang layak.
- Scan 825 record: **29 kandidat fragmen, semuanya dari dokumen 28** → isu terisolasi.

Dampak: matriks menampilkan 29 baris sampah `⚠ (usulan tanpa nomenklatur…)` + `— (tidak ada klausul eksisting…)`; publikasi TASK-216 Fase 5 **ditahan**.

## 2. Tujuan

Merekonstruksi dokumen 28 dari PDF/OCR, mengganti 29 record fragmen dengan record yang sah, menambahkan guard agar tidak terulang, lalu membuka kembali TASK-216 Fase 5.

## 3. Ruang Lingkup

**Termasuk:** re-ekstraksi dokumen 28 (18 halaman), verifikasi tabel, re-atomisasi KL-28, guard fragmen, migrasi ID, diff/lint, integrasi dengan TASK-216.

**Di luar lingkup:** re-ekstraksi seluruh dokumen KL; perubahan model komparasi 3 tingkat; publikasi mandiri di luar TASK-216.

## 4. Acceptance Criteria

- [x] 29 record fragmen diinventaris dan diberi disposisi (diganti/dikarantina) dengan bukti.
- [x] Re-ekstraksi 18 halaman dokumen 28 terverifikasi; tidak ada baris “satu kata per record”.
- [x] Master + skema + linter hijau; diff hanya menyentuh KL-28 (atau didokumentasikan).
- [x] Guard atomizer menolak/menandai baris fragmen; unit test tersedia.
- [x] Peta ID lama → baru (atau keputusan ID dipertahankan) terdokumentasi.
- [x] TASK-216 Fase 5 dapat dilanjutkan setelah KL-28 bersih.

## Subtasks

- [x] TASK-217-A: Fase 0 — audit read-only fragmen & sumber (laporan tersedia)
- [x] TASK-217-B: Fase 1 — keputusan karantina, ID, dan hotfix kanal
- [x] TASK-217-C: Fase 2 — re-ekstraksi PDF 18 halaman + verifikasi tabel
- [x] TASK-217-D: Fase 3 — re-atomisasi + guard fragmen + lint/diff
- [x] TASK-217-E: Fase 4 — integrasi TASK-216 Fase 5 + verifikasi publikasi

## 5. Rencana Kerja Bertahap (tiap fase bergate)

### Fase 0 — Audit read-only (SELESAI 2026-10-17)
- [x] 0.1 Inventaris 29 fragmen + contoh field.
- [x] 0.2 Telusuri sumber OCR dan atomizer.
- [x] 0.3 Scan 825 record untuk pola serupa.
- **Gate 0:** laporan `temuan-ekstraksi-kl-28-perumahan.md` disetujui.

### Fase 1 — Keputusan pemilik (SELESAI 2026-10-17)
- [x] 1.1 **D1 = karantina sekarang** — 29 record ditandai `DEPRECATED` dan dikeluarkan dari master + batch.
- [x] 1.2 **D2 = ID baru + peta migrasi** — ID lama tidak dipakai ulang; `pengganti` diisi di Fase 3.
- [x] 1.3 **D3 = tanpa hotfix** — kanal arsip dibiarkan; publikasi tetap ditahan.
- **Gate 1:** ✅ keputusan D1–D3 tercatat dan dieksekusi.

**Bukti karantina:**
- Master **825 → 796**; `SARM-KL-28-*` **30 → 1** (`KL-28-030`).
- Arsip: `storage/quarantine/task-217-kl-28-fragmen-20261017/` (`fragmen_29_records.jsonl`, `peta_id_kl28.json`).
- Backup: `storage/backups/task-217-quarantine-20261017/`.
- Lint master **796 LOLOS**; batch squad4 **15 LOLOS**.
- Scan fragmen master (`LAMPIRAN_URUSAN` + sub kosong + teks ≤40 char): **29 → 0**.

### Fase 2 — Re-ekstraksi dokumen 28 (SELESAI 2026-10-17)
- [x] 2.1 Ekstrak ulang 18 halaman; akar masalah = **halaman 2–18 miring 90°**, tabel **10 kolom**.
- [x] 2.2 Verifikasi tabel: **6 baris** (NO 1–6) × 10 kolom; silang Tesseract median ≥ 0,99.
  Batas header dikoreksi ke garis ke-3 (halaman 5/6/8/11/12/15); frasa lanjutan
  `limbah, gas, listrik ...` (p14→p15) terdeteksi di NO 4 / Keterangan.
- [x] 2.3 Markdown bersih baru `..._reextract.md`; sumber lama tidak ditimpa.
- [x] 2.4 Lampiran II (halaman 18) dipisahkan sebagai entitas tersendiri
  (`lampiran_ii`: judul + 4 kolom × 11 baris); bukan record matriks.
- **Gate 2:** ✅ tidak ada baris fragmen; 5+ baris diverifikasi dan dikutip.
- Laporan: `workspace/evaluasi-uu23-2014/storage/reports/task-217-fase2-ekstraksi-kl-28.md`.

### Fase 3 — Re-atomisasi & guard (SELESAI 2026-10-17)
- [x] 3.1 Terbit **6 record baru** `SARM-KL-28-031…036`; 29 ID lama tetap `DEPRECATED`
  dengan peta migrasi (17 fragmen p2–13 → 031, 12 fragmen p17 → 036).
- [x] 3.2 Guard `is_fragment_row()` di `atomize_saran_kl_squad2.py` + unit test
  `tests/test_atomizer_fragment_guard.py` (**7/7 lulus**).
- [x] 3.3 Lint master **802 LOLOS**, batch **21 LOLOS**; diff **+6** tanpa perubahan lain;
  12 mapping TASK-216 dipertahankan; `KL-28-030` tidak berubah.
- **Gate 3:** ✅ lint hijau; diff terbatas; scan fragmen master **0**.
- Laporan: `workspace/evaluasi-uu23-2014/storage/reports/task-217-fase3-atomisasi-kl-28.md`.

### Fase 4 — Integrasi & publikasi (SELESAI 2026-10-17)
- [x] 4.1 Matriks diregenerasi: **802 ID**, 7 KL-28 (030–036), 0 fragmen lama.
- [x] 4.2 Checklist Jatim: **99/99**, 69 `html_line` bergeser; laporan Fase 4 ditulis.
- [x] 4.3 Publikasi TASK-216 Fase 5: `public/assets` + arsip; manifest `1.0.1`.
- **Gate 4:** ✅ 99/99 Jatim (147), PII 0, KL-28 bersih, arsip `<main>` = publik, HTTP 200.
- Laporan: `workspace/evaluasi-uu23-2014/storage/reports/task-217-fase4-integrasi-publikasi.md`.

## Dependensi

- Depends on: None
- Blocks: TASK-216
- Terkait: TASK-206 (higiene data), TASK-216 (matriks)

## 6. Risiko & Mitigasi

| Risiko | Mitigasi |
| :--- | :--- |
| OCR PDF tetap buruk | Bandingkan dengan dokumen 29 (usulan 2024) dan verifikasi manual per baris |
| Rekonstruksi tabel salah | Sample 5 baris + hitung kolom; gate 2 |
| Migrasi ID memecah referensi | Peta ID lama→baru; pertahankan ID bila memungkinkan |
| Scope melebar ke semua KL | Batasi ke dokumen 28 + guard; audit global terpisah |
| Publikasi menampilkan sampah | TASK-216 Fase 5 ditahan sampai gate 4 |

## 7. Catatan

- Sesi 2026-10-17: TASK-216 Fase 0–4 selesai, publikasi ditahan.
- Temuan audit: `storage/reports/temuan-ekstraksi-kl-28-perumahan.md`.
- Jangan publikasikan matriks sebelum 29 record KL-28 dibereskan.
- Tidak menggunakan `sudo`; artefak laporan ke `storage/`.

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---------|--------|------|---------|
| 2026-10-17 | BACKLOG | agent | Task dibuat dari audit KL-28; Fase 0 selesai |
| 2026-10-17 | IN_PROGRESS | agent | Fase 1: D1 karantina (master 825→796), D2 ID baru + peta migrasi, D3 tanpa hotfix |
| 2026-10-17 | IN_PROGRESS | agent | Fase 2: re-ekstraksi 6 baris × 10 kolom; verifikasi silang Tesseract; Gate 2 lulus |
| 2026-10-17 | IN_PROGRESS | agent | Koreksi batas header (p5/6/8/11/12/15); frasa `limbah, gas, listrik ...` p14→p15 masuk NO 4 Keterangan |
| 2026-10-17 | IN_PROGRESS | agent | Lampiran II p18 dipisahkan sebagai entitas (4 kolom × 11 baris); bukan record matriks |
| 2026-10-17 | IN_PROGRESS | agent | Fase 3: 6 record 031–036; guard + 7 unit test; master 802, batch 21, diff +6; Gate 3 lulus |
| 2026-10-17 | COMPLETED | agent | Fase 4: matriks 802, publikasi terbit, 99/99 Jatim, PII 0, HTTP 200, arsip=public |

<!-- prune-backup-note-20261126 -->
> **Catatan pemangkasan (26 Nov 2026):** sebagian rujukan `storage/backups/...` pada
> dokumen ini sudah dipangkas saat pembersihan backup. Jejak lengkap (nama, ukuran,
> umur) ada di `storage/reports/prune-backups-20261126.txt`; kronologi dan alasannya di
> `storage/reports/INSIDEN-prune-backup-20261126.md`.
