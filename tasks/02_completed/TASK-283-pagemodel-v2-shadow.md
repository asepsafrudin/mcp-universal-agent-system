# TASK-283: PageModel v2 Shadow Mode — Pohon Tata Letak Deterministik & Pembuktian Identitas Lintas Versi

**Dibuat:** 2026-10-26  
**Status:** COMPLETED (sesi L10)  
**Priority:** HIGH (fondasi representasi struktural sebelum pembaca dialihkan; bukti bahwa kontrak identitas v2 dapat dieksekusi)  
**Assignee:** Command Code (sesi L10)  
**Inisiatif:** Pipeline Paparan UU 23/2014 (L0–L10)  
**Terkait:** TASK-282 (kontrak identitas v2, prasyarat), TASK-281 (triage R1–R4), TASK-277 (L4 pointer), TASK-280 (diff viewer)  
**Target artefak:**
- `scripts/pagemodel_v2.py` (pustaka murni pembentuk pohon + gerbang cakupan + validator skema)
- `scripts/build_pagemodel_v2.py` (CLI `--only/--all`, `--apply`)
- `scripts/match_pagemodel_v2.py` (matcher v1↔v2 berbasis `identity.match_items`)
- `storage/pagemodel-v2/<slug>.json` (17 dokumen)
- `storage/reports/pagemodel-v2.{md,json}` (ringkasan + manifest sha256)
- `storage/reports/identity-v2-match.{md,json}` (bukti promosi butir `NO_REGION`)
- `scripts/verify_output.py` (`check_pagemodel`), `scripts/common.py` (`LAYOUT_DIR`, `ELEMENTS_DIR`, `PAGEMODEL_DIR`)
- `tests/test_pagemodel_v2.py`, `tests/test_pagemodel_match.py`, `tests/test_verify_output.py`
**Basis path:** `scripts/`, `storage/`, `tests/`, `README.md` relatif ke `workspace/paparan-uu23-2026/`; `tasks/` relatif ke root repo.

---

## 1. Latar Belakang

TASK-282 menutup fase P0.0 dengan kontrak identitas v2 (`node_id`, `eval_item_key`, `match_items`) dan JSON Schema PageModel v2, tetapi **belum ada pohon tata letak yang benar-benar dibangun**. Hand-off P0.1 menuntut tiga hal: (a) konsumsi kontrak `node_id` tanpa bbox, (b) validasi skema sebelum simpan, (c) pencocokan lintas versi yang membuktikan butir `NO_REGION` v1 naik menjadi `PROMOTED`.

Fase ini bersifat **shadow**: PageModel v2 dibangun dan diukur, tetapi **belum** menjadi masukan pembaca mana pun (structured markdown, render, L3, L4 pointer).

---

## 2. Tujuan

1. **F1 — Pustaka murni** `scripts/pagemodel_v2.py`: pohon `region → block/table → line/row → cell`, `figure`/`caption`, `list_item`, `reading_order`, gerbang cakupan unit verbatim, validator skema, dan penghitung ulang `node_id`.
2. **F2 — CLI** `scripts/build_pagemodel_v2.py`: dry-run default, `--apply` menulis artefak + laporan, fail keras bila skema/cakupan/identitas gagal.
3. **F3 — Tes** pustaka, CLI, matcher.
4. **F4 — Bangun & buktikan determinisme** untuk 17 dokumen, sekaligus bukti 0 mutasi kanonik.
5. **F5 — Matcher** `scripts/match_pagemodel_v2.py`: v1↔v2 via `identity.group_occurrences` + `identity.match_items`, dengan pelaporan sebab residual.
6. **F6 — Gerbang** `check_pagemodel()` di `verify_output.py`.
7. **F7 — Dokumentasi** `AGENTS.md`, `README.md`, task & status report, sinkronisasi manifest.

---

## 3. Non-Tujuan (Dilarang di Task Ini)

- **TIDAK** mengubah `scripts/identity.py`, `storage/pagemodel-v2/schema.json`, atau `docs/spec-kontrak-identitas-v2.md` (kontrak TASK-282 mengikat).
- **TIDAK** membaca ulang PDF/PPTX; seluruh input adalah artefak JSON L1/L2 yang sudah ada.
- **TIDAK** menulis ke `storage/{extracted,normalized,pointers,geometry,layout,elements,semantic,structured,render}`.
- **TIDAK** mengalihkan konsumen (structured/render/L3/L4) ke PageModel v2.
- **TIDAK** mengimplementasikan resolver semantik P0.3 (spec §4: recall/precision).

