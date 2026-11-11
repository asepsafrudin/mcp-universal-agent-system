# Bahan Paparan UU 23/2014 2026

Proyek uji maturitas ekstraksi dokumen dan pembangunan indeks untuk **17 bahan paparan
revisi UU No. 23 Tahun 2014 tentang Pemerintahan Daerah** (13 PDF + 4 PPTX).

Tujuan ganda:

1. **Menguji** apakah engine ekstraksi yang sudah ada
   (`.agents/skills/universal-document-extractor`) benar-benar menghasilkan data yang bisa
   dipercaya pada format dan tipologi dokumen paparan — bukan hanya lolos di kertas.
2. **Menghasilkan** `INDEX.md` dan indeks per dokumen yang bisa dipakai untuk navigasi cepat
   isi paparan, lengkap dengan bukti provenance (sha256 + skor gate).

## Struktur

```
paparan-uu23-2026/
├── project.json            metadata + kebijakan
├── AGENTS.md               aturan lokal
├── INDEX.md                indeks master 17 dokumen (deliverable utama)
├── manifests/
│   └── sumber.json         inventaris sumber: path, sha256, bytes, format
├── scripts/
│   ├── run_extraction.py   harness: engine -> storage/extracted/*.md + *.meta.json
│   ├── fidelity_checks.py  cek independen + verdict PASS/WARN/FAIL
│   └── build_index.py      indeks per dokumen + INDEX.md
├── tests/                  unit test pemeriksaan fidelity
└── storage/
    ├── extracted/          hasil ekstraksi (.md) + sidecar (.meta.json)
    ├── indexes/            indeks per dokumen
    └── reports/            fidelity.json, maturitas-ekstraksi.md
```

## Mengapa ada cek independen

Engine memanggil `ForensicQualityGate.audit_markdown_content(draft_document)` **tanpa**
`original_raw_text` maupun `source_path` (lihat `universal_extractor_engine.py:180`).
Akibatnya tiga metrik berbobot total 0,30 — `verbatim_retention`, `entity_completeness`,
`column_inventory` — otomatis bernilai 100, dan `source_sha256` kosong. Skor gate ≥ 90 dari
engine karena itu **tidak cukup** sebagai bukti. `fidelity_checks.py` menutup celah ini dengan
pembanding eksternal:

| Pemeriksaan | Pembanding | Ambang |
| :--- | :--- | :--- |
| Retensi karakter | `pdftotext` / `python-pptx` | ≥ 0,80 PASS, ≥ 0,60 WARN |
| Cakupan halaman | token per halaman `pdftotext` | ≥ 0,80 PASS, ≥ 0,60 WARN |
| Paritas slide | `python-pptx` (`## Slide N`) | tepat sama |
| Mojibake | `U+FFFD` + sekuens `Ã`/`â€` | 0 |
| Placeholder OCR | teks penanda fallback | tidak ada |
| Frontmatter | 12 kunci wajib | lengkap |
| Halaman/slide bergambar tanpa teks | PyMuPDF `get_images` / python-pptx | 0 |
| Kualitas OCR | panjang teks ≥120 char dan ≤40% baris satu kata | layak |
| Vision (halaman diagram) | deskripsi Qwen2.5-VL ≥200 char | layak |

Verdict akhir: **FAIL** bila ada kegagalan keras (error, placeholder, retensi < 0,60,
cakupan < 0,60, frontmatter rusak); **WARN** bila di antara ambang, bila masih ada halaman
tanpa layer teks, atau bila teks OCR-nya lemah (fragmen kata dari halaman diagram); **PASS**
bila semua di atas ambang dan seluruh celah tertutup teks yang layak.

## Alur

```bash
V=/home/aseps/MCP/.venv/bin/python
$V scripts/convert_pptx.py        # 0. PPTX -> PDF turunan (provenance + token gate)
$V scripts/run_extraction.py      # 1. ekstraksi (PPTX memakai PDF turunan)
$V scripts/fidelity_checks.py     # 2. verdict
$V scripts/ocr_gaps.py            # 3. isi celah tanpa layer teks via OCR RunPod
$V scripts/fidelity_checks.py     # 4. verdict ulang (celah OCR tidak lagi dihitung hilang)
$V scripts/vision_gaps.py         # 5. halaman dengan OCR lemah -> vision Qwen2.5-VL
$V scripts/fidelity_checks.py     # 6. verdict ulang (vision layak menutup celah)
$V scripts/normalize_structure.py # 7. tampilan struktural (heading, pointer, subtitle)
$V scripts/detect_figures.py      # 7b. tandai halaman bergrafik (figures.json)
$V scripts/build_elements.py      # 7c. L2 arketipe halaman, scan tempelan, pasangan callout
$V scripts/numeric_gate.py        # 7d. gerbang numerik (4 kategori + rekonsiliasi)
$V scripts/build_legal_sources.py # 7d1. impor sumber resmi + sources.json (sha256/URL/tanggal)
$V scripts/build_legal_registry.py                 # 7d2. registry hukum (UU 23, UUD 1945, HKPD)
$V scripts/build_semantic_seed.py --only <slug>   # 7e. seed L3 per halaman
$V scripts/run_semantic.py --only <slug> --pages 4,5,8 --endpoint <id>  # 7f. kartu L3
$V scripts/build_index.py         # 8. indeks (memakai storage/normalized/)
$V scripts/verify_output.py       # 9. verifikasi silang manifest/INDEX/verdict
$V scripts/build_page_diff_html.py # 10. diff per halaman (sumber vs ekstraksi)
$V scripts/build_pointers.py --all --apply --coverage storage/reports/pointers.md  # 10b. L4 pointer
$V -m pytest tests -q             # 11. unit test
$V scripts/audit_regression.py check  # 12. gate regresi audit visual 199 halaman
```

Gate F0 (`scripts/audit_regression.py`) membandingkan metrik pipeline dengan baseline
beku dari TASK-288. Baseline dibuat sekali dengan `snapshot`; detail kode keluar dan
kebijakan allowlist ada di [`docs/audit-regression-gate.md`](docs/audit-regression-gate.md).
Teks OCR/vision tetap tidak menaikkan cakupan digital; gate akan menolak kenaikan
cakupan yang tidak disertai tambahan teks digital.

Teks OCR dilampirkan ke `<slug>.md` pada bagian `## Lampiran OCR` dan **tidak** ikut
dihitung dalam retensi/cakupan, supaya metrik tidak terlihat membaik hanya karena ada
tambahan teks OCR. Hal yang sama berlaku untuk `## Lampiran Vision`.

## L2 — Arketipe halaman & elemen

`scripts/build_elements.py` (deterministik, tanpa model) menghasilkan
`storage/elements/<slug>.json` + `storage/reports/elements.{json,md}`:

