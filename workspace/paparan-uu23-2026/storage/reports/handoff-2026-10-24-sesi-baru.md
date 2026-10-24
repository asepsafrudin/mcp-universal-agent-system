# Serah-Terima Sesi — TASK-276 Validasi Rujukan UU 23/2014

Tanggal: 2026-10-24
Proyek: `/home/aseps/MCP/workspace/paparan-uu23-2026`
Cabang: `task-136-rotasi-purge-kredensial-ltm-publik`
Status: pekerjaan belum di-commit; tidak ada proses latar berjalan.
Langkah A–G, Fase 2b, dan housekeeping (H) **selesai** 2026-10-24.
Sisa: impor pasal-level UU 6/2023/1/2026/9/2015 (opsional) dan L4 (di luar lingkup).
Rincian: `reference-triage.md` §8–§13 dan `resolusi-konflik-angka.md`.

## Ringkasan keadaan sekarang

Pipeline L0–L3 dan registry hukum sudah berjalan. Fokus sesi ini adalah
TASK-276 (mesin validasi rujukan), bukan ekstraksi/OCR/L4.

Hasil pemindaian terakhir:

- 17 dokumen, 565 sitasi.
- 50 temuan: **0 ERROR, 43 WARNING, 7 INFO**.
- 0 `RUJUKAN_AMBIGU`.
- 0 `PASAL_TIDAK_DAPAT_DIVALIDASI`.

Rincian kode:

| Kode | Jumlah |
| :--- | ---: |
| PASAL_SEBAGIAN_DICABUT | 21 |
| PASAL_DICABUT | 15 |
| HUKUM_TIDAK_TERDAFTAR | 7 |
| ERRATA_TERKOREKSI | 5 |
| PASAL_SISIPAN | 2 |
| RUJUKAN_TANPA_KONTEKS | 2 |

Tes: `162 passed`. L3: 231 kartu, 161 temuan (0 ERROR, 67 WARNING, 94 INFO);
161 kartu `terverifikasi`, 70 `draft`.

## Yang sudah diselesaikan pada sesi ini

### 1. Pasal 292A — ambiguitas terakhir

- Verifikasi resmi: UU 6/2023 hlm 729 (angka 6) menyisipkan Pasal 292A
  di antara Pasal 292 dan 293 UU 23/2014.
- PDF resmi disalin ke
  `storage/raw_documents/legal/uu-6-2023.pdf`
  SHA-256 `590093603e55b1564cc94e016a8d98b453a86fca0db0df49e4579035caaa776f`.
- Registry kini punya model `insertions` (bukan menambah pasal ke batang tubuh asli).
- `292A` dan `402A` tercatat sebagai sisipan UU 6/2023.
- 402A diverifikasi di UU 6/2023 hlm 731-732 (angka 10); OCR asli menulis `4O2A`.
- `PASAL_SISIPAN` berstatus INFO, bukan WARNING/ERROR.

### 2. Lima hukum relevan yang belum terdaftar

Ditambahkan ke `references/catalog-overrides.json`:

- `PERPPU-2-2014` — Perubahan atas UU 23/2014 (BPK 53262)
- `UU-25-1999` — Perimbangan Keuangan (BPK 45337; Tidak Berlaku)
- `UU-20-2023` — ASN (BPK 269470)
- `UU-3-2024` — Perubahan Kedua UU 6/2014 Desa (BPK 283617)
- `UU-6-2014` — Desa (BPK 38582)

Katalog: 547 → 552 entri. `HUKUM_TIDAK_TERDAFTAR` 12 → 7.
Tujuh sisanya sengaja dibiarkan historis: UU 1/1945, 2/1948, 5/1974,
18/1965, 1/1957, 8/2005, 12/2008.

### 3. Sebelas pasal yang tidak dapat divalidasi

Ternyata bukan pasal UU 9/2015, UU 1/2026, atau Perppu 2/2022.
Tabel amandemen menyebut **pasal UU 23/2014 yang diubah/disisipkan**.
Solusi: peta konteks per halaman + insertions.

