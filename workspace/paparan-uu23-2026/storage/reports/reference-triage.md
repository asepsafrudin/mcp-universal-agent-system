# Triase Rujukan Hukum — Hasil & Keputusan

**Dibuat:** 2026-10-24
**Basis:** `storage/reports/reference-validation.json`, 564 sitasi dari 17 dokumen + 231 kartu
**Status:** triase selesai; sisa temuan adalah celah cakupan/konteks, bukan ERROR

---

## 1. Ringkasan Sebelum → Sesudah

| Metrik | Awal | Setelah triase | Setelah aturan konteks |
| :--- | ---: | ---: | ---: |
| ERROR | 3 | 0 | **0** |
| WARNING | 189 | 163 | **146** |
| INFO errata | 4 | 5 | **5** |
| Hukum belum terdaftar | 37 | 12 | **12** |
| Rujukan ambigu | 45 | 33 | **1** |
| Pasal belum dapat divalidasi | 10 | 11 | **11** |

Tidak ada ERROR tersisa. Kenaikan “pasal belum dapat divalidasi” terjadi karena
`UU 22/2014` kini dikenali sebagai hukum (katalog) tetapi teks pasalnya belum diindeks —
status yang lebih jujur daripada “hukum tidak dikenal”.

## 2. Tindakan yang Sudah Dilakukan

1. **Atribusi daftar pencabutan** — paragraf dengan tepat dua hukum dan frasa “dicabut”,
   di mana hukum target berada setelah daftar pasal, kini diatribusikan ke hukum target.
   - 12 rujukan di *Bahan Sekretaris* hlm 13 berubah dari `RUJUKAN_AMBIGU` menjadi
     `PASAL_DICABUT` / `PASAL_SEBAGIAN_DICABUT` yang presisi.
2. **Errata kartu** — `ERR-002` mengoreksi “Tahun Undang-Undang Nomor 2 Tahun 2022” menjadi
   “Tahun Perppu Nomor 2 Tahun 2022” pada kartu *Evaluasi* hlm 8.
3. **Katalog override** — 5 hukum diverifikasi ke BPK dan dicatat sebagai katalog
   (bukan pasal-level): `UU 32/2004`, `UU 22/1999`, `UU 17/2019`, `UU 3/2020`,
   `UU 22/2014`. Ini menghapus 25 peringatan “tidak terdaftar”.
4. **Errata Pasal 68** — `ERR-001` mengoreksi “Pasal 68 Perpres 141/2024” menjadi
   “Pasal 68 Permenko Polkam 6/2024”; Permenko 6/2024 (355 pasal) masuk registry.
5. **Aturan konteks tabel/kartu** (`storage/legal/context-rules.json`):
   - `evaluasi` hlm 3: peta pasal kolom kiri → UU 12/2011, kolom kanan → UU 23/2014 (16 rujukan).
   - `bahan-sekretaris` hlm 13: default UU 23/2014 untuk kartu (12 rujukan).
   - `pengantar` hlm 4: default UU 23/2014 untuk kartu (2 rujukan).
   - `bahan-dir` hlm 8: Pasal 252/260 → UU 23/2014; Pasal 292A sengaja dibiarkan ambigu
     karena merupakan pasal sisipan UU 6/2023 yang tidak ada di naskah asli.
   Hasil: ambiguitas 33 → **1**.

## 3. Hukum yang Masih Belum Terdaftar (12)

| Hukum | Jumlah | Klasifikasi | Keputusan |
| :--- | ---: | :--- | :--- |
| Perppu 2/2014 | 1 | Relevan (perubahan UU 23/2014) | Tambah katalog bila metadata BPK terverifikasi |
| UU 25/1999 | 1 | Relevan (perimbangan keuangan) | Tambah katalog |
| UU 20/2023 | 1 | Relevan (ASN) | Tambah katalog |
| UU 3/2024 | 1 | Relevan (Desa) | Tambah katalog |
| UU 6/2014 | 1 | Relevan (Desa) | Tambah katalog |
| UU 1/1945 | 1 | Historis | Cukup WARNING; jangan diprioritaskan |
| UU 2/1948 | 1 | Historis | Cukup WARNING |
| UU 5/1974 | 1 | Historis | Cukup WARNING |
| UU 18/1965 | 1 | Historis | Cukup WARNING |
| UU 1/1957 | 1 | Historis | Cukup WARNING |
| UU 8/2005 | 1 | Historis (penetapan Perppu 3/2005) | Cukup WARNING |
| UU 12/2008 | 1 | Historis (perubahan UU 32/2004) | Cukup WARNING |

