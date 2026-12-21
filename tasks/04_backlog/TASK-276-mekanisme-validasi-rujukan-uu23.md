# TASK-276: Mekanisme Validasi Rujukan Hukum UU 23/2014

**Dibuat:** 2026-10-24
**Status:** BACKLOG — fase 1–4 + 2b (mesin, L3, ayat/cakupan, graf relasi, parser tabel); sisa impor pasal-level UU 6/2023/1/2026/9/2015 (diparkir 2026-12-21)
**Priority:** HIGH (kualitas rujukan menentukan kredibilitas bahan paparan)
**Inisiatif:** Pipeline Paparan UU 23/2014 (L0–L3)
**Terkait:** TASK-274, TASK-275, `workspace/paparan-uu23-2026`

**Target Komponen:**
- `.commandcode/skills/legal-source-registry/scripts/legal_citations.py`
- `.commandcode/skills/legal-source-registry/scripts/validate_citations.py`
- `workspace/paparan-uu23-2026/storage/reports/reference-validation.{md,json}`
- `Makefile` target `reference-check`

---

## 1. Latar Belakang

Pemeriksa rujukan lama berbasis regex + atribusi jarak terbatas. Ekspansi L3 dan penambahan
Perpres 141/2024 mengungkap kasus yang tidak tertangani:

- “Peraturan Pemerintah Pengganti Undang-Undang Nomor 2 Tahun 2022” salah dibaca sebagai
  `UU 2/2022` (false positive).
- “Pasal 68 Perpres 141/2024” tidak tertangkap karena hukum disebut setelah pasal.
- Daftar pencabutan multi-hukum berisiko salah pemilik pasal.
- Hukum yang hanya ada di katalog (belum pasal-level) diperlakukan sama dengan hukum tak dikenal.
- Tidak ada laporan agregat rujukan untuk 17 dokumen dan 231 kartu.

## 2. Mekanisme (fase 1, selesai)

Tiga lapisan:

1. **Ekstraksi sitasi** — `extract_law_refs`, `extract_pasal_refs`.
   Mengenali UU/UUD/PP/Perpres/Perppu, bentuk “Nomor … Tahun …” dan “23/2014”, pasal,
   ayat, huruf, angka, serta span teks.
2. **Atribusi konteks** — eksplisit dalam paragraf, satu-hukum per halaman, warisan konteks,
   atau **ambigu**. Daftar pencabutan multi-hukum sengaja ditandai ambigu, bukan ditebak.
3. **Resolver status** — memakai registry + katalog + revocations:
   - ERROR `PASAL_TIDAK_ADA`, `PASAL_UUD_TIDAK_ADA`;
   - WARNING `HUKUM_TIDAK_TERDAFTAR`, `PASAL_TIDAK_DAPAT_DIVALIDASI`,
     `RUJUKAN_AMBIGU`, `RUJUKAN_TANPA_KONTEKS`, `PASAL_DICABUT`,
     `PASAL_SEBAGIAN_DICABUT`, `PASAL_TIDAK_ADA_KONTEKS_DIINFERENSI`.

Kebijakan: **ERROR hanya bila hukum pasti dan pasal benar-benar tidak ada.** Konteks lemah
tidak boleh menghasilkan ERROR.

## 3. Keluaran & gate

- `validate_citations.py` memindai halaman L0 + kartu L3.
- **Errata** (`storage/legal/errata.json`) mengoreksi rujukan salah tanpa mengubah L0:
  `ERR-001` mengganti “Pasal 68 Perpres 141/2024” menjadi **Pasal 68 Permenko Polkam 6/2024**.
  Permenko 6/2024 (355 pasal) ditambahkan ke registry agar koreksi tervalidasi.
- Laporan: `storage/reports/reference-validation.md` (ringkasan, per sumber, temuan) dan
  `.json` (mesin).
- Gate: `make reference-check` (report-only).
- Integrasi registry: `legal_catalog.parse_catalog` kini mengambil nomor/tahun dari URL
  detail BPK bila judul generik (mis. “Penyesuaian Pidana” → `UU-1-2026`).

## 4. Bukti Fase 1 (2026-10-24)

- 17 dokumen, 564 sitasi, **193 temuan**: **0 ERROR**, **189 WARNING**, **4 INFO errata**.
- 3 ERROR lama (`Pasal 68 Perpres 141/2024`) kini menjadi INFO setelah errata; rujukan
  dikoreksi ke Permenko Polkam 6/2024 Pasal 68.
- WARNING terbanyak: 91 tanpa konteks, 45 ambigu, 38 hukum belum terdaftar,
  10 pasal belum dapat divalidasi.
- `pytest` **133 passed** (termasuk 11 test mesin sitasi + errata + katalog URL fallback).
- `make reference-check` menghasilkan laporan; `make legal-registry-check` tetap lolos.

### Triase lanjutan (2026-10-24)

- Atribusi daftar pencabutan: 12 rujukan *Bahan Sekretaris* hlm 13 berubah dari
  `RUJUKAN_AMBIGU` menjadi `PASAL_DICABUT`/`PASAL_SEBAGIAN_DICABUT` yang presisi.
- `ERR-002`: kartu *Evaluasi* hlm 8 “UU 2/2022” dikoreksi menjadi Perppu 2/2022.
- Katalog override +5: `UU 32/2004`, `UU 22/1999`, `UU 17/2019`, `UU 3/2020`, `UU 22/2014`
  (total katalog 547).
- Hasil: **0 ERROR**, **146 WARNING**, **5 INFO** dari 564 sitasi; hukum belum terdaftar
  37→12; ambigu 45→**1**; pasal belum dapat divalidasi 10→11.