- `bahan-dir... hlm 8`: seluruh pasal tabel dipetakan ke `UU-23-2014`
  (16, 63, 65, 66, 88, 101, 154, 238, 250, 251, 252, 260, 292A, 300,
  349, 350, 402A).
- `evaluasi... hlm 8`: peta yang sama.
- `pengantar... hlm 3`: default `UU-23-2014` (halaman berjudul
  “Ketentuan dalam UU 23/2014…”), menyelesaikan Pasal 193.
- `PASAL_TIDAK_DAPAT_DIVALIDASI` 11 → 0.

### 4. Perbaikan mesin

- `default_law` kini mengalahkan atribusi `inherited`/`ambiguous`/`none`,
  bukan hanya saat owner kosong.
- Schema `law-spec` dan `legal-registry` menerima `insertions`.
- `legal_lookup.pasal_status` mengembalikan `SISIPAN`.
- `legal_citations` mengeluarkan INFO `PASAL_SISIPAN`.
- `legal_registry_build` menyalin `insertions` dari spec ke registry.
- Tes baru: `test_pasal_sisipan_dikenali_sebagai_info`.

## Berkas yang berubah

Skill kanonik `.commandcode/skills/legal-source-registry/`:

- `references/schema/law-spec.schema.json`
- `references/schema/legal-registry.schema.json`
- `references/laws/uu-23-2014.json`
- `references/catalog-overrides.json`
- `scripts/legal_lookup.py`
- `scripts/legal_citations.py`
- `scripts/legal_registry_build.py`

Proyek:

- `storage/legal/context-rules.json` (ditulis ulang, 91 baris)
- `storage/legal/registry.json` (rebuild; UU 23 tetap 411 pasal)
- `storage/reports/reference-validation.md`
- `storage/reports/reference-validation.json`
- `storage/raw_documents/legal/uu-6-2023.pdf` (bukti sisipan)
- `tests/test_legal_citations.py`

`workspace/paparan-uu23-2026` tidak tampak sebagai perubahan git
(diabaikan/terpisah); skill belum di-commit.

## Pekerjaan berikutnya — urut dan satu per satu

### Langkah A — SELESAI 2026-10-24 (konteks halaman)

`RUJUKAN_TANPA_KONTEKS` 90 → 2; temuan 136 → 52 (0 ERROR, 45 WARNING, 7 INFO)
setelah tindak lanjut `18A`/`18B` hlm 2 dan perbaikan span sitasi.
Aturan baru ada di `storage/legal/context-rules.json`; rincian keputusan per
halaman dan alasannya di `storage/reports/reference-triage.md` §8.

Dua koreksi penting dibanding catatan awal di bawah:

- Halaman `rekomendasi-*` dan `revisi-*` yang mengutip Pasal 18/Pasal 4 adalah
  **UUD 1945**, bukan UU 23/2014. Mesin kini mendukung `default_law`/`pasal_map`
  bernilai `UUD-1945`.
- Sisa 2 temuan (`revisi-peningkatan-…` hlm 25, `revisi-strategi-…` hlm 8) sengaja
  dibiarkan: label “Pasal 22” tidak cocok dengan isi daftar urusan.

### Langkah B — SELESAI 2026-10-24 (L3 memakai mesin sitasi)

`semantic_lib.verify_card` kini memanggil `legal_registry.check_card_text` →
`apply_errata` + `context_for` + `legal_citations.validate_text`. Kartu L3
memakai errata dan aturan konteks halaman yang sama dengan L0.

`run_semantic.py --merge-only` memverifikasi ulang 231 kartu: 236 → **252** temuan
(+16 temuan hukum: 9 `PASAL_SEBAGIAN_DICABUT`, 7 `PASAL_DICABUT`; +3 INFO errata).
Tidak ada `RUJUKAN_TANPA_KONTEKS` di L3. `check_text` lama tetap diekspor untuk
kompatibilitas API skill, tetapi tidak lagi dipakai L3.

Tes: `pytest` **141 passed** (2 tes wiring: konteks halaman dan errata kartu).

