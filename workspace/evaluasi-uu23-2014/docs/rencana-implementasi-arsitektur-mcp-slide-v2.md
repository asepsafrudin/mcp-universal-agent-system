# Dokumentasi Rencana & Spesifikasi Implementasi — Arsitektur Mesin Paparan MCP Slide v2.1

> **Tanggal Penyusunan:** 2026-11-20  
> **Sumber Referensi:** `dokumentasi_arsitektur_pedoman_operasional_agen_mcp_slide.md` (v2.1)  
> **Baseline Eksisting:** Runtime **DeckCraft v0.18.1** (`~/.local/bin/deckcraft-cli`), [`scripts/build_paparan_deckcraft.py`](../scripts/build_paparan_deckcraft.py), dan Skill [`.agents/skills/deckcraft-paparan/SKILL.md`](../../../.agents/skills/deckcraft-paparan/SKILL.md)  
> **Status:** **SELESAI DIIMPLEMENTASIKAN & TERVERIFIKASI** (Fase 1, Fase 2, dan Fase 3 lulus `58 passed`)

---

## 1. Analisis Kelayakan & Pemetaan Manfaat (*Fit-Gap Analysis*)

Dokumen referensi **Arsitektur Dataset & Pedoman Operasional Agen MCP Slide (v2.1)** membawa prinsip fundamental yang sangat selaras dengan invariant proyek kita:
> *"Aturan yang bersifat deterministik (ritme visual, kelengkapan sitasi, batas kepadatan teks, provenance, verifikasi angka turunan, dan aksesibilitas dasar) **wajib ditegakkan oleh kode server/compiler**, bukan sekadar diminta melalui prompt."*

### 1.1 Perbandingan Baseline Eksisting vs Arsitektur v2.1

| Aspek | Kondisi Mesin Paparan Saat Ini (v1.0) | Penyempurnaan dari Referensi v2.1 | Nilai Tambah Nyata |
| :--- | :--- | :--- | :--- |
| **Otoritas Koordinat & Layout** | Koordinat `[x, y, w, h]` ditulis manual di fungsi Python (`build_paparan_deckcraft.py`) per slide. | Agen/skrip hanya mengirim `template_id` & `slot_id`; **compiler menyuntikkan koordinat** dari katalog otoritatif. | Menghilangkan risiko halusinasi koordinat, *overlap*, atau pergeseran margin saat membuat dek topik baru. |
| **Validasi Kepadatan Teks (*Density Gate*)** | Teks kepanjangan baru terdeteksi di akhir setelah render PNG (Visual QA Gate). | Tool `validate_slide_density` menghitung **estimasi baris** dengan faktor ekspansi Bahasa Indonesia ($1{,}25\times$) & `min_font_pt` **sebelum** render. | Mencegah *text overflow* sejak level JSON dan memberi `suggested_action` (`summarize`, `reduce_items`, `auto_paginate`). |
| **Verifikasi Angka Turunan** | Persentase/jumlah dihitung langsung di skrip khusus UU 23/2014; belum ada alat verifikasi umum bagi agen. | Tool `verify_numbers` menghitung deterministik (`delta_points`, `delta_pct`, `share`, `sum`, `yoy`, `cagr`) dan menerbitkan `verification_id` berbasis *hash*. | Mencegah LLM salah hitung mental atau memakai klaim hiperbolis (*"melonjak"*, *"akselerasi"*) tanpa bukti matematis. |
| **Ritme Visual & Kuota Layout** | Diatur manual oleh pembuat skrip. | Compiler menolak `template_id` identik berurutan (`E_TEMPLATE_REPEAT`) & membatasi `single_column` maksimal $\max(1, \lfloor 0{,}25 \times N_{\text{konten}} \rfloor)$ (`E_SINGLE_COLUMN_QUOTA`). | Dek presentasi selalu variatif, dinamis, dan tidak monoton. |
| **Integritas Sumber & Data Kosong** | Semua data diasumsikan sudah ada di `dashboard_status.json`. | Kontrak `provenance` (`factual`, `user_document`, `illustrative`), wajib `source_citation` (`E_CITATION_MISSING`), dan status eksplisit `needs_data`. | Nol karangan angka (*zero hallucination*) saat agen menyusun paparan dari dokumen baru yang datanya belum lengkap. |
| **Aksesibilitas & Naskah Bicara** | Naskah paparan (`naskah-paparan-12-slide.md`) ditulis terpisah dari skrip generator `.pptx`. | Kontrak `alt_text` wajib pada visual (`E_ALT_TEXT_MISSING`) dan `speaker_notes` bersitasi melekat di setiap objek slide. | Satu kali kompilasi menghasilkan `.pptx`, preview `.png`, sekaligus dokumen Markdown **Naskah Bicara & Sitasi** yang sinkron 100%. |