- Laporan triase: `storage/reports/reference-triage.md`.
- Aturan konteks `storage/legal/context-rules.json`: peta pasal tabel dua kolom
  (evaluasi hlm 3), default-law kartu (Bahan Sekretaris hlm 13, Pengantar hlm 4), dan
  peta 252/260 (bahan-dir hlm 8). Sisa 1: Pasal 292A (sisipan UU 6/2023).

### Bukti lanjutan: Langkah A–C (2026-10-24)

- **A — konteks halaman:** `RUJUKAN_TANPA_KONTEKS` **90 → 2**; temuan **136 → 52**
  (0 ERROR, 45 WARNING, 7 INFO). 16 aturan `default_law`/`pasal_map` baru, termasuk
  koreksi halaman `rekomendasi-*`/`revisi-*` menjadi **UUD 1945** (bukan UU 23/2014).
  Mesin kini mendukung `default_law: UUD-1945`; span sitasi absolut per halaman.
- **B — integrasi L3:** `semantic_lib.verify_card` memakai
  `legal_registry.check_card_text` → errata + context rules + `legal_citations`.
  L3 diverifikasi ulang: 231 kartu, **252** temuan (sebelumnya 236); tanpa
  `RUJUKAN_TANPA_KONTEKS`. `check_text` lama tetap diekspor untuk kompatibilitas.
- **C — ayat & cakupan:** `revocation_status` mencocokkan `cakupan`
  (`ayat`/`huruf`/`angka`), pesan menyebut cakupan, `AYAT_TIDAK_ADA` (WARNING),
  parser menerima “ayat N” tanpa kurung. Temuan **52 → 50**.
- **D — graf relasi:** `references/relations.json` + blok `relations` di registry
  (4 `amends`, 2 `alias_of`, 6 `revokes` turunan; inverse otomatis). Pesan pencabutan
  menyebut pelaku (“dicabut oleh UU-1-2022 Pasal 189 ayat (1)”). `context_for`
  mendahulukan aturan halaman di atas default dokumen.
- **E — kualitas kartu L3:** normalisasi kutipan bertingkat, perbaikan deterministik
  ≥0.95 (kandidat 70–140% panjang, tanpa artefak) dengan catatan `kutipan_perbaikan`,
  parafrase dipisah + INFO `KUTIPAN_PARAFRASE`, `status_verifikasi` draft bila ada
  parafrase. Kartu L3: ERROR **159 → 0**, 184 temuan, 157 terverifikasi / 74 draft.
- **Fase 2b — parser tabel/kolom:** `legal_tables.py` membaca tabel dua kolom,
  tabel amandemen, dan blok daftar paralel; `context-rules` menang sebagai override.
  Tiga peta manual dihapus, diff temuan 0 hilang/0 baru, sitasi 564 → 565.
- Tes: **159 passed**. Rincian: `storage/reports/reference-triage.md` §8–§12.

## 5. Backlog

### Fase 2 — integrasi ke L3 (selesai 2026-10-24)
- Ganti `legal_lookup.check_text` lama dengan `legal_citations.validate_text` setelah
  tuning atribusi; ukur perubahan temuan L3 dan perbarui `semantic.md`.
- Pertahankan kompatibilitas pesan/severity untuk test lama.

### Fase 2b — parser tabel/kolom generik (selesai 2026-10-24)
- Aturan konteks halaman sudah menangani 3 tabel/kartu saat ini. Untuk dokumen baru,
  bangun parser kolom generik (bukan peta manual) dan pertahankan `context-rules.json`
  sebagai override yang diaudit.
- **Hasil:** `legal_tables.py` (tabel dua kolom, tabel amandemen, daftar paralel);
  3 peta manual dihapus, 1 override dipertahankan, diff temuan 0.
- `Pasal 292A` (sisipan UU 6/2023) tetap INFO sampai UU 6/2023 diimpor pasal-level.

### Fase 3 — validasi ayat/huruf/angka (selesai 2026-10-24)
- Parse struktur `(1)`, `a.`, `1.` dari teks pasal dan simpan di registry.
- Validasi `ayat`, `huruf`, `angka`; saat ini baru dicatat, belum dinyatakan valid/tidak.

### Fase 4 — cakupan & graf relasi (selesai 2026-10-24, sebagian)
- Tambah pasal-level `UU 6/2023`, `UU 1/2026`, `UU 9/2015` (PDF sudah lokal) untuk
  11 rujukan yang belum dapat divalidasi. → **ditunda**; 11 rujukan itu sudah
  diselesaikan aturan konteks, impor pasal-level menunggu Langkah F.
- Tambah katalog `Perppu 2/2014`, `UU 25/1999`, `UU 20/2023`, `UU 3/2024`, `UU 6/2014`
  setelah metadata resmi diverifikasi. → **selesai** (katalog 552 entri).
- Model relasi `amends`/`amended_by`/`revokes`/`alias_of` agar rujukan ke pasal yang diubah
  tidak disamakan dengan pasal yang dicabut. → **selesai**: `references/relations.json`,
  blok `relations` di registry (12 edge, inverse otomatis), pesan temuan menyebut pelaku.
- Turunkan `RUJUKAN_TANPA_KONTEKS` dengan default hukum per dokumen. → **selesai**
  (didahulukan aturan halaman; 90 → 2, sisa 2 disengaja).

## 6. Aturan

- Jangan menaikkan status menjadi ERROR tanpa hukum yang pasti.
- Jangan menambah hukum ke registry tanpa naskah resmi + sha256.
- Jangan mengubah kutipan verbatim; normalisasi hanya untuk pencocokan.