Catatan: WARNING `HUKUM_TIDAK_TERDAFTAR` berarti **belum terverifikasi**, bukan invalid.
Jangan menambah entri tanpa judul/URL resmi yang dapat dipertanggungjawabkan.

## 4. Rujukan Ambigu yang Tersisa (1)

| Sumber | Jumlah | Penyebab | Keputusan |
| :--- | ---: | :--- | :--- |
| `bahan-dir-perencanaan-...` hlm 8 | 1 | `Pasal 292A` adalah pasal sisipan UU 6/2023, tidak ada di naskah asli UU 23/2014 | Biarkan WARNING; validasi setelah UU 6/2023 diimpor pasal-level |

Rujukan ambigu lain sudah diselesaikan: 16 tabel perbandingan (`evaluasi` hlm 3),
12 kartu (`bahan-sekretaris` hlm 13), 2 kartu (`pengantar` hlm 4), dan 2 pasal tabel
amandemen (`bahan-dir` hlm 8). Tidak ada lagi ambiguitas pada halaman sumber
*Bahan Sekretaris* hlm 13.

## 5. Pasal Belum Dapat Divalidasi (11)

| Hukum | Jumlah | Tindakan |
| :--- | ---: | :--- |
| Perppu 2/2022 | 5 | Tambah `UU 6/2023` pasal-level (PDF lokal) atau alias Perppu→UU 6/2023 |
| UU 1/2026 | 5 | Tambah `UU 1/2026` pasal-level (PDF lokal 337869) |
| UU 9/2015 | 1 | Tambah `UU 9/2015` pasal-level (PDF lokal 38209) |

## 6. Keputusan & Backlog

**Selesai pada triase ini:**
- 0 ERROR; 12 halaman pencabutan presisi; 1 false label kartu dikoreksi; 5 hukum masuk katalog.

**Backlog (fase lanjut TASK-276):**
1. Parser tabel/kolom untuk `evaluasi` hlm 3 dan `bahan-dir` hlm 8.
2. Default-law per kartu (terutama kartu ringkasan) untuk menekan ambigu model.
3. Tambah pasal-level `UU 6/2023`, `UU 1/2026`, `UU 9/2015` (PDF sudah lokal).
4. Tambah katalog `Perppu 2/2014`, `UU 25/1999`, `UU 20/2023`, `UU 3/2024`, `UU 6/2014`
   setelah metadata resmi diverifikasi.
5. Integrasi penuh `legal_citations` ke L3 (`check_text`) setelah parser tabel stabil.

## 7. Cara Mengulang

```bash
cd /home/aseps/MCP
make reference-check
```

Laporan mesin: `storage/reports/reference-validation.{md,json}`.
Errata: `storage/legal/errata.json`.

---

## 8. Langkah A — konteks halaman (2026-10-24)

Tujuan: menekan `RUJUKAN_TANPA_KONTEKS` hanya pada halaman yang konteks hukumnya
jelas; tidak ada halaman yang diberi default berdasarkan tebakan.

### Hasil

| Metrik | Sebelum Langkah A | Sesudah Langkah A |
| :--- | ---: | ---: |
| Temuan total | 136 | **54** |
| ERROR | 0 | **0** |
| WARNING | 129 | **47** |
| INFO | 7 | **7** |
| `RUJUKAN_TANPA_KONTEKS` | 90 | **2** |
| Sitasi terpindai | 564 | 564 |

### Hukum yang ditetapkan per halaman