### 1.2 Keputusan Adaptasi (Mana yang Diadopsi vs Disesuaikan)

1. **Diadopsi Penuh (Prioritas Tinggi):**
   - Katalog **Master Component Library** & **Template Blueprints** (diadaptasi dengan dukungan ganda: koordinat persentase `coordinates_pct` untuk lintas-mesin **dan** koordinat poin `rect_pt` untuk kanvas DeckCraft `960 × 540 pt`).
   - Tiga primitif guardrail deterministik: `verify_numbers`, `validate_slide_density` (dengan faktor ekspansi Bahasa Indonesia $1{,}25\times$), dan `compile_deck_outline` beserta **9 kode error terstruktur**.
   - Kontrak metadata `provenance`, `source_citation`, `verification_ids`, `alt_text`, `speaker_notes`, dan representasi slot kosong `needs_data`.
   - SOP Operasional Agen 6 Langkah (termasuk titik persetujuan *outline* HITL dan batas maksimal 3× *retry* per slide / per dek).
2. **Disesuaikan dengan Arsitektur Lokal (Tanpa Beban Infrastruktur Baru):**
   - **Pencarian Aset (`search_slide_assets`):** Alih-alih membangun indeks vektor terpisah dari nol, tool ini akan dihubungkan ke **adapter data terkurasi lokal** (`storage/reports/*.json`, `*.jsonl`) dan server `mcp-knowledge-server` (`pgvector`) yang sudah berjalan di ekosistem MCP Unified Hub.
   - **Pipeline Hugging Face (`DocLayNet` & `ChartQA`):** **Ditunda / Tidak Diperlukan untuk Produksi Inti.** Dataset `DocLayNet` (dokumen potret) dan `ChartQA` (sintetis bahasa Inggris) tidak efisien untuk diunduh di lingkungan kerja saat ini. Sebagai gantinya, katalog template diisi langsung dari **7 Blueprint Eksekutif Kurasi Internal** yang sudah teruji pada DeckCraft v0.18.1, ditambah kumpulan *seed* `illustrative` lokal berukuran ringan untuk pengujian regresi (*Golden Set*).

---

## 2. Arsitektur Target Mesin Paparan v2.1 (4 Lapis Deterministik)

Arsitektur 3 lapis yang sudah ada diperkuat dengan menyisipkan **Lapis 2 (Guardrail & Outline Compiler)** sebelum masuk ke **Lapis 3 (Engine Render DeckCraft)**:

```text
[Lapis 1: Data Faktual & Retrieval Aset]
Data Terkurasi (dashboard_status.json, strict-presentasi.jsonl, dokumen pengguna)
   ──► search_slide_assets() / Adapter Faktual (provenance: factual | user_document)
   ──► verify_numbers() ──► Menerbitkan verification_id (hash di session audit store)
        │
        ▼
[Lapis 2: Guardrail & Deterministic Outline Compiler]  ◄── (PENYEMPURNAAN BARU v2.1)
   ├── Katalog Otoritatif: slide_templates_v2.json & policy_rules_v2.json
   ├── validate_slide_density() ──► Cek estimasi baris (1,25x Bahasa Indonesia) & min_font_pt
   └── compile_deck_outline()   ──► Cek 9 aturan (E_TEMPLATE_REPEAT, E_CITATION_MISSING, dll.)
                                ──► Suntikkan coordinates_pct & rect_pt [x, y, w, h] (960x540 pt)
                                ──► Hasilkan Deck Outline JSON v2.1 Terverifikasi
        │
        ├──► [Output A] DeckCraft Command Compiler ──► paparan_commands.txt
        ├──► [Output B] Speaker Script Compiler    ──► naskah_paparan.md (otomatis dari speaker_notes)
        └──► [Output C] Multi-Engine Payload       ──► paparan_payload_v2.json
        │
        ▼
[Lapis 3: Engine Render & Design System]
DeckCraft Runtime (~/.local/bin/deckcraft-cli) + Master Template (.pptx)
   ──► deckcraft-cli run --in template.pptx --cmd-file ... --save out.pptx
        │
        ▼
[Lapis 4: Visual QA & Accessibility Gate]
   ──► deckcraft-cli render --all --scale 1.5 png/
   ──► Verifikasi visual (nol overlap, kontras >= 4.5:1, nol teks terpotong)
```

