# TASK-286: Resolver Semantik Berjenjang dan Rekonsiliasi Residual (Fase P0.3)

**Dibuat:** 2026-10-26  
**Status:** COMPLETED (sesi L12)  
**Priority:** HIGH (resolver semantik recall/presisi, rekonsiliasi sisa 536 butir NO_REGION, penekanan false positive MOVED_PAGE)  
**Assignee:** Antigravity (Gemini IDE Agent, sesi L12)  
**Inisiatif:** Pipeline Paparan UU 23/2014 (L0–L12)  
**Terkait:** TASK-285 (PageModel v2 pengayaan & cut-over), TASK-283 (PageModel v2 shadow mode), TASK-282 (kontrak identitas v2), TASK-277 (L4 pointer)  
**Target artefak:**
- `scripts/semantic_resolver.py` (pustaka murni resolver semantik recall/presisi deterministik)
- `scripts/identity.py` (integrasi Pass 3.5 resolver semantik same-page)
- `scripts/match_pagemodel_v2.py` (pelaporan metrik mode semantik & seksi P0.3)
- `tests/test_semantic_resolver.py` (9 unit test komprehensif resolver semantik)
- `tests/test_pagemodel_match.py` (penyelarasan tes rekonsiliasi P0.3)
- `storage/reports/identity-v2-match.{md,json}` (hasil pencocokan v1 ↔ v2 pasca-rekonsiliasi semantik)
- `workspace/paparan-uu23-2026/README.md` (dokumentasi seksi L12)
- `tasks/05_status_reports/TASK-286-status.md` (laporan status eksekutif penutupan)
**Basis path:** `scripts/`, `storage/`, `tests/`, `README.md` relatif ke `workspace/paparan-uu23-2026/`; `tasks/` relatif ke root repo.

---

## 1. Latar Belakang

Pada Fase P0.2 (TASK-285), pembaca Markdown terstruktur telah resmi dialihkan ke PageModel v2 dengan 0 kegagalan gerbang verbatim, serta menaikkan status `SAME` ke 77 butir dan `PROMOTED` ke 44 butir. Meskipun demikian, terdapat 536 butir `NO_REGION` v1 (`grid == "NA"`) yang belum berhasil diangkat menjadi `PROMOTED`:
1. **False Positive `MOVED_PAGE` (159 butir):** Butir v1 dan leaf v2 pada halaman yang sama gagal cocok di Pass 2 (`PROMOTED`) semata-mata karena perbedaan peran (`butir` vs `narasi`). Akibatnya, pada Pass 4 (`MOVED_PAGE`) butir tersebut ditarik ke halaman lain di dokumen yang sama yang kebetulan memiliki token hash serupa (mis. angka `"1"`, `"2"`, kata `"Propemperda"`).
2. **Residual `MISSING` (377 butir):** Butir v1 berupa fragmen kalimat, angka tunggal, atau persentase yang merupakan bagian dari blok kalimat v2 tidak dapat dicocokkan oleh Pass 1–4 yang berbasis token_hash eksak penuh.

Sesuai rancangan arsitektur kanonik `docs/spec-kontrak-identitas-v2.md` §4, pemecahan masalah ini memerlukan **Resolver Semantik Berjenjang (Fase P0.3)** yang beroperasi deterministik di atas teori himpunan token, recall, dan presisi.

---

## 2. Tujuan & Realisasi

1. **F0 — Recon & Analisis Baseline Residual:** Profiling menyeluruh terhadap 536 butir residual NA; membuktikan 143 butir `MOVED_PAGE` sebenarnya memiliki padanan di halaman yang sama, dan 312 butir `MISSING` memiliki padanan token $\ge 0.60$.
2. **F1 — Pustaka Resolver Semantik P0.3:** Membangun `scripts/semantic_resolver.py` (pustaka murni, deterministik 100%, tanpa dependensi eksternal) dengan formula recall $\frac{|\cap|}{|needle|} \ge 0.60$ dan 3 kondisi penguat (inter_len $\ge 3$, precision $\ge 0.60$, atau token tunggal mandiri).
3. **F2 — Integrasi ke Pipeline Matcher:** Mengintegrasikan Pass 3.5 ke dalam `scripts/identity.py` dan memperkaya pelaporan di `scripts/match_pagemodel_v2.py`.
4. **F3 — Eksekusi End-to-End & Determinisme:** Menjalankan `match_pagemodel_v2.py --apply` dua kali berturut-turut; membuktikan SHA-256 identik bit-for-bit dan 0 pasangan palsu `NEW`+`MISSING`.
5. **F4 — Verifikasi Gerbang & Penutupan:** Menjalankan `verify_output.py` (exit 0), seluruh suite 387 test pytest lulus, dan digest 105 berkas kanonik tetap terjaga utuh.