- **`page_archetype`** per halaman: `COVER`, `OUTLINE`, `SECTION_DIVIDER`, `CHART_AND_LIST`,
  `CHART`, `TABLE_DENSE`, `CONTENT_DENSE`, `SPARSE`, `CLOSING`.
- **Klasifikasi gambar**: `background`, `template` (ukuran sama muncul di ≥30% halaman —
  logo/latar berulang), `embedded_scan` (potret 0,04–0,60 luas halaman), `figure`,
  `figure_kecil`, `icon`.
- **`paired_elements`**: gambar tempelan dipasangkan ke blok callout terdekat
  (kanan/kiri/bawah, celah ≤8%/6% halaman, overlap ≥30–40%).

Hasil 17 dokumen / 311 halaman: **84 gambar tempelan**, **64 pasangan** gambar↔callout,
setelah 129 templat berulang disaring. Konsisten dengan audit manual: pada *Bahan Sekretaris*
gambar tempelan terdeteksi di hlm **5, 6, 7, 9, 10, 16** dan callout-nya terbaca
("Isi surat: …", "CATATAN: …").

## Registry hukum deterministik (spec-driven, bukan vector search)

Sumber kebenaran logika ada di skill **`.commandcode/skills/legal-source-registry/`**
(mirror `.agents/skills/legal-source-registry`):

- `references/laws/*.json` — spec per-UU (sumber, pola parsing, ekspektasi pasal, revocations).
- `references/schema/` — skema `law-spec`, `sources`, `legal-registry`.
- `scripts/legal_source.py` — CLI `add`, `verify`, `registry build`, `registry verify`.
- `scripts/legal_registry_build.py` — perakitan registry generik.

Skrip proyek `scripts/build_legal_sources.py` dan `scripts/build_legal_registry.py` adalah
wrapper tipis yang meneruskan path proyek + katalog BPK ke CLI tersebut. Menambah UU baru
cukup dengan spec JSON + naskah resmi; tidak perlu mengedit kode.

Cakupan registry saat ini:

- **Pasal-level**: UU 23/2014 — **411 pasal** (27 BAB) dari naskah resmi
  (`storage/reports/uu23_2014_naskah_resmi_lengkap.md`), dengan sha256 sumber.
- **Pasal-level**: UUD 1945 — **72 pasal** (37 pasal + 35 pasal hasil amandemen I–IV,
  termasuk 18A/18B) dari naskah satu BPK (`UUD45_SatuNaskah.pdf`). Aturan Peralihan/
  Tambahan (pasal Romawi) sengaja di luar batang tubuh.
- **Pasal-level**: UU 1/2022 (HKPD) — **193 pasal** dari PDF resmi BPK, plus
  `revocations` Pasal 189: UU 33/2004, UU 28/2009, **12 pasal UU 23/2014**
  (1 [angka 30, 38, 47–49], 245, 279, 285 ayat (2) huruf a angka 1–4, 288–291, 296, 302,
  324, 325), dan ketentuan tertentu UU 11/2020.
- **Pasal-level**: UU 12/2011 (Pembentukan Peraturan Perundang-undangan) — **104 pasal**,
  status `diubah`; `revocations` Pasal 102 mencabut UU 10/2004. Batang tubuh berakhir
  Pasal 104; Penjelasan dan Lampiran tidak masuk registry.
- **Pasal-level**: UU 15/2019 dan UU 13/2022 (perubahan UU 12/2011) — masing-masing
  **2 pasal** (Pasal I dan II). Pasal bernomor di dalam Pasal I adalah kutipan UU 12/2011,
  bukan pasal UU perubahan; karena itu `heading_pattern` kedua spec dibatasi ke angka
  Romawi. Penjelasan tidak masuk registry.
- **Pasal-level**: Perpres 141/2024 (Kementerian Koordinator Bidang Politik dan Keamanan) —
  **55 pasal**; `revocations` Pasal 54 mencabut Perpres 73/2020. Sumber: detail BPK,
  berkas dari `peraturan.go.id` (BPK sedang pemeliharaan).
- **Pasal-level**: Permenko Polkam 6/2024 (Organisasi dan Tata Kerja Kemenko Polkam) —
  **355 pasal**; Pasal 68 memuat fungsi Asdep Koordinasi Desentralisasi dan Otonomi Daerah.
  Dasar: Perpres 141/2024 Pasal 45 ayat (1) huruf b.
- **Katalog**: **552 entri** dari state crawler BPK + 11 override manual
  (`PERPPU-2-2022`, `PERPPU-2-2014`, `UU 32/2004`, `UU 22/1999`, `UU 17/2019`, `UU 3/2020`,
  `UU 22/2014`, `UU 25/1999`, `UU 20/2023`, `UU 3/2024`, `UU 6/2014`).
- **Konstitusional**: seluruh 72 pasal UUD 1945 di registry.

`storage/legal/sources.json` mencatat provenance setiap sumber: URL detail, `file_url`
(bila tersedia), sha256 PDF dan markdown, ukuran, halaman, tanggal, dan catatan mutu.
Registry menolak dibangun bila hash sumber berubah. Untuk UU 12/2011, `file_url` tidak
dicatat karena portal detail BPK sedang pemeliharaan; PDF berasal dari katalog resmi
BPK ID 39188 dan hash-nya tetap tercatat.

`scripts/legal_registry.py` memberi status jujur: `PASAL_LEVEL`, `TERDAFTAR`,
`TIDAK_TERDAFTAR` (belum terverifikasi — bukan "invalid"), plus `revocation_status`
(`DICABUT` / `SEBAGIAN` / `TIDAK_DICABUT`). Verifier L3 memeriksa rujukan hukum exact dan
**mengatribusikan pasal ke UU terdekat**, sehingga teks yang menyebut beberapa UU sekaligus
tidak menghasilkan ERROR palsu; pasal UUD di luar registry menjadi ERROR.

Semua sumber pasal-level sudah diimpor; `coverage.missing_texts` kini kosong.
Uji cepat: `Pasal 285` UU 23 → ADA, `Pasal 999` → TIDAK_ADA, `Pasal 28D UUD 1945` → ADA,
`Pasal 184 UUD 1945` → ditolak, `UU 1/2022`, `UU 12/2011`, `UU 13/2022`, `UU 15/2019`,
dan `Perpres 141/2024` → PASAL_LEVEL,
`Pasal 68 Perpres 141/2024` → TIDAK_ADA (Perpres hanya 55 pasal),
`revocation_status("UU-23-2014","245")` → SEBAGIAN.