| Dokumen (hlm) | Default | Dasar |
| :--- | :--- | :--- |
| `pengantar-diskusi-uu-23` 5 (+kartu) | `UU-23-2014` | Halaman “Peta UU 23/2014 (27 Bab dan 411 Pasal)” |
| `evaluasi-uu-23-tahun-2014` 4, 6, 7 (+kartu) | `UU-23-2014` | Perbandingan UU PPP vs UU Pemda; Pasal 240–245 |
| `evaluasi-uu-23-tahun-2014` 9 (+kartu) | `UU-12-2011` | Halaman Naskah Akademik: Pasal 1 angka 11, 43, 56, 63 |
| `bahan-dir-perencanaan-…` 9 (+kartu) | `UU-23-2014` | Tabel putusan MA/MK atas pasal UU 23/2014 |
| `fgd-revisi-uu-23-2014-copy` 29, 35, 36, 45, 48, 49 (+kartu) | `UU-23-2014` | Materi FGD; hlm 35 menulis “Pasal 10 dan 19 UU/23” |
| `rekomendasi-penataan-…` 5, 6, 7, 14, 27 (+kartu) | `UUD-1945` | Pasal 18 dan Pasal 4 adalah UUD 1945, bukan UU 23/2014 |
| `rekomendasi-penataan-…` 28, 29 | `UU-23-2014` | Pasal 58, 61, 67, 68 UU 23/2014 |
| `revisi-peningkatan-kapasitas-…` 10, 12 (+kartu) | `UUD-1945` | Kutipan BAB VI Pasal 18 dan BAB III Pasal 4 UUD 1945 |
| `revisi-strategi-…` 4 (+kartu) | `UUD-1945` | Kutipan BAB VI Pasal 18 UUD 1945 |

**Koreksi terhadap dugaan handoff.** Handoff menduga `rekomendasi-*` dan
`revisi-*` memakai default `UU-23-2014`. Pemeriksaan naskah menunjukkan
Pasal 18/4 pada halaman tersebut adalah **UUD 1945** (berjudul “BAB VI Pemerintah
Daerah”/“BAB III Kekuasaan Pemerintahan Negara”, bertanda `**)` sebagai catatan
perubahan). Memberi default `UU-23-2014` akan lolos tanpa temuan karena UU 23/2014
juga punya Pasal 18 dan Pasal 4 — hasil “bersih” yang menyesatkan. Karena itu mesin
diperluas: `default_law`/`pasal_map` bernilai `UUD-1945` kini memakai resolver
konstitusional (`PASAL_UUD_TIDAK_ADA`), bukan resolver UU.

### Sisa 2 `RUJUKAN_TANPA_KONTEKS` (sengaja)

- `revisi-peningkatan-kapasitas-…` hlm 25 dan `revisi-strategi-…` hlm 8.
- Keduanya menampilkan label “Pasal 22” di bawah daftar urusan pemerintahan
  (isi daftar berasal dari Pasal 11–14 UU 23/2014). Label tidak cocok dengan isi,
  jadi tidak ada default yang jujur dapat diterapkan.
- Bukti tambahan: pada PDF sumber, blok teks “Pasal 22” berada di kaki halaman
  `(675.8, 518.7)–(734.1, 537.1)` — tepat di samping nomor halaman, bukan bagian
  isi slide. Ini catatan kaki penyusun, bukan rujukan yang dapat dipetakan tanpa
  menebak. Rujukan ke Pasal 22 UU 23/2014 juga tidak cocok: pasal itu mengatur
  Tugas Pembantuan, bukan daftar urusan.

### Catatan granularitas

Tiga WARNING `PASAL_SEBAGIAN_DICABUT` untuk rujukan “Pasal 1”
(`fgd` hlm 29, 45; kartu `pengantar` hlm 5) berasal dari UU 1/2022 yang mencabut
**Pasal 1 angka 30, 38, dan 47–49**, bukan seluruh Pasal 1. Peringatan ini benar
secara pasal tetapi terlalu kasar; presisi cakupan ditangani pada §9 (Langkah C).

### Tindak lanjut sesi yang sama

1. `pasal_map` `18A`/`18B` → `UUD-1945` untuk `pengantar` hlm 2 (halaman “Amanat
   UUD 1945”). Dua warning warisan UU 23/2014 hilang: 54 → **52** temuan.
