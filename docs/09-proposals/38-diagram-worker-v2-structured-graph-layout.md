# 38 — Proposal & Arsitektur `diagram-worker` v2: Structured Graph Layout (`graphlay`) & Precision Text Metrics (`ab_glyph`)

> **Status:** Disetujui untuk Implementasi (Bertahap — Lanjutan dari Proposal 34)  
> **Tanggal:** 28 Desember 2026  
> **Rujukan:** [`34-adopsi-mermaid-svg-rust-renderer.md`](./34-adopsi-mermaid-svg-rust-renderer.md), [`services/diagram-worker/Cargo.toml`](../../services/diagram-worker/Cargo.toml), [`servers/office/tools/gov_canvas_tools.py`](../../servers/office/tools/gov_canvas_tools.py), [`.agents/skills/gov-canvas-mcp/SKILL.md`](../../.agents/skills/gov-canvas-mcp/SKILL.md)

---

## 1. Latar Belakang & Tujuan

`services/diagram-worker` (Fase 1–4 dari Proposal 34) telah menyediakan sintesis visual komposit 12-kolom untuk `gov-canvas-mcp` menggunakan `mermaid-svg`, `plotters`, dan `resvg`. Namun terdapat dua keterbatasan struktural pada implementasi awal:

1. **`flow_network` bergantung penuh pada sintaks teks Mermaid:** AI *agent* harus menyusun string Mermaid yang rentan *syntax error* pada graf kompleks atau struktur node-edge terprogram.
2. **Estimasi lebar teks masih berbasis heuristik jumlah karakter:** Fungsi `estimate_chars_per_width()` di `services/diagram-worker/src/layout.rs` memakai rasio rata-rata lebar karakter (`0.58 * font_size`) dengan *safety margin* 12%, bukan metrik *glyph* font aktual.

Proposal ini merancang peningkatan **v2** dalam Rust murni (tanpa *headless browser* maupun biner C Graphviz):

- **Primitif baru `structured_graph`:** Menerima payload JSON terstruktur (`nodes`, `edges`, `groups`, `direction`) dan memetakannya ke mesin tata letak Sugiyama/tree deterministik **`graphlay`** (`0.5.0`) untuk menghasilkan SVG bersih (serta opsi evaluasi lanjutan `elkr` bila diperlukan untuk *nested containers* & *orthogonal routing* kompleks).
- **Pengukuran teks presisi (`ab_glyph`):** Memuat font sistem yang tersedia (dengan *fallback* aman ke heuristik eksisting bila tidak ada font di lingkungan *headless*) agar *bounding box* kotak dan *word-wrap* lebih akurat.
- **Backward Compatibility penuh:** Primitif `flow_network` (Mermaid) dan seluruh kontrak `office.json` tetap dipertahankan tanpa perubahan *breaking*.

---

## 2. Desain Teknis

### 2.1. Skema Input `structured_graph` (`schema.rs`)

```rust
#[derive(Debug, Clone, Deserialize, Serialize)]
pub struct StructuredGraphData {
    #[serde(default)]
    pub title: Option<String>,
    #[serde(default)]
    pub direction: Option<String>, // "TB" (default) | "LR"
    #[serde(default)]
    pub groups: Vec<GraphGroup>,
    #[serde(default)]
    pub nodes: Vec<GraphNode>,
    #[serde(default)]
    pub edges: Vec<GraphEdge>,
}
```

- Setiap `GraphNode` memiliki `id`, `label`, `group_id` (opsional), dan `tone` (opsional: `info`, `success`, `warning`, `danger`, `neutral`).
- Setiap `GraphEdge` memiliki `from`, `to`, dan `label` (opsional).
- Setiap `GraphGroup` memiliki `id` dan `label`.

### 2.2. Mesin Tata Letak & Rendering (`layout.rs` & `svg_render.rs`)

1. **Pengukuran Teks (`ab_glyph`):**
   - Mencari berkas font TrueType/OpenType standar pada sistem Linux (mis. DejaVu Sans / Liberation Sans / Noto Sans) saat inisialisasi.
   - Menghitung lebar piksel aktual string untuk `word_wrap` dan estimasi dimensi node sebelum diserahkan ke `graphlay`.
   - Jika berkas font tidak ditemukan, otomatis *fallback* ke `estimate_chars_per_width()` tanpa gagal.
2. **Tata Letak Graf (`graphlay`):**
   - Mengonversi `StructuredGraphData` ke graf `graphlay` (tata letak berlapis Sugiyama).
   - Mengekstrak posisi node, grup, dan jalur *edge* atau merender SVG deterministik yang kemudian dibungkus ke dalam komponen `<g>` di kanvas 12-kolom `diagram-worker` dan disanitasi oleh `sanitize_svg()`.

### 2.3. Integrasi MCP & Skill

- **Tool MCP (`servers/office/tools/gov_canvas_tools.py`):** Menambahkan dokumentasi primitif `structured_graph` pada deskripsi schema `render_visual_block` dan `compose_briefing_canvas`, tetap melewati `ProcessGuard` timeout dan batas ukuran input.
- **Skill (`gov-canvas-mcp/SKILL.md`):** Menambahkan panduan pemilihan antara `structured_graph` (graf terstruktur JSON) dan `flow_network` (Mermaid ringkas).

---

## 3. Rencana Tahapan & Gerbang Verifikasi

1. **Fase 0 (`docs/`):** Proposal 38 + pembaruan indeks `docs/09-proposals/README.md` & status Proposal 34.
2. **Fase 1 (`Cargo.toml` & `schema.rs`):** Tambah `graphlay` dan `ab_glyph`, definisikan `StructuredGraphData` pada `PrimitiveKind`.
3. **Fase 2 (`layout.rs` & `svg_render.rs`):** Implementasi *text measurement* `ab_glyph` + adapter `graphlay` + sanitasi SVG + unit test.
4. **Fase 3 (`servers/office/` & `.agents/skills/`):** Perbarui deskripsi tool MCP, `SKILL.md`, dan tambah test integrasi di `servers/tests/test_gov_canvas_tools.py`.
5. **Fase 4 (Quality Gate):** `cargo fmt --check`, `cargo clippy -p diagram-worker -- -D warnings`, `cargo test -p diagram-worker`, `cargo build --release -p diagram-worker`, serta `pytest servers/tests/test_gov_canvas_tools.py servers/tests/test_office_server.py`.