Catatan rujukan: `UU 2/2022` pada beberapa kartu adalah **salah tafsir** dari
“Peraturan Pemerintah Pengganti Undang-Undang Nomor 2 Tahun 2022” (Cipta Kerja), yang
ditetapkan menjadi UU 6/2023. Parser kini mengenali `Perppu` secara terpisah; entri
`PERPPU-2-2022` dicatat di katalog, bukan sebagai UU 2/2022.

Catatan mutu: layer teks HKPD berasal dari OCR penerbit dan memuat galat glyph (`Pasa1 10`,
`Pasal 2 1`, `Pasal T2`, `Pasal L77`); parser menormalkan hanya penanda/rujukan dan mencatat
variannya. UU 12/2011 mengungkap dua kasus tambahan: kata huruf kecil `penjelasan` tidak boleh
mengakhiri batang tubuh, dan heading pasal berulang akibat page break harus tetap mengisi teks.
Teks pasal serta kutipan verbatim tidak diubah.

Gerbang paket + registry + test proyek: `make legal-registry-check`.

## L3 — Kartu semantik (231 halaman)

- `scripts/build_semantic_seed.py` — seed deterministik per halaman (arketipe, judul kandidat,
  angka yang boleh disebut, panjang daftar, rujukan hukum, gambar/callout, anomali gerbang).
  Halaman COVER/CLOSING/SECTION_DIVIDER/OUTLINE dilewati → **231 seed** dari 17 dokumen.
- `scripts/run_semantic.py` — mengisi kartu (`judul`, `inti_pesan`, `poin`, `data`, `anomali`,
  `kutipan`, `confidence`) via Qwen2.5-VL job API; endpoint dibaca dari `config/env` saat
  dipanggil (endpoint dapat berotasi); `--pages`/`--all`, `--max-tokens`, `--max-side`.
  `--merge-only` menerapkan ulang anomali deterministik tanpa memanggil model.
- `scripts/semantic_lib.py` — prompt + verifikasi: angka kartu harus ada di halaman/daftar,
  kutipan harus verbatim; pelanggaran dicatat.

Hasil ekspansi: **231/231 kartu** terbentuk, **236 temuan verifikasi** —
**159 ERROR kutipan tidak verbatim**, **71 WARNING angka**, **3 WARNING rujukan tidak ada di
halaman**, **3 ERROR rujukan pasal tidak ada** (`Pasal 68 Perpres 141/2024` pada dua dokumen)
dan satu WARNING kartu yang masih menulis “UU 2/2022” padahal maksudnya Perppu 2/2022.
Laporan agregat ada di `storage/reports/semantic.md`.

Perbaikan pipa saat ekspansi:
- prompt dibatasi maksimal 6 poin / 5 data, tanpa nomor halaman, dan tabel diringkas;
- `data` yang hanya nomor halaman dibuang deterministik sebelum verifikasi;
- `--max-tokens` dapat dinaikkan untuk halaman tabel padat (satu halaman sempat gagal-parse
  karena output model membanjir, lalu berhasil dengan batas 1800);
- laporan L3 kini mengagregasi seluruh sidecar, bukan hanya batch terakhir.

Mutu: kartu dapat dibaca dan berguna untuk navigasi, tetapi **belum otoritatif**. Dominasi
ERROR kutipan menunjukkan model 7B sering memparafrase; angka juga kadang salah konteks.
Anomali deterministik (label ganda, daftar↔grafik) tetap masuk kartu karena digabung dari
gerbang, bukan dari model. **Kesimpulan: pipa L3 siap untuk 17 dokumen, tetapi keluaran tetap
draft** sampai memakai model lebih kuat atau pendekatan deterministik-dulu (data diisi gerbang,
model hanya menulis narasi).

## L4 — Pointer paparan (selesai 2026-10-25)

L4 adalah lapisan **pointer bukti** di atas L3: setiap butir `data`/`kutipan` kartu ditautkan
ke halaman/region/kutipan L0 dan status rujukan hukum, tanpa mengubah L0–L3. Status:
**SELESAI** untuk produksi; residual B1 tetap terbuka dan terpisah.

```bash
V=/home/aseps/MCP/.venv/bin/python
$V scripts/build_pointers.py --only <slug> --pages 4,10,11            # dry-run per halaman
$V scripts/build_pointers.py --only <slug> --apply                    # tulis satu dokumen
$V scripts/build_pointers.py --all --apply \
    --register storage/reports/pointers-residual.md \
    --register-json storage/reports/pointers-residual.json \
    --coverage storage/reports/pointers.md                            # produksi penuh
```

Keluaran dan kontrak:

- `storage/pointers/<slug>.jsonl` — satu baris per butir (`data`/`kutipan`), tervalidasi
  `storage/pointers/schema.json` (JSON Schema 2020-12).
- `storage/pointers/policy.json` — label residual (F0 + `TIDAK_LITERAL` B1).
- `storage/pointers/baseline-b1.json` — butir B1 + residual F0 untuk rekonsiliasi.
- `storage/reports/pointers.md` — cakupan per dokumen + manifest sha256 (kanonik).
- `storage/reports/pointers-residual.md` — register residual + rekonsiliasi B1.
- `storage/reports/pointers-<slug>.md` — rincian per dokumen (status, residual, catatan audit).

Aturan yang tidak boleh dilanggar:

- `OK` = pointer punya region/bbox; `NO_REGION` = hanya halaman. Bbox hanya untuk kecocokan
  kontigu (`EXACT`/`TYPO`/`MARKDOWN`).
- Angka pendek (<16 karakter, murni angka) tidak pernah diberi bbox.
- `catatan` wajib bila angka cocok ke label sumbu/baris atau nomor halaman.
- Residual memakai status eksplisit (`L0_GAP`, `L0_TERPOTONG`, `PARAFRASE`, `TIDAK_LITERAL`,
  `TURUNAN`, `HUMAN_VERIFIED`, `NO_QUOTE`, `AMBIGU`); tidak ada pointer karangan.
- **Pointer bukan verdict.** Nilai yang cocok ke label sumbu tetap salah konteks; B1 tidak
  boleh ditutup oleh keberadaan pointer.

Hasil produksi 2026-10-25: 231/231 kartu, 994/994 pointer, 0 dilewati; `OK` 414 ·
`NO_REGION` 557 · residual 23 (`L0_GAP` 11, `TIDAK_LITERAL` 8, `PARAFRASE` 3, `TURUNAN` 1);
dua kali jalan menghasilkan 20 berkas identik.

- Rencana kanonik: [`TASK-277`](../../tasks/02_completed/TASK-277-pointer-paparan-l4-uu23.md)
- Brief sesi: [`docs/prompt-sesi-2026-10-25-l4-pointer-paparan.md`](docs/prompt-sesi-2026-10-25-l4-pointer-paparan.md)
- Baseline angka: [`storage/reports/keputusan-angka-l3.md`](storage/reports/keputusan-angka-l3.md) §6

