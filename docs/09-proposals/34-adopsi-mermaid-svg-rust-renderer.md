# 34 — Proposal Arsitektur `gov-canvas-mcp`: Composable Rust Visual Synthesis Engine (`mermaid-svg` + `svg`/`resvg`/`plotters`)

> **Status:** Diimplementasikan (Fase 1–4; lanjutan v2 di [`38-diagram-worker-v2-structured-graph-layout.md`](./38-diagram-worker-v2-structured-graph-layout.md))  
> **Tanggal:** 18 Desember 2026  
> **Konteks:** Evaluasi lanjutan pasca-insiden rendering `application/vnd.mermaid` di LibreChat (percakapan `9d679f6e-87c6-5cda-acd2-68698942eb5a`) serta kebutuhan sintesis visual lintas-kanal (LibreChat Canvas, sisipan Nota Dinas/DOCX `mcp-office-server`, slide paparan `16:9`, dan WhatsApp Bot) tanpa ketergantungan Node.js/Chromium.  
> **Rujukan Regulasi Infrastruktur:** [`AGENTS.md`](../../AGENTS.md), [`.agents/AGENTS.md`](../../.agents/AGENTS.md), [`Cargo.toml`](../../Cargo.toml), [`config/port-registry.json`](../../config/port-registry.json), [`config/modular-servers.json`](../../config/modular-servers.json), skill `rust-engineering`, `tool-implementer-standards`, dan `deckcraft-paparan`.

---

## 1. Latar Belakang & Rumusan Masalah

