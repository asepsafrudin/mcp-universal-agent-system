# Referensi Mesin Paparan Populer & Pola Adopsi di Ekosistem MCP

> **Tanggal Kurasi:** 2026-11-19  
> **Konteks:** Pengayaan mesin paparan `evaluasi-uu23-2014` di atas runtime **DeckCraft v0.18.1** (`~/.local/bin/deckcraft-cli`).

---

## 1. Peta Mesin Paparan Populer & Ekosistem MCP

### A. Mesin `.pptx` Programatik & MCP-Ready (Editable PowerPoint)

| Mesin / Proyek | Basis | Kekuatan Utama | Relevansi Adopsi di MCP |
| :--- | :--- | :--- | :--- |
| **DeckCraft** (`storytold/deckcraft`) | Rust (CLI + MCP) | Perintah granular (`--cmd-file` & `mcp`), render PNG bawaan cepat tanpa LibreOffice, `--automation-read/write-root` | **Engine utama aktif** (`v0.18.1`) |
| **PptxGenJS** | Node.js / TS | Standar industri agentic `.pptx`; model objek JSON-like presisi untuk tabel, chart, dan layout grid | Referensi pola **Layout DSL / Grid Helper** |
| **Office-PowerPoint-MCP-Server** (`GongRzhe`) | Python (`python-pptx`) | 30+ tool MCP tematik (master slide, chart, round-trip `.pptx`) | Pelengkap/fallback untuk manipulasi XML `.pptx` spesifik atau injeksi template |
| **MarpToPptx** (`jongalloway/pptx-tools`) | .NET (`--mcp`) | Mengkompilasi Markdown Marp langsung menjadi `.pptx` native editable | Referensi pola **Markdown-to-PPTX** cepat |

### B. Mesin *Slides-as-Code* (Web / PDF / Riset)
- **Marp (`marp-cli` / `masaki39/marp-mcp`):** Sintaks Markdown ringkas dan tahan error LLM; ideal untuk dek rapat cepat atau auto-build CI/CD (HTML/PDF/PPTX).
- **Slidev (`slidev-mcp`):** Berbasis Vite + Vue + Markdown; terbaik untuk paparan teknis/arsitektur interaktif dan *live code*.
- **Quarto:** Berbasis Pandoc; mampu mengeksekusi blok kode Python/R langsung di dalam slide untuk laporan analitik.
- **Typst:** Pengganti LaTeX modern dengan kompilasi milidetik dan kontrol tipografi presisi untuk keluaran PDF resmi.

---

## 2. Standar Desain Paparan Eksekutif (McKinsey / BCG / Bain)

1. **Pyramid Principle & SCQA (*Lead with the Answer*):**
   - Mulai dari kesimpulan/keputusan utama di slide pembuka, turunkan ke 3–4 pilar pendukung (**MECE**), dan topang tiap pilar dengan data.
2. **Action Title (Bukan Topic Title):**
   - Setiap judul slide harus berupa **kalimat utuh deklaratif** yang menyatakan *"so what?"* (uji alur: membaca judul slide 1 sampai akhir membentuk ringkasan cerita eksekutif yang utuh).
3. **4 Pola Grid Layout Baku:**
   - **3-Column Pillar (*Rule of Three*):** 3 kolom sejajar dengan gutter seragam.
   - **Split Comparison:** 50/50 atau 60/40 untuk *Before vs After*, *Siap vs Prioritas*, atau *Opsi A vs B*.
   - **Anchor Chart + Context Panel:** 60–70% area untuk visual/chart utama + 30–40% panel samping berisi poin *"so what"*.
   - **Driver / Issue Tree:** alur kiri-ke-kanan untuk membedah struktur atau akar masalah.
4. **Visual Hygiene:**
   - *One idea, one slide*; palet warna terbatas (latar netral + 1 warna jangkar + 1 warna aksen); sitasi sumber & nomor halaman di footer setiap slide.

---

## 3. Pola Terbaik untuk Diadopsi di MCP Kita

1. **Template-First Injection:** Memakai `.pptx` *Master Template* instansi (`file.open` / `slide.reuse`) agar branding, kop, dan footer konsisten tanpa menggambar ulang latar dari nol.
2. **High-Level Layout Primitives:** Membungkus koordinat `(x, y, w, h)` menjadi fungsi grid (`three_pillars`, `chart_plus_callout`, `auto_paged_table`) agar LLM/skrip tidak rawan salah hitung koordinat dan tabel panjang otomatis terpecah ke slide lanjutan (*auto-pagination*).
3. **Visual QA Render Loop:** Siklus wajib `deckcraft-cli render` → inspeksi PNG (cek overlap, clipping, kontras) sebelum `.pptx` dirilis.
4. **Dual-Output Opsional:** DeckCraft untuk `.pptx` eksekutif editable; Marp dapat ditambahkan bila sewaktu-waktu butuh dek Markdown super cepat.