### L5 — Rangkuman pointer (selesai 2026-10-25)

L5 menyusun **rangkuman Markdown siap baca** dari pointer L4: butir bukti per dokumen/halaman
dengan ID bukti, status presisi (`OK`/`NO_REGION`), status hukum, dan blok residual terpisah.
Status **SELESAI** (D1–D9 = A). Rangkuman tidak menambah klaim dan tidak mengubah L0–L4.

```bash
V=/home/aseps/MCP/.venv/bin/python
$V scripts/build_pointer_summary.py --dry-run                        # ringkas semua, tanpa tulis
$V scripts/build_pointer_summary.py --only <slug> --preview 120       # cek satu dokumen
$V scripts/build_pointer_summary.py --apply                           # tulis rangkuman-pointer.md
```

Keluaran: `storage/reports/rangkuman-pointer.md` — 17 dokumen · 231 kartu · 994 pointer ·
971 bukti (`OK` 414 · `NO_REGION` 557) · residual 23 (blok terpisah, bukan bukti) ·
266 catatan audit (penanda inline + tabel per dokumen). Setiap baris bukti ber-ID
`[<slug> hlm <N> · <card_path>]`; `inti_pesan` kartu hanya muncul sebagai konteks
"tanpa pointer". Dua kali `--apply` menghasilkan sha256 identik
(`219ba4fc06939e684d17543522416841a8003cb1805c1a38c135c4800cfde763`).

- Task: [`TASK-278`](../../tasks/02_completed/TASK-278-rangkuman-pointer-paparan-uu23.md)
- Brief sesi + 9 keputusan: [`docs/prompt-sesi-2026-10-25-l5-rangkuman-pointer.md`](docs/prompt-sesi-2026-10-25-l5-rangkuman-pointer.md)
- Batas: tidak menambah klaim, tidak mengubah L0–L4; residual tidak pernah menjadi bukti.

### L6 — Registry sumber & outline paparan (selesai 2026-10-25)

L6 menyiapkan bahan paparan baru yang **bertanda sumber**: registry `[SRC-001]`…`[SRC-017]`
(slug, sha256, format, jumlah halaman/slide, kandidat pemilik) dan outline **kandidat** slide
dari bukti L5 (judul kartu draft, bullet verbatim ber-ID, presisi, status hukum, residual
terpisah). Status **SELESAI** (D1–D9 = A). L6 tidak memilih slide final dan tidak mengubah L0–L5.

```bash
V=/home/aseps/MCP/.venv/bin/python
$V scripts/build_source_manifest.py --dry-run --preview 20   # tabel 17 pemilik kandidat
$V scripts/build_source_manifest.py --apply                  # tulis sumber-paparan.json
$V scripts/build_deck_outline.py --dry-run --preview 60       # cek outline tanpa tulis
$V scripts/build_deck_outline.py --only SRC-007 --preview 80  # satu sumber (pratinjau)
$V scripts/build_deck_outline.py --apply                      # tulis outline-paparan.md
```

Keluaran:

- `storage/reports/sumber-paparan.json` — **17** SRC (`SRC-001`…`SRC-017`, urut slug manifest),
  sha256 identik manifest, **311** halaman/slide. Pemilik: **14 kandidat · 3
  tidak teridentifikasi · 0/17 terverifikasi**; **4** dokumen memakai teks Lampiran OCR
  halaman 1 dengan label eksplisit (SRC-006, SRC-010, SRC-014, SRC-015). PPTX memakai
  `total_halaman` (bukan `pages` manifest yang bernilai 0) dan selisih kartu dilaporkan:
  SRC-004 22/19, SRC-008 51/44, SRC-009 12/9, SRC-010 10/8.
- `storage/reports/outline-paparan.md` — **214** slide kandidat, **971** bukti ber-ID
  (`OK` 414 · `NO_REGION` 557), **23** residual di blok terpisah (0 bullet residual), dan
  **16** kartu tanpa butir. **215 kartu berbutir vs 214 slide**: `SRC-009 · hlm 11` hanya
  berisi 3 `L0_GAP`, sehingga sesuai D5 tidak menjadi slide. `NO_REGION` tidak menampilkan bbox.

Deterministik: dua kali `--apply` menghasilkan sha256 identik —
`sumber-paparan.json` `d0718533dbe2bb47f196e0a5510572b71b5c2685c4371ae16c25c7b6095c5b96`,
`outline-paparan.md` `c30b72227dfccffd3b8207d88052341c68ccaec13c590f8de8d5ffa7bdbeb0dd`.
Gate: `pytest tests -q` **305 passed**, `verify_output.py` hijau, `make tasks-check` hijau,
0 mutasi `storage/{extracted,normalized,semantic,pointers,geometry,layout}`.

- Task: [`TASK-279`](../../tasks/02_completed/TASK-279-registry-sumber-dan-outline-paparan-uu23.md)
- Brief sesi + 9 keputusan: [`docs/prompt-sesi-2026-10-25-l6-registry-sumber-dan-outline.md`](docs/prompt-sesi-2026-10-25-l6-registry-sumber-dan-outline.md)
- Batas: tidak memilih slide final, tidak menulis narasi baru, tidak membuat `.pptx`;
  kandidat pemilik wajib dikonfirmasi owner; lisensi/kredit wajib diverifikasi.

### L7 — Diff review L0–L4 & triage defect (selesai 2026-10-26)

`storage/diff` adalah **viewer read-only**, bukan lapisan ekstraksi. Peningkatan L0–L4 dipakai
untuk **review dan diagnosis visual deterministik**: L4 memberi lokasi bukti (`OK`/`NO_REGION`/residual),
L1+ memberi model region dan relasi visual (`storage/layout`), dan residual L4 menunjukkan butir kartu
yang tidak memiliki kutipan L0 verbatim. Status: **SELESAI** (D1–D8 = A).

```bash
V=/home/aseps/MCP/.venv/bin/python
$V scripts/build_page_diff_html.py --reuse-images --reproducible      # build viewer deterministik
$V scripts/build_diff_triage.py --dry-run                             # pratinjau triage defect
$V scripts/build_diff_triage.py --apply                               # simpan diff-triage.{json,md}
```

Keluaran dan capaian:

