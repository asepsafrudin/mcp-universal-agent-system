# TASK-294: PageModel v2 — Integrasi Arketipe, Sub-Cell BBox, Kolom, dan Span In-Line (F3)

**Dibuat:** 2026-10-27  
**Status:** COMPLETED  
**Priority:** HIGH  
**Assignee:** TBD  
**Inisiatif:** Pipeline Paparan UU 23/2014 (L15 / F3 — Spatial Model)  
**Terkait:** TASK-290 (epic), TASK-291 (baseline), **TASK-289 (ACTIVE — detektor arketipe infografis)**, TASK-283/285 (PageModel v2), TASK-287 (viewer), TASK-281 (triage)  
**Target artefak:**
- `scripts/layout_model.py` (hanya arketipe pelengkap; detektor utama milik TASK-289)
- `scripts/spatial.py` (`table_payload` baris sel, `column_model`, `conflict_stats`)
- `scripts/pagemodel_v2.py` (`_order_key`, `table_node`)
- `scripts/build_pointers.py` (`resolve_region` → `resolve_span`)
- `scripts/build_diff_triage.py` (penekanan `READING_ORDER` palsu)
- `scripts/build_page_diff_html.py` (render kotak `ESTIMATED`)
- `tests/test_pagemodel_v2.py`, `tests/test_layout_model.py`, `tests/test_build_pointers.py`, `tests/test_page_diff.py`
**Basis path:** relatif ke `workspace/paparan-uu23-2026/`.

---

## 1. Latar Belakang

Empat insight TASK-288 berakar pada **model tata letak yang menganggap semua halaman linear**:

1. **#2 Infographic Layout Awareness** — timeline horizontal, central ribbon, dan kuadran 2×2 dipaksa menjadi urutan kolom sehingga `spatial.conflict_stats()` melaporkan `is_conflict=True`. Bukti: `pengantar-diskusi-uu-23` Slide 2, `bahan-sekretaris` Slide 6, `20260714sdp-iipg` Slide 4. **Deteksi arketipe adalah lingkup TASK-289 (ACTIVE); task ini hanya mengintegrasikan keluarannya.**
2. **#4 Sub-Cell Text Line BBox** — `spatial.table_payload()` hanya menyimpan `{row, col, bbox, text}` per sel (terverifikasi pada `storage/geometry/bahan-sekretaris-29-april-2026.json` baris 1104–1115). Akibatnya teks multi-baris dalam satu sel tidak punya bbox baris dan L4 jatuh ke `NO_REGION`.
3. **#7 Columnar Reading Order** — `pagemodel_v2._order_key()` memakai `(band, y0, x0, rank, id)`. Dalam satu band, dua kolom diselang-seling menurut `y0`, bukan dituntaskan per kolom. `spatial.column_model()` sudah menghitung kolom, tetapi hasilnya belum dipakai PageModel.
4. **#8 In-Line Span BBox** — `build_pointers.resolve_region()` hanya mencocokkan baris utuh; angka pendek di tengah kalimat ditandai `NO_REGION` oleh `is_short_numeric()`. Bukti: hampir seluruh halaman `VERIFIED_INTENDED` dengan `bukti · NO_REGION`.

Task ini memperbaiki model spasial, **bukan** menambah waiver.

---

## 2. Ruang Lingkup

### 2.1 Masuk Lingkup
- Integrasi arketipe non-linear dari TASK-289 + penekanan konflik urutan baca yang sah.
- Urutan baca berbasis kolom pada PageModel v2.
- BBox per baris di dalam sel tabel (hulu: `spatial.table_payload`; hilir: `pagemodel_v2.table_node`).
- Interpolasi bbox span in-line dengan status `ESTIMATED` yang eksplisit.
- Rendering kotak `ESTIMATED` di viewer.
- Uji paritas + versioning PageModel.

### 2.2 Keluar Lingkup
- OCR/vision (TASK-295).
- Perubahan isi kartu L3 (TASK-292).
- Perubahan taksonomi semantik L3 (TASK-293), kecuali kode `READING_ORDER` yang dipicu model spasial.

---

## 3. Desain Teknis

### 3.1 Insight #2 — Integrasi arketipe dari TASK-289 (Subtask 294-A)

**Kepemilikan:** deteksi `HORIZONTAL_TIMELINE`, `MATRIX_2X2`, dan `UNKNOWN_INFOGRAPHIC` adalah lingkup **TASK-289 (ACTIVE)**. Task ini **dilarang** membuat implementasi tandingan; yang dikerjakan hanya integrasi dan penutupan celah.

**Titik ubah (integrasi):**
- `scripts/spatial.py`:
  - `conflict_stats()` menerima `archetype` + `reading_order` dari keluaran `layout_model` TASK-289; jika urutan ekstraksi sesuai arketipe, `is_conflict=False` walaupun ada `switches`.
  - Larang penekanan konflik untuk arketipe non-linear yang terdeteksi dengan bukti.
