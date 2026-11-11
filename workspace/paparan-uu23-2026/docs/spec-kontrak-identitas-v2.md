# Spesifikasi Mengikat: Kontrak Identitas v2 (PageModel & Evaluasi Lintas Versi)

> **Status:** Mengikat (TASK-282 / P0.0c).  
> **Versi:** `node-v2.0.0` / `eval-v1.0.0`.  
> **Bahasa Rujukan:** Bahasa Indonesia.

Dokumen ini mendefinisikan kontrak identitas deterministik untuk elemen tata letak PageModel v2 (`node_id`) dan identitas butir evaluasi lintas versi (`eval_item_key`) sebelum PageModel v2 dibangun. Kontrak ini menjamin stabilitas tautan, keterlacakan bukti, dan resolusi perbandingan antara pointer v1 dan PageModel v2 tanpa ambiguitas identitas.

---

## 1. Identitas Node Tata Letak: `node_id`

`node_id` adalah identitas kanonik dari setiap simpul struktural dalam pohon tata letak PageModel v2.

### 1.1 Rumus Perhitungan
```text
node_id = sha256(source_fingerprint | page | node_type | struct_path)
```
- **Karakter Pemisah:** Tanda pipa vertikal (`|`).
- **Kotak Pembatas (`bbox`):** **DILARANG** dimasukkan ke dalam hash. Hal ini menjaga stabilitas identitas simpul saat pergeseran sub-piksel (misalnya jitter koordinat 0.5 pt atau kalibrasi resolusi rendering) terjadi tanpa mengubah hierarki dokumen.

### 1.2 `source_fingerprint`
- **PDF Asli:** `meta.source.sha256:node-v2.0.0`
- **PPTX:** `meta.converted.pdf_sha256:node-v2.0.0` (merujuk pada hash PDF turunan yang benar-benar diekstraksi). Hash PPTX sumber dicatat secara terpisah sebagai `source_parent` (`meta.source.sha256`).
- **Suffix Versi:** `:node-v2.0.0`.

### 1.3 Jenis Node (`node_type`)
`node_type` dibatasi pada himpunan kanonik berikut:
```text
node_type ∈ {region, block, line, table, row, cell, figure, caption, list_item}
```

### 1.4 Jalur Struktural (`struct_path`)
`struct_path` merepresentasikan posisi simpul dalam hierarki geometri dokumen:
```text
struct_path: page/<role>/<type>/<ordinal>[/<child_type>/<ordinal>...]
```
- **Contoh Valid:**
  - `page/title/0`
  - `page/figure/0`
  - `page/body/1/card/0/table/0/row/3/cell/2`
- **Ordinal:** Indeks 0-based antar-saudara setipe, diurutkan secara deterministik murni berdasarkan geometri:
  - `node-v2.0.0`: `(band_index, y0, x0)`
  - `node-v2.1.0`: `(band_index, column_rank, y0, x0, rank, ident)` — memprioritaskan penyelesaian kolom kiri sebelum kolom kanan dalam band yang sama (TASK-294).
- **Sub-Cell Line Nodes (`node-v2.1.0`):** Simpul `cell` tabel dapat memiliki `children` berjenis `line` jika baris teks terdeteksi ber-bbox di dalam sel (`page/<role>/table/<idx>/row/<r>/cell/<c>/line/<l>`).

### 1.5 Kontrak Stabilitas
- `node_id` bersifat stabil penuh selama pasangan `(source_fingerprint, builder_version)` identik.
- Setiap perubahan pada skema partisi band horizontal, logika segmentasi baris, atau perurutan saudara mengharuskan peningkatan versi minor (`node-v2.1.0`). Indeks lama dibuang dan dibangun ulang dari awal, bukan dimigrasikan diam-diam. Versi `2.1.0` mengadopsi urutan baca berbasis kolom dan node baris di dalam sel tabel (ADR TASK-294).

---

## 2. Identitas Butir Evaluasi: `eval_item_key`

`eval_item_key` adalah identitas deterministik butir data/kutipan/narasi yang memungkinkan pelacakan evolusi butir dari pointer v1 (`storage/pointers/*.jsonl`) ke PageModel v2 (`storage/pagemodel-v2/`).

### 2.1 Rumus Perhitungan
```text
eval_item_key = sha256(eval-v1.0.0 | doc_id | page | field_role | norm_tokens_hash | coarse_grid_cell | occurrence_in_grid)
```
- **Konstanta Versi:** `eval-v1.0.0`.
- **`doc_id`:** Slug dokumen sumber (string).
- **`page`:** Nomor halaman berbasis 1 (integer).

### 2.2 Taksonomi Peran (`field_role`)
Untuk menjembatani perbedaan skema antara representasi v1 (kartu L3) dan v2 (pohon tata letak), digunakan klasifikasi 3 peran kasar:
1. `butir`: data kuantitatif, metrik, nilai tabel (v1: `data[i]`; v2: sel tabel / `cell`).
2. `narasi`: uraian deskriptif, gagasan utama, anomali (v1: `poin[i]`, `inti_pesan`, `judul`, `anomali[i]`; v2: blok paragraf).
3. `kutipan`: verbatim ucapan, kutipan regulasi langsung (v1: `kutipan[i]`; v2: blok kutipan/quote).