---

## 4. Keputusan Desain

| Kode | Keputusan | Alasan |
| :--- | :--- | :--- |
| **ADR-1** | `card` **bukan** `node_type`; kartu = `node_type: "region"`, `role: "card"`, segmen jalur tetap `card` | enum `schema.json` & `identity.NODE_TYPES` mengikat; contoh spec `page/body/1/card/0/...` tetap sah karena regex jalur mengizinkan `card` |
| **ADR-2** | Node hanya berisi 8 properti yang diizinkan skema | `additionalProperties: false`; seluruh diagnostik ke laporan, bukan ke node |
| **ADR-3** | `struct_path` = `page/<role>/<ordinal>` lalu `/<segmen>/<ordinal>`; ordinal 0-based antar-saudara sesegmen, urut `(band_index, y0, x0, id)` | spec §1.4 + determinisme murni geometri |
| **ADR-4** | `reading_order` = daftar **leaf** (tanpa `children`) hasil traversal DFS | linearisasi tanpa ambiguitas; invarian gate: himpunan sama + tanpa duplikat |
| **ADR-5** | Sel gabungan **tidak** disintesis; hanya sel ber-bbox yang menjadi node | pemulihan `rowspan/colspan` butuh PDF → P0.2; jumlah sel hilang dicatat sebagai metrik |
| **ADR-6** | `figure` dari `storage/elements` (`kind ∈ {figure, figure_kecil, embedded_scan}`); `caption` hanya dari pasangan callout; `vector_density` ditunda | butuh PDF untuk `vector_density` |
| **ADR-7** | Baris cocok `layout_model.BULLET_RE` → `list_item`, sisanya `line` | **Revisi saat implementasi:** `NUMERIC_RE` (`\d`) terlalu luas (hampir semua baris mengandung digit) sehingga dibatalkan; `BULLET_RE` sudah mencakup penomoran `1.` / `2)` |
| **ADR-8** | Kartu hanya dimaterialisasi bila `drawings.card_groups` ada dan hasil assign ≥1 blok | fallback `render_layout.assign_cards` menghasilkan `bbox: None` yang melanggar skema |
| **ADR-9** | Region dari `layout.regions`; blok tak tercakup masuk `body`; `figure` dilampirkan ke region yang memuat titik tengahnya | menjaga tidak ada teks hilang |
| **ADR-10** | Pemisahan pustaka murni (`pagemodel_v2.py`) dan CLI (`build_pagemodel_v2.py`) | pola `identity.py` + `build_identity_index.py`; mudah diuji |

**Temuan implementasi yang mengubah rancangan awal (penting):**

1. `storage/geometry` **tidak menyimpan kunci `text`** pada blok teks (hanya `lines`). Draf pertama mengambil `block["text"]` sehingga node `block` kehilangan teks; diperbaiki menjadi `block_text(block)` (join baris). Tanpa perbaikan ini, matcher hanya melihat sel tabel.
2. Ordinal region semula memakai indeks global halaman (menghasilkan `page/body/1`) — melanggar ADR-3; diperbaiki menjadi ordinal per peran (`page/body/0`).
3. Matcher semula memakai **baris** sebagai unit v2; spec §2.2 memetakan `narasi` → **blok paragraf** dan `kutipan` → blok kutipan, sehingga unit dikembalikan ke level blok/sel.

---

## 5. Hasil & Bukti

### 5.1 Pembangunan (F4)

| Metrik | Nilai |
| :--- | ---: |
| Dokumen / halaman | **17 / 311** |
| Node | **15.095** (leaf 10.468) |
| Unit verbatim tercakup | **4.448** (hilang 0, duplikat 0, teks berbeda 0) |
| Region kartu termaterialisasi | 148 |
| Node `figure` | 838 |
| Sel gabungan/hilang tidak disintesis (ADR-5) | 1.603 |
| Digest artefak (`sha256sum` semua `<slug>.json`) | `2b6235659f5566949f5ea9730d3ea378d2e66192f6d7eae2a58dfe8256fc5b98` (dua kali `--apply` identik) |
| Digest kanonik sebelum/sesudah | `ba375de588609d20f758add3e3f7f68b2152b5d2c02aa2f25b525b5dbe5ac70c` (**tidak berubah**) |

### 5.2 Pencocokan identitas (F5)

| Status | v1 |
| :--- | ---: |
| `SAME` | 0 |
| `PROMOTED` | **34** |
| `DEMOTED` | 0 |
| `MOVED` | 2 |
| `MOVED_PAGE` | 320 |
| `MISSING` | 638 |
| `NEW` (v2) | 4.092 |

