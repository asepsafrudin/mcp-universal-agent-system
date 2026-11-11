# TASK-293: Guardrail Integritas Semantik L3 — Rentang, Sitasi Hukum, Angka Grafik, Tabel Bersambung (F2)

**Dibuat:** 2026-10-27  
**Status:** COMPLETED  
**Priority:** HIGH  
**Assignee:** TBD  
**Inisiatif:** Pipeline Paparan UU 23/2014 (L15 / F2 — L3 Semantic Integrity)  
**Terkait:** TASK-290 (epic), TASK-291 (baseline), TASK-292 (remediasi data), TASK-286 (resolver semantik), TASK-281 (triage)  
**Target artefak:**
- `scripts/semantic_lib.py` (rentang + entitas hukum)
- `scripts/numeric_gate.py` (lapisan anotasi grafik)
- `scripts/build_pointers.py` (`legal_refs`, catatan angka ganda)
- `scripts/build_diff_triage.py` (kode `CARD_PAGE_MISMATCH`, pemisahan `CARD_MISMATCH`)
- `scripts/match_pagemodel_v2.py` (guardrail bbox halaman)
- `storage/semantic/schema.json` (bila ada) + dokumentasi kontrak L3
- `tests/test_semantic_lib.py`, `tests/test_numeric_gate.py`, `tests/test_pagemodel_match.py`, `tests/test_diff_triage.py`
**Basis path:** relatif ke `workspace/paparan-uu23-2026/`.

---

## 1. Latar Belakang

Empat insight TASK-288 berakar pada **kesalahan interpretasi angka dan identitas halaman** di layer L3/L4:

1. **#1 Range Expansion** — pola `"Ps.31 sd 56"` dipecah menjadi angka diskret `32..41` yang tidak ada di halaman, lalu divonis `CARD_MISMATCH`. Bukti: `pengantar-diskusi-uu-23`, Slide 5.
2. **#5 Law Citation Integrity** — nomor dan tahun undang-undang dicacah sebagai angka metrik. Pencocokan rujukan juga kaku: `verify_card()` hanya menerima frasa `"UU No. 23 Tahun 2014"`, sementara slide memakai `"UU 23/2014"` atau `"Perubahan UU 23/2014"`. Bukti: `bahan-sekretaris-29-april-2026` Slide 10, `menyoal-otonomindaerah...` Slide 6.
3. **#9 Graphic-to-Narrative Binding** — angka yang muncul di label grafik dan narasi dianggap konflik, bukan dua peran berbeda. Bukti: `fgd-revisi-uu-23-2014-copy` Slide 11 (target non-literal `1700`), `share-bappenas...` Slide 7 (7 SPM).
4. **#10 Continuation Table Disambiguation** — dua slide berjudul sama membuat kartu L3 bergeser halaman. Bukti: `materi-fitra-fgd-dagri-uu-23-tahun-2014` Slide 9–10.

Task ini memperbaiki **akar masalah di mesin**, sehingga halaman serupa tidak lagi menghasilkan temuan palsu.

---

## 2. Ruang Lingkup

### 2.1 Masuk Lingkup
- Parser rentang pasal menjadi objek atomik.
- Resolver entitas hukum kanonik (nomor + tahun + jenis) dengan varian penulisan.
- Pemisahan lapisan anotasi grafik vs narasi pada gerbang numerik.
- Guardrail bbox halaman sebelum kartu L3 diikatkan ke halaman.
- Pemisahan kode temuan agar `CARD_MISMATCH` tidak lagi mencampur range, non-literal, dan tabel.
- Uji regresi + pembaruan dokumentasi kontrak.

### 2.2 Keluar Lingkup
- OCR/vision (TASK-295).
- Perubahan urutan baca/bbox PageModel (TASK-294).
- Penyuntingan isi kartu (TASK-292).

---

## 3. Desain Teknis

### 3.1 Insight #1 — Rentang sebagai entitas atomik (Subtask 293-A)

**Titik ubah:**
- `scripts/semantic_lib.py`:
  - Tambah `PASAL_RANGE_RE` yang mengenali `Pasal|Ps.|Psl.` + angka + `s.d.|sd|sampai|–|-` + angka.
  - Tambah `parse_article_range(text) -> list[dict]` → `{"type":"article_range","start":31,"end":56,"raw":"Ps.31 sd 56"}`.
  - `extract_content_numbers()` **membuang seluruh rentang** sebelum mengekstrak angka, sehingga endpoint dan angka antara tidak dihitung sebagai metrik.
  - `verify_card()` menerima `data[].rentang` (objek) dan memverifikasi:
    1. literal `raw` ada di teks halaman (verbatim/normalisasi), dan
    2. `start`/`end` termasuk dalam teks halaman.
    Status temuan baru: `RANGE_VERIFIED` (INFO), bukan `semantic_number` WARNING.