2. Span sitasi di `validate_text` kini absolut per halaman/kartu, bukan relatif
   paragraf; `snippet` laporan menunjuk kutipan yang benar.

Hasil akhir: **564 sitasi, 52 temuan (0 ERROR, 45 WARNING, 7 INFO)**; `pytest` 139 passed.

### Verifikasi

- `pytest tests -q` → **139 passed** (3 tes baru: default UUD mengenali pasal yang
  ada; pasal UUD yang tidak ada menjadi WARNING
  `PASAL_UUD_TIDAK_ADA_KONTEKS_DIINFERENSI` bila berasal dari default, sedangkan
  rujukan eksplisit tetap ERROR; span sitasi absolut per halaman).
- `make reference-check` → 564 sitasi, 52 temuan (0 ERROR, 45 WARNING, 7 INFO).
  (Angka terkini setelah Langkah C ada di §9.)

---

## 9. Langkah C — validasi ayat & cakupan pencabutan (2026-10-24)

### Yang ditambahkan ke mesin

1. **Cakupan pencabutan dihormati.** `revocation_status` menerima `ayat`, `huruf`,
   dan `angka`. Klausa `cakupan` di registry (mis. “ayat (2) huruf a angka 1 sampai
   dengan angka 4”) dicocokkan dengan rujukan: rujukan ke bagian yang tidak tercabut
   tidak lagi diberi `PASAL_SEBAGIAN_DICABUT`.
2. **Pesan menyebut cakupan.** Peringatan pencabutan sebagian kini menuliskan
   cakupannya, mis. “Pasal 1 … SEBAGIAN (cakupan: angka 30; angka 38; angka 47
   sampai dengan angka 49)”.
3. **Validasi ayat.** `AYAT_TIDAK_ADA` (WARNING) muncul bila ayat yang dirujuk
   melebihi ayat terakhir pada teks pasal registry. Sengaja WARNING, bukan ERROR,
   karena teks pasal bisa belum lengkap akibat ekstraksi.
4. **Parser `ayat N` tanpa tanda kurung.** “Pasal 1 ayat 8” kini terbaca sebagai
   ayat 8, bukan rujukan pasal generik.

### Dampak pada korpus

| Metrik | Sebelum C | Sesudah C |
| :--- | ---: | ---: |
| Temuan | 52 | **50** |
| WARNING | 45 | **43** |
| ERROR | 0 | **0** |
| `AYAT_TIDAK_ADA` | — | **0** |

- Dua warning hilang: “Pasal 1 ayat 8” (fgd hlm 29) dan “Pasal 1 ayat 9”
  (fgd hlm 45) bukan bagian yang dicabut UU 1/2022.
- Empat belas `PASAL_SEBAGIAN_DICABUT` yang tersisa semuanya rujukan generik
  (“Pasal 1”, “pasal l”, “Pasal 285”, “Pasal 245”) — tetap WARNING karena bagian
  tertentu memang dicabut dan rujukan tidak menyebut bagian mana.
- Tidak ada rujukan pada korpus yang memicu `AYAT_TIDAK_ADA`; satu-satunya rujukan
  ber-ayat (Pasal 285 ayat (2) huruf a angka 1) valid.

### Verifikasi

- `pytest tests -q` → **143 passed** (2 tes baru: ayat di luar teks pasal;
  cakupan pencabutan menghormati `angka`).
- L3 `--merge-only`: 231/231 kartu, 252 temuan (tidak berubah).
- `make reference-check` → 564 sitasi, 50 temuan (0 ERROR, 43 WARNING, 7 INFO).

---

## 10. Langkah D — graf relasi & default per dokumen (2026-10-24)

### Yang ditambahkan

1. **`references/relations.json`** — edge antar-hukum dengan provenance:
   - `amends`: UU 2/2015, UU 9/2015, UU 6/2023, UU 1/2026 → UU 23/2014, masing-masing
     dengan daftar pasal dan rujukan “bahan-dir hlm 8 baris 1–4”.
   - `alias_of`: Perppu 2/2014 → UU 2/2015; Perppu 2/2022 → UU 6/2023.