---

## 3. Spesifikasi Teknis Komponen yang Akan Diimplementasikan

### 3.1 Katalog Template Spasial (`catalog/slide_templates_v2.json`)

Setiap template mendefinisikan `grid_type`, kuota struktural/konten, serta daftar `slots` dengan koordinat persentase (`coordinates_pct`) sekaligus koordinat poin DeckCraft (`rect_pt` pada kanvas `960 × 540 pt`, area konten efektif `864 × 476 pt`):

| `template_id` | `grid_type` | Kategori Kuota | Susunan Slot Utama & Batas Kepadatan (`max_lines`, `min_font_pt`) |
| :--- | :--- | :--- | :--- |
| `tpl_cover_executive_v2` | `cover` | Struktural (Non-Kuota) | `slot_title` (2 baris, 36 pt), `slot_subtitle` (2 baris, 14 pt), `slot_highlight_pills` (`metric_card_group`, maks 3 item) |
| `tpl_section_divider_v2` | `section_divider` | Struktural (Non-Kuota) | `slot_section_badge` (1 baris), `slot_title` (2 baris, 28 pt), `slot_context` (3 baris, 13 pt) |
| `tpl_single_narrative_v2` | `single_column` | Konten (Dibatasi Kuota $\le 25\%$) | `slot_title` (2 baris, 20 pt), `slot_main` (`narrative_block` / `process_flow`, maks 10 baris, `min_font_pt: 12`) |
| `tpl_two_col_split_v2` | `two_column` | Konten | `slot_title`, `slot_left` (`w: 416 pt`, maks 11 baris, `min_font_pt: 11.5`), `slot_right` (`w: 416 pt`, maks 11 baris, `min_font_pt: 11.5`) |
| `tpl_hybrid_chart_callout_v2` | `hybrid` | Konten | `slot_title`, `slot_chart` (`chart_dataset`, `w: 536 pt`), `slot_callout` (`narrative_block` / `metric_card_group`, `w: 304 pt`, maks 10 baris) |
| `tpl_grid_three_pillars_v2` | `grid_matrix` | Konten | `slot_title`, `slot_col_1`, `slot_col_2`, `slot_col_3` (masing-masing `w: 272 pt`, gutter `24 pt`, maks 9 baris, `min_font_pt: 11`) |
| `tpl_grid_kpi_and_table_v2` | `grid_matrix` | Konten | `slot_title`, `slot_kpi_strip` (`metric_card_group`, 3–4 kartu atas), `slot_table` (`comparison_table`, maks 6 baris data, `min_font_pt: 10.5`) |
| `tpl_auto_paged_table_v2` | `grid_matrix` | Konten | `slot_title`, `slot_full_table` (`comparison_table`, maks 5 kolom × 7 baris per slide, `min_font_pt: 10`) |

### 3.2 Spesifikasi 7 Tipe Komponen (`catalog/component_schema_v2.json`)

1. **`slide_title`**: `{ "text": str, "subtitle": str? }` — Wajib berupa *Action Title* deklaratif ($\le 14$ kata).
2. **`metric_card_group`**: `{ "cards": [{ "label": str, "value": str, "delta": str?, "status": "positive"|"negative"|"neutral", "subtext": str }] }` (maksimal 4 kartu per grup).
3. **`chart_dataset`**: `{ "chart_type": "bar"|"column"|"line"|"pie", "value_semantics": "cumulative"|"periodic"|"snapshot", "unit": str, "alt_text": str, "data_points": [{ "label": str, "value": float }], "key_takeaway": str }`.
4. **`comparison_table`**: `{ "headers": list[str], "rows": list[list[str]], "col_widths_pt": list[int]?, "highlight_rules": dict? }`.
5. **`process_flow`**: `{ "steps": [{ "step_num": int, "title": str, "description": str }] }` (3–5 langkah, $\le 15$ kata/langkah).
6. **`narrative_block`**: `{ "heading": str?, "bullets": list[str], "accent_tone": str? }`.
7. **`status_needs_data`** (Representasi slot kosong): `{ "status": "needs_data", "missing": list[str] }`.