> **Catatan:** Sub-tipe detail (`field_role_fine`) seperti `data`, `kutipan`, `poin`, `cell` tetap disimpan sebagai atribut audit terpisah pada indeks, tetapi tidak menjadi pembeda peran kasar pada hash kunci.

### 2.3 Hash Token Ternormalisasi (`norm_tokens_hash`)
Tokenisasi dilakukan secara deterministik dengan mempertahankan integritas data numerik:
1. Normalisasi teks Unicode menggunakan formulasi NFKC.
2. Konversi ke huruf kecil (`lowercase`).
3. Ekstraksi token alfanumerik menggunakan regex `[0-9a-zA-Z\u00c0-\u024f]+` (**DIGIT HARUS DIPERTAHANKAN**).
4. Pembuangan stopword bahasa Indonesia (`common.STOPWORDS`).
5. Pengurutan token secara leksikografis (`sorted`).
6. Penggabungan dengan pembatas Unit Separator (`\x1f`).
7. Pemotongan hash: 16 karakter pertama dari SHA-256 (`sha256[:16]`).

### 2.4 Sel Grid Kasar (`coarse_grid_cell`)
Membedakan kemunculan teks yang sama di lokasi spasial berbeda pada satu halaman tanpa bergantung pada presisi float:
- **Default Grid 4×4:** Menggunakan titik tengah kotak pembatas:
  ```text
  cx = (x0 + x1) / 2
  cy = (y0 + y1) / 2
  col = min(3, max(0, int(cx / width * 4)))
  row = min(3, max(0, int(cy / height * 4)))
  format: "4x4:r{row}c{col}"
  ```
- **Halaman Tanpa Bounding Box (mis. `NO_REGION`):** Diisi dengan string `"NA"`.

### 2.5 Ordinal dalam Grid (`occurrence_in_grid`) & Eskalasi Resolusi
- Dalam sebuah grup homogen `(doc_id, page, field_role, norm_tokens_hash)`, setiap kemunculan diurutkan berdasarkan tuple `(grid, y0, x0, card_path)` (item dengan bbox `None` menggunakan koordinat `(-1, -1)`).
- `occurrence_in_grid` adalah indeks urutan 0-based di dalam sel grid tersebut.
- **Kebijakan Resolusi Tabrakan:** Jika dalam sel grid 4×4 yang sama terdapat ≥2 anggota grup yang memiliki teks dan peran identik, sistem **dieskalasi ke resolusi 6×6** HANYA untuk grup tersebut. Resolusi pencocokan dicatat ke dalam metadata audit agregat.

---

## 3. Matcher Berjenjang (v1 ↔ v2 Lifecycle)

Untuk membedakan status evolusi butir antarversi (misalnya item yang sebelumnya tidak memiliki region pada v1 berhasil ditemukan lokasinya di v2), matcher berjenjang beroperasi dalam 4 pass deterministik:

1. **Pass 1 — `SAME`:** Pencocokan eksak pada `eval_item_key` (halaman, peran, teks, dan sel grid identik).
2. **Pass 2 — `PROMOTED` / `DEMOTED`:** Pencocokan pada tuple basis `(doc_id, page, field_role, norm_tokens_hash)`:
   - Jika v1 memiliki grid `"NA"` dan v2 memiliki sel grid spasial valid $\rightarrow$ status **`PROMOTED`**.
   - Jika v1 memiliki sel grid spasial dan v2 berstatus `"NA"` $\rightarrow$ status **`DEMOTED`**.
   - Menghindari ilusi cacat di mana peningkatan resolusi dibaca sebagai kombinasi palsu `NEW` + `MISSING`.
3. **Pass 3 — `MOVED`:** Pasangan pada halaman dan peran yang sama namun bergeser sel grid spasial.
4. **Pass 4 — `MOVED_PAGE`:** Pasangan dengan token hash yang sama pada dokumen yang sama namun berada pada halaman yang berbeda.
5. **Residual:** Seluruh butir v1 yang tidak terpasangkan menjadi **`MISSING`**; butir v2 yang belum terpasangkan menjadi **`NEW`**.

---

## 4. Catatan Desain P0.3: Kontrak Pencocokan Teks Semantik (Referensi Arsitektur)

> **PENTING:** Bagian ini merupakan spesifikasi perancangan masa depan untuk fase P0.3. **DILARANG DIIMPLEMENTASIKAN** pada TASK-282 (Sesi L9).

Pada fase penyempurnaan resolver (P0.3):
- **Recall Baris:**
  $$\text{recall} = \frac{|\text{token\_needle} \cap \text{token\_line}|}{|\text{token\_needle}|}$$
- **Presisi Baris:**
  $$\text{precision} = \frac{|\text{token\_needle} \cap \text{token\_line}|}{|\text{token\_line}|}$$
- **Ambang Penerimaan Resolusi:**
  Kandidat baris dinyatakan **`OK`** jika:
  1. Lingkup (`scope`) sesuai hierarki dokumen; **DAN**
  2. $\text{recall} \ge \text{ambang\_batas}$; **DAN**
  3. Memenuhi salah satu dari kondisi penguat:
     - Jumlah interseksi token $|\cap| \ge 3$; **ATAU**
     - $\text{precision} \ge 0.6$; **ATAU**
     - Didukung oleh kesesuaian konteks atau koordinat parent container.