- `scripts/numeric_gate.py`:
  - `PASAL_RE`/`PASAL_RANGE_RE` tidak boleh memperlakukan endpoint rentang sebagai pasal terpisah.
  - Larang perluasan deret: tidak ada fungsi yang mengembalikan `list(range(start, end+1))` untuk verifikasi.

**Kontrak data L3 (aditif, backward-compatible):**
```json
{"data": [{"nilai": "Ps.31 sd 56", "konteks": "...", "rentang": {"type": "article_range", "start": 31, "end": 56}}]}
```

**Uji wajib:**
- `"Ps.31 sd 56"` → 1 entri rentang, 0 angka metrik.
- `"Pasal 31 sampai 56"`, `"Pasal 31–56"`, `"Ps. 31 s.d. 56"` → objek setara.
- Kartu dengan `rentang` valid **tidak** memicu `CARD_MISMATCH`.

### 3.2 Insight #5 — Entitas hukum atomik (Subtask 293-B)

**Titik ubah:**
- `scripts/semantic_lib.py`:
  - Tambah `LEGAL_ENTITY_RE` yang mengenali: `UU No. 23 Tahun 2014`, `UU 23/2014`, `UU Nomor 23 Tahun 2014`, `Perubahan UU 23/2014`, `PP 12/2021`, `Perpres 141/2024`, `Perppu 1/2020` (dan varian `No.`/`Nomor`).
  - Tambah `canonical_legal_id(jenis, nomor, tahun) -> "uu:23:2014"` dan `extract_legal_entities(text) -> dict[id, {raw_variants, jenis, nomor, tahun}]`.
  - `extract_content_numbers()` membuang **seluruh entitas hukum** (bukan hanya satu pola frasa).
  - `extract_refs()["legal"]` mengembalikan ID kanonik + varian mentah; jangan menduplikasi entitas yang sama.
- `scripts/build_pointers.py` (`legal_refs`) dan `scripts/numeric_gate.py` memakai resolver yang sama (single source of truth).
- `scripts/semantic_lib.verify_card()` membandingkan **ID kanonik**, bukan string mentah. `"UU 23/2014"` di kartu cocok dengan `"UU No. 23 Tahun 2014"` di halaman.
- `scripts/legal_registry.py` tetap menjadi otoritas status norma (`DICABUT`/`SEBAGIAN`/`TIDAK_DICABUT`); resolver hanya menyatukan identitas.

**Uji wajib:**
- Semua varian `"UU 23/2014"`, `"UU No. 23 Tahun 2014"`, `"UU Nomor 23 Tahun 2014"` → `uu:23:2014`.
- Angka `23`, `2014`, `1`, `2022` **tidak** muncul sebagai temuan `semantic_number`.
- Dua varian pada satu halaman → satu entitas, bukan dua rujukan.

### 3.3 Insight #9 — Lapisan anotasi grafik (Subtask 293-C)

**Titik ubah:**
- `scripts/numeric_gate.py`:
  - `chart_labels()` mengembalikan `layer: "chart_annotation"` dan `source_line`.
  - `analyze_page()` memisahkan pemeriksaan:
    - `chart_annotation` → konflik hanya jika label sama dipetakan ke angka berbeda **di dalam layer grafik**;
    - `narrative` → angka di teks narasi dicocokkan ke entitas/daftar, bukan ke label grafik.
  - Rekonsiliasi `list_chart_reconcile` hanya membandingkan angka grafik dengan daftar pada halaman yang sama dan **tidak** mencampur nomor butir daftar.
- `scripts/build_pointers.py`:
  - `label_note()` membedakan `DUPLICATE_OCCURRENCE` grafik vs narasi.
  - Angka yang hanya muncul sebagai label grafik dicatat sebagai `chart_label`, bukan `NO_UNIQUE_REGION`.
- `scripts/build_elements.py` dipakai sebagai sumber `paired_elements` (tidak diubah di task ini) untuk menandai area grafik.

**Uji wajib:**
- Angka ganda grafik + narasi pada halaman yang sama tidak menghasilkan `NO_UNIQUE_REGION`.
- Dua label grafik berbeda dengan angka sama tetap dilaporkan.
- Nomor butir daftar `1..23` tidak dianggap label grafik.

### 3.4 Insight #10 — Guardrail bbox halaman (Subtask 293-D)

**Titik ubah:**
- `scripts/match_pagemodel_v2.py`:
  - Sebelum menerima `MOVED_PAGE`, validasi bahwa teks kartu benar-benar dapat dilokalisasi pada **leaf PageModel halaman tujuan** (bukan hanya `token_hash` global).
  - Jika tidak ditemukan: status baru `CARD_PAGE_MISMATCH` (bukan `MOVED_PAGE`), dengan bukti `token_hash` + halaman asal.
- `scripts/build_diff_triage.py`:
  - Tambah kode `CARD_PAGE_MISMATCH` ke `TAXONOMY` dan `PRIMARY_TAXONOMY`.
  - Pisahkan `CARD_MISMATCH` menjadi subkode: `RANGE_EXPANSION`, `NON_LITERAL`, `TABLE_CONTINUATION`, `PAGE_BINDING`.