### 3.3 Rumus Deterministik `validate_slide_density`

Untuk setiap slot teks/narasi/tabel dengan lebar kotak `w_pt` (dikurangi padding horizontal $28\text{ pt}$) dan ukuran huruf `font_pt`:
1. **Kapasitas karakter efektif per baris (Bahasa Indonesia):**
   $$\text{chars\_per\_line} = \left\lfloor \frac{w_{\text{efektif}}}{0{,}55 \times \text{font\_pt} \times 1{,}25} \right\rfloor$$
   *(Faktor $1{,}25\times$ mengompensasi panjang kata morfologis Bahasa Indonesia dibanding Bahasa Inggris).*
2. **Estimasi jumlah baris (`actual_lines`):**
   $$\text{actual\_lines} = \sum_{i \in \text{paragraf/bullet}} \max\left(1, \left\lceil \frac{\text{len}(\text{teks}_i)}{\text{chars\_per\_line}} \right\rceil\right)$$
3. **Aturan Pelanggaran:**
   - Jika `actual_lines > slot.max_lines`, atau ukuran huruf yang dibutuhkan agar muat $< \text{slot.min\_font\_pt}$, kembalikan `valid: false` beserta `suggested_action`:
     - `summarize` (jika narasi/bullet terlalu panjang),
     - `reduce_items` (jika jumlah poin/baris melebihi `max_items_estimate`),
     - `change_component` (jika `component_type` tidak ada di dalam `slot.accepts`),
     - `change_template` (jika kepadatan lebih cocok untuk `two_column` / `grid_matrix`).

### 3.4 Verifikator Angka Deterministik (`verify_numbers`)

- **Input:** Daftar klaim `[{ "claim_id": str, "type": "delta_points"|"delta_pct"|"yoy"|"sum"|"share"|"cagr", "series": list[float], "total_ref": float?, "stated": str }]`.
- **Proses:**
  1. Menghitung nilai eksak dari `series` (mis. `delta_points`: $[x_1 - x_0, x_2 - x_1, \dots]$; `share`: $x_i / \text{total\_ref} \times 100$).
  2. Memeriksa kesesuaian angka yang disebut di dalam `stated` (toleransi pembulatan $\pm 0{,}5$ poin atau $\pm 1\%$ sesuai konvensi).
  3. Memeriksa **Kamusal Tren Terlarang**: menolak kata *"melonjak"*, *"eksponensial"*, *"akselerasi tajam"*, atau *"rekor"* apabila laju kenaikan antar-periode konstan atau $< 15\%$.
  4. Menerbitkan `verification_id = "ver_" + sha256(f"{session_secret}:{series}:{type}:{stated}")[:10]` dan menyimpannya ke `storage/reports/paparan/audit_verifications.json`.

### 3.5 Penegakan 9 Kode Error pada `compile_deck_outline`

Compiler memeriksa seluruh slide secara idempotent dan menolak kompilasi (`ok: false`) jika ditemukan salah satu pelanggaran berikut:

| Kode Error | Kondisi Pemicu | Hint Perbaikan Otomatis |
| :--- | :--- | :--- |
| `E_TEMPLATE_REPEAT` | `slides[i].template_id == slides[i-1].template_id` | Ganti salah satu dengan variasi grid lain (`two_column`, `grid_matrix`, `hybrid`). |
| `E_SINGLE_COLUMN_QUOTA` | Jumlah slide konten `single_column` $> \max(1, \lfloor 0{,}25 \times N_{\text{konten}} \rfloor)$ | Pindahkan isi ke `two_column` atau `grid_matrix`. |
| `E_SLOT_TYPE` | `component_type` tidak terdaftar pada `slot.accepts` | Sesuaikan `component_type` atau pilih template yang menerima komponen tersebut. |
| `E_CITATION_MISSING` | Slot konten faktual atau `speaker_notes` tidak menyertakan `source_citation` | Tambahkan sumber dokumen/halaman/record ID kanonik. |
| `E_PROVENANCE` | Aset berstatus `provenance: "illustrative"` masuk ke dek `mode: "final"` | Ganti dengan data `factual` / `user_document` atau ubah ke `status: "needs_data"`. |
| `E_DENSITY` | Re-validasi `validate_slide_density` pada payload gagal | Ringkas teks sesuai `limit` baris atau pecah tabel ke slide lanjutan. |
| `E_UNVERIFIED_NUMBER` | Slot memuat klaim selisih/persentase/tren tanpa `verification_id` yang sah di audit log | Panggil `verify_numbers` terlebih dahulu dan lampirkan `verification_id`. |
| `E_ALT_TEXT_MISSING` | Komponen `chart_dataset` / visual tidak memiliki `alt_text` ($\ge 15$ karakter) | Tambahkan deskripsi `alt_text` yang menjelaskan tren dan angka utama grafik. |
| `W_NEEDS_DATA` *(Warning)* | Terdapat slot dengan `status: "needs_data"` | Lolos kompilasi outline dengan `warnings`, namun renderer `.pptx` memblokir mode cetak final kecuali `allow_placeholders: true`. |

---

## 4. Peta Berkas & Struktur Direktori Target

Agar bersih, modular, dan mematuhi *Storage Isolation* (`AGENTS.md`), implementasi dibagi ke dalam modul engine, katalog, dan artefak keluaran:

```text
/home/aseps/MCP/
├── .agents/skills/deckcraft-paparan/
│   └── SKILL.md                                  # Diperbarui dengan SOP 6 Langkah & Guardrail v2.1
├── servers/office/tools/
│   └── slide_mcp_tools.py                        # (Opsional Fase 3) Ekspos tool MCP: verify_numbers, validate_slide_density, compile_deck_outline
└── workspace/evaluasi-uu23-2014/
    ├── design/
    │   ├── template_uu23_bangda.pptx             # Master Template .pptx (sudah ada)
    │   ├── slide_templates_v2.json               # Katalog blueprint & koordinat slot otoritatif
    │   ├── component_schema_v2.json              # Skema JSON 7 komponen atomik
    │   └── slide_policy_v2.json                  # Aturan ritme visual, faktor 1.25x, & kamus diksi tren
    ├── scripts/
    │   ├── slide_engine/                         # Paket Python Compiler & Guardrail Deterministik
    │   │   ├── __init__.py
    │   │   ├── verifier.py                       # Implementasi verify_numbers + HMAC audit log
    │   │   ├── density.py                        # Implementasi validate_slide_density (1.25x ID)
    │   │   ├── compiler.py                       # Implementasi compile_deck_outline + 9 kode error
    │   │   └── render_deckcraft.py               # Translasi Outline JSON v2.1 -> DeckCraft cmd & Markdown naskah
    │   └── build_paparan_deckcraft.py            # Di-refactor menjadi pengguna slide_engine v2.1
    ├── tests/
    │   ├── test_paparan_deckcraft.py             # Uji regresi eksisting (tetap hijau)
    │   └── test_slide_engine_v2.py               # Golden Set & uji 9 kode error + density + verify_numbers
    └── storage/reports/paparan/                  # Artefak keluaran (terisolasi di storage/)
        ├── paparan_payload_v2.json               # Output terkompilasi (kontrak JSON v2.1)
        ├── audit_verifications.json              # Log hash verification_id sesi
        ├── paparan_uu23_commands.txt             # Baris perintah DeckCraft
        ├── paparan_uu23_2014.pptx                # Berkas presentasi final
        └── png/                                  # Hasil render Visual QA Gate
```

---

## 5. Rencana Implementasi Bertahap (Fase Bernomor)

Sesuai norma proyek (**rencana $\rightarrow$ setujui $\rightarrow$ fase bernomor**), pekerjaan dibagi menjadi 4 fase terukur:

### Fase 1 — Katalog Otoritatif & Mesin Guardrail (`slide_engine`)
- **Ruang Lingkup:**
  1. Menyusun `design/slide_templates_v2.json`, `design/component_schema_v2.json`, dan `design/slide_policy_v2.json`.
  2. Membangun `scripts/slide_engine/verifier.py` (`verify_numbers`) dan `scripts/slide_engine/density.py` (`validate_slide_density` dengan faktor ekspansi Bahasa Indonesia $1{,}25\times$).
  3. Membangun `scripts/slide_engine/compiler.py` (`compile_deck_outline`) yang menegakkan ke-9 kode error (`E_TEMPLATE_REPEAT` s.d. `E_ALT_TEXT_MISSING`) serta menyuntikkan `coordinates_pct` dan `rect_pt` secara otomatis.
- **Gerbang Verifikasi Fase 1:**
  - Unit test `tests/test_slide_engine_v2.py` lulus 100% untuk seluruh 9 skenario penolakan kode error, perhitungan `verify_numbers`, ekspansi teks Bahasa Indonesia $1{,}25\times$, rumus kuota `single_column` pada dek kecil ($\le 3$ slide) maupun dek besar (12 slide), serta skenario `needs_data` dan *prompt injection defense*.

### Fase 2 — Compiler DeckCraft & Migrasi Paparan 12 Slide UU 23/2014
- **Ruang Lingkup:**
  1. Membangun `scripts/slide_engine/render_deckcraft.py` untuk menerjemahkan JSON hasil `compile_deck_outline` menjadi instruksi `deckcraft-cli` (`--cmd-file`) dan naskah bicara Markdown (`speaker_notes` + daftar sitasi).
  2. Memigrasikan `scripts/build_paparan_deckcraft.py` agar menggunakan `verify_numbers` $\rightarrow$ `validate_slide_density` $\rightarrow$ `compile_deck_outline` $\rightarrow$ `render_deckcraft`.
  3. Merender ulang `paparan_uu23_2014.pptx` dan preview PNG 12 slide, serta memverifikasi dengan Visual QA Gate.
- **Gerbang Verifikasi Fase 2:**
  - `pytest tests/test_paparan_deckcraft.py tests/test_slide_engine_v2.py` lulus 100% (*hijau*).
  - Seluruh 12 slide lolos `compile_deck_outline` dengan `0` error, memiliki `verification_id` sah untuk seluruh klaim persentase/porsi, memiliki `alt_text` pada seluruh chart, dan hasil render PNG bebas *overlap*.

### Fase 3 — Integrasi Tool MCP & Pembaruan Skill `deckcraft-paparan`
- **Ruang Lingkup:**
  1. Mengekspos primitif `verify_numbers`, `validate_slide_density`, `compile_deck_outline`, dan pembacaan katalog template sebagai tool MCP di `servers/office/` (atau modul CLI pendamping MCP) sehingga agen AI dapat memanggilnya secara interaktif.
  2. Memperbarui `.agents/skills/deckcraft-paparan/SKILL.md` dengan SOP 6 Langkah, kontrak `provenance`, dan daftar kode error server.
- **Gerbang Verifikasi Fase 3:**
  - `make gate` / `pytest` pada suite `servers/office` dan `workspace/evaluasi-uu23-2014` lulus hijau.

---

## 6. Keputusan / Konfirmasi yang Diperlukan dari Pengguna

Sebelum kita memulai **Fase 1**, mohon konfirmasi atau arahan atas 2 hal berikut:
1. **Cakupan Fase Eksekusi:** Apakah Anda setuju dengan pembagian **Fase 1 $\rightarrow$ Fase 2 $\rightarrow$ Fase 3** di atas, dan ingin kita mulai mengeksekusi **Fase 1 & Fase 2** terlebih dahulu pada `workspace/evaluasi-uu23-2014`?
2. **Penempatan Eksposur MCP (Fase 3):** Apakah tool guardrail slide (`verify_numbers`, `validate_slide_density`, `compile_deck_outline`) cukup disediakan sebagai paket Python + CLI di `workspace/evaluasi-uu23-2014/scripts/slide_engine/` terlebih dahulu, atau sekaligus didaftarkan sebagai tool baru di dalam `mcp-office-server` (`servers/office/`)?