2. **Registry `relations`** — `{sumber, edges, by_law}`. `revokes` diturunkan dari
   `revocations` tiap hukum, edge sisipan digabung dari `insertions`, dan inverse
   (`amended_by`, `revoked_by`, `aliases`) dibangun otomatis. Skema registry diperluas.
3. **Pesan temuan menyebut pelaku** — “Pasal 245 … berstatus SEBAGIAN — dicabut oleh
   UU-1-2022 Pasal 189 ayat (1) (cakupan: …)”.
4. **Default per dokumen** — `context_for` kini memilih aturan paling spesifik:
   aturan ber-`pages` mengalahkan aturan tingkat dokumen, tanpa bergantung urutan berkas.
5. **Katalog override** — sudah tuntas pada sesi sebelumnya (552 entri; 11 override).
   Tujuh hukum historis (UU 1/1945, 2/1948, 5/1974, 18/1965, 1/1957, 8/2005, 12/2008)
   sengaja tetap tanpa entri sampai metadata resmi tersedia.

### Hasil

- Graf: **12 edge** — 4 `amends`, 2 `alias_of`, 6 `revokes` turunan.
- `relations.by_law["UU-23-2014"]`: `revoked_by` UU 1/2022, `amended_by` UU 1/2026,
  UU 2/2015, UU 6/2023, UU 9/2015.
- Temuan tetap **50** (0 ERROR, 43 WARNING, 7 INFO); L3 252 temuan; `pytest` **146 passed**.
- Relasi `amends` sengaja **tidak** menghasilkan temuan: pasal yang diubah tidak
  disamakan dengan pasal yang dicabut.

### Sisa untuk fase lanjutan

- Impor pasal-level UU 6/2023, UU 1/2026, UU 9/2015 (Langkah F) agar `alias_of` dan
  `amends` bisa dipakai memvalidasi pasal, bukan hanya keterangan.
- Parser tabel/kolom generik (Fase 2b) bila ada dokumen baru.

---

## 11. Langkah E — kualitas kartu L3 (2026-10-24)

Prinsip: jangan mengarang dan jangan mengklaim verbatim. Perbaikan dilakukan
deterministik; tidak ada model dipanggil ulang.

### Tiga lapis penanganan kutipan

1. **Normalisasi bertingkat** (`semantic_lib.quote_is_verbatim`): ketat → tipografi
   (NFKC, tanda hubung, kutip, soft hyphen) → abaikan penanda markdown/HTML
   (`**`, `#`, `<span>`, `<br>`). Kata tidak diubah.
2. **Perbaikan otomatis** (`repair_quotes`): bila kemiripan dengan kalimat halaman
   ≥ **0.95**, tanpa artefak tabel/markdown, dan panjang kandidat 70–140% kutipan
   asli, kutipan diganti dengan kalimat verbatim dari halaman. Kutipan asli dicatat
   di `kutipan_perbaikan` (asli, verbatim, kemiripan) — dapat diaudit. Pemecah
   kalimat tidak memotong pada singkatan seperti “No.” atau “hal.”.
3. **Parafrase dipisahkan**: kutipan yang tidak dapat diperbaiki dipindahkan ke
   `parafrase` beserta INFO `KUTIPAN_PARAFRASE`; tidak dihapus dan tidak diklaim
   verbatim. Proses ini konvergen: parafrase yang ternyata ada di halaman
   dipromosikan kembali pada `--merge-only` berikutnya.

Status per kartu (`status_verifikasi`): `draft` bila masih ada ERROR/WARNING **atau**
kutipan parafrase; `terverifikasi` hanya bila tidak ada satu pun.

### Hasil

| Metrik | Sebelum E | Sesudah E |
| :--- | ---: | ---: |
| ERROR | 159 | **0** |
| WARNING | 90 | **90** |
| INFO | 3 | **94** |
| Kutipan verbatim | 317 | **382** |
| Perbaikan otomatis | 0 | **14** |
| Parafrase | 0 | **91** |
| Kartu terverifikasi / draft | — | **157 / 74** |