- `scripts/build_diff_triage.py`:
  - `GEOMETRY_CONFLICT` hanya dipancarkan bila `is_conflict=True` **dan** arketipe bukan non-linear sah.
- `scripts/layout_model.py`:
  - Hanya menambah arketipe yang **belum** dicakup TASK-289 bila bukti audit menuntutnya (`CENTRAL_RIBBON`, `TREE_HIERARCHY` untuk Bagan Candi). Wajib koordinasi dengan pemilik TASK-289 sebelum menambah.

**Uji wajib:**
- Memakai dataset/fixture TASK-289 (`storage/datasets/infographic_benchmarks/`) bila sudah tersedia.
- Timeline horizontal: 5 kotak sejajar → `READING_ORDER` tidak muncul.
- 2 kolom teks biasa: `READING_ORDER` tetap muncul bila urutan ekstraksi menyelang-seling.
- Uji statik: hanya ada satu definisi fungsi detektor per arketipe (tidak ada duplikasi dengan TASK-289).

### 3.2 Insight #7 — Urutan baca per kolom (Subtask 294-B)

**Titik ubah:**
- `scripts/pagemodel_v2.py`:
  - `_order_key(band, column_rank, y0, x0, rank, id)`.
  - `column_rank` diturunkan dari `spatial.column_model()` yang sudah ada; blok selebar halaman dan blok di luar kolom memakai `column_rank=0` sehingga perilaku lama tidak berubah.
  - `band_index_map()` tetap menjadi sumbu utama; kolom hanya memecah urutan **di dalam band**.
- Naikkan `SCHEMA_VERSION` PageModel (mis. `2.1.0`) dan catat ADR baru: “band → column → y → x”.
- Sediakan flag `--legacy-order` di builder untuk perbandingan paritas.

**Uji wajib:**
- Halaman tanpa kolom: hash/urutan identik dengan versi lama.
- Halaman 2 kolom: seluruh blok kolom kiri mendahului kolom kanan dalam band yang sama.
- Halaman dengan header/footer selebar halaman: posisi tetap di atas/bawah.

### 3.3 Insight #4 — BBox baris di dalam sel (Subtask 294-C)

**Titik ubah (hulu):**
- `scripts/spatial.py` → `table_payload(table, words=None)`:
  - Setelah bbox sel didapat, klip kata (`page.get_text("words")`) yang pusatnya berada di dalam bbox sel.
  - Kelompokkan kata per baris berdasarkan `y` (toleransi tinggi baris), urutkan `x`.
  - Tambah `cell["lines"] = [{"bbox": [...], "text": "..."}]`; `cell["bbox"]` dan `cell["text"]` tetap dipertahankan (backward-compatible).
- `scripts/build_geometry.py` memastikan `lines` ikut tersimpan di `storage/geometry/*.json`.

**Titik ubah (hilir):**
- `scripts/pagemodel_v2.py` → `table_node()`:
  - Node `cell` mendapat `children` bertipe `line` dari `cell["lines"]`.
  - `expected_units()` tetap memakai teks sel utuh (tidak berubah) agar paritas terjaga.
- `scripts/build_pointers.py` → `resolve_region()` dapat mengembalikan bbox baris (bukan hanya bbox sel).

**Guardrail:**
- Jika `cell["lines"]` tidak tersedia (geometri lama), perilaku lama dipertahankan dan **tidak** dianggap regresi.
- `NO_REGION` hanya boleh turun bila bbox baris benar-benar ada.

**Uji wajib:**
- Sel 3 baris → 3 node `line` dengan bbox monoton naik.
- Teks sel utuh tetap identik dengan sebelumnya.
- Pointer ke frasa di baris ke-2 sel mengembalikan bbox baris ke-2, bukan bbox sel.

### 3.4 Insight #8 — Interpolasi span in-line (Subtask 294-D)

**Titik ubah:**
- `scripts/build_pointers.py`:
  - Tambah `resolve_span(page, needle, geometry) -> dict | None`:
    1. Cari baris yang memuat `needle` (normalisasi unicode).
    2. Hitung `char_offset` relatif di dalam teks baris.
    3. Estimasi `x0 = line.x0 + (offset / len(line_text)) * line_width`, `x1` berdasarkan panjang needle.
    4. Kembalikan bbox estimasi + `region_level: "SPAN_ESTIMATED"`.
  - `build_record()`: bila `resolve_region()` gagal dan `is_short_numeric(teks)`, coba `resolve_span()` sebelum menjatuhkan status.
  - Status pointer: `ESTIMATED` **bukan** `OK`. `sumber.level = "SPAN_ESTIMATED"`.
- `scripts/build_page_diff_html.py`:
  - Render kotak `ESTIMATED` dengan garis putus-putus + legenda “posisi diperkirakan”.
  - Dilarang menampilkan `ESTIMATED` sebagai bukti presisi penuh.
- `scripts/semantic_resolver.py` tidak boleh mempromosikan `ESTIMATED` menjadi `OK`.

