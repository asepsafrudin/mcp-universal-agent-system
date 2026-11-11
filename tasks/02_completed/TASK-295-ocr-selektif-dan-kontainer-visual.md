# TASK-295: Pipeline OCR Selektif & Kontainer Visual — Scan Tempelan, Callout Merah, Dashboard UI (F4)

**Dibuat:** 2026-10-27  
**Status:** COMPLETED  
**Priority:** HIGH  
**Assignee:** TBD  
**Inisiatif:** Pipeline Paparan UU 23/2014 (L15 / F4 — Selective Visual Extraction)  
**Terkait:** TASK-290 (epic), TASK-291 (baseline), TASK-292 (transkripsi manusia), TASK-294 (arketipe PageModel), TASK-288 (audit visual)  
**Target artefak:**
- `scripts/ocr_gaps.py` (mode region-targeted + provenance)
- `scripts/vision_gaps.py` (fallback terkoordinasi)
- `scripts/build_elements.py` (pemicu visual)
- `scripts/detect_callouts.py` (baru: deteksi bingkai merah)
- `scripts/detect_dashboard_tables.py` (baru: deteksi UI dashboard)
- `scripts/common.py` (konstanta tag provenance, tanpa mengubah aturan cakupan)
- `storage/ocr/regions/<slug>.json` (overlay region + bbox + engine + confidence)
- `tests/test_ocr_selection.py`, `tests/test_callout_detect.py`, `tests/test_dashboard_tables.py`
**Basis path:** relatif ke `workspace/paparan-uu23-2026/`.

---

## 1. Latar Belakang

Tiga insight TASK-288 berakar pada **teks yang hanya ada di dalam gambar**:

1. **#3 Selective Dual-Layer OCR** — `ocr_gaps.py` sudah mengisi halaman tanpa layer teks, tetapi bekerja **per halaman** dan menaruh hasil di `## Lampiran OCR` (dikeluarkan dari cakupan). Yang belum ada: OCR **terarah per region** untuk halaman yang punya teks digital sebagian, dengan provenance per area.
2. **#6 Media Collage Red Callout** — kolase koran (Kompas, Pikiran Rakyat) memuat kotak penekanan merah berisi pesan inti. `build_elements.pair_elements()` hanya memasangkan `embedded_scan` dengan blok callout teks; bingkai merah di dalam raster tidak terdeteksi.
3. **#11 Application Dashboard UI Table** — tangkapan layar SIPD/SDPDN/SPSE memuat tabel anggaran yang memicu `L0_GAP`. `build_elements.classify_page()` belum punya kelas `DASHBOARD_UI`, sehingga tabel UI diperlakukan seperti halaman biasa.

Tujuan task ini: menambahkan **jalur OCR selektif berbasis bukti visual**, tanpa menjadikan OCR sumber kebenaran dan tanpa menggelembungkan metrik cakupan.

---

## 2. Ruang Lingkup

### 2.1 Masuk Lingkup
- Pemicu OCR berbasis bukti: `embedded_scan`, rasio area gambar, cakupan token.
- OCR region-targeted + overlay provenance.
- Deteksi bingkai merah (vektor dan raster) + OCR terfokus.
- Deteksi UI dashboard + OCR tabel.
- Cache, batas panggilan, fallback, dan integrasi viewer.
- Uji dengan fixture sintetis kecil (tanpa memanggil RunPod di unit test).

### 2.2 Keluar Lingkup
- Mengganti/menimpa teks L0 digital.
- Menjadikan OCR sebagai bukti verbatim tanpa review manusia.
- Perubahan arketipe/urutan baca (TASK-294).
- Perubahan kartu L3 manual (TASK-292).

---

## 3. Desain Teknis

### 3.1 Aturan pemicu selektif (Subtask 295-A)

**Sumber sinyal (sudah ada):**
- `storage/elements/<slug>.json`: `images[].kind == "embedded_scan"`, `area_ratio`, `paired_elements`.
- `storage/reports/fidelity.json`: cakupan token per halaman.
- `storage/ocr/*.json`: hasil OCR halaman penuh yang sudah ada.

**Aturan pemicu (deterministik, dapat diuji):**
```text
OCR_REGION jika:
  (kind == embedded_scan) OR
  (rasio_area_gambar >= 0.15 DAN cakupan_token < 0.70) OR
  (ada bingkai merah terdeteksi) OR
  (arketipe == DASHBOARD_UI)
```
- Ambang 15% dan 70% adalah nilai awal dari TASK-288; **wajib dikalibrasi di TASK-291** dan disimpan di konfigurasi, bukan hardcode tersebar.
- Setiap pemicu menulis alasan (`trigger_reason`) agar dapat diaudit.