1. **Viewer Diff Deterministik (`storage/diff/*.html` & `index.html`)**:
   - Tab **Bukti L4** di setiap halaman: 994 pointer pada 215 halaman (`OK` 414 ber-bbox,
     `NO_REGION` 557 sebagai badge halaman saja tanpa bbox, dan 23 residual di blok terpisah).
   - Overlay pointer terpisah warna: kutipan (hijau) dan data (amber), hanya untuk status `OK`.
   - Halaman residual-only (`SRC-009 · hlm 11`) ditandai badge eksplisit "residual-only — tidak menjadi slide kandidat".
   - Tab **Tata letak**: membaca model kanonik `storage/layout/*.json` untuk 290 halaman (region)
     dan 30 halaman (edge visual flow); 21 halaman lainnya fallback ke tata letak geometri dasar dengan catatan eksplisit.
   - Identitas L6: header halaman menampilkan `Halaman {page} — {SRC-xxx} · {S-xxx}` untuk 214 slide kandidat.
   - Mode `--reproducible`: timestamp dinamis digantikan hash SHA256 manifest kanonik `bef9f7888c2d`;
     dua kali build menghasilkan berkas dengan SHA256 identik 100%.

2. **Laporan Triage Defect (`storage/reports/diff-triage.{json,md}`)** (schema v1.1.0 pasca-TASK-281):
   - Total **1.062 item unik** terklasifikasi secara deterministik ke dalam 6 kode taksonomi (tanpa ID duplikat):
     - `NO_UNIQUE_REGION`: 557 butir (52.4%) — tidak memiliki region unik di halaman; dirinci ke dalam 4 subkode jujur berdasarkan catatan audit:
       - `SHORT_NUMBER`: 155 butir (27.8%) — token angka pendek / digit berdiri sendiri berulang.
       - `DUPLICATE_OCCURRENCE`: 57 butir (10.2%) — frasa/klausa berulang di halaman.
       - `PAGE_FOOTER`: 54 butir (9.7%) — nomor halaman / catatan kaki.
       - `UNCLASSIFIED`: 291 butir (52.2%) — butir NO_REGION tanpa catatan audit spesifik di pointer L4.
     - `NO_DEFECT`: 414 butir (39.0%) — bukti verbatim presisi dengan region/bbox terverifikasi.
     - `READING_ORDER`: 64 halaman (6.0%) — konflik urutan baca multi-kolom dari geometri.
     - `EXTRACTION_LOSS`: 15 item (1.4%) — 11 L0_GAP residual butir + 4 halaman cakupan token lemah fidelity.
     - `CARD_MISMATCH`: 12 butir (1.1%) — 3 parafrase, 8 tabel/non-literal, 1 turunan pada kartu L3.
     - Multi-label `POLICY_OR_LEGAL_LABEL`: 1 butir (0.1%) — label yuridis B1/hukum (Pasal 245 UU 23/2014) diintegrasikan ke atribut butir `[SRC-007 · hlm 7 · kutipan[0]]`.
   - Isolasi unit: 994 butir dan 68 halaman dilaporkan terpisah.
   - Distribusi repair scope: `none` 970 item, `upstream` 79 item, `card` 12 item, `policy` 1 item.
   - Rekomendasi tindakan dan ID item `[SRC-xxx · hlm N · card_path]` tercatat lengkap dan 100% unik.

- Tasks: [`TASK-280`](../../tasks/02_completed/TASK-280-diff-review-l0-l4-dan-triage-defect.md) (viewer diff) dan [`TASK-281`](../../tasks/02_completed/TASK-281-perbaikan-triage-r1-r4.md) (perbaikan triage R1–R4).
- Brief sesi: [`docs/prompt-sesi-2026-10-25-l7-diff-l0-l4-dan-triage-defect.md`](docs/prompt-sesi-2026-10-25-l7-diff-l0-l4-dan-triage-defect.md) dan [`docs/prompt-sesi-2026-10-26-l8-perbaikan-triage-r1-r4.md`](docs/prompt-sesi-2026-10-26-l8-perbaikan-triage-r1-r4.md).
- Batas kanonik: viewer tetap read-only; 0 mutasi pada data kanonik `storage/{extracted,normalized,semantic,pointers,geometry,layout}`; perbaikan kanonik (Jalur C) ditunda ke task terpisah.

### L9 — Kontrak Identitas v2 & Alat Ukur Fidelity (selesai 2026-10-26)

L9 mengunci spesifikasi kanonik [`docs/spec-kontrak-identitas-v2.md`](docs/spec-kontrak-identitas-v2.md) (`node_id` & `eval_item_key`), JSON Schema [`storage/pagemodel-v2/schema.json`](storage/pagemodel-v2/schema.json), serta memperbaiki pembagi cakupan halaman pada `scripts/fidelity_checks.py` dan filter waiver pada `scripts/verify_output.py`. Status: **SELESAI** ([`TASK-282`](../../tasks/02_completed/TASK-282-kontrak-identitas-v2-dan-alat-ukur.md)).

### L10 — PageModel v2 Shadow Mode (selesai 2026-10-26)

L10 membangun PageModel v2 dari artefak tata letak yang sudah ada — tanpa membaca ulang PDF dan tanpa mengubah konsumen mana pun. Hasil: **17 dokumen / 311 halaman / 15.095 node** di [`storage/pagemodel-v2/`](storage/pagemodel-v2/), seluruhnya valid terhadap JSON Schema 2020-12, setiap `node_id` terbukti dapat dihitung ulang, `reading_order` identik dengan himpunan leaf, dan **0 unit verbatim hilang/duplikat** dari 4.448 unit geometri. Ringkasan: [`storage/reports/pagemodel-v2.md`](storage/reports/pagemodel-v2.md). Pencocokan identitas v1↔v2: [`storage/reports/identity-v2-match.md`](storage/reports/identity-v2-match.md) — 34 butir `NO_REGION` naik menjadi `PROMOTED`, **0 pasangan palsu** `NEW`+`MISSING`. Status: **SELESAI** ([`TASK-283`](../../tasks/02_completed/TASK-283-pagemodel-v2-shadow.md)).

### L11 — Pengayaan Visual, Peran Kutipan & Cut-Over Pembaca (selesai 2026-10-26)

L11 menuntaskan pengayaan atribut `vector_density` pada 838 figur, mengklasifikasi 379 blok dengan peran `kutipan`, dan mengalihkan pembaca Markdown terstruktur (`scripts/build_structured_md.py`) mengonsumsi langsung PageModel v2 untuk seluruh 17 dokumen (311 halaman) dengan **0 kegagalan gerbang verbatim**. Hasil pencocokan v1↔v2 ([`storage/reports/identity-v2-match.md`](storage/reports/identity-v2-match.md)) membuktikan kenaikan: **77 butir `SAME`** dan **44 butir `PROMOTED`**, dengan 0 pasangan palsu `NEW`+`MISSING`. Status: **SELESAI** ([`TASK-285`](../../tasks/02_completed/TASK-285-pagemodel-v2-pengayaan-dan-cutover.md)).