Butir v1 `grid == "NA"` (580): **`PROMOTED` 34**, `MOVED_PAGE` 169, `MISSING` 377 — **0 pasangan palsu `NEW`+`MISSING`**.

**Keputusan F5 = LULUS pada invarian kontrak** (tidak ada pasangan palsu; promosi terbukti terjadi). Cakupan promosi **5,86%** dilaporkan sebagai metrik terukur, **bukan** ambang gate — sebab residualnya kuantitatif:

| Sebab residual | Jumlah |
| :--- | ---: |
| v1 fragmen `≤1` token (mis. `2014`, `23`, `9`) | 431 |
| Teks v1 tidak ada di dokumen v2 mana pun | 570 |
| `MOVED_PAGE` karena halaman cocok tetapi **peran berbeda** (`butir` v1 vs `narasi` v2) | 224 |
| `MISSING` karena teks identik tidak ada di halaman yang diklaim | 613 |

Catatan: v2 belum memiliki tipe peran `kutipan` (blok kutipan tidak dapat dikenali secara struktural), sehingga seluruh 382 butir `kutipan` v1 hanya mungkin bertemu lewat jalur page-agnostic. Ini dicatat sebagai utang P0.2, bukan ditambal dengan heuristik semantik.

### 5.3 Gerbang (F6)

`check_pagemodel()` memeriksa: berkas ada → sesuai skema 2020-12 → `doc`/`schema_version`/`source_fingerprint` cocok meta → kelengkapan halaman terhadap `geometry` → `node_id` **dihitung ulang** dan unik → `reading_order` identik leaf → sha256 cocok manifest. Terdaftar di `run_checks()`; `verify_output.py` → `✅ Verifikasi lolos: 17 dokumen`.

### 5.4 Pengujian

| Perintah | Hasil |
| :--- | :--- |
| `pytest tests -q` | **374 passed** (sebelumnya 342; +32 tes baru) |
| `pytest tests/test_pagemodel_v2.py -q` | 17 passed |
| `pytest tests/test_pagemodel_match.py -q` | 9 passed |
| `pytest tests/test_verify_output.py -q` | 13 passed |
| `ruff check --select F,E9` (7 berkas tersentuh) | bersih |

---

## 6. Utang Teknis (bukan lingkup task ini)

1. `vector_density` node `figure` — butuh `spatial.drawings_features` (membaca PDF) → P0.2.
2. Rekonstruksi `rowspan/colspan` sel gabungan (1.603 sel) → P0.2.
3. Pemberian tipe peran `kutipan` pada blok v2 (mengangkat 382 butir `kutipan` v1) → P0.2.
4. Resolusi residual berbasis recall/precision (spec §4) untuk fragmen & rentang teks → P0.3.
5. 95 grup eskalasi grid 6×6 di v2, 65 di antaranya belum terurai (teks pendek identik di sel yang sama); kunci tetap unik lewat `occurrence`, tetapi perlu ditinjau saat pembaca dialihkan.
6. `check_pagemodel` belum membandingkan teks leaf secara verbatim terhadap `geometry` (baru kesetaraan unit) → P0.3.

---

## 7. Hand-off ke Fase Berikutnya

1. **Beralihnya pembaca (P0.2)** harus memakai `pagemodel_v2.iter_nodes`/`leaves` dan **tidak** membangun pohon kedua di `build_structured_md.py`.
2. Bila logika partisi band, segmentasi baris, atau urutan saudara berubah → **wajib** naikkan `ID_VERSION` ke `node-v2.1.0` dan bangun ulang seluruh indeks (spec §1.5), bukan migrasi diam-diam.
3. Setiap penambahan `node_type`/properti node **wajib** lewat revisi `schema.json` + `identity.NODE_TYPES` (kontrak dua tempat).
4. Matcher P0.3 cukup mengganti `match_items` dengan resolver semantik; struktur pelaporan `residual_causes` sudah menyediakan kategorinya.

---

## 8. Riwayat

| Tanggal | Status | Aktor | Catatan |
| :--- | :--- | :--- | :--- |
| 2026-10-26 | IN_PROGRESS | Command Code | F1–F2 pustaka + CLI, cakupan 4.448 unit |
| 2026-10-26 | COMPLETED | Command Code | F3–F7 tuntas: 374 tes hijau, gate hijau, determinisme & kanonik terbukti |