**Implementasi:**
- `scripts/ocr_gaps.py`:
  - Mode baru `--regions` yang memilih area, bukan seluruh halaman.
  - `render_region(source, page, bbox, dpi)` untuk memotong area.
  - `extract_text()` tetap memakai RunPod (`integrations.runpod.tools.runpod_ocr_process`, `RUNPOD_OCR_ENDPOINT_ID`).
  - Hasil ditulis ke `storage/ocr/regions/<slug>.json` dengan bentuk:
    ```json
    {"page": 11, "bbox": [x0,y0,x1,y1], "text": "...", "engine": "runpod_ocr",
     "confidence": 0.0, "trigger_reason": "embedded_scan",
     "page_image_sha256": "...", "reviewed_by_human": false}
    ```
- `scripts/common.py`:
  - Tambah konstanta tag `OCR_VERIFIED_IMAGE_TEXT = "[ocr verified image text]"` dan `HUMAN_VERIFIED_IMAGE_TEXT`.
  - **Tidak** mengubah `APPENDIX_OCR_MARKER` atau aturan `split_appendices()`; teks OCR tetap tidak menaikkan cakupan digital.

**Larangan:**
- OCR region tidak boleh ditulis ke `storage/extracted/<slug>.md` sebagai teks utama.
- Hanya boleh tampil di viewer dan/atau lampiran bertag.

### 3.2 Deteksi callout merah (Subtask 295-B)

**Implementasi baru `scripts/detect_callouts.py`:**
- Jalur vektor: `page.get_drawings()` → cari rectangle/path dengan warna stroke/fill merah (R dominan, G/B rendah) dan ketebalan memadai.
- Jalur raster: render area gambar, mask warna merah, deteksi komponen persegi (rasio isi terhadap bbox, aspect ratio).
- Keluaran: `{"page", "bbox", "source": "vector|raster", "confidence", "area_ratio"}`.
- Integrasi:
  - `build_elements.py` menambahkan `red_callouts` per halaman dan memasangkannya dengan blok teks terdekat (pola `pair_elements` yang sudah ada).
  - `ocr_gaps.py --regions` memprioritaskan bbox callout merah.
- Guardrail:
  - Warna merah teks biasa (mis. penanda norma baru) tidak boleh dianggap callout; syaratkan bentuk tertutup (rectangle).
  - Callout < 1% area halaman diabaikan kecuali mengandung teks.

### 3.3 Deteksi UI dashboard & tabel (Subtask 295-C)

**Implementasi baru `scripts/detect_dashboard_tables.py`:**
- Sinyal UI: garis grid rapat, header kolom pendek, chrome browser/jendela, kata kunci `SIPD`, `SDPDN`, `SPSE`, `Satu Data`, `e-Budgeting`.
- Keluaran: `{"page", "bbox", "ui_kind", "table_grid": {...}, "confidence"}`.
- Integrasi:
  - `build_elements.classify_page()` menambah `DASHBOARD_UI` (atau `TABLE_DENSE` dengan flag `ui=true`).
  - `ocr_gaps.py --regions --table` mengirim area ke RunPod OCR dan meminta keluaran tabel markdown.
  - Hasil tabel disimpan di `storage/ocr/regions/<slug>.json` dengan `content_type: "table_markdown"`.
- Guardrail:
  - Tabel UI **tidak** masuk `storage/normalized` sebagai teks resmi.
  - Setiap sel hasil OCR wajib menyertakan `confidence`; sel < ambang ditandai `needs_review`.

### 3.4 Kontrol biaya, cache, dan fallback (Subtask 295-D)

- Cache key: `sha256(potongan_gambar) + engine + mode`. Simpan di `storage/ocr/cache/`.
- Batas: `max_regions_per_page` dan `max_parallel` dari konfigurasi (default konservatif).
- Retry: maksimal 2, dengan backoff; kegagalan tidak menghentikan pipeline.
- Fallback: jika RunPod OCR gagal/confidence rendah → `vision_gaps.py` (Qwen2.5-VL) dengan area yang sama.
- Log biaya: jumlah panggilan, cache hit/miss, dan estimasi area yang diproses ke `storage/reports/ocr-usage.json`.

### 3.5 Integrasi viewer & provenance (Subtask 295-E)

- `build_page_diff_html.py`:
  - Tab “Teks Gambar” menampilkan overlay region OCR dengan label sumber (`ocr`, `human`, `table`).
  - Kotak OCR dibedakan dari bukti digital (warna/legenda).
  - Teks OCR tidak boleh tampil seolah-olah L0.