### L12 — Resolver Semantik Berjenjang & Rekonsiliasi Residual (selesai 2026-10-26)

L12 merealisasikan resolver semantik berjenjang (`scripts/semantic_resolver.py`) berbasis recall/presisi sesuai `docs/spec-kontrak-identitas-v2.md` §4 untuk merekonsiliasi butir residual v1 `NO_REGION` (`grid == "NA"`). Terintegrasi pada Pass 3.5 matcher berjenjang (`scripts/identity.py` dan `scripts/match_pagemodel_v2.py`), sebanyak **461 pasangan semantik terselesaikan pada halaman yang sama** (121 lintas-peran eksak, 162 interseksi $\ge 3$, 10 presisi $\ge 0.60$, 168 token tunggal mandiri). Hasil pencocokan v1↔v2 ([`storage/reports/identity-v2-match.md`](storage/reports/identity-v2-match.md)) melonjak: butir `PROMOTED` naik drastis dari **44 menjadi 310 butir** (cakupan 53.4%), butir `SAME` naik ke **200 butir**, false positive `MOVED_PAGE` ditekan dari 203 menjadi **61 butir**, dan residual `MISSING` berkurang separuhnya (dari 638 menjadi 319). Invarian kontrak identitas terjaga 100% (**0 pasangan palsu `NEW`+`MISSING`**, keputusan: `LULUS`). Idempotensi terbukti identik bit-for-bit pada dua kali `--apply`, dan digest kanonik 105 berkas tetap tidak berubah (`ba375de5...`). Status: **SELESAI** ([`TASK-286`](../../tasks/02_completed/TASK-286-resolver-semantik-dan-rekonsiliasi-residual.md)).

### L13 — Integrasi PageModel v2 & Hasil Pencocokan Identitas ke Visualizer HTML Diff (selesai 2026-10-26)

L13 mengalirkan seluruh hasil PageModel v2 kanonik dan pencocokan identitas semantik ke visualizer web [`storage/diff/`](storage/diff/). Pembangkitan HTML (`scripts/build_page_diff_html.py`) kini memetakan **310 butir `PROMOTED`** ke koordinat bounding box leaf node v2 pasangannya dengan layer overlay spasial baru beraksen Cyan `#0891b2` (`.ov-ptr-promoted`, label `data[...] ★`, tooltip identitas v2). Tabel Bukti L4 diperkaya dengan chip status evolusi (`PROMOTED`, `SAME`, `MOVED`, `MISSING`) dan koordinat leaf v2. Seluruh 311 halaman pada 17 dokumen kini dilengkapi tab baru **"PageModel v2"** yang menampilkan pohon hierarki dokumen terstruktur, statistik agregat simpul, peran `kutipan`, densitas vektor figur (`vector_density`), dan urutan baca (`reading_order`). Viewer deterministik dibangun dengan `--reuse-images --reproducible`, meluluskan 32 unit test diff, seluruh suite 393 test pytest, serta mempertahankan zero canon mutation pada 105 berkas (`ba375de5...`). Status: **SELESAI** ([`TASK-287`](../../tasks/02_completed/TASK-287-integrasi-pagemodel-v2-ke-diff-viewer.md)).

## Sintesis tematik materi paparan

- `storage/reports/l3-digest.md` — digest deterministik 231 kartu (judul, inti, poin, data,
  temuan) sebagai bahan navigasi.
- `storage/reports/sintesis-materi-paparan-uu23.md` — sintesis 7 tema (urgensi/legislasi,
  pembagian urusan, fiskal, kelembagaan/ASN, binwas/Perda, asimetri/SPM, tata kelola) dengan
  legenda bukti **A/B/C/X**, tabel angka kunci, dan daftar klaim yang tidak boleh dipakai.
- Prinsip: kartu L3 hanya navigasi; kutipan verbatim dan angka final tetap diambil dari L0.

## Validasi rujukan hukum

Mekanisme baru di skill `legal-source-registry` memisahkan ekstraksi sitasi, atribusi konteks,
dan resolusi registry:

- `scripts/legal_citations.py` — parser sitasi (UU/Perppu/PP/Perpres, pasal, ayat, huruf,
  angka, span), atribusi eksplisit/paragraf/warisan, dan resolver status.
- `scripts/validate_citations.py` — memindai seluruh halaman L0 + kartu L3, menerapkan errata,
  dan menulis `storage/reports/reference-validation.md` dan `.json`.
- `storage/legal/errata.json` — koreksi rujukan tingkat halaman (mis. salah nama instrumen)
  tanpa mengubah L0/extracted yang immutable.
- `storage/legal/context-rules.json` — peta pasal tabel dua kolom dan default-law per kartu.
- Kebijakan: **ERROR** hanya bila hukum pasti dan pasal tidak ada; hukum belum terdaftar,
  pasal belum terindeks, konteks ambigu, atau pasal dicabut menjadi **WARNING**.
- Gate repo: `make reference-check` (report-only; temuan sumber bisa historis/disengaja).

Hasil pemindaian 564 sitasi: **151 temuan** (0 ERROR, 146 WARNING, 5 INFO) — 12 hukum belum
terdaftar, **1 ambigu** (Pasal 292A sisipan UU 6/2023), 11 pasal belum dapat divalidasi.
**0 ERROR** dicapai setelah errata `ERR-001` (“Pasal 68 Perpres 141/2024” → **Pasal 68
Permenko Polkam 6/2024**) dan `ERR-002` (kartu “UU 2/2022” → Perppu 2/2022).
Aturan konteks tabel/kartu di `storage/legal/context-rules.json` menurunkan ambiguitas
33 → 1. Errata disimpan di `storage/legal/errata.json`; L0 tidak diubah. Triase lengkap ada
di `storage/reports/reference-triage.md`.

## Audit bukti & gerbang numerik

Dua alat deterministik untuk menjaga agar "insight" (termasuk dari model besar) tidak masuk
spesifikasi tanpa bukti:

- `scripts/audit_claims.py` — menguji klaim eksternal terhadap L0. Status: `CONFIRMED`
  (verbatim di halaman), `INFERRED_FROM_LIST` (angka hasil hitung daftar), `INFERRED_FROM_CHART`
  (angka pada label grafik), `FOUND_OTHER_PAGE`, `NOT_FOUND`. Menyimpan sha256 berkas sumber
  klaim di `storage/reports/claims-audit.json`.
- `scripts/numeric_gate.py` — empat kategori angka (metric, legal identifier, nomor dokumen,
  temporal), validasi rentang, pasal UUD 1945 (1–37, 18A, 18B), label grafik ganda,
  rekonsiliasi daftar↔grafik, dan total lintas halaman → `storage/reports/numeric-gate.md`.