**Guardrail:**
- Interpolasi tidak boleh dipakai untuk teks non-numerik panjang atau kutipan; hanya untuk token pendek.
- Jika baris tidak ditemukan, tetap `NO_REGION` (jangan mengarang bbox).

**Uji wajib:**
- Angka `"2026"` di tengah kalimat → `SPAN_ESTIMATED` dengan bbox di dalam bbox baris.
- Token yang tidak ada → tetap `NO_REGION`.
- `ESTIMATED` tidak pernah muncul sebagai `OK` di laporan pointer.

### 3.5 Paritas & versioning (Subtask 294-E)

- Uji paritas: untuk 17 dokumen, bandingkan PageModel `--legacy-order` vs baru; perbedaan hanya di halaman berkolom/arketipe baru.
- `docs/spec-kontrak-identitas-v2.md` diperbarui (urutan baca + node line dalam sel).
- `storage/pagemodel-v2/schema.json` diperbarui bila ada.

---

## 4. Rencana Kerja Bernomor
 
- [x] **294-A — Integrasi arketipe TASK-289 + penekanan konflik** (`spatial`, `build_diff_triage`; `layout_model` hanya bila ada celah) + uji.
- [x] **294-B — Urutan baca per kolom** (`pagemodel_v2`) + versioning + uji paritas.
- [x] **294-C — BBox baris sel** (`spatial`, `build_geometry`, `pagemodel_v2`, `build_pointers`) + uji.
- [x] **294-D — Interpolasi span** (`build_pointers`, `build_page_diff_html`) + uji.
- [x] **294-E — Dokumentasi kontrak + migrasi viewer**.
- [x] **294-F — Gate baseline** (`audit_regression.py check`) + metrik sebelum/sesudah.

Urutan wajib A → B → C → D karena D memakai resolver region yang diperkaya C.

---

## 5. Acceptance Criteria

- [x] (Wajib) Menjalankan `semantic_analyze_file` sebelum memodifikasi `pagemodel_v2.py`, `spatial.py`, `build_pointers.py`, `build_page_diff_html.py`.
- [x] (Wajib) Tidak mengubah teks L0/L1 dan tidak mengubah isi kartu L3.
- [x] Detektor arketipe tetap satu sumber (TASK-289); TASK-294 tidak menambah definisi duplikat.
- [x] Arketipe non-linear terdeteksi dengan bukti; `READING_ORDER` palsu turun tanpa mematikan deteksi 2 kolom nyata.
- [x] Halaman tanpa kolom menghasilkan urutan PageModel identik dengan versi lama.
- [x] Sel multi-baris memiliki node `line` ber-bbox; teks sel utuh tidak berubah.
- [x] `NO_REGION` untuk frasa di baris sel turun hanya bila bbox baris tersedia.
- [x] Span in-line menghasilkan `SPAN_ESTIMATED`, tidak pernah `OK`.
- [x] Viewer membedakan `ESTIMATED` secara visual dan legendanya jelas.
- [x] `SCHEMA_VERSION` PageModel dinaikkan + ADR urutan baca dicatat.
- [x] `audit_regression.py check` exit 0; tidak ada `NEW_DEFECT_ON_INTENDED`.
- [x] `pytest tests -q` ≥393 passed; `verify_output.py` bersih.

---

## 6. Dependensi

- Depends on: TASK-291 (baseline), **TASK-289 (detektor arketipe, ACTIVE)**, TASK-283/285 (PageModel v2 & enrichment), TASK-287 (viewer).
- Blocks: TASK-291-F (gate akhir), TASK-295-B/C (deteksi area visual memakai arketipe).

---

## 7. Risiko & Mitigasi

| Risiko | Mitigasi |
| :--- | :--- |
| Perubahan urutan baca memecah identitas/hash | `SCHEMA_VERSION` naik; uji paritas `--legacy-order`; hash identitas tidak memuat bbox |
| BBox baris sel salah karena kata melintasi batas sel | Klip berdasarkan pusat kata + toleransi; uji sel gabungan |
| Interpolasi dianggap bukti presisi | Status `ESTIMATED` eksplisit + render putus-putus + larangan promosi |
| Arketipe baru menutupi konflik nyata | Uji negatif 2 kolom; bukti klasifikasi wajib tersimpan |
| Kontrak keluaran TASK-289 berubah saat TASK-294 berjalan | Sepakati bentuk `archetype` + `reading_order` lebih dulu; TASK-294 hanya membaca, tidak menulis detektor |

---

## 8. Non-Tujuan

- Tidak mengubah isi/urutan slide paparan.
- Tidak menambah OCR.
- Tidak mengubah kode taksonomi selain `READING_ORDER`/`CARD_PAGE_MISMATCH` yang relevan.

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
| :--- | :--- | :--- | :--- |
| 2026-10-27 | BACKLOG | agent | Task dibuat sebagai F3 epic TASK-290 |
