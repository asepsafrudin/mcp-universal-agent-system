# Rencana Audit Visual Pra-Ekstraksi (Raster/OCR)

Status: **rencana, belum diimplementasikan**. Dokumen ini menyimpan usulan
prapemrosesan citra dan audit kelayakan visual sebelum ekstraksi, beserta koreksi
teknis dan batasannya pada korpus paparan UU 23/2014.

## 1. Konteks korpus (basis keputusan)

| Ukuran | Nilai |
| :--- | ---: |
| Halaman total | 311 |
| Halaman dengan layer teks vektor | 291 |
| Halaman tanpa layer teks | 20 |
| Halaman tanpa teks yang sudah punya OCR | 20 |
| Halaman tanpa teks yang sudah punya vision | 5 |
| Halaman mengandung `embedded_scan` | 43 |
| Halaman dengan baris < 7 pt | 2 |
| Halaman dengan median font < 9 pt | 1 |
| Halaman dengan figure/gambar | 155 |

Konsekuensi: ekstraksi teks dan geometri pada 291 halaman berasal dari objek PDF
vektor, bukan piksel. Prapemrosesan citra **tidak mengubah teks maupun bbox** pada
halaman-halaman itu, sehingga tidak menyelesaikan halaman FAIL pada renderer
template (masalah klasifikasi layout, bukan ketajaman citra).

## 2. Prinsip

1. Prapemrosesan citra hanya untuk jalur **raster/OCR**, bukan jalur vektor.
2. Sumber tidak pernah diubah. Turunan disimpan terpisah dengan parameter + sha256.
3. Setiap klaim peningkatan harus dibuktikan A/B (OCR sebelum vs sesudah) dengan
   gerbang multiset token dan confidence, bukan penilaian visual semata.
4. Audit visual bersifat **report-only**; tidak ada kontrol manual di antarmuka.

## 3. Pipeline yang diusulkan (dengan koreksi)

### 3.1 Render high-DPI
- Target 300 DPI untuk halaman yang ditandai, bukan seluruh korpus.
- Slide 960x540 pt pada 300 DPI = 4000x2250 px; A4 = 2480x3508 px.
- Batasi lebar efektif ~3000–3500 px untuk OCR/vision, lalu tile bila lebih besar.
- Simpan: `dpi`, ukuran piksel, sha256 citra turunan.

### 3.2 Bilateral filter
- **Bukan API Canvas 2D.** Canvas 2D tidak menyediakan bilateral/CLAHE; gunakan
  OpenCV (`cv2.bilateralFilter`, `cv2.createCLAHE`), WebGL shader, atau WASM.
- Parameter awal: `d=5`, `sigmaColor=30`, `sigmaSpace=5`.
- Hanya untuk halaman hasil pindai; render vektor bersih justru kehilangan
  ketajaman anti-aliasing.

### 3.3 CLAHE
- Terapkan pada kanal luminansi (LAB `L`), bukan RGB, agar warna slide tidak bergeser.
- Parameter awal: `tileGridSize=(8,8)`, `clipLimit=2.0`.
- Mask ke area teks bila memungkinkan; latar gelap/merah pada slide dapat
  meningkatkan derau dan menyesatkan model visi.

### 3.4 Provenance
- Turunan: `storage/preprocessed/<slug>/pNNN@{dpi}.png` + sidecar JSON.
- Sidecar memuat parameter, versi algoritme, sha256 sumber dan turunan.
- Dilarang menimpa `storage/raw_documents/` atau berkas sumber.

## 4. Audit kelayakan otomatis (report-only)

Metrik per halaman:
- cakupan layer teks (karakter / 1000 pt^2),
- DPI efektif gambar (piksel gambar / ukuran tampil),
- ukuran font minimum dan proporsi baris < 7 pt,
- rasio kontras teks vs latar (warna span + warna isian),
- kemungkinan pindai (tanpa teks atau gambar penuh halaman),
- rotasi/skew,
- blockiness JPEG dan ketajaman (variance of Laplacian),
- ukuran sel tabel minimum,
- teks di atas gambar.

Verdict yang diusulkan:
`VECTOR_OK` · `IMAGE_ONLY` · `LOW_TEXT` · `TINY_TEXT` · `LOW_CONTRAST` ·
`SCAN_ROTATED`.

Keluaran: `storage/reports/visual-audit.{json,md}`. Tidak ada prapemrosesan pada
tahap ini.

## 5. Tahapan

1. **Fase 1 — audit** (`build_visual_audit.py`): hitung metrik dari PDF vektor,
   hasilkan verdict per halaman. Tanpa mengubah citra.
2. **Fase 2 — prapemrosesan kondisional**: hanya halaman `IMAGE_ONLY`,
   `LOW_CONTRAST`, atau `SCAN_ROTATED`; simpan turunan + parameter + hash.
3. **Fase 3 — A/B OCR**: bandingkan hasil OCR lama vs OCR turunan; gerbang
   multiset token identik/lebih lengkap, confidence tidak turun, dan tidak ada
   teks baru yang tidak ada di sumber.
4. **Fase 4 — evaluasi manfaat**: laporkan halaman yang benar-benar membaik.
   Hentikan pipeline bila tidak ada peningkatan terukur.

## 6. Batasan dan risiko

- Tidak memperbaiki halaman FAIL pada `similarity.md`; itu masalah template dan
  klasifikasi layout.
- CLAHE/bilateral dapat menurunkan kualitas pada render vektor yang bersih.
- 300 DPI seluruh korpus membuang CPU dan memperbesar token visi tanpa manfaat.
- Prapemrosesan menambah satu lapis turunan; tanpa sidecar hash, provenance rusak.

## 7. Keputusan yang menunggu

- Apakah prapemrosesan hanya untuk 20 halaman tanpa teks (semua sudah ber-OCR),
  atau juga 43 halaman ber-`embedded_scan` di dalam halaman vektor.
- Apakah vision dipakai untuk pembacaan diagram (arah panah/hierarki) pada
  halaman `DIAGRAM`/`HIERARCHY` yang masih lemah terdeteksi.