### Langkah C — SELESAI 2026-10-24 (ayat & cakupan pencabutan)

- `revocation_status` menghormati `cakupan` (`ayat`/`huruf`/`angka`); rujukan ke
  bagian yang tidak tercabut tidak lagi diberi `PASAL_SEBAGIAN_DICABUT`.
- Pesan pencabutan sebagian menyebut cakupannya.
- `AYAT_TIDAK_ADA` (WARNING) bila ayat melebihi ayat terakhir pada teks pasal.
- Parser menerima “ayat N” tanpa tanda kurung.
- Temuan 52 → **50** (0 ERROR, 43 WARNING, 7 INFO); L3 tetap 252 temuan.
- Tes: **143 passed**. Rincian di `reference-triage.md` §9.

### Langkah D — SELESAI 2026-10-24 (graf relasi & default dokumen)

- `references/relations.json` + blok `relations` di registry: 4 `amends`, 2 `alias_of`,
  6 `revokes` turunan; inverse `amended_by`/`revoked_by`/`aliases` otomatis.
- Pesan temuan menyebut pelaku pencabutan (UU-1-2022 Pasal 189 ayat (1)).
- `context_for` mendahulukan aturan halaman di atas default dokumen.
- Katalog 552 entri (override tuntas sesi sebelumnya); 7 hukum historis dibiarkan.
- Temuan tetap 50; tes **146 passed**. Rincian: `reference-triage.md` §10.
- Sisa: impor pasal-level UU 6/2023, 1/2026, 9/2015 agar relasi dipakai memvalidasi
  pasal (Langkah F).

### Langkah E — SELESAI 2026-10-24 (kualitas kartu L3)

- Normalisasi kutipan bertingkat (tipografi + penanda markdown) tanpa mengubah kata.
- `repair_quotes` deterministik: kemiripan ≥0.95, kandidat 70–140% panjang kutipan,
  tanpa artefak; kutipan asli dicatat di `kutipan_perbaikan`. Konvergen & idempoten.
- Kutipan yang tak dapat diperbaiki → `parafrase` + INFO `KUTIPAN_PARAFRASE`,
  tidak dihapus dan tidak diklaim verbatim. `status_verifikasi` = `draft` bila masih
  ada ERROR/WARNING **atau** parafrase.
- L3: ERROR **159 → 0**; 231 kartu, 184 temuan (90 WARNING, 94 INFO);
  382 kutipan verbatim, 14 perbaikan, 91 parafrase; 157 kartu `terverifikasi`,
  74 `draft`. 71 angka model tetap WARNING (tidak dapat diperbaiki tanpa mengubah makna).
- Tes **151 passed** (termasuk idempotensi & status draft); rincian
  `reference-triage.md` §11. Sitasi L0/L3 tetap 564.

### Fase 2b — SELESAI 2026-10-24 (parser tabel/kolom generik)

- `legal_tables.py`: tabel dua kolom, tabel amandemen (target “... Atas UU ...”,
  fallback target dominan), dan blok daftar paralel; pasal ambigu dibuang.
- `scan_text` menggabungkan peta struktural; `context-rules.json` menang sebagai override.
- Tiga `pasal_map` manual dihapus (evaluasi 3, evaluasi 8, bahan-dir 8); satu
  override dipertahankan (kartu evaluasi hlm 8, Pasal 251).
- `REF_RE`/`normalize_jenis` menerima varian OCR “Undang- Undang”.
- Diff temuan vs baseline: 0 hilang, 0 baru; sitasi 564 → **565**.
- Tes **159 passed**. Rincian: `reference-triage.md` §12.

### Langkah F — SELESAI 2026-10-24 (impor UU 15/2019 & UU 13/2022)

- Sumber resmi BPK 121716 dan 212810 disalin ke `storage/raw_documents/legal/`;
  `sources.json` mencatat sha256 + halaman + URL detail.
- Keduanya UU perubahan: `heading_pattern` dibatasi angka Romawi sehingga hanya
  Pasal I–II yang dihitung (pasal bernomor di dalamnya adalah kutipan UU 12/2011).