- 94 INFO = 91 `KUTIPAN_PARAFRASE` (satu per parafrase) + 3 `ERRATA_TERKOREKSI`.
- 90 WARNING yang tersisa: **71 angka** model yang tidak ada di halaman dan
  **19 temuan hukum** (pencabutan/rujukan). Angka tidak dapat diperbaiki
  deterministik tanpa mengubah makna; kartu terkait berstatus `draft`.
- Empat perbaikan otomatis pada percobaan pertama dibatalkan saat evaluasi ulang:
  satu terpotong pada “No.” (kini parafrase) dan tiga tidak lolos batas panjang
  baru. Tidak ada kutipan yang diklaim verbatim padahal tidak.
- Sitasi L0/L3 **564** (parafrase ikut dipindai, tidak ada duplikasi ganda);
  menjadi **565** setelah Fase 2b (§12).

### Verifikasi

- `pytest tests -q` → **151 passed** (5 tes baru: kutipan ber-markdown, perbaikan
  ≥0.95, parafrase + INFO, idempotensi perbaikan, status draft bila parafrase).
- `run_semantic.py --merge-only` dijalankan dua kali → hasil identik:
  231/231 kartu, **184 temuan**, 14 perbaikan, 382 kutipan, 91 parafrase.
- `make reference-check` → 564 sitasi, 50 temuan (0 ERROR, 43 WARNING, 7 INFO).

---

## 12. Fase 2b — parser tabel/kolom generik (2026-10-24)

Tujuan: atribusi hukum pada tabel/kolom tidak lagi bergantung pada peta manual
per halaman; `context-rules.json` hanya untuk pengecualian.

### Yang ditambahkan

1. **`legal_tables.py`** (skill):
   - **Tabel dua kolom** — header kolom memuat satu hukum → pasal di kolom itu
     dipetakan ke hukum header.
   - **Tabel amandemen** — kolom “Perubahan”/“Ketentuan”; target diambil dari
     “... Atas UU ...” pada sel hukum, atau hukum yang disebut di sel target.
     Baris tanpa target memakai target dominan tabel (hanya bila dominan tunggal).
   - **Blok daftar paralel** — beberapa header hukum diikuti run bernomor 1..N
     yang berulang; jumlah run harus sama dengan jumlah hukum.
   - Hanya hukum `PASAL_LEVEL` yang dipakai; pasal yang muncul di lebih dari satu
     hukum dibuang (ambigu).
2. **Integrasi** — `scan_text` menggabungkan peta struktural dengan
   `context-rules`; aturan manual **menang** sebagai override.
3. **Normalisasi rujukan** — `REF_RE` menerima varian OCR “Undang- Undang”
   (hyphen + spasi), dan `normalize_jenis` menormalkannya.

### Bukti

- Parser memetakan **2 halaman** yang sebelumnya manual:
  `bahan-dir… hlm 8` (17 pasal, tabel amandemen) dan `evaluasi… hlm 3`
  (16 pasal, daftar paralel). `evaluasi… hlm 8` ternyata teks datar, bukan tabel,
  sehingga diselesaikan lewat toleransi OCR + satu override.
- Tiga `pasal_map` manual dihapus (evaluasi hlm 3, evaluasi hlm 8, bahan-dir hlm 8);
  satu override dipertahankan: kartu `evaluasi` hlm 8 → `Pasal 251` = UU 23/2014
  (kartu menyebut Perppu 2/2022, sedangkan pasalnya milik UU 23/2014).
- Diff temuan terhadap commit baseline: **0 hilang, 0 baru** (50 temuan,
  0 ERROR, 43 WARNING, 7 INFO).
- Sitasi **564 → 565**: satu rujukan “Undang- Undang Nomor 23 Tahun 2014”
  (evaluasi hlm 8) yang sebelumnya tidak terbaca kini dikenali.

### Verifikasi

- `pytest tests -q` → **159 passed** (8 tes tabel/daftar + 1 tes varian OCR).
- `make reference-check` → 565 sitasi, 50 temuan (0 ERROR, 43 WARNING, 7 INFO).