1. **Insiden Parser Mermaid di Sisi Klien:**
   - Pada LibreChat `v0.8.8`, output `application/vnd.mermaid` yang ditulis tanpa pagar kode ```` ```mermaid ```` dapat rusak oleh parser `remark-directive` ketika terdapat baris kosong (`\n\n`), menyebabkan error `Parse error on line 2` di panel Artifacts.
   - Perbaikan jangka pendek telah diterapkan pada playbook v7 ([`scripts/ops/update_librechat_agent_artifacts.py`](../../scripts/ops/update_librechat_agent_artifacts.py)), namun validasi sintaks masih bergantung pada browser klien setelah respons dikirim ke pengguna.
2. **Kebutuhan Visualisasi Pemerintahan yang Dinamis & Composable:**
   - Pengguna sering meminta AI *agent* meringkas draf regulasi menjadi gabungan kartu KPI, matriks perbandingan pasal (*Semula vs. Menjadi*), bagan alur, kronologi Nota Dinas, hingga slide paparan pimpinan (`16:9`).
   - Membiarkan LLM menulis SVG/HTML mentah memboroskan token, rawan *overflow* teks, dan berisiko melanggar aturan keamanan kanvas (CSP/XSS).
3. **Kesiapan Workspace Rust:**
   - Root [`Cargo.toml`](../../Cargo.toml) sudah memakai Cargo workspace (`edition = "2024"`, profil release `lto = "thin"`, `codegen-units = 1`, `strip = true`) dengan member aktif `services/rust-crawler`, `services/ui-verifier`, `services/mcp-execution-engine`, dan `services/ocr-worker`.

---

## 2. Arsitektur Target: `gov-canvas-mcp` (PRD v3.0)

Memisahkan kecerdasan analisis teks pada **LLM (ekstraksi konteks ke JSON terstruktur)** dari presisi geometris pada **Rust Engine (kalkulasi tata letak 2-fase, *word-wrapping*, proyeksi isometrik 2.5D, dan rendering SVG/PNG mandiri)**.

### 2.1. Tiga *Core Tools* MCP
1. **`render_visual_block`** — Merender satu blok visual mandiri (sisipan Nota Dinas, Telaahan Staf, kronologi disposisi, atau bagan tunggal).
2. **`compose_briefing_canvas`** — Menggabungkan 2–4 blok berbeda ke dalam tata letak *grid* 12-kolom yang selaras otomatis (`executive_brief`, `policy_matrix`, `performance_dash`, `meeting_brief`).
3. **`mutate_visual_canvas`** — Pembaruan inkremental per blok menggunakan `canvas_id` dan `block_id` tanpa mengirim ulang seluruh konteks (penghematan token hingga ~70%).

### 2.2. Katalog 7 *Visual Primitives* (Pure Rust Priority)

| Kode *Primitive* | Fungsi Utama | *Engine* Backend di Rust |
|---|---|---|
| `isometric_stack` | Lapisan hierarki kewenangan, arsitektur SPBE, pilar kebijakan 2.5D | Custom Rust Isometric Projector (`svg` crate) |
| `flow_network` | Peta proses bisnis, *swimlane* SOP, alur perizinan, bagan SOTK | `mermaid-svg` / `graphviz-rust` (opsi D2 CLI hanya bila dibutuhkan) |
| `chronological_timeline` | Linimasa evaluasi regulasi, kronologi disposisi surat, *roadmap* | Custom Rust Timeline Layout (`svg` crate) |
| `structured_matrix` | Matriks *Semula vs. Menjadi*, DIM, *As-Is vs. To-Be*, tabel risiko | Custom Rust Table Grid Engine (`svg` crate) |
| `stat_chart` | Grafik batang komparatif, garis tren triwulanan, proporsi IKU/anggaran | `plotters` (`SVGBackend`) |
| `callout_summary` | Kartu sorotan angka makro (KPI), dasar hukum utama, *key takeaways* | Native SVG Card Builder (`svg` crate) |
| `quadrant_matrix` | Diagram Kartesius 2x2 pemetaan prioritas (*Dampak vs. Kemudahan/Urgensi*) | Custom Rust Quadrant Builder (`svg` crate) |

### 2.3. Taksonomi Semantik Multi-Domain

#### A. Klaster Regulasi, Korespondensi, Kelembagaan & Monev (Mode Dokumen / Kanvas)
- **Regulasi & Legalisasi**:
  - *Ringkasan Draf Kebijakan / Raperda / RPP*: `callout_summary` + `structured_matrix` (Semula vs. Menjadi) + `flow_network` (`compose_briefing_canvas`, preset `executive_brief`).
  - *DIM & Harmonisasi*: `stat_chart` (proporsi status Setuju/Pending/Tolak) + `structured_matrix` (Matriks Isu & Solusi, preset `policy_matrix`).
  - *Pembagian Urusan Pemerintahan*: `isometric_stack` (Pusat/Provinsi/Kab-Kota) atau `structured_matrix` 3 kolom (`render_visual_block`, mode `print_a4`).
- **Korespondensi & Tata Naskah**:
  - *Sisipan Lampiran Nota Dinas & Telaahan Staf*: `callout_summary` (Rekomendasi) + `structured_matrix` (Opsi A vs. B) / `stat_chart` (mode `doc_attachment`).
  - *Pelacakan Disposisi & Kronologi Surat*: `chronological_timeline` + lencana status (bersinergi dengan data `ula_track_surat_detail`).
- **Kelembagaan & Proses Bisnis**:
  - *Arsitektur Tupoksi & Domain SPBE*: `isometric_stack` bertingkat 2.5D.
  - *Peta Proses Bisnis & SOP Lintas Unit*: `flow_network` (*swimlane* + *decision gateway*).
- **Perencanaan, Monev & Rapat**:
  - *Laporan Realisasi Anggaran & IKU*: `callout_summary` + `stat_chart` + `structured_matrix` (preset `performance_dash`).
  - *Notulensi Rapat & Action Plan*: `callout_summary` (Keputusan) + `structured_matrix` (PIC & Tenggat) + `flow_network` (preset `meeting_brief`).

#### B. Klaster Materi Paparan (`presentation_16x9`)
1. **Executive Hook**: `callout_summary` (3–4 KPI, font `32–48px`) + `stat_chart`.
2. **Perbandingan (As-Is vs. To-Be)**: `structured_matrix` 2 kolom (maks 4–5 poin paralel/kolom).
3. **Pilar Kebijakan Strategis**: `isometric_stack` atau Kartu Pilar Vertikal (maks 5 pilar/slide).
4. **Peta Jalan (Roadmap)**: `chronological_timeline` horizontal (maks 5 *milestone*).
5. **Alur Tata Kelola**: `flow_network` *Left-to-Right* (maks 6–8 *node*/slide).
6. **Analisis Risiko & Mitigasi**: `structured_matrix` 3 kolom + kode warna status.
7. **Deep-Dive Evaluasi Data**: `stat_chart` (65% kiri) + `callout_summary` (35% kanan).
8. **Matriks Prioritas (2x2)**: `quadrant_matrix` (maks 3–4 item/kuadran).

### 2.4. *2-Phase Dynamic Layout Engine* & Preset Fisik
1. **Fase 1 (`Measure`):** Menjalankan *word-wrap* Bahasa Indonesia deterministik per *grid span* (1–12) untuk menghitung tinggi minimum (*bounding box*).
2. **Fase 2 (`Arrange & Compose`):** Menyelaraskan tinggi baris dan menyusun `<g transform="translate(x, y)">` dalam SVG induk.
3. **Preset Fisik & *Overflow Guardrail*:**
   - `chatbot_canvas` (default): lebar `1200px`, tinggi *auto-grow*.
   - `doc_attachment`: lebar `1000px`, latar `#FFFFFF`, ekspor **PNG 300 DPI (`resvg`)** + SVG untuk sisipan `.docx`.
   - `presentation_16x9`: terkunci `1280x720` (PNG `@2x` `2560x1440` via `resvg`, font min `14px`). Jika tinggi `Measure > 720px`, engine mengembalikan `{"status": "overflow_detected", "current_height": ..., "max_height": 720, "suggested_action": "split_into_slides", "recommended_splits": ...}` agar *agent* memecah slide otomatis tanpa mengecilkan font.
4. **Keamanan Kanvas (CSP/XSS-Safe):** *Self-contained SVG* (ikon vektor `<path>`, *system font stack*), *sanitizer* memblokir `<script>`, `on*`, dan URI eksternal (`http://`/`https://`), dengan target latensi `< 150ms`.

---

## 3. Kepatuhan Regulasi Infrastruktur Workspace

