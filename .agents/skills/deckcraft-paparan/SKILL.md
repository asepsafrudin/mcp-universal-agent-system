---
name: deckcraft-paparan
description: SOP operasional ArtCraft (DeckCraft) CLI & MCP Slide Guardrail v2.1 untuk menyusun, memvalidasi, merender, dan memverifikasi paparan .pptx berbasis data terkurasi (Arsitektur 4 Lapis + Guardrail Deterministik + Design System + Visual QA Gate).
---

# DeckCraft Paparan & MCP Slide Guardrail v2.1 — SOP Operasional

Panduan standar untuk mengoperasikan **DeckCraft (`~/.local/bin/deckcraft-cli`)** bersama **Mesin Guardrail Deterministik v2.1 (`slide_engine` & `mcp-office-server`)** dalam membangun paparan `.pptx` yang akurat, bebas halusinasi angka/koordinat, dan konsisten secara visual.

---

## 1. Arsitektur 4 Lapis Deterministik (v2.1)

1. **Lapis 1 — Data Faktual, Provenance & Verifikasi Angka:**
   - Dilarang mengarang angka atau menghitung persentase/selisih secara mental.
   - Setiap aset komponen wajib memiliki `provenance` (`factual`, `user_document`, atau `illustrative`; aset `illustrative` dilarang masuk ke mode `final`).
   - Setiap klaim angka turunan (`delta_points`, `delta_pct`, `yoy`, `sum`, `share`, `cagr`) **wajib** diverifikasi lewat `verify_slide_numbers` (`verify_numbers`) untuk memperoleh `verification_id` berbasis *hash* di *audit store*.
2. **Lapis 2 — Guardrail & Deterministic Outline Compiler (`slide_engine` / `mcp-office-server`):**
   - Agen tidak mengirim koordinat manual; agen hanya memilih `template_id` dan `slot_id` dari katalog otoritatif (`design/slide_templates_v2.json`), lalu compiler yang menyuntikkan `grid_type`, `coordinates_pct`, dan `rect_pt` (`960 × 540 pt`).
   - Jalankan `validate_slide_density` (menggunakan estimasi jumlah baris dengan **faktor ekspansi Bahasa Indonesia $1{,}25\times$** dan `min_font_pt`).
   - Jalankan `compile_deck_outline` untuk menegakkan 9 aturan deterministik dan menghasilkan perintah DeckCraft (`--cmd-file`) sekaligus Markdown **Naskah Bicara & Sitasi**.
3. **Lapis 3 — Engine Render & Design System (`deckcraft-cli`):**
   - Eksekusi batch deterministik: `deckcraft-cli run --in <template.pptx> --cmd-file <file> --save <out.pptx>`.
   - Bila terdapat slot berstatus `needs_data`, renderer memblokir pencetakan final (`E_NEEDS_DATA_BLOCK`) kecuali `allow_placeholders=True`.
4. **Lapis 4 — Visual QA & Accessibility Gate (Wajib):**
   - Render setiap slide ke PNG (`deckcraft-cli render <file.pptx> --all --scale 1.5 <dir_png>/`).
   - Periksa PNG hasil render: pastikan nol teks terpotong, nol *overlap*, margin konsisten, kontras $\ge 4{,}5:1$, dan setiap chart memiliki `alt_text`.

---

## 2. SOP Operasional Agen (6 Langkah Wajib)

1. **Langkah 1 — Perencanaan Alur (*Outline Planning* & HITL):** Identifikasi topik, jumlah slide, `target_audience` (`pimpinan`, `teknis`, `publik`), dan `mode` (`final` atau `demo`). Tampilkan *outline* kepada pengguna dan tunggu persetujuan kecuali diminta mode cepat.
2. **Langkah 2 — Inspeksi Kebijakan & Katalog Template:** Baca `slide://rules/policy` dan `slide://templates/index` (via tool `read_slide_catalog_resource`), lalu muat `slide://templates/{grid_type}` hanya untuk jenis grid yang dibutuhkan. Patuhi aturan ritme visual:
   - Dilarang memakai `template_id` identik pada dua slide berurutan (`E_TEMPLATE_REPEAT`).
   - Jumlah slide konten `single_column` maksimal $\max(1, \lfloor 0{,}25 \times N_{\text{konten}} \rfloor)$ di luar `cover`/`section_divider`/`closing` (`E_SINGLE_COLUMN_QUOTA`).