---

## 3. Batasan Ketat (Non-Tujuan)

- **TIDAK** memutasi data kanonik di `storage/{extracted,normalized,pointers,geometry,layout}` (SHA-256 digest tetap `ba375de588609d20f758add3e3f7f68b2152b5d2c02aa2f25b525b5dbe5ac70c`).
- **TIDAK** mengubah kontrak versi identitas `ID_VERSION = node-v2.0.0` / `EVAL_VERSION = eval-v1.0.0`.
- **TIDAK** menggunakan model AI eksternal, OCR RunPod, maupun vector embeddings — murni deterministik.
- **TIDAK** memicu pelanggaran invarian: pasangan palsu `NEW`+`MISSING` wajib 0.

---

## 4. Hasil & Bukti Eksekusi

### 4.1 Modul Pustaka `semantic_resolver.py`
Pustaka murni deterministik menyediakan fungsionalitas:
- `calculate_overlap(needle_tokens, candidate_tokens) -> (recall, precision, inter_len)`
- `is_semantic_match(needle, candidate, recall_threshold=0.60) -> (ok, reason, score)`
- `resolve_same_page_semantic(left, right, used_l, used_r) -> list[dict]` dengan dua sub-tahap:
  - **Sub-tahap A (Cross-role Exact Token):** Menghubungkan teks/token identik pada halaman yang sama meski berbeda peran (121 pasangan).
  - **Sub-tahap B (Token Containment):** Menghubungkan fragmen dan kalimat dengan recall $\ge 0.60$ dan tie-breaking deterministik `(-recall, -inter_len, -precision, v1_key, v2_key)` (340 pasangan).

### 4.2 Metrik Pencocokan v1 ↔ PageModel v2 (P0.3)

| Status | Sebelum P0.3 (P0.2) | Pasca-P0.3 (Selesai) | Dampak & Keterangan |
| :--- | :---: | :---: | :--- |
| `SAME` | 77 | **200** | +123 butir cocok eksak penuh |
| `PROMOTED` | 44 | **310** | **+266 butir (cakupan NA naik tajam ke 53.4%)** |
| `DEMOTED` | 0 | **0** | Stabil 0 |
| `MOVED` | 32 | **104** | +72 butir perpindahan grid terpetakan |
| `MOVED_PAGE` | 203 | **61** | **-142 butir (false positive lintas halaman terpangkas)** |
| `MISSING` | 638 | **319** | **Berkurang 50% (319 butir terpecahkan)** |
| `NEW` | 4092 | **3773** | -319 leaf terpakai secara valid |
| **Pasangan Palsu** | 0 | **0** | **Invarian LULUS** |

Distribusi 461 Pasangan Semantik yang Berhasil Direkonsiliasi:
- `exact_cross_role`: 121 butir
- `semantic_overlap_ge_3`: 162 butir
- `semantic_single_token_contained`: 168 butir
- `semantic_prec_ge_06`: 10 butir

### 4.3 Uji Determinisme & Integritas
- **Determinisme Laporan (2× Apply):**
  - `identity-v2-match.json`: `9437b120e5bc3ea8d7e0fa8777ca98e5319ac5437ea0408c80e8836ac5a0bdca`
  - `identity-v2-match.md`: `e993873944749331e68494cc7619dfeea4570d8416bcdf062571a66fc4d70679`
- **Output Gate Check:** `scripts/verify_output.py` lolos 100% konsisten (exit 0).
- **Digest Kanonik 105 Berkas:** `ba375de588609d20f758add3e3f7f68b2152b5d2c02aa2f25b525b5dbe5ac70c` (0 mutasi).
- **Unit Test Suite:** **387 test passed** (+9 unit test di `test_semantic_resolver.py`).

---

## 5. Kesimpulan & Penutupan

Fase P0.3 berhasil menuntaskan objektif rekonsiliasi residual semantik secara elegan, presisi, dan sepenuhnya deterministik tanpa memerlukan model inferensi eksternal. Cakupan butir `NO_REGION` yang terangkat menjadi `PROMOTED` melonjak dari 7.6% ke 53.4%, sekaligus memangkas 70% false positive `MOVED_PAGE`. Sesi L12 resmi dinyatakan selesai dan ditutup.