Hasil pertama: gerbang numerik menemukan **40 ≠ 38** pada *Bahan Sekretaris* (daftar hlm 7
vs label grafik hlm 8), label grafik ganda `BATANG TUBUH` untuk angka 7 dan 19, dan
ketidakcocokan daftar↔grafik. Audit atas insight eksternal: **2 klaim terbukti verbatim,
3 dari hitungan daftar, 5 dari label grafik, 10 di halaman lain, 33 tidak ditemukan** —
antara lain klaim `UU 1/2002` dan `Pasal 184 UUD 1945` yang **tidak ada** di L0 maupun
text-layer PDF.

## Konversi PPTX → PDF (jalur tunggal)

Empat PPTX dikonversi sekali ke PDF turunan (`storage/conv/`) memakai LibreOffice headless,
dengan **provenance** di `storage/conv/_meta/<stem>.json`: sha256 PPTX asli, sha256 PDF,
versi LibreOffice, waktu konversi, dan **gerbang token** (kata PPTX asli vs PDF terkonversi).
Cakupan token terukur 95,7–99,2% — artinya jalur PDF sedikit lebih lossy daripada adapter
PPTX; itu diukur, bukan disembunyikan. Karena itu **baseline retensi tetap teks PPTX asli**:
`fidelity_checks.py` memakai PDF turunan untuk cakupan halaman tetapi membandingkan retensi
terhadap PPTX. Nomor slide = nomor halaman pada dokumen terkonversi.
Keuntungan: penanda halaman, deteksi tabel (PyMuPDF), deteksi halaman gambar, dan cakupan
halaman kini seragam untuk 17 dokumen; `build_page_diff_html.py` pun tidak perlu soffice lagi.

## Diff per halaman (alat review visual)

`scripts/build_page_diff_html.py` menghasilkan `storage/diff/index.html` + satu halaman
per dokumen. Setiap halaman memuat:

- **kiri**: citra halaman/slide sumber (lazy-load, zoom, buka ukuran penuh);
- **kanan**: tab **Teks ekstraksi**, **Kartu L3**, dan **Temuan** (rujukan + gerbang kartu,
  sudah dideduplikasi);
- **kepala halaman**: jumlah temuan, arketipe, kata/karakter, penanda cakupan lemah;
- **teks bersih**: tag inline bocor (`<span style="color:red">`, `<br>`, `<div>`, dst.)
  dan penanda bold lintas-baris dibuang untuk tampilan, `<br>` menjadi baris baru;
  data ekstraksi/kartu tidak diubah;
- **kontrol**: pilih dokumen, lompat halaman, prev/next, filter “hanya bertemuan”,
  pintasan `←` `→` dan `f`; filter temuan (severity + asal halaman/kartu);
- **temuan actionable**: snippet konteks, tombol **“Sorot di teks”** yang menyorot
  sitasi di tab teks, dan asal temuan (halaman vs kartu);
- **indeks**: chip halaman “perlu dilihat” (temuan/cakupan lemah/OCR/vision) yang
  menaut langsung ke `#pgN`, plus sortir warning/halaman/cakupan;
- **Beda token**: tab per halaman yang membandingkan token teks sumber (baseline PDF/PPTX)
  dengan teks ekstraksi — persentase cakupan, daftar token hilang/tambahan, dan teks
  baseline lengkap;
- **Tata letak**: tab rekonstruksi kolom dari blok teks PDF (indikatif, header selebar
  halaman dipisah); muncul hanya bila ≥2 kolom terdeteksi;
- **riwayat perbaikan kutipan**: tab Kartu menampilkan `kutipan_perbaikan`
  (asli → verbatim + skor kemiripan);
- **aksesibilitas**: skip link, tab `aria-controls`/`aria-labelledby` dengan navigasi
  panah, fokus terlihat, dan `prefers-reduced-motion`.

> **L7 (TASK-280) selesai 2026-10-26:** viewer menampilkan tab **Bukti L4** (pointer
> `OK`/`NO_REGION`/residual), overlay bbox hanya untuk `OK`, model `storage/layout`, dan ID
> `SRC-xxx`/`S-xxx`; lihat §L7. Viewer tetap read-only dan tidak mengubah L0–L4.
>
> **L8 (TASK-281) selesai 2026-10-26:** triage defect R1–R4 diperbaiki — taksonomi
> `NO_UNIQUE_REGION` + 4 subkode objektif (155 `SHORT_NUMBER` · 57 `DUPLICATE_OCCURRENCE` ·
> 54 `PAGE_FOOTER` · 291 `UNCLASSIFIED`), identitas item unik (0 ID duplikat), unit
> butir/halaman (994 + 68 = **1.062 item**), dan field audit `catatan`/`konteks`/`rujukan_hukum`.
> Gate 0 D1–D4 = A (APPROVED). Build deterministik dan **0 mutasi kanonik** — digest SHA256
> 105 berkas kanonik `ba375de588609d20f758add3e3f7f68b2152b5d2c02aa2f25b525b5dbe5ac70c`
> identik sebelum/sesudah `--apply`. Brief:
> [`docs/prompt-sesi-2026-10-26-l8-perbaikan-triage-r1-r4.md`](docs/prompt-sesi-2026-10-26-l8-perbaikan-triage-r1-r4.md).

`index.html` memberi ringkasan 17 dokumen (halaman, verdict, E/W/I, cakupan, halaman lemah,
OCR/Vision) dengan filter pencarian, verdict, temuan, dan cakupan lemah. Halaman tanpa layer
teks menampilkan OCR/Vision berlabel “belum diverifikasi manusia”; teks dicari di kedua
bucket (`pdf_pages` dan `slides`) sehingga dokumen PPTX tetap menampilkan OCR meski citranya
berasal dari PDF pasangan.

Gunakan `--reuse-images` untuk membangun ulang HTML tanpa merender ulang PNG.
`--only <slug>` hanya membangun HTML dokumen yang cocok, tetapi **indeks tetap lengkap**
17 dokumen; `--force` merender ulang semua citra (mengalahkan `--reuse-images`).
Untuk dokumen PPTX, bila ada **PDF pasangan bernama sama** di folder sumber, diff memakai
PDF itu sebagai citra (hasil ekspor PowerPoint lebih rapi daripada konversi soffice).
Pipeline tetap **17 dokumen**: PDF pasangan diabaikan `discover_sources`.
Gambar disimpan di `storage/diff/<slug>/pNNN.png` (110 dpi). Total ±118 MB.
Aset tampilan: `storage/diff/_assets/{style.css,app.js}`; catatan desain:
`docs/design-review-diff.md`.

## Normalisasi struktur (point 2)