3. **Langkah 3 — Pencarian Aset & Protokol Fallback:** Gunakan `search_slide_assets`. Jika data tidak tersedia, dilarang mengarang angka: isi slot dengan `status: "needs_data"` dan deskripsi pada `missing`.
4. **Langkah 4 — Verifikasi Angka & Validasi Kepadatan:** Panggil `verify_slide_numbers` untuk seluruh angka turunan (hindari kata tren kuat seperti *"akselerasi"*, *"melonjak"*, *"rekor"* tanpa bukti matematis), lengkapi `alt_text` pada chart, dan jalankan `validate_slide_density` (batas maksimal **3× retry per slide**).
5. **Langkah 5 — Kompilasi Outline Final & HITL Patching:**
   - Panggil `compile_deck_outline` (batas maksimal **3× retry per dek**). Tindak lanjuti kode error (`E_TEMPLATE_REPEAT`, `E_SINGLE_COLUMN_QUOTA`, `E_SLOT_TYPE`, `E_CITATION_MISSING`, `E_PROVENANCE`, `E_DENSITY`, `E_UNVERIFIED_NUMBER`, `E_ALT_TEXT_MISSING`).
   - Saat *editing* interaktif via prompt HITL untuk 1 slide tertentu, gunakan parameter `patch_slide` (`patch_deck_slide`) dan sajikan **`hitl_recommendations` (`Opsi_A` / `Opsi_B` / `Opsi_C`)** serta **`data_context_candidates`** kepada pengguna bila terdapat kelebihan kepadatan atau slot `needs_data`.
6. **Langkah 6 — Render DeckCraft, Pelaporan & Evaluasi Akurasi:**
   - Render ke `.pptx` dan `.png`, jalankan Visual QA Gate, lalu laporkan ringkasan slide, daftar sitasi, daftar slot `needs_data`, peringatan keamanan (*prompt injection defense*), dan metrik `agent_accuracy_telemetry`.
   - Untuk audit *Golden Set* dan simulasi *self-healing* agen, jalankan `python workspace/evaluasi-uu23-2014/scripts/evaluate_agent_catalog_accuracy.py`.

---

## 3. Aturan Design System (Kanvas 960 × 540 pt)

- **Margin aman:** `48 pt` kiri/kanan, `22–28 pt` atas, `36 pt` bawah (area konten efektif `864 × 476 pt`; footer sitasi di `y = 508 pt`).
- **Palet Warna:**
  - **Vibrant Light Theme (Dashboard Eksekutif):** Canvas `#FFFFFF` / `#F0F9FF`, Ink `#0F172A`, Muted `#475569`, Blue `#2563EB` (`#EFF6FF`), Teal `#0D9488` (`#F0FDFA`), Orange `#F97316` (`#FFF7ED`), Violet `#7C3AED` (`#F5F3FF`), Emerald `#10B981` (`#ECFDF5`).
  - **Executive Navy (Alternatif Formal):** Primary Navy `#0F2942`, Accent Amber `#D97706`, Canvas Slate `#F8FAFC`.
- **Aturan Komponen DeckCraft (`v0.18.1`):**
  - **`roundRect`:** selalu diikuti `shape.smoothCorners={"smoothing":60,"radius":8}`.
  - **Tabel (`insert.table`):** selalu atur lebar kolom eksplisit dengan `table.columnWidth` dan batasi maksimal 7 baris data per slide (*auto-pagination* dengan varian `tpl_grid_table_A_v2` dan `tpl_grid_table_B_v2`).
  - **Chart (`insert.chart`):** selalu aktifkan `dataLabels: true` dan `gridlines: true` pada `chart.options`.

---

## 4. Batasan & Storage Isolation

- **Storage isolation:** seluruh artefak keluaran (`paparan_payload.json`, `paparan_outline_v2.json`, `audit_verifications.json`, `naskah_paparan_v2.md`, `.txt`, `.pptx`, `.pdf`, `.png`) **wajib** disimpan di `storage/` (mis. `storage/reports/paparan/`).
- **Dilarang `sudo`** dan dilarang mengubah `inputs/` atau data master saat menyusun paparan.
