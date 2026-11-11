# TASK-285: PageModel v2 Pengayaan Visual, Penyelarasan Peran & Pengalihan Pembaca (Fase P0.2)

**Dibuat:** 2026-10-26  
**Status:** COMPLETED (sesi L11 / P0.2)  
**Priority:** HIGH (penyempurnaan atribut fisik PageModel v2, penutupan utang teknis P0.1, dan pengalihan pembaca resmi)  
**Assignee:** Antigravity / Command Code  
**Inisiatif:** Pipeline Paparan UU 23/2014 (L0–L11)  
**Terkait:** TASK-283 (PageModel v2 shadow mode, prasyarat), TASK-282 (kontrak identitas v2), TASK-277 (L4 pointer)  
**Target artefak:**
- `storage/pagemodel-v2/schema.json` (penambahan atribut `rowspan` dan `colspan` opsional pada node)
- `scripts/pagemodel_v2.py` (penghitungan `vector_density`, penandaan `role: "kutipan"`, dan propagasi `rowspan`/`colspan`)
- `scripts/build_pagemodel_v2.py` (ekstraksi fitur gambar PDF dan pemuatan semantic/callout)
- `scripts/build_structured_md.py` (pengalihan pembaca langsung dari PageModel v2 via API kanonik)
- `storage/pagemodel-v2/<slug>.json` (17 dokumen teregenerasi dengan atribut pengayaan)
- `storage/reports/pagemodel-v2.{md,json}` (manifest sha256 + metrik densitas vektor dan sel pulih)
- `storage/reports/identity-v2-match.{md,json}` (peningkatan status SAME/PROMOTED dari pengenalan kutipan)
- `tests/test_pagemodel_v2.py`, `tests/test_structured_md.py`
**Basis path:** `scripts/`, `storage/`, `tests/`, `README.md` relatif ke `workspace/paparan-uu23-2026/`; `tasks/` relatif ke root repo.

---

## 1. Latar Belakang

Fase P0.1 (TASK-283) berhasil membuktikan bahwa pohon tata letak PageModel v2 dapat dibangun secara deterministik (15.095 node pada 17 dokumen, 100% cakupan verbatim 4.448 unit). Namun, P0.1 beroperasi dalam mode *shadow* dan meninggalkan 4 utang teknis:
1. `vector_density` pada 838 node `figure` belum diisi (membutuhkan pembacaan irisan vektor drawing PDF).
2. 1.603 sel tabel gabungan (*merged cells*) tidak memiliki atribut jangkauan `rowspan`/`colspan`.
3. 382 butir `kutipan` v1 mengalami *role mismatch* karena seluruh blok v2 diberi peran narasi default (`poin`).
4. Konsumen hilir (`build_structured_md.py`, perender visual, L3/L4) masih merekonstruksi pohon sendiri alih-alih mengonsumsi PageModel v2.

---

## 2. Tujuan

1. **F1 — Skema & Kontrak:** Menambahkan properti opsional `rowspan` dan `colspan` ($\ge 1$) pada node di `storage/pagemodel-v2/schema.json` dengan validasi Draft 2020-12.
2. **F2 — Pustaka `pagemodel_v2.py`:**
   - Menghitung `vector_density` untuk setiap node `figure` dari irisan gambar vektor terhadap kotak pembatas.
   - Mengisi `rowspan` dan `colspan` pada sel tabel gabungan.
   - Mengklasifikasikan `role: "kutipan"` pada blok kutipan teks / callout verbatim.
3. **F3 — Pembangun CLI `build_pagemodel_v2.py`:**
   - Membaca berkas PDF sumber untuk mengekstraksi `vector_density` deterministik.
   - Membaca artefak semantik/callout untuk penyelarasan peran `kutipan`.
4. **F4 — Pengalihan Konsumen Pembaca (`build_structured_md.py`):**
   - Mengalihkan generator markdown terstruktur ke API kanonik `pagemodel_v2.iter_nodes()` / `leaves()`.
   - Memastikan gerbang verbatim token multiset markdown $\equiv$ geometri 100% lulus.
5. **F5 — Pengujian & Pembuktian:**
   - Unit test baru untuk pengayaan visual, sel gabungan, dan pengalihan pembaca.
   - Bukti peningkatan drastis status `SAME` dan `PROMOTED` di `match_pagemodel_v2.py`.
   - Bukti 0 mutasi kanonik (SHA-256 105 berkas tetap identik).

---

## 3. Non-Tujuan (Dilarang di Task Ini)

- **TIDAK** mengubah rumus hash `node_id` di `scripts/identity.py` (kontrak identitas deterministik tanpa bbox tetap mengikat).
- **TIDAK** memutasi 105 berkas kanonik L0–L2 (`storage/{extracted,normalized,pointers,geometry,layout}`).
- **TIDAK** mengimplementasikan resolver semantik P0.3 (spec §4: recall/precision) sebelum P0.2 tuntas.

---

## 4. Rencana Eksekusi

| Fase | Deskripsi | Status |
| :--- | :--- | :--- |
| **F1** | Dokumen task, tasks_manifest, dan pembaharuan `schema.json` (`rowspan`/`colspan`) | COMPLETED |
| **F2** | Pustaka `pagemodel_v2.py` (densitas vektor, sel gabungan, peran kutipan) | COMPLETED |
| **F3** | Pembangun `build_pagemodel_v2.py` & CLI regenerasi 17 dokumen | COMPLETED |
| **F4** | Pengalihan `build_structured_md.py` ke PageModel v2 kanonik | COMPLETED |
| **F5** | Uji coba, pelaporan matcher `identity-v2-match`, gate check & penutupan task | COMPLETED |
