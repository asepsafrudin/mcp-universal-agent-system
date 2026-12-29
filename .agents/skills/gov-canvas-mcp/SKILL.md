---
name: gov-canvas-mcp
description: Panduan reasoning agent untuk menyusun visualisasi komposit pemerintahan (regulasi, korespondensi/Nota Dinas, kelembagaan, monev, dan slide paparan 16:9) menggunakan gov-canvas-mcp (render_visual_block, compose_briefing_canvas, mutate_visual_canvas).
---
# SOP Agent: Composable Rust Visual Synthesis (`gov-canvas-mcp`)

Skill ini menjadi panduan *reasoning* bagi AI Agent (termasuk `Build & Diagram` dan `Draft Naskah`) saat menerjemahkan konteks regulasi, Nota Dinas, data monev, atau materi paparan menjadi payload JSON terstruktur untuk **`gov-canvas-mcp`** (Rujukan Arsitektur: [`docs/09-proposals/34-adopsi-mermaid-svg-rust-renderer.md`](../../docs/09-proposals/34-adopsi-mermaid-svg-rust-renderer.md)).

> **Status Implementasi:** Jika binary/tool `gov-canvas-mcp` belum aktif di daftar tool sesi berjalan, gunakan fallback `application/vnd.mermaid` (wajib berpagar ```` ```mermaid ```` di dalam `:::artifact`) atau `text/html` bersih sesuai playbook LibreChat.

---

## 1. Aturan Pemilihan Tool

| Kebutuhan Pengguna | Tool Pilihan | Keterangan |
|---|---|---|
| Visualisasi tunggal (1 kronologi surat, 1 bagan SOP, 1 stack tupoksi, 1 grafik) | `render_visual_block` | Ringan, cocok untuk sisipan Nota Dinas (`doc_attachment`) |
| Graf arsitektur/alur terstruktur JSON (`nodes`, `edges`, `groups`) | `render_visual_block` (`type: "structured_graph"`) | Tata letak Sugiyama deterministik (`graphlay`), bebas risiko *syntax error* Mermaid |
| Gabungan 2–4 dimensi visual (KPI + Matriks + Alur/Grafik) dalam satu layar | `compose_briefing_canvas` | Grid 12-kolom otomatis (`Measure` → `Arrange`) |
| Revisi sebagian (ubah angka, tambah blok, pecah slide) pada kanvas aktif | `mutate_visual_canvas` | Gunakan `canvas_id` + `block_id`; hemat token |
| User butuh mengedit kode Mermaid langsung di tab *Code* LibreChat | `:::artifact{type="application/vnd.mermaid"}` | Wajib dibungkus ```` ```mermaid ... ``` ```` |

---

## 2. Matriks Keputusan Taksonomi Semantik

### A. Klaster Regulasi, Korespondensi, Kelembagaan & Monev
1. **Ringkasan Draf Kebijakan / Raperda / RPP** → `compose_briefing_canvas` (`preset: "executive_brief"`):
   `callout_summary` (Dasar Hukum) + `structured_matrix` (*Semula vs. Menjadi*) + `flow_network` (Mekanisme).
2. **Daftar Inventarisasi Masalah (DIM) & Harmonisasi** → `compose_briefing_canvas` (`preset: "policy_matrix"`):
   `stat_chart` (Proporsi Setuju/Pending/Tolak) + `structured_matrix` (Pasal, Masukan, Solusi).
3. **Pembagian Urusan Pemerintahan** → `render_visual_block` (`mode: "doc_attachment"`):
   `isometric_stack` (Pusat → Provinsi → Kab/Kota) atau `structured_matrix` 3 kolom.
4. **Sisipan / Lampiran Nota Dinas & Telaahan Staf** → `render_visual_block` (`mode: "doc_attachment"`):
   `callout_summary` (Rekomendasi) + `structured_matrix` (Opsi A vs. B) atau `stat_chart`.
5. **Pelacakan Disposisi & Kronologi Surat (ULA / Nota Dinas)** → `render_visual_block` (`type: "chronological_timeline"`):
   Sumber data langsung dari `ula_track_surat_detail` / `ula_search_korespondensi_bangda` (cantumkan tanggal, posisi, status).
6. **Arsitektur Tupoksi & Domain SPBE** → `render_visual_block` (`type: "isometric_stack"`).
7. **Peta Proses Bisnis & SOP Lintas Unit** → `render_visual_block` (`type: "flow_network"`, orientasi `LR` atau *swimlane*).
8. **Laporan Realisasi Anggaran & IKU** → `compose_briefing_canvas` (`preset: "performance_dash"`):
   `callout_summary` (KPI) + `stat_chart` + `structured_matrix` (Tindak Lanjut).
9. **Notulensi Rapat & Action Plan** → `compose_briefing_canvas` (`preset: "meeting_brief"`):
   `callout_summary` (Keputusan) + `structured_matrix` (PIC & Tenggat) + `flow_network`.

### B. Klaster Materi Paparan (`mode: "presentation_16x9"`)
- **1. Executive Hook:** `callout_summary` (maks 3–4 KPI, angka dominan) + `stat_chart` (1 tren).
- **2. Perbandingan (*As-Is vs. To-Be*):** `structured_matrix` 2 kolom (maks 4–5 poin paralel/kolom).
- **3. Pilar Kebijakan Strategis:** `isometric_stack` atau kartu vertikal (maks 5 pilar/slide).
- **4. Peta Jalan (*Roadmap*):** `chronological_timeline` horizontal (maks 5 *milestone*).
- **5. Alur Tata Kelola:** `flow_network` `LR` (maks 6–8 *node*/slide; pecah bila lebih).
- **6. Analisis Risiko & Mitigasi:** `structured_matrix` 3 kolom (*Risiko → Dampak → Mitigasi*) + badge warna status.
- **7. Deep-Dive Evaluasi Data:** `stat_chart` (span 8 kolom kiri) + `callout_summary` (span 4 kolom kanan).
- **8. Matriks Prioritas (2x2):** `quadrant_matrix` (maks 3–4 item/kuadran).

---

## 3. Protokol *Overflow Guardrail* & *Self-Correction*

1. **Saat `mode: "presentation_16x9"` mengembalikan `status: "overflow_detected"`:**
   - **DILARANG** memadatkan teks secara paksa atau meminta font < `14px`.
   - Baca `recommended_splits` dari respons tool, lalu pecah konten menjadi **Slide 1, Slide 2, dst.** dengan memanggil `compose_briefing_canvas` (atau `mutate_visual_canvas` untuk memangkas blok pada kanvas pertama dan membuat kanvas lanjutan untuk sisa blok).
2. **Saat `flow_network` mengembalikan `syntax_error` beserta nomor baris:**
   - Perbaiki sintaks Mermaid/graf sesuai pesan *stderr* baris terkait, lalu panggil ulang `render_visual_block` / `mutate_visual_canvas` sebelum menampilkan hasil ke pengguna.
3. **Kepatuhan Keamanan & Penyimpanan:**
   - Keluaran SVG langsung disematkan ke `:::artifact{identifier="..." type="image/svg+xml" title="..."}` (tanpa `<script>`, tanpa `on*`, tanpa URL eksternal).
   - Berkas PNG 300 DPI (`doc_attachment` / `presentation_16x9`) disimpan hanya di `storage/diagrams/exports/` agar siap dipakai oleh `mcp-office-server`.

---

## 4. Contoh *Few-Shot JSON Payload*

### Contoh 1: Kronologi Nota Dinas (`render_visual_block` · `doc_attachment`)
```json
{
  "mode": "doc_attachment",
  "title": "Linimasa Tindak Lanjut Nota Dinas 004-06/SD.II/TU.SUPD.II/I/2026",
  "block": {
    "block_id": "timeline_nd_004",
    "type": "chronological_timeline",
    "data": {
      "orientation": "vertical",
      "events": [
        {"date": "2026-01-06", "actor": "TU SUPD II", "label": "Penerbitan Nota Dinas", "status": "selesai"},
        {"date": "2026-01-07", "actor": "Loket ULA", "label": "Registrasi Agenda Masuk", "status": "selesai"},
        {"date": "2026-01-08", "actor": "Substansi PUU", "label": "Telaah & Disposisi Tim", "status": "proses"}
      ]
    }
  }
}
```

### Contoh 2: Ringkasan Draf Kebijakan (`compose_briefing_canvas` · `executive_brief`)
```json
{
  "mode": "chatbot_canvas",
  "preset": "executive_brief",
  "title": "Ringkasan Raperda Tata Kelola SPBE Daerah",
  "blocks": [
    {
      "block_id": "dasar_hukum",
      "type": "callout_summary",
      "col_span": 12,
      "data": {
        "cards": [
          {"label": "Dasar Hukum", "value": "UU 23/2014 & Perpres 95/2018"},
          {"label": "Pasal Perubahan", "value": "12 Pasal Krusial"},
          {"label": "Target Implementasi", "value": "TW II 2027"}
        ]
      }
    },
    {
      "block_id": "matriks_norma",
      "type": "structured_matrix",
      "col_span": 7,
      "data": {
        "headers": ["Pasal", "Semula", "Menjadi"],
        "rows": [
          ["Pasal 14", "Integrasi data bersifat opsional", "Wajib terhubung ke Portal Data Daerah"],
          ["Pasal 21", "Audit TIK 2 tahun sekali", "Audit keamanan & interoperabilitas tahunan"]
        ]
      }
    },
    {
      "block_id": "alur_mekanisme",
      "type": "flow_network",
      "col_span": 5,
      "data": {
        "direction": "LR",
        "mermaid": "flowchart LR\n  A[\"OPD Usul\"] --> B[\"Verifikasi Diskominfo\"]\n  B --> C[\"Integrasi Portal\"]"
      }
    }
  ]
}
```

### Contoh 3: Penanganan *Overflow* Slide `16:9` (`mutate_visual_canvas`)
Jika `compose_briefing_canvas` dengan `mode: "presentation_16x9"` mengembalikan `{"status": "overflow_detected", "recommended_splits": 2}`, pecah blok ke dua slide:
```json
{
  "canvas_id": "cv_paparan_01",
  "operations": [
    {"op": "remove_block", "block_id": "tabel_risiko_lanjutan"}
  ]
}
```
Lalu panggil `compose_briefing_canvas` baru untuk **Slide 2** yang khusus memuat `tabel_risiko_lanjutan`.
