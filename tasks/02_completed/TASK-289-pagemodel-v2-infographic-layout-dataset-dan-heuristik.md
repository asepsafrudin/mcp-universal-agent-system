# TASK-289: Penguatan Pengenalan Layout Infografis PageModel v2 (Timeline & Kuadran 2x2: Heuristik, Dataset Nyata & Sintetis)

**Dibuat:** 2026-10-27  
**Status:** COMPLETED  
**Priority:** HIGH (eliminasi false column-jump warnings, pengenalan arketipe timeline & kuadran 2x2, serta generator dataset sintetis)  
**Assignee:** Antigravity (Gemini IDE Agent) & User (Lead Reviewer)  
**Inisiatif:** Pipeline Paparan UU 23/2014 & Universal Document Extractor (PageModel v2 Infographic Layout)  
**Terkait:** TASK-288 (audit visual manual 199 halaman & 11 Engine Insights), TASK-287 (integrasi PageModel v2 viewer diff), TASK-283 (fondasi PageModel v2), `docs/02-architecture/21-pagemodel-v2-infographic-layout-dataset.md`  
**Target Artefak:**
- `docs/02-architecture/21-pagemodel-v2-infographic-layout-dataset.md` (arsip cetak biru dataset & arsitektur deteksi)
- `workspace/paparan-uu23-2026/scripts/layout_model.py` (penyempurnaan detektor geometris `HORIZONTAL_TIMELINE`, `MATRIX_2X2`, `UNKNOWN_INFOGRAPHIC`)
- `workspace/paparan-uu23-2026/storage/datasets/infographic_benchmarks/` (koleksi benchmark ~30 slide nyata bertipe timeline/kuadran dari 17 paparan)
- `workspace/paparan-uu23-2026/scripts/generate_synthetic_layout.py` (generator data sintetis SVG/HTML berbasis korpus hukum riil)
- `workspace/paparan-uu23-2026/tests/test_layout_infographics.py` (pengujian otomatis arketipe dan eliminasi false warning)
- `tasks/05_status_reports/TASK-289-status.md` (laporan status penyelesaian task)  
**Basis Path:** `scripts/`, `storage/`, `tests/` relatif ke `workspace/paparan-uu23-2026/`; `tasks/`, `docs/` relatif ke root repo.

---

## 1. Latar Belakang & Motivasi

Berdasarkan hasil audit visual komprehensif pada **TASK-288** terhadap 199 halaman anomali di 17 dokumen bahan paparan revisi UU 23/2014, terungkap bahwa **98,5% halaman berstatus warning (196 halaman) sebenarnya berstatus `VERIFIED_INTENDED`**. Salah satu pemicu utama false warning tersebut adalah **ketidakmampuan algoritma membaca tata letak infografis non-linear**:
1. **Horizontal Timeline (Garis Waktu Horizontal):** Elemen-elemen berderet dari kiri ke kanan melintasi beberapa kolom imajiner (misal: Slide 2 *Timeline 81 Tahun* pada `pengantar-diskusi-uu-23`). Mesin pembaca berbasis kolom menganggap pembaca melompat kolom secara salah (*column jump*).
2. **Matrix / Kuadran 2x2:** 4 blok informasi simetris yang seharusnya dibaca dengan alur Z-flow (kiri-atas → kanan-atas → kiri-bawah → kanan-bawah) sering kali dipaksa dibaca secara vertikal kolom per kolom, memicu kebingungan urutan baca.

Melalui telaah dokumen masukan pengguna ([`docs/02-architecture/21-pagemodel-v2-infographic-layout-dataset.md`](docs/02-architecture/21-pagemodel-v2-infographic-layout-dataset.md)), disimpulkan bahwa **tidak ada dataset publik global yang secara khusus melabeli timeline horizontal dan kuadran 2x2**. Oleh karena itu, diperlukan strategi tiga lapis:
- **Lapis 1:** Penguatan aturan geometris deterministik (*zero-data heuristic*) di `layout_model.py`.
- **Lapis 2:** Kurasi data nyata internal sebagai *Gold Benchmark*.
- **Lapis 3:** Generator data sintetis prosedural SVG/HTML berbasis korpus hukum riil untuk pelatihan model masa depan.

---

## 2. Rencana Kerja Bernomor (Fase F0 – F3)

### Fase F0: Inventarisasi & Kurasi Data Nyata Internal (Gold Benchmark)
- Kurasi ~25–30 slide nyata dari 17 dokumen bahan paparan yang memiliki arketipe non-linear (Slide 2 `pengantar-diskusi`, Slide 4 `bappenas`, Slide 5 `materi-fitra`, Slide 18–20 `fgd-revisi-uu-23-2014-copy`).
- Simpan katalog anotasi ground-truth di `storage/datasets/infographic_benchmarks/manifest.json` memuat nomor halaman, arketipe visual target, dan urutan baca kanonik.

### Fase F1: Implementasi Detektor Geometris di `layout_model.py` (Lapis 1 — Quick Impact)
- Tambahkan fungsi klasifikasi geometris:
  1. `_detect_horizontal_timeline`: deteksi simpul sejajar Y ($\Delta y \le 15\%$) dengan spasi X reguler dan token sekuensial (`YEAR_RE`, fase, panah `→`). Mode urutan: `linear-horizontal`.
  2. `_detect_matrix_2x2_symmetric`: deteksi 4 kuadran simetris terhadap sumbu silang $(W/2, H/2)$ dan kunci alur baca ke `row-major` (Z-flow).
  3. `UNKNOWN_INFOGRAPHIC`: label pelindung untuk halaman kaya vektor/grafis non-tabel agar tidak memicu false *column jump warning*.
- Buat test suite di `tests/test_layout_infographics.py` untuk menguji deteksi pada data geometri nyata.

### Fase F2: Pembangunan Generator Data Sintetis Prosedural (Lapis 2)
- Buat modul Python `scripts/generate_synthetic_layout.py` berbasis template Jinja2 + SVG/HTML:
  - Mengambil perbendaharaan frasa/kata asli dari korpus UU 23/2014 dan 17 dokumen paparan di `storage/normalized/`.
  - Memproduksi variasi: 3–6 node timeline horizontal, kuadran 2x2 dengan warna kartu dan bullet points dinamis.
  - Menghasilkan pasangan otomatis: Citra slide (PNG/PDF) + Bounding box ground-truth beranotasi JSON (100% presisi matematis tanpa anotasi manual).

### Fase F3: Validasi, Evaluasi Regresi, dan Penutupan Task
- Jalankan regenerasi PageModel v2 & layout model pada 17 dokumen paparan dan ukur penurunan angka false warning pada visualizer `storage/diff/`.
- Verifikasi pemenuhan kriteria *Zero Canon Mutation* dan kelulusan seluruh unit test (`pytest tests/`).
- Susun laporan status penutupan di `tasks/05_status_reports/TASK-289-status.md`.

---

## 3. Batasan Ketat (Non-Tujuan & Guardrails)

- **DILARANG** memutasi berkas kanonik L0–L4 (`storage/{extracted,normalized,pointers,geometry,layout}`).
- **DILARANG `sudo`** di seluruh workspace (`/home/aseps/MCP` dimiliki `aseps:aseps`).
- **Storage Isolation:** Seluruh dataset benchmark dan sampel sintetis wajib disimpan di `storage/datasets/`, bukan di dalam folder `scripts/` atau root workspace.
- **Bahasa:** Seluruh dokumentasi, commit, dan komunikasi wajib dalam Bahasa Indonesia.
