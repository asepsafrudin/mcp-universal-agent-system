# Rencana Implementasi Prioritas Peningkatan Logika & Arsitektur Evaluasi UU No. 23 Tahun 2014

**Nomor Registrasi Dokumen:** REG-ARSITEKTUR-PRIORITAS-2026-V1  
**Lokasi Berkas:** [`workspace/evaluasi-uu23-2014/docs/rencana-implementasi-prioritas-logika.md`](file:///home/aseps/MCP/workspace/evaluasi-uu23-2014/docs/rencana-implementasi-prioritas-logika.md)  
**Target Artefak Utama:** [`arsip_html_publik/matriks-komparasi-perubahan-uu23-redline.html`](file:///home/aseps/MCP/storage/reports/arsip_html_publik/matriks-komparasi-perubahan-uu23-redline.html)  
**Terkait:**  
- [`justifikasi-taksonomi-matriks-komparasi-uu23.md`](file:///home/aseps/MCP/workspace/evaluasi-uu23-2014/docs/justifikasi-taksonomi-matriks-komparasi-uu23.md)  
- [`rencana-detil-navigasi-k3-k4.md`](file:///home/aseps/MCP/workspace/evaluasi-uu23-2014/docs/rencana-detil-navigasi-k3-k4.md)  
**Status Naskah:** SELESAI DIEKSEKUSI & TERVERIFIKASI PENUH (P1 – P5 LULUS 72/72 PYTEST GATE)

---

## 1. Latar Belakang & Konteks Pasca-Implementasi Klaster 32 Urusan

Pasca diterapkannya **Peta Sebaran Interaktif 32 Urusan Konkuren (`#peta-klaster-urusan`)** dan mesin **Mode Fokus Klaster Urusan (*In-Place Cluster Focus* `setUrusanFocus`)**, pengguna kini dapat mengumpulkan seluruh 397 butir materi Lampiran Urusan (`Bagian II`, `K1`, `K2`, `K3`, dan `K4`) berdasarkan kunci **Nama Urusan (`Huruf A` s.d. `Huruf FF`)** dalam satu tampilan terpadu.

Audit menyeluruh terhadap logika *codebase* [`evaluasi-uu23-2014`](file:///home/aseps/MCP/workspace/evaluasi-uu23-2014) dan generator [`generate_matriks_komparasi_redline_v4.py`](file:///home/aseps/MCP/workspace/korespondensi-server/scripts/generate_matriks_komparasi_redline_v4.py) mengidentifikasi **5 area peningkatan logika prioritas (P1 s.d. P5)** untuk menyempurnakan pengalaman telaah Panitia Antar-Kementerian (PAK), menghilangkan utang teknis (*technical debt*), dan memastikan ketahanan pengujian (*zero regression*).

---

## 2. Peta Prioritas Peningkatan Logika (P1 – P5)

| Prioritas | Fokus Peningkatan Logika | Target Berkas Utama | Kompleksitas | Dampak Fungsional & Teknis |
| :---: | :--- | :--- | :---: | :--- |
| **P1** | **Pengurutan & Pengelompokan Kanonik per Sub-Urusan di Dalam Tabel `Huruf A–FF` (Bagian II & K1)** | [`generate_matriks_komparasi_redline_v4.py`](file:///home/aseps/MCP/workspace/korespondensi-server/scripts/generate_matriks_komparasi_redline_v4.py) | Rendah | **Sangat Tinggi** — Usulan dari berbagai Pemda/K/L yang menyasar Sub-Urusan yang sama langsung berdampingan (tidak terpencar menurut abjad ID pengusul). |
| **P2** | **Pemisahan Simetris Batang Tubuh vs Lampiran Urusan pada Bagian K4** | [`generate_matriks_komparasi_redline_v4.py`](file:///home/aseps/MCP/workspace/korespondensi-server/scripts/generate_matriks_komparasi_redline_v4.py) | Rendah | **Tinggi** — Menjadikan Bagian K4 (43 Batang Tubuh + 48 Lampiran) konsisten dengan struktur Bagian K2 dan K3. |
| **P3** | **Penyelarasan *Test Suite* Regresi (`778 → 769`) & Orkestrasi Satu Komando Build** | [`test_resolver_regression.py`](file:///home/aseps/MCP/workspace/evaluasi-uu23-2014/tests/test_resolver_regression.py), [`test_gate_bagian_i.py`](file:///home/aseps/MCP/workspace/evaluasi-uu23-2014/tests/test_gate_bagian_i.py), [`render_matriks_html.py`](file:///home/aseps/MCP/workspace/evaluasi-uu23-2014/tools/upstream/render_matriks_html.py) | Rendah | **Tinggi (Teknis)** — 70/70 pengujian `pytest` lulus 100%, menghilangkan duplikasi file *upstream*, dan mengotomasi 4 tahap build. |
| **P4** | **Tautan Silang (*Cross-Reference*) Pasal Batang Tubuh ↔ Lampiran Urusan** | [`generate_matriks_komparasi_redline_v4.py`](file:///home/aseps/MCP/workspace/korespondensi-server/scripts/generate_matriks_komparasi_redline_v4.py), [`render_matriks_html.py`](file:///home/aseps/MCP/scripts/render_matriks_html.py) | Sedang | **Menengah–Tinggi** — Saat pengguna memfokuskan suatu Urusan (misal Huruf CC ESDM), pasal Batang Tubuh yang relevan (Pasal 12/14/15) ikut tertaut. |
| **P5** | **Kanonisasi Atribut Resolusi Urusan & Sub-Urusan ke Hulu (`strict-presentasi.jsonl`)** | [`strict-presentasi.jsonl`](file:///home/aseps/MCP/workspace/evaluasi-uu23-2014/storage/reports/strict-presentasi.jsonl), [`generate_matriks_komparasi_redline_v4.py`](file:///home/aseps/MCP/workspace/korespondensi-server/scripts/generate_matriks_komparasi_redline_v4.py) | Sedang | **Tinggi (Arsitektural)** — Memindahkan heuristik regex/kamus *override* dari *render time* menjadi skema data deklaratif di JSONL. |

---

## 3. Rincian Desain & Spesifikasi Teknis per Prioritas

### 3.1 Prioritas 1 (P1): Pengurutan & Pengelompokan Kanonik per Sub-Urusan (`Bagian II` & `Bagian K1`)

#### A. Masalah Saat Ini
Pada [`generate_matriks_komparasi_redline_v4.py`](file:///home/aseps/MCP/workspace/korespondensi-server/scripts/generate_matriks_komparasi_redline_v4.py#L2441) (baris 2441 untuk Bagian II dan baris 2109 untuk Bagian K1), baris-baris di dalam satu bidang urusan diurutkan semata-mata menggunakan:
```python
sorted(items, key=lambda r: r["id_usulan"])
```
Akibatnya, pada bidang urusan dengan banyak usulan seperti **Huruf P (Perhubungan — 25 butir di Bagian II)** atau **Huruf C (Pekerjaan Umum — 17 butir di Bagian II)**, usulan dari Provinsi/Kabupaten (`SARM-DAERAH-...`) dan Kementerian (`SARM-KL-...`) yang membahas **Sub-Urusan yang persis sama** (mis. *Pelayaran* atau *Lalu Lintas dan Angkutan Jalan*) terpisah jauh di atas dan di bawah tabel.

#### B. Desain Solusi
1. **Fungsi Kunci Urut Kanonik (`sub_urusan_sort_key(row, rec, kode, bidang_map)`):**
   - Memetakan setiap record ke indeks urutan Sub-Urusan resmi sesuai Lampiran UU No. 23 Tahun 2014 (`0, 1, 2, ...` berdasarkan urutan di `bidang_map[kode]["subs"]`).
   - Record yang menyasar beberapa sub-urusan sekaligus (*multi-sub*) atau lintas sub-urusan ditempatkan setelah sub-urusan spesifik dengan urutan deterministik.
   - Kunci urut komposit: `(sub_index, norm_sub_name, id_usulan)`.
2. **Label Visual Sub-Urusan yang Konsisten:**
   - Pada kolom `Lokus Usulan` di Bagian II dan K1, tambahkan lencana (*badge*) nomor/nama Sub-Urusan kanonik sehingga pembaca langsung melihat kelompok sub-urusan yang sedang disandingkan tanpa merusak kontrak jumlah `<tr>` atau `<table>` pada `test_strict_presentation.py`.

---

### 3.2 Prioritas 2 (P2): Pemisahan Simetris Batang Tubuh vs Lampiran pada Bagian K4

#### A. Sebaran Empiris Bagian K4 (91 Butir)
Berdasarkan audit terhadap 91 baris `K4_STATUS_TINDAK_LANJUT`:

| Kelompok Bagian K4 | Batang Tubuh (`BT`) | Lampiran Urusan (`A–FF`) | Total |
| :--- | :---: | :---: | :---: |
| **Kelompok A — Restrukturisasi Sub-Bidang & Nomenklatur** | 9 | 34 | **43** |
| **Kelompok B — Status Quo / Tetap Dipertahankan** | 23 | 8 | **31** |
| **Kelompok C — Relokasi Materi Muatan Antar-Klaster** | 5 | 5 | **10** |
| **Kelompok D — Konsiderans Preamble & Aspirasi Makro** | 6 | 1 | **7** |
| **Total Bagian K4** | **43** | **48** | **91** |

#### B. Desain Solusi
1. **Pengurutan Internal Kelompok K4 (`sort_key` di `k4_table`):**
   - Pastikan di dalam setiap tabel Kelompok A, B, C, dan D pada Bagian K4, seluruh butir **Batang Tubuh** (`Pasal` dan `BAB`) diurutkan lebih dulu secara kronologis nomor pasal/BAB, diikuti secara terstruktur oleh butir **Lampiran Urusan** yang diurutkan menurut urutan **Huruf Kanonik (`A` s.d. `FF`)** lalu `id_usulan` (bukan abjad mentah teks lokus).
2. **Pemisahan Fisik Sub-Tabel Mandiri (`####`) pada Bagian K4:**
   - Memecah setiap Kelompok A, B, C, dan D pada Bagian K4 menjadi **2 sub-tabel fisik mandiri** dengan sub-heading `####`:
     - `Sub-Kelompok {A..D}.1 — Ketentuan Batang Tubuh` (`#k4-kelompok-{a..d}-bt`)
     - `Sub-Kelompok {A..D}.2 — Ketentuan Lampiran Urusan Konkuren` (`#k4-kelompok-{a..d}-lampiran`)
   - Memperbarui kontrak `test_k4_matriks_5_kolom` (`sec.count('<table class="k1-table kajian-table">') == 8`) dengan total baris tetap `91` (`K4-001` s.d. `K4-091`).

---

### 3.3 Prioritas 3 (P3): Penyelarasan *Test Suite* Regresi & Orkestrasi Build Tunggal

#### A. Perbaikan 2 Test File Regresi yang Tertinggal (*Stale Baseline*)
1. **[`tests/test_resolver_regression.py`](file:///home/aseps/MCP/workspace/evaluasi-uu23-2014/tests/test_resolver_regression.py):**
   - Memperbarui asersi `stats["total"] == 778` menjadi jumlah record aktif kanonik pasca-deduplikasi (`769`, di mana 6 record berstatus `DIGABUNG` dan 39 berstatus `FRAGMEN`).
2. **[`tests/test_gate_bagian_i.py`](file:///home/aseps/MCP/workspace/evaluasi-uu23-2014/tests/test_gate_bagian_i.py) & [`scripts/validate_bagian_i.py`](file:///home/aseps/MCP/workspace/evaluasi-uu23-2014/scripts/validate_bagian_i.py):**
   - Saat ini `validate_bagian_i.py` membaca `sarmak_master_atomik.json` mentah menggunakan filter lama (`old_bucket`), padahal pemisahan definitif `Bagian I/II` vs `K1–K4` sudah dikunci di [`strict-presentasi.jsonl`](file:///home/aseps/MCP/workspace/evaluasi-uu23-2014/storage/reports/strict-presentasi.jsonl) (35 record yang dulunya `FAIL` di Bagian I sudah resmi dipindahkan ke `K1–K4`).
   - Selaraskan `validate_bagian_i.py` dan baseline `storage/reports/bagian_i_gate_baseline.json` agar memvalidasi record yang benar-benar berada di `I_REDLINE_BATANG` (157 butir) pada `strict-presentasi.jsonl`.
   - Target: **70/70 pengujian di `workspace/evaluasi-uu23-2014/tests/` lulus 100%**.

#### B. Eliminasi Duplikasi `render_matriks_html.py` & Skrip Build Atomik
1. Ubah [`workspace/evaluasi-uu23-2014/tools/upstream/render_matriks_html.py`](file:///home/aseps/MCP/workspace/evaluasi-uu23-2014/tools/upstream/render_matriks_html.py) menjadi modul *re-export* tipis yang memuat [`/home/aseps/MCP/scripts/render_matriks_html.py`](file:///home/aseps/MCP/scripts/render_matriks_html.py) sebagai satu-satunya sumber kanonik (*Single Source of Truth*).
2. Buat skrip orkestrator [`workspace/evaluasi-uu23-2014/scripts/rebuild_all_matriks.py`](file:///home/aseps/MCP/workspace/evaluasi-uu23-2014/scripts/rebuild_all_matriks.py) yang mengeksekusi secara berurutan:
   - Tahap 1: Generate Markdown & Audit JSON (`generate_matriks_komparasi_redline_v4.py`)
   - Tahap 2: Render HTML mandiri (`scripts/render_matriks_html.py`)
   - Tahap 3: Publikasi ke `public/assets` (`scripts/publish_public.py`)
   - Tahap 4: Bangun kanal `/arsip/` ber-sidebar & teredaksi (`workspace/evaluasi-uu23-2014/scripts/build_arsip_uu23.py`)
   - Tahap 5: Jalankan `pytest workspace/evaluasi-uu23-2014/tests/` sebagai gerbang verifikasi akhir.

---

### 3.4 Prioritas 4 (P4): Tautan Silang (*Cross-Reference*) Pasal Batang Tubuh ↔ Lampiran Urusan

#### A. Masalah Saat Ini
Usulan pada **Batang Tubuh** (Bagian I, K2 Kelompok A, K3 Kelompok B) yang secara eksplisit menyebut urusan pemerintahan konkuren tertentu — seperti:
- **Pasal 12** (Klasifikasi Urusan Pemerintahan Wajib Pelayanan Dasar & Non-Pelayanan Dasar),
- **Pasal 14 & Pasal 15** (Pembagian kewenangan bidang Kehutanan, Kelautan, serta ESDM),
- **Pasal 16 & Pasal 17** (Norma, Standar, Prosedur, dan Kriteria / NSPK),
saat ini berlabel `data-urusan="BT"` sehingga tidak terlihat saat tim substansi mengaktifkan **Mode Fokus Klaster Urusan (`A–FF`)**.

#### B. Desain Solusi
1. **Deteksi Keterkaitan Pasal ↔ Urusan (`resolve_related_urusan_bt(row, rec)`):**
   - Mengidentifikasi baris Batang Tubuh (`I`, `K2-A`, `K3-A/B/D`, `K4-BT`) yang memiliki metadata `bidang_urusan` eksplisit atau menyebut nomenklatur bidang urusan spesifik pada Pasal 11–25.
   - Menyematkan atribut `data-related-urusan="CC"` pada elemen `<tr>` terkait di Bagian I, K2-A, K3-B, dan K4.
2. **Tampilan di Mode Fokus Klaster Urusan (`setUrusanFocus`):**
   - Menambahkan tombol opsional pada `#urusan-focus-bar`: **`[🔗 Lihat Keterkaitan Pasal Batang Tubuh (N)]`** apabila urusan yang sedang difokuskan memiliki irisan usulan pada Pasal Batang Tubuh.

---

### 3.5 Prioritas 5 (P5): Kanonisasi Metadata Resolusi Urusan ke `strict-presentasi.jsonl`

#### A. Desain Solusi
1. Memperkaya setiap baris di [`strict-presentasi.jsonl`](file:///home/aseps/MCP/workspace/evaluasi-uu23-2014/storage/reports/strict-presentasi.jsonl) dengan atribut kanonik yang telah tervalidasi:
   - `"urusan_kode"`: `"A"`..`"FF"`, `"LINTAS"`, atau `"BT"`
   - `"sub_urusan_kanonik"`: nama sub-urusan resmi sesuai baseline UU 23/2014 (bila ada)
   - `"related_urusan"`: daftar kode urusan terkait untuk baris Batang Tubuh.
2. Menyederhanakan [`generate_matriks_komparasi_redline_v4.py`](file:///home/aseps/MCP/workspace/korespondensi-server/scripts/generate_matriks_komparasi_redline_v4.py) agar membaca `row.get("urusan_kode")` secara langsung sebagai prioritas pertama sebelum menjalankan *fallback* heuristik.
3. Mengekstraksi seluruh kamus taksonomi 32 urusan (`KLASTER_REGISTRY`, `BIDANG_ALIAS`, `INSTANSI_BIDANG_OVERRIDE`, `BIDANG_KEYWORD`, `MULTI_SUB_REGISTRY`) dan fungsi heuristik resolusi ke modul kanonik mandiri [`urusan_resolver.py`](file:///home/aseps/MCP/workspace/korespondensi-server/scripts/urusan_resolver.py), dengan *re-export* penuh pada [`generate_matriks_komparasi_redline_v4.py`](file:///home/aseps/MCP/workspace/korespondensi-server/scripts/generate_matriks_komparasi_redline_v4.py) demi menjaga kompatibilitas mundur 100%.

---

## 4. Urutan Eksekusi & Gerbang Verifikasi (*Verification Gates*)

Setiap prioritas dikerjakan secara bertahap dan wajib melewati gerbang pengujian berikut sebelum dinyatakan selesai:

1. **Kontrak Rekonsiliasi Ketat:**
   ```bash
   /home/aseps/MCP/.venv/bin/pytest /home/aseps/MCP/workspace/evaluasi-uu23-2014/tests/test_strict_presentation.py -v
   ```
   *(Wajib 100% lulus, menjaga keutuhan 769 record aktif dan struktur tabel Bagian I, II, K1, K2, K3, K4).*
2. **Suite Regresi Penuh:**
   ```bash
   /home/aseps/MCP/.venv/bin/pytest /home/aseps/MCP/workspace/evaluasi-uu23-2014/tests/ -v
   ```
   *(Target pasca-P3: 70/70 pengujian lulus tanpa kegagalan baseline lama).*
3. **Kualitas Kode & Kepemilikan Berkas:**
   ```bash
   /home/aseps/MCP/.venv/bin/ruff check /home/aseps/MCP/workspace/korespondensi-server/scripts/generate_matriks_komparasi_redline_v4.py /home/aseps/MCP/scripts/render_matriks_html.py
   find /home/aseps/MCP/workspace/evaluasi-uu23-2014 -not -user aseps
   ```
   *(Wajib bebas error lint dan 0 berkas milik root).*

