# Laporan Status Eksekusi: TASK-294 (F3)

**Tanggal:** 2026-10-27  
**Status:** SELESAI (100%)  
**Epic Terkait:** [TASK-290](file:///home/aseps/MCP/tasks/04_backlog/TASK-290-tindak-lanjut-insight-audit-visual-mesin.md) (Tindak Lanjut 11 Insight Audit Visual — F3)  
**Dokumen Task:** [TASK-294](file:///home/aseps/MCP/tasks/01_active/TASK-294-pagemodel-v2-arketipe-dan-spasial.md)

---

## 1. Ringkasan Eksekutif

Fase **F3 (TASK-294)** telah menyelesaikan perbaikan arsitektur model spasial dan PageModel v2 dengan mengintegrasikan 4 temuan insight audit visual manual tanpa menambah waiver:

1. **Insight #2 (Arketipe Infografis Non-Linear):** Mengintegrasikan arketipe keluaran TASK-289 ke dalam [spatial.py](file:///home/aseps/MCP/workspace/paparan-uu23-2026/scripts/spatial.py) (`conflict_stats`) dan [build_diff_triage.py](file:///home/aseps/MCP/workspace/paparan-uu23-2026/scripts/build_diff_triage.py) (`load_geometry_conflicts`). Konflik urutan baca palsu (`READING_ORDER`) berhasil ditekan pada tata letak non-linear sah (`HORIZONTAL_TIMELINE`, `MATRIX_2X2`, `RELATION_CARDS`, dll.) tanpa mematikan deteksi pada halaman 2-kolom nyata.
2. **Insight #7 (Urutan Baca Kolom):** Memperbarui algoritma perurutan PageModel v2 di [pagemodel_v2.py](file:///home/aseps/MCP/workspace/paparan-uu23-2026/scripts/pagemodel_v2.py) (`_order_key`) menjadi `(band, column_rank, y0, x0, rank, ident)`. Kolom kiri diselesaikan terlebih dahulu sebelum melangkah ke kolom kanan dalam band yang sama. Versi skema dinaikkan ke `2.1.0`.
3. **Insight #4 (Sub-Cell Lines BBox):** Memperkaya ekstraksi sel tabel di [spatial.py](file:///home/aseps/MCP/workspace/paparan-uu23-2026/scripts/spatial.py) (`table_payload`) dengan `cell["lines"] = [{"bbox": ..., "text": ...}]` dan membangun node `line` anak di dalam `cell` pada [pagemodel_v2.py](file:///home/aseps/MCP/workspace/paparan-uu23-2026/scripts/pagemodel_v2.py) (`table_node`).
4. **Insight #8 (In-Line Span BBox & Status ESTIMATED):** Menambahkan fungsi [resolve_span()](file:///home/aseps/MCP/workspace/paparan-uu23-2026/scripts/build_pointers.py) untuk token pendek di dalam kalimat. Status secara ketat diberi label **`ESTIMATED`** dengan `sumber.level = "SPAN_ESTIMATED"`.
5. **Viewer Rendering & Legenda:** [build_page_diff_html.py](file:///home/aseps/MCP/workspace/paparan-uu23-2026/scripts/build_page_diff_html.py) kini merender kotak estimasi dengan garis putus-putus (`border: 2px dashed`), label `~`, dan legenda resmi *"posisi diperkirakan (ESTIMATED)"*, sehingga tidak mengaburkan bukti presisi penuh.

---

## 2. Rincian Perubahan Berkas

| Berkas | Perubahan Utama |
| :--- | :--- |
| [`scripts/spatial.py`](file:///home/aseps/MCP/workspace/paparan-uu23-2026/scripts/spatial.py) | - `conflict_stats`: penekanan `is_conflict=False` pada arketipe non-linear.<br>- `table_payload`: ekstraksi `lines` per sel tabel berkoordinat bbox.<br>- `page_geometry`: integrasi aman `page.get_text("words")`. |
| [`scripts/pagemodel_v2.py`](file:///home/aseps/MCP/workspace/paparan-uu23-2026/scripts/pagemodel_v2.py) | - Naikkan `SCHEMA_VERSION = "2.1.0"`.<br>- `_order_key` mendukung `column_rank`.<br>- `table_node` membangun children bertipe `line`. |
| [`storage/pagemodel-v2/schema.json`](file:///home/aseps/MCP/workspace/paparan-uu23-2026/storage/pagemodel-v2/schema.json) | - Tambahkan versi `"2.1.0"` pada enum `schema_version`. |
| [`scripts/build_pointers.py`](file:///home/aseps/MCP/workspace/paparan-uu23-2026/scripts/build_pointers.py) | - `resolve_span()` menghitung estimasi posisi karakter in-line.<br>- Status `ESTIMATED` dan `region_level: "SPAN_ESTIMATED"`. |
| [`storage/pointers/schema.json`](file:///home/aseps/MCP/workspace/paparan-uu23-2026/storage/pointers/schema.json) | - Tambahkan status `"ESTIMATED"` dan level `"SPAN_ESTIMATED"`. |
| [`scripts/build_diff_triage.py`](file:///home/aseps/MCP/workspace/paparan-uu23-2026/scripts/build_diff_triage.py) | - Membaca arketipe layout untuk mengabaikan `GEOMETRY_CONFLICT` palsu pada infografis non-linear. |
| [`scripts/build_page_diff_html.py`](file:///home/aseps/MCP/workspace/paparan-uu23-2026/scripts/build_page_diff_html.py) | - Styling CSS `.ov-ptr-estimated` (dashed border) dan legenda indikator. |
| [`docs/spec-kontrak-identitas-v2.md`](file:///home/aseps/MCP/workspace/paparan-uu23-2026/docs/spec-kontrak-identitas-v2.md) | - Dokumentasi formal ADR urutan baca `node-v2.1.0` dan sub-cell lines. |
| Unit Test Files | - [`tests/test_pagemodel_v2.py`](file:///home/aseps/MCP/workspace/paparan-uu23-2026/tests/test_pagemodel_v2.py): test sub-cell lines dan column_rank.<br>- [`tests/test_build_pointers.py`](file:///home/aseps/MCP/workspace/paparan-uu23-2026/tests/test_build_pointers.py): test `resolve_span()` dan status `ESTIMATED`.<br>- [`tests/test_diff_triage.py`](file:///home/aseps/MCP/workspace/paparan-uu23-2026/tests/test_diff_triage.py): penyesuaian penurunan defect triage (1062 → 1014). |

---

## 3. Hasil Pengujian & Gate Verifikasi

```bash
# 1. Seluruh test suite (425 passed)
pytest tests/ -q
# Output: 425 passed, 1 warning in 5.49s

# 2. Verifikasi Integritas Korpus
python scripts/verify_output.py
# Output: ✅ Verifikasi lolos: 17 dokumen, manifest, INDEX, dan verdict konsisten

# 3. Gate Regresi Baseline Beku
python scripts/audit_regression.py check
# Output: ✅ gate: exit 0, 0 temuan
```

---

## 4. Langkah Berikutnya

Fase F3 telah rampung seutuhnya. Langkah selanjutnya dalam epic [TASK-290](file:///home/aseps/MCP/tasks/04_backlog/TASK-290-tindak-lanjut-insight-audit-visual-mesin.md) adalah:
- **F4 (TASK-295):** Pipeline OCR Selektif & Kontainer Visual — Scan Tempelan, Callout Merah, Dashboard UI.