Agar selaras dengan aturan [`AGENTS.md`](../../AGENTS.md) dan [`Cargo.toml`](../../Cargo.toml), implementasi mengikuti batasan berikut:

1. **Pola Eksekusi Bertahap (CLI On-Demand dulu, Daemon `rmcp` Opsional):**
   - **Tahap Awal (Zero New Port):** Bangun sebagai member Rust workspace `services/diagram-worker` (CLI *on-demand* via `stdin`/`stdout` JSON) yang dipanggil lewat `ProcessGuard` dari `mcp-office-server` (`:8017`) / `satria-mcp` (`:8107`). Pola ini tidak membutuhkan port baru dan menjaga konsumsi RAM *idle* = **0 MiB** (penting untuk host 7.8 GiB RAM).
   - **Tahap Lanjut (Jika dijadikan MCP Daemon `rmcp` mandiri):** Wajib mendaftarkan port baru (`8000–8999`) di [`config/port-registry.json`](../../config/port-registry.json), entri di [`config/modular-servers.json`](../../config/modular-servers.json), serta whitelist `mcpSettings.allowedDomains` di [`services/librechat/librechat.yaml`](../../services/librechat/librechat.yaml).
2. **Storage Isolation (*"Code is Code, Data is Storage"*):**
   - State kanvas untuk `mutate_visual_canvas` (`canvas_id`) dan berkas PNG/SVG yang diekspor wajib disimpan di `storage/diagrams/` (mis. `storage/diagrams/state/` dan `storage/diagrams/exports/`), **bukan** di `services/` atau `servers/`.
3. **Quality Gate & Keamanan (`rust-engineering` & `tool-implementer-standards`):**
   - Wajib lolos `cargo fmt --check`, `cargo clippy -- -D warnings`, dan `cargo test`.
   - Pemanggilan subprocess dari Python wajib memakai `ProcessGuard` (timeout ketat 5–10 detik, batas ukuran payload input) dan path canonicalization.
   - Untuk `flow_network`, prioritaskan *pure Rust* (`mermaid-svg` / `graphviz-rust`) sebelum menambah dependensi biner eksternal seperti Go/D2.
4. **Sinergi dengan Stack Eksisting:**
   - **LibreChat `Build & Diagram`:** Tetap mempertahankan `application/vnd.mermaid` (berpagar ```` ```mermaid ````) saat user butuh tab *Code* interaktif; gunakan `gov-canvas-mcp` (`image/svg+xml`) untuk visual komposit, timeline, matriks, isometrik, dan preset paparan.
   - **`mcp-office-server` (`:8017`):** PNG 300 DPI (`doc_attachment`) siap disisipkan ke `write_docx` / `generate_nota_dinas`; mode `presentation_16x9` melengkapi skill `deckcraft-paparan` (`compile_deck_outline`).

---

## 4. Rencana Implementasi Bertahap (Menunggu Persetujuan)

- **Fase 1 — Core Engine & Layout 2-Fase (`services/diagram-worker`):**
  - Setup crate di [`Cargo.toml`](../../Cargo.toml) (`serde`, `svg`, `resvg`, dan `rmcp` bila mode daemon diaktifkan).
  - Implementasi *12-column grid* (`Measure` & `Arrange`), `word-wrap` deterministik Bahasa Indonesia, *sanitizer* SVG, `callout_summary`, dan `structured_matrix`.
- **Fase 2 — Proyeksi Isometrik, Timeline & Kuadran:**
  - Implementasi `isometric_stack` (2.5D), `chronological_timeline`, dan `quadrant_matrix` beserta unit test bounding box.
- **Fase 3 — Alur Kerja & Grafik Statistik:**
  - Integrasi `mermaid-svg` / `graphviz-rust` untuk `flow_network` (dengan pengembalian pesan error baris ke-berapa untuk *self-correction*) dan `plotters` (`SVGBackend`) untuk `stat_chart`.
- **Fase 4 — Preset Output, Overflow Check, `mutate_visual_canvas` & `SKILL.md`:**
  - Implementasi mode `doc_attachment` (PNG 300 DPI), `presentation_16x9` (*overflow detector*), state mutasi di `storage/diagrams/state/`, integrasi MCP wrapper + update `config/modular-servers.json`, serta penyusunan `SKILL.md` untuk *agent*.

---

## 5. Risiko & Mitigasi

| Risiko | Dampak | Mitigasi |
|---|---|---|
| Perbedaan metrik lebar huruf *system font* di berbagai OS/viewer | Teks *overflow* tipis pada kotak sempit | Beri *safety margin* 10–15% pada estimasi lebar karakter di fase `Measure` |
| Cakupan sintaks `mermaid-svg` vs Mermaid.js klien | Fitur diagram tertentu belum terdukung | Jalankan *test suite* korpus diagram Bangda; pertahankan `application/vnd.mermaid` (berpagar) sebagai fallback interaktif LibreChat |
| Input payload terlalu besar / rekursif | Lonjakan CPU sesaat | Batasi ukuran JSON input & jumlah node/blok maksimum, serta terapkan timeout `ProcessGuard` |