- Aturan disambiguasi tabel bersambung:
  - Fingerprint = `judul` + `header` tabel (baris pertama) + jumlah kolom.
  - Jika fingerprint sama pada dua halaman berurutan, kartu hanya boleh diikat ke halaman yang memiliki **sel/header yang sama** di PageModel.
  - Jika tidak dapat dipastikan: `CARD_PAGE_MISMATCH` (butuh review manusia), bukan penempelan otomatis.

**Uji wajib:**
- Fixture dua halaman berjudul sama → kartu tidak berpindah tanpa bukti bbox.
- `MOVED_PAGE` tetap sah bila teks benar-benar ada di halaman tujuan.
- `CARD_MISMATCH` tidak lagi mencampur empat penyebab.

### 3.5 Versioning & migrasi (Subtask 293-E)

- `semantic_lib` menaikkan versi kontrak L3 (mis. `1.1.0`) dan menulis `schema_version` pada sidecar baru.
- Sidecar lama tetap dapat dibaca (field baru opsional).
- Dokumentasi kontrak diperbarui di `workspace/paparan-uu23-2026/docs/` dan README.

---

## 4. Rencana Kerja Bernomor

- [x] **293-A — Rentang pasal atomik** (`semantic_lib`, `numeric_gate`) + uji.
- [x] **293-B — Resolver entitas hukum kanonik** (`semantic_lib`, `build_pointers`, `numeric_gate`, `verify_card`) + uji.
- [x] **293-C — Lapisan anotasi grafik** (`numeric_gate`, `build_pointers`) + uji.
- [x] **293-D — Guardrail bbox halaman & subkode triage** (`match_pagemodel_v2`, `build_diff_triage`) + uji.
- [x] **293-E — Versioning, dokumentasi, migrasi sidecar**.
- [x] **293-F — Jalankan gate baseline** (`audit_regression.py check`) dan lampirkan metrik sebelum/sesudah.

Urutan internal wajib A → B → C → D → E → F karena B memakai parser rentang A, C memakai resolver B, dan D memakai subkode C.

---

## 5. Acceptance Criteria

- [x] (Wajib) Menjalankan `semantic_analyze_file` sebelum memodifikasi `semantic_lib.py`, `numeric_gate.py`, `build_pointers.py`, `match_pagemodel_v2.py`.
- [x] (Wajib) Tidak mengubah `storage/extracted`, `normalized`, `geometry`, `layout`.
- [x] `"Ps.31 sd 56"` tidak pernah menghasilkan angka `32..41` sebagai entitas L3.
- [x] Semua varian rujukan UU 23/2014 menghasilkan satu ID kanonik `uu:23:2014`.
- [x] Nomor/tahun UU tidak lagi dilaporkan sebagai `semantic_number`.
- [x] Angka grafik dan angka narasi tidak lagi saling meniadakan.
- [x] Kartu tidak dapat berpindah halaman tanpa bukti bbox pada halaman tujuan.
- [x] `CARD_MISMATCH` terpisah menjadi 4 subkode; `CARD_PAGE_MISMATCH` tersedia.
- [x] Sidecar L3 lama tetap terbaca; `schema_version` terdokumentasi (`1.1.0`).
- [x] `audit_regression.py check` exit 0, tanpa `NEW_DEFECT_ON_INTENDED`.
- [x] `pytest tests -q` ≥393 passed (hasil aktual: 421 passed); `verify_output.py` bersih.
- [x] Metrik sebelum/sesudah dilampirkan di laporan task.

---

## 6. Dependensi

- Depends on: TASK-291 (baseline), TASK-292 (kartu bersih), TASK-286 (resolver semantik).
- Blocks: TASK-291-F (gate akhir), TASK-294-D (interpolasi span memakai resolver region yang sama).

---

## 7. Risiko & Mitigasi

| Risiko | Mitigasi |
| :--- | :--- |
| Resolver hukum terlalu agresif sehingga menelan angka metrik nyata | Uji negatif: `"Pasal 31"` biasa dan `"23%"` tetap terdeteksi |
| Perubahan `extract_content_numbers` menurunkan sensitivitas gate | Bandingkan dengan baseline; larang penurunan temuan nyata |
| `CARD_PAGE_MISMATCH` membanjiri laporan | Hanya aktif untuk kandidat `MOVED_PAGE`; sisanya tetap alur lama |
| Sidecar lama tidak kompatibel | Field baru opsional + uji baca sidecar historis |

---

## 8. Non-Tujuan

- Tidak menambah model/LM untuk menilai kebenaran substansi.
- Tidak mengubah registry hukum atau status pencabutan.
- Tidak memperbaiki OCR.

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
| :--- | :--- | :--- | :--- |
| 2026-10-27 | BACKLOG | agent | Task dibuat sebagai F2 epic TASK-290 |
| 2026-10-27 | ACTIVE | agent | Rencana 293-A..293-E diimplementasikan; 421 tests passed; gate exit 0 |