Berkas hasil mentah dari adapter PDF nyaris tanpa heading (13/13), sehingga sulit dinavigasi.
`scripts/normalize_structure.py` membuat tampilan struktural di `storage/normalized/`:

- Baris yang **seluruhnya tebal** (dan tampak seperti judul: pendek, ≥2 kata, bukan URL)
  diangkat menjadi heading `## …`. Hasilnya paparan kini punya daftar bagian yang bisa
  dirujuk (mis. *Bahan Sekretaris* 26 heading, *Rekomendasi Penataan* 9 heading).
- **Subjudul**: baris KAPITAL pendek (≥2 kata, ≤120 char) diangkat jadi `### …`.
- **Pointer bernomor**: paragraf yang memuat urutan `1. … 2. … 3. …` dipecah menjadi baris
  list (hanya bila berurutan mulai 1 dan tiap segmen ≥5 char) — contoh *Bahan Sekretaris*
  kini punya 71 baris bernomor rapi.
- **Glyph bullet** (`•`, `►`, `▪`, `◦`) di awal baris dinormalkan menjadi `- `.

Semua transformasi tetap **lossless**: token (kata/angka) tidak berubah, hanya penanda
tampilan (heading, newline, glyph) yang dirapikan.
- **Tabel terfragmentasi tidak dirombak** (menjaga makna); penanda halaman `<!-- halaman N -->`
  dan lampiran OCR/Vision dipertahankan. Gerbang lossless menolak hasil (exit error) bila
  token berubah.

### Halaman bergrafik/visual

`scripts/detect_figures.py` menandai halaman yang padat vektor (`drawings ≥ 60`, indikasi
bagan/diagram) atau hampir tanpa teks (`< 60` char, pembatas/cover), lalu menuliskannya ke
`storage/reports/figures.json` (82 halaman pada 14 dokumen). Indeks per dokumen memuat
bagian **Halaman Bergrafik/Visual** dengan tautan langsung ke gambar halaman di
`storage/diff/<slug>/pNNN.png`, sehingga isi infografis diperiksa secara visual, bukan
dipaksa menjadi teks.

Dua lapis hasil yang kini dipakai:
- `storage/extracted/` — **canonical verbatim**, sumber metrik & verdict (tidak disentuh).
- `storage/normalized/` — **tampilan readable**, yang ditautkan `INDEX.md` dan dipakai indeks
  per dokumen untuk daftar bagian.

## Perbaikan engine (point 1)

Empat cacat yang ditemukan di skill `universal-document-extractor` sudah diperbaiki di
sumbernya (bukan cuma workaround proyek): gate diukur dengan teks asli, jalur OCR RunPod
menggunakan API yang benar + endpoint dari env + error tidak senyap, penanda batas halaman
PDF, dan deteksi halaman gambar tanpa layer teks. Rincian dan bukti regresi ada di
[`storage/reports/engine-fixes-registry.md`](storage/reports/engine-fixes-registry.md).
Akibatnya `gate_engine` kini 99,46–99,99 (≈ ukuran independen), bukan 100,0 yang menyesatkan;
ambang PASS ≥90 tidak berubah.

## Status vision (fase 5)

`scripts/vision_gaps.py` berjalan pada endpoint RunPod `frmiqlq61uic54` (vLLM
`qwen/qwen2.5-vl-7b-instruct`) dan **berhasil 5/5** halaman yang OCR-nya lemah.

Temuan operasional yang penting:

- Path OpenAI-compatible (`/openai/v1/chat/completions`) pada endpoint ini selalu
  **502**, sedangkan job API (`/run` + `/status`) berjalan. Karena itu skrip memakai
  `--mode job` sebagai default.
- Endpoint memakai **`RUNPOD_VLLM_API_KEY`**; key RunPod lain (`RUNPOD_API_KEY`,
  `RUNPOD_HEAVY_OCR_API_KEY`, dst.) dijawab **403** untuk endpoint ini.
- Model 7B ini punya **context 4096 token**. Citra 200 dpi (A4) memakan ~5.176 token
  dan ditolak vLLM (`Input length exceeds maximum context length`), sehingga citra
  diperkecil ke `--max-side 1200` (~2.500 token) sebelum dikirim.
- Cold start worker ~220 detik; gunakan `--timeout 420` atau lebih.

Rerun bila perlu:

```bash
$V scripts/vision_gaps.py --endpoint frmiqlq61uic54 --force --timeout 420
$V scripts/fidelity_checks.py && $V scripts/build_index.py && $V scripts/verify_output.py
```

## Sesi L14: Audit Visual Manual & Perumusan Engine Insights (TASK-288)

Pada sesi L14, dilakukan audit visual manual berdampingan (*side-by-side*) terhadap seluruh 199 halaman berstatus warning/anomali pada 17 bahan paparan revisi UU 23/2014, menggunakan visualizer interaktif `storage/diff/*.html`.

### Ringkasan Disposisi Resmi:
- **Total Halaman Terverifikasi:** 199 halaman (100% tuntas)
- **`VERIFIED_INTENDED`:** 196 halaman (98,5%) — tata letak wajar, nomor regulasi/pasal, teks verbatim akurat
- **`WAIVER_JUSTIFIED`:** 9 halaman (4,5%) — teks angka berada di dalam citra raster/grafik (mis. kliping koran, screenshot SIPD, grafik BKPM)
- **`ACTION_EXTRACTION_GAP`:** 2 halaman (1,0%) — bagan candi Slide 5 & raster 4 kotak Slide 11 pada `diskusi-kemendagri`
- **`ACTION_CARD_ERRATA`:** 6 halaman (3,0%) — pergeseran indeks kartu L3 (Slide 9 vs 10 FITRA) dan ringkasan sintetis non-literal

### Artefak Hasil Audit:
- Data Terstruktur: [`storage/reports/manual-visual-audit.json`](storage/reports/manual-visual-audit.json)
- Laporan Naratif Komprehensif & 11 Engine Insights: [`storage/reports/manual-visual-audit.md`](storage/reports/manual-visual-audit.md)
- Laporan Status Sesi: [`../../tasks/05_status_reports/TASK-288-status.md`](../../tasks/05_status_reports/TASK-288-status.md)

## Catatan integritas

Berkas sumber berada di luar repo (`/mnt/c/Users/aseps/Downloads/...`). Selama pengerjaan
diakses lewat symlink `workspace/bahan-paparan-uu23`; symlink itu sudah dihapus, sehingga
skrip kini memakai `sumber.real_path` di `project.json` sebagai fallback. Tidak ada salinan
bahan di dalam proyek; yang disimpan hanyalah `sha256` sehingga hasil ekstraksi selalu bisa
ditelusuri ke berkas asalnya.
