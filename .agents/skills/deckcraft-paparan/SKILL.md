---
name: deckcraft-paparan
description: SOP operasional ArtCraft (DeckCraft) CLI & MCP untuk menyusun, merender, dan memverifikasi paparan .pptx berbasis data terkurasi (Arsitektur 3 Lapis + Design System + Visual QA Gate).
---

# DeckCraft Paparan — SOP Operasional & Design System

Panduan standar untuk mengoperasikan **DeckCraft (`~/.local/bin/deckcraft-cli`)** dalam membangun paparan `.pptx` yang handal (angka terverifikasi dari data) dan premium (tata letak konsisten, bersih, bebas overlap).

---

## 1. Arsitektur 3 Lapis

1. **Lapis 1 — Data & Narasi Deterministik:**
   - Dilarang mengarang angka. Baca seluruh metrik dan rincian langsung dari berkas data terkurasi (mis. `storage/reports/dashboard_status.json` pada `evaluasi-uu23-2014`).
   - Padatkan tiap slide menjadi: 1 *action-title* (≤12 kata), 1 subjudul konteks, dan maksimal 3–4 kartu/poin atau 1 visual utama (chart/tabel).
2. **Lapis 2 — Engine Render & Design System (`deckcraft-cli`):**
   - Gunakan `deckcraft-cli run --cmd-file <file> --save <out.pptx>` untuk eksekusi batch deterministik, atau MCP server `deckcraft` (`deckcraft-cli mcp`) untuk penyuntingan interaktif.
   - Bila ada elemen kompleks yang belum optimal pada rilis DeckCraft aktif, gunakan `python-pptx` + `libreoffice` sebagai pelengkap/fallback hibrida.
3. **Lapis 3 — Visual QA Gate (Wajib):**
   - Render setiap slide ke PNG (`deckcraft-cli render <file.pptx> --all --scale 1.5 <dir_png>/`).
   - Buka dan periksa PNG hasil render: pastikan nol teks terpotong, nol overlap, margin konsisten, dan kontras terbaca.
   - Uji kompatibilitas lintas-aplikasi dengan `libreoffice --headless --convert-to pdf <file.pptx>` bila paparan akan didistribusikan.

---

## 2. Aturan Design System (Kanvas 960 × 540 pt)

- **Margin aman:** `48 pt` kiri/kanan, `28 pt` atas, `36 pt` bawah (area konten efektif `864 × 476 pt`).
- **Palet Warna Resmi (Pemerintahan / Kebijakan):**
  - Primary Navy: `#0F2942` (sampul, header bar, judul)
  - Accent Amber: `#D97706` / `#FBBF24` (strip aksen, sorotan prioritas)
  - Success Emerald: `#059669` (indikator lolos/hijau)
  - Canvas Slate: `#F8FAFC` (latar isi slide), Card White: `#FFFFFF`, Border: `#E2E8F0`
  - Teks utama: `#1E293B`, Teks sekunder: `#475569` / `#64748B`
- **Tipografi & Hierarki:**
  - Judul sampul: `36–40 pt` bold; *Action-title* isi: `22–24 pt` bold; Subjudul: `12–13 pt`; Isi kartu/tabel: `12–13 pt`.
- **Aturan Komponen (Berdasarkan Uji PoC v0.18.1):**
  - **`roundRect` besar:** selalu terapkan `shape.smoothCorners={"smoothing":60,"radius":8}` agar sudut lengkung proporsional dan modern.
  - **Tabel (`insert.table`):** selalu atur lebar kolom eksplisit dengan `table.columnWidth` (mis. `keepTotal: true` atau atur kolom `0..N-1`) agar label teks panjang tidak ter-wrap di tengah kata.
  - **Chart (`insert.chart`):** aktifkan `dataLabels: true` dan `gridlines: true` pada `chart.options` agar nilai langsung terbaca.

---

## 3. Batasan & Storage Isolation

- **Storage isolation:** seluruh artefak keluaran (`.txt` perintah, `.pptx`, `.pdf`, `.png`) **wajib** disimpan di `storage/` (mis. `storage/reports/paparan/`).
- **MCP Confined Roots:** server MCP `deckcraft` dikonfigurasi dengan `--automation-read-root /home/aseps/MCP/workspace` dan `--automation-write-root /home/aseps/MCP/workspace/evaluasi-uu23-2014/storage`.
- **Dilarang `sudo`** dan dilarang mengubah `inputs/` atau data master saat menyusun paparan.