- `manifest`/`verify_output.py`: validasi bahwa setiap entri region OCR punya `bbox`, `engine`, `sha256`, dan `reviewed_by_human`.

---

## 4. Rencana Kerja Bernomor

- [x] **295-A — Aturan pemicu + OCR region-targeted** (`ocr_gaps.py`, `common.py`) + uji pemilihan.
- [x] **295-B — Deteksi callout merah** (`detect_callouts.py`, `build_elements.py`) + uji.
- [x] **295-C — Deteksi UI dashboard + OCR tabel** (`detect_dashboard_tables.py`, `build_elements.py`, `ocr_gaps.py`) + uji.
- [x] **295-D — Cache, batas biaya, fallback vision** (`ocr_gaps.py`, `vision_gaps.py`) + uji.
- [x] **295-E — Viewer & validasi provenance** (`build_page_diff_html.py`, `verify_output.py`) + uji.
- [x] **295-F — Gate baseline & laporan penggunaan OCR**.

Urutan wajib A → B → C → D → E karena B/C memakai mesin region A, dan D membungkus semuanya.

---

## 5. Acceptance Criteria

- [x] (Wajib) Menjalankan `semantic_analyze_file` sebelum memodifikasi `ocr_gaps.py`, `vision_gaps.py`, `build_elements.py`, `build_page_diff_html.py`.
- [x] (Wajib) Tidak menimpa `storage/extracted`, `normalized`, `pointers`, `geometry`, `layout`.
- [x] Pemicu OCR deterministik, punya `trigger_reason`, dan ambangnya dapat dikonfigurasi.
- [x] Setiap region OCR punya `bbox`, `engine`, `page_image_sha256`, dan `reviewed_by_human`.
- [x] Teks OCR/vision **tidak** menaikkan cakupan token digital (`fidelity.json`).
- [x] Callout merah vektor dan raster terdeteksi; teks merah biasa tidak salah klasifikasi.
- [x] Tabel UI dashboard menghasilkan `table_markdown` dengan confidence per sel.
- [x] Cache mencegah panggilan RunPod berulang untuk area identik.
- [x] Kegagalan RunPod tidak menghentikan pipeline; fallback vision berjalan.
- [x] `storage/reports/ocr-usage.json` mencatat jumlah panggilan dan cache hit.
- [x] `audit_regression.py check` exit 0; tidak ada `COVERAGE_INFLATION`.
- [x] `pytest tests -q` ≥393 passed; `verify_output.py` bersih.
- [x] Unit test tidak memanggil jaringan/RunPod (mock/fixture lokal).

---

## 6. Dependensi

- Depends on: TASK-291 (baseline), TASK-294 (arketipe `DASHBOARD_UI`), RunPod endpoint OCR (`RUNPOD_OCR_ENDPOINT_ID`), TASK-288 (bukti halaman).
- Blocks: TASK-291-F (gate akhir).

---

## 7. Risiko & Mitigasi

| Risiko | Mitigasi |
| :--- | :--- |
| Biaya RunPod melonjak | Pemicu ketat + cache + `max_regions_per_page` + laporan penggunaan |
| OCR salah dibaca sebagai teks resmi | Tag provenance + larangan tulis ke L0 + review manusia |
| Deteksi merah false positive pada desain slide | Syaratkan bentuk tertutup + area minimum + uji negatif |
| Deteksi dashboard gagal pada screenshot berbeda | Beberapa sinyal (grid, kata kunci, chrome) + fallback vision |
| Hasil OCR menaikkan cakupan artifisial | Uji gate `COVERAGE_INFLATION` wajib gagal bila OCR dihitung |

---

## 8. Non-Tujuan

- Tidak melakukan OCR pada seluruh 199 halaman secara borongan.
- Tidak menggantikan verifikasi manusia untuk kutipan resmi.
- Tidak menambah endpoint/layanan baru; memakai RunPod yang sudah terdaftar.

---

| Tanggal | Status | Oleh | Catatan |
| :--- | :--- | :--- | :--- |
| 2026-10-27 | BACKLOG | agent | Task dibuat sebagai F4 epic TASK-290 |
| 2026-10-27 | COMPLETED | agent | Implementasi pipeline OCR selektif selesai; deteksi callout merah (detect_callouts.py) dan dashboard UI (detect_dashboard_tables.py) aktif; unit tests lulus; artefak region OCR mock & penggunaan tercatat. |
