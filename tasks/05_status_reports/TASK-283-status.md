# Status Report — TASK-283 (Sesi L10 / Fase P0.1): PageModel v2 Shadow Mode

**Tanggal:** 2026-10-26  
**Status:** ✅ COMPLETED  
**Lokasi kerja:** `workspace/paparan-uu23-2026`  
**Rujukan:** [`TASK-283`](../02_completed/TASK-283-pagemodel-v2-shadow.md) · rencana `~/.commandcode/plans/p0-1-pagemodel-v2-shadow.md`

---

## 1. Ringkasan

Sesi L10 membangun **PageModel v2** dari artefak tata letak yang sudah ada (`geometry`, `layout`, `elements`) tanpa membaca ulang PDF dan tanpa mengubah satu pun konsumen. Kontrak identitas TASK-282 (`node_id` tanpa bbox, `eval_item_key`, `match_items`) kini **terbukti dapat dieksekusi**, bukan hanya dispesifikasikan.

Keluaran: 17 dokumen / 311 halaman / 15.095 node, seluruhnya valid terhadap JSON Schema 2020-12, dengan **0 unit verbatim hilang atau duplikat** dari 4.448 unit geometri, dan digest kanonik **tidak berubah**.

---

## 2. Status per Fase

| Fase | Deskripsi | Status | Bukti |
| :--- | :--- | :---: | :--- |
| **F1** | Pustaka murni `pagemodel_v2.py` | ✅ | pohon region/block/line/list_item/table/row/cell/figure/caption + `reading_order` + gerbang cakupan + validator skema |
| **F2** | CLI `build_pagemodel_v2.py` | ✅ | dry-run default; `--apply` menulis 17 artefak + laporan; fail keras pada skema/cakupan/identitas |
| **F3** | Tes pustaka & CLI | ✅ | `tests/test_pagemodel_v2.py`: 17 passed |
| **F4** | Bangun + determinisme | ✅ | digest `2b6235659f5566949f5ea9730d3ea378d2e66192f6d7eae2a58dfe8256fc5b98` dua kali `--apply` identik |
| **F5** | Matcher v1↔v2 | ✅ | `identity-v2-match.md`: `PROMOTED` 34, **pasangan palsu 0**, keputusan invarian **LULUS** |
| **F6** | Gerbang `check_pagemodel` | ✅ | `verify_output.py` → `✅ Verifikasi lolos: 17 dokumen` |
| **F7** | Dokumentasi & penutupan | ✅ | `AGENTS.md` (perintah + Definisi selesai #22), `README.md` (L10), task + status report, manifest tersinkron |

---

## 3. Angka Kunci

| Metrik | Nilai |
| :--- | ---: |
| Dokumen / halaman | 17 / 311 |
| Node / leaf | 15.095 / 10.468 |
| Unit verbatim tercakup | 4.448 (hilang 0 · duplikat 0 · teks beda 0) |
| Region kartu · node figure | 148 · 838 |
| Sel gabungan/hilang (ADR-5) | 1.603 (dilaporkan, tidak disintesis) |
| `pytest tests -q` | **374 passed** |
| Digest kanonik (sebelum = sesudah) | `ba375de588609d20f758add3e3f7f68b2152b5d2c02aa2f25b525b5dbe5ac70c` |

### Pencocokan identitas v1 ↔ v2

| Kelompok | Hasil |
| :--- | :--- |
| Butir v1 `grid == "NA"` (580) | `PROMOTED` **34** · `MOVED_PAGE` 169 · `MISSING` 377 |
| Pasangan palsu `NEW`+`MISSING` | **0** |
| Cakupan promosi | 5,86% (metrik terukur, bukan ambang gate) |

Sebab residual terukur: 431 butir v1 berupa fragmen `≤1` token, 570 butir teksnya tidak ada di dokumen v2 mana pun, 224 `MOVED_PAGE` karena peran berbeda (`butir` v1 vs `narasi` v2), 613 `MISSING` karena teks identik tidak ada di halaman yang diklaim. Seluruhnya ranah resolver semantik P0.3 (spec §4).

---

## 4. Berkas Baru / Berubah

**Baru:** `scripts/pagemodel_v2.py`, `scripts/build_pagemodel_v2.py`, `scripts/match_pagemodel_v2.py`, `tests/test_pagemodel_v2.py`, `tests/test_pagemodel_match.py`, `storage/pagemodel-v2/<slug>.json` (17), `storage/reports/pagemodel-v2.{md,json}`, `storage/reports/identity-v2-match.{md,json}`.

**Berubah (aditif):** `scripts/common.py` (`LAYOUT_DIR`, `ELEMENTS_DIR`, `PAGEMODEL_DIR`), `scripts/verify_output.py` (`check_pagemodel` + registrasi), `tests/test_verify_output.py` (fixture PageModel + 5 tes gerbang), `AGENTS.md`, `README.md`, `tasks/tasks_manifest.json`.

**Tidak tersentuh:** `scripts/identity.py`, `storage/pagemodel-v2/schema.json`, `docs/spec-kontrak-identitas-v2.md`, seluruh direktori kanonik.

---

## 5. Temuan yang Perlu Diketahui Fase Berikutnya

1. `storage/geometry` **tidak** menyimpan `text` pada blok teks — konsumen wajib menjumlahkan `lines`.
2. v2 belum punya tipe peran `kutipan`; 382 butir `kutipan` v1 hanya dapat bertemu lewat jalur page-agnostic. Kandidat perbaikan P0.2.
3. 95 grup eskalasi grid 6×6 (65 belum terurai) akibat teks pendek identik pada sel yang sama; kunci tetap unik via `occurrence`, perlu ditinjau saat pembaca dialihkan.
4. Perubahan logika partisi/segmentasi **wajib** menaikkan `ID_VERSION` (`node-v2.1.0`) dan membangun ulang indeks.

---

## 6. Hand-off P0.2

1. Alihkan pembaca (structured/render/L3) memakai `pagemodel_v2.iter_nodes`/`leaves`; jangan membangun pohon kedua.
2. Isi `vector_density` figure dan pulihkan `rowspan/colspan` (keduanya butuh pembacaan PDF — satu-satunya alasan sah menyentuh PDF).
3. Tambahkan penentuan peran `kutipan` struktural, lalu ukur ulang `identity-v2-match`.
4. Pertahankan `check_pagemodel` sebagai gerbang; setiap perubahan kontrak harus lewat `schema.json` + `identity.NODE_TYPES` sekaligus.