---

## 13. Langkah F — impor UU 15/2019 & UU 13/2022 (2026-10-24)

### Sumber & spec

- BPK 121716 (UU 15/2019, 20 hlm) dan BPK 212810 (UU 13/2022, 63 hlm) disalin dari
  katalog resmi ke `storage/raw_documents/legal/`; `sources.json` mencatat sha256,
  halaman, dan URL detail.
- Keduanya **UU perubahan**: batang tubuh hanya Pasal I dan Pasal II. Pasal bernomor
  di dalam Pasal I adalah kutipan UU 12/2011 yang diubah, bukan pasal UU perubahan.
- Karena itu `heading_pattern` kedua spec dibatasi ke angka Romawi
  (`^(?:pasal)\s+([IVXLC]+)\s*$`), dan `expectations.pasal_count` = **2**.

### Perbaikan mesin

- `parse_law_markdown` kini benar-benar memakai `heading_pattern` dan `stop_markers`
  dari spec (sebelumnya kedua field itu hanya konfigurasi mati). Perilaku lama tetap
  sebagai default bila field tidak diisi.

### Hasil

- Registry: **8 hukum** pasal-level; `UU-15-2019` 2 pasal, `UU-13-2022` 2 pasal,
  `missing_numeric` kosong, Penjelasan tidak bocor (`body_stop_line` 527/613).
- `coverage.missing_texts` **kosong**.
- Graf relasi bertambah 2 edge `amends` → **14 edge**;
  `UU-12-2011.amended_by = [UU-13-2022, UU-15-2019]`.
- `verify_output.py` memeriksa pasal I–II dan entri `sources.json` kedua UU.
- Pemindaian rujukan tidak berubah: **565 sitasi, 50 temuan** (tidak ada dokumen
  yang mengutip kedua UU itu).

### Verifikasi

- `pytest tests -q` → **160 passed** (1 tes pola Romawi: kutipan “Pasal 9” tidak
  dihitung sebagai pasal UU perubahan).
- `make legal-registry-check` → spec=8, registry, sources, tests, `verify_output` lolos.

---

## 14. Review angka kartu L3 (2026-10-24)

Tindak lanjut pasca-Langkah G: angka model adalah sisa risiko kualitas terbesar
(sebelumnya 71 WARNING, 74 kartu draft).

### Perbaikan verifier (deterministik)

1. `NUMBER_RE` kini menangkap angka **5+ digit**; sebelumnya `42.000` terbaca `4200`.
2. Angka di dalam **URL** diabaikan (`print.kompas.com/baca/2015/11/09`).
3. **Rujukan hukum** (`UU 23/2014`, `Pasal 158`) tidak dihitung sebagai angka data
   pada kartu; halaman tetap permisif agar tahun yang hanya muncul di rujukan hukum
   tidak hilang dari daftar angka yang sah.

Ketiga perbaikan menurunkan WARNING angka **71 → 48** tanpa menghapus temuan nyata.

### Antrean review

- `scripts/build_number_review.py` → `storage/reports/review-angka-l3.md`.
- 48 baris: **2** `desimal_geser` (dugaan koma bergeser), **9** `tahun`,
  **37** `perlu_review`.
- Antrean **tidak** mengubah kartu; setiap baris harus diputuskan: koreksi angka,
  tandai turunan/hitungan, atau pindahkan ke `anomali`.

### Status L3 setelah perbaikan

| Metrik | Sebelum | Sesudah |
| :--- | ---: | ---: |
| Temuan | 184 | **161** |
| ERROR | 0 | **0** |
| WARNING | 90 | **67** |
| INFO | 94 | **94** |
| Kartu terverifikasi / draft | 157 / 74 | **161 / 70** |

Sisa 37 baris `perlu_review` adalah pekerjaan peninjauan manual, bukan cacat mesin.

### Verifikasi

- `pytest tests -q` → **162 passed** (2 tes baru: angka 5 digit/URL, rujukan hukum).
- `run_semantic.py --merge-only` → 231/231 kartu, **161 temuan**.