- `parse_law_markdown` kini benar-benar memakai `heading_pattern`/`stop_markers`
  dari spec (sebelumnya config mati).
- Registry 8 hukum; `coverage.missing_texts` kosong; graf relasi 14 edge
  (`UU-12-2011.amended_by = [UU-13-2022, UU-15-2019]`).
- Pemindaian rujukan tetap 565 sitasi / 50 temuan; tes **160 passed**.
- Rincian: `reference-triage.md` §13.

### Langkah G — SELESAI 2026-10-24 (resolusi konflik angka)

- **40 vs 38 institusi:** 38 institusi (23 K/L + 15 Pemda); 2 UKE I menambah menjadi
  40 entri. Bukan kontradiksi.
- **APBD 50% vs 70%:** beda cakupan — 50% gaji ASN saja, 70% gaji + overhead.
- **Kemiskinan 45% vs 8,47%:** “45” adalah tick sumbu Y grafik (X); nilai sah 8,47%
  (2025, FG hlm 24).
- **Daftar pasal MK:** diverifikasi ke salinan resmi. Koreksi: 7/2015 adalah **MK**
  (Pasal 158 ayat (1) huruf c); 31/2022 menyangkut Pasal **112** ayat (4), bukan 122;
  amar 137/2015 dan 56/2016 dirinci. Amar 88/2023 dan tahapan 135/2024 belum dikutip
  lengkap.
- Log bukti: `storage/reports/resolusi-konflik-angka.md`; sintesis §4, §7, §11–§13
  diperbarui.

### Tindak lanjut pasca-G — review angka L3 (2026-10-24)

- Verifier diperbaiki: angka 5+ digit (42.000), angka di URL, dan rujukan hukum
  (UU/Pasal) tidak lagi dihitung sebagai angka data. WARNING angka **71 → 48**.
- Antrean review reproducible: `scripts/build_number_review.py` →
  `storage/reports/review-angka-l3.md` (48 baris: 2 desimal, 9 tahun, 37 manual).
- L3: 184 → **161 temuan**; kartu terverifikasi **161**, draft **70**; tes **162 passed**.
- **Sisa:** 37 baris `perlu_review` harus diputuskan peninjau (koreksi angka,
  tandai turunan, atau pindahkan ke `anomali`). Rincian: `reference-triage.md` §14.

### Langkah H — SELESAI 2026-10-24 (housekeeping)

- TASK-274 & TASK-275 dipindahkan ke `tasks/02_completed/`.
- `tasks/tasks_manifest.json`: TASK-274/275 masuk `completed_tasks`; TASK-276 masuk
  `active_tasks` dengan progres “fase 1–3 selesai; fase 2b & 4 pending”;
  `last_updated` diperbarui. `make tasks-check` lolos.
- `TASK-276` diperbarui: status fase 1–3 selesai + bukti Langkah A–C.
- **Tersisa tindakan pengguna:** reload IDE agar skill `legal-source-registry`
  muncul di `/skills`.

## Perintah kanonik

```bash
cd /home/aseps/MCP/workspace/paparan-uu23-2026
V=/home/aseps/MCP/.venv/bin/python
$V scripts/build_legal_registry.py
$V -m pytest tests -q
make legal-registry-check
make reference-check
$V scripts/verify_output.py
```

Pemindaian manual:

```bash
$V ../../.commandcode/skills/legal-source-registry/scripts/validate_citations.py \
  --registry storage/legal/registry.json \
  --documents storage/normalized \
  --semantic storage/semantic \
  --errata storage/legal/errata.json \
  --context-rules storage/legal/context-rules.json \
  --out storage/reports/reference-validation.md \
  --json-out storage/reports/reference-validation.json
```

## Batasan yang tetap berlaku

- `storage/extracted/` verbatim dan immutable.
- Jangan mengarang teks hukum; sumber resmi BPK/JDIH/peraturan.go.id.
- Tanpa `sudo`.
- Artefak ke `storage/`, bukan `scripts/`.
- L3 draft, bukan otoritatif.
- Tidak ada L4 atau scraping massal tanpa persetujuan.
