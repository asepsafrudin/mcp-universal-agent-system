# Rencana — Integrasi & Operasional ArtCraft (DeckCraft) untuk Paparan `evaluasi-uu23-2014`

> **Dasar:** [`docs/observasi-artcraft-deckcraft.md`](observasi-artcraft-deckcraft.md)  
> **Prinsip:** Kerja bertahap (rencana → persetujuan → implementasi per fase), tanpa `sudo`, keluaran terisolasi di `storage/`.

---

## 1. Tujuan

Membangun kemampuan *end-to-end* agar agen dan pengguna dapat mengoperasikan **DeckCraft (`deckcraft-cli`)** — baik melalui CLI headless maupun MCP — untuk menyusun, memodifikasi, memverifikasi visual, dan mengekspor paparan `.pptx` berbasis data terkurasi `evaluasi-uu23-2014`.

---

## 2. Arsitektur Target (3 Lapis)

Agar mesin paparan benar-benar **handal** (angka akurat, tidak rapuh) dan **premium** (tata letak rapi, tidak penuh sesak), arsitektur dibagi menjadi 3 lapis:

```text
[Lapis 1: Data & Narasi Deterministik]
Data Terkurasi (storage/reports/*, storage/insights/*)
   ──► Skrip / Payload JSON terstruktur (action-title, KPI riil, poin ringkas)
        │
        ▼
[Lapis 2: Engine Render & Design System]
DeckCraft Runtime (~/.local/bin/deckcraft-cli) + Design System (grid, palet, tipografi)
   ├── Mode Headless CLI  ──► Ekspor .pptx & render PNG preview
   ├── Mode MCP Server    ──► deckcraft-cli mcp (opsional: --connect <port>)
   └── Pelengkap/Fallback ──► python-pptx + libreoffice (bila elemen tertentu belum matang di DeckCraft)
        │
        ▼
[Lapis 3: Visual QA Gate]
Render PNG per slide ──► Cek overlap, text-wrap, margin, kontras
        │
        ▼
Artefak Paparan Final (storage/reports/*.pptx & preview PNG)
```

---

## 3. Rencana Fase Bertahap

### Fase 1 — Pengadaan Runtime & Uji Kelayakan Teknis (PoC 4 Slide)
- **Aksi:**
  - Mengecek rilis resmi Linux `storytold/deckcraft` (binary pre-compiled `.tar.gz`/AppImage/binary `deckcraft-cli` agar tidak perlu kompilasi Rust penuh jika tersedia).
  - Memasang binary di `~/.local/bin/` tanpa `sudo`.
  - Menjalankan **PoC 4 slide nyata** berbasis data `evaluasi-uu23-2014`:
    1. Slide sampul eksekutif,
    2. Slide ringkasan KPI (778 record pemda),
    3. Slide tabel/matriks ringkas,
    4. Slide perbandingan/rekomendasi.
- **Gerbang Verifikasi:**
  - `deckcraft-cli --version` / `--help` berjalan sukses.
  - Hasil `.pptx` PoC dapat dibuka bersih di `libreoffice` dan render PNG-nya lolos pemeriksaan visual (wrapping teks, tabel, dan margin rapi).
  - Keputusan *go/no-go* apakah DeckCraft dipakai penuh atau dipadukan dengan `python-pptx` untuk elemen tertentu.

### Fase 2 — Integrasi MCP & Registry
- **Aksi:**
  - Mendaftarkan server MCP `deckcraft` (`deckcraft-cli mcp`) di konfigurasi MCP (atas persetujuan pengguna).
  - Jika mode `--connect <port>` akan dipakai, mendaftarkan alokasi port terlebih dahulu di `config/port-registry.json`.
- **Gerbang Verifikasi:**
  - Handshake MCP `deckcraft-cli mcp` berhasil (`initialize` & `tools/list` mengembalikan daftar tool DeckCraft).

### Fase 3 — Pembakuan Agent Skill & Uji Paparan `evaluasi-uu23-2014`
- **Aksi:**
  - Menyusun Agent Skill operasional DeckCraft (mengikuti standar proyek `AGENTS.md`).
  - Menyusun struktur paparan perdana dari data `storage/reports/` (`dashboard_status.json`, `strict-final-preview.json`, `strict-presentasi.jsonl`, `decision-sheet.md`) dan mengekspor `.pptx` + render PNG slide ke `storage/reports/`.
  - Memeriksa keterbacaan visual hasil render PNG (anti-overlap, tata letak, kontras).
- **Gerbang Verifikasi:**
  - File `.pptx` valid (bisa dibuka dan/atau dikonversi via `libreoffice`/`pdftoppm` atau renderer DeckCraft).
  - Seluruh artefak keluaran berada di `storage/reports/`.
  - `inputs/` dan data master tidak berubah.

---

## 4. Persetujuan yang Diperlukan Sebelum Eksekusi

Sesuai aturan proyek (`/home/aseps/MCP/.agents/AGENTS.md` dan `AGENTS.md` lokal), persetujuan eksplisit pengguna diperlukan untuk:
1. Mengunduh dan memasang binary `deckcraft-cli` / `deckcraft` ke `~/.local/bin/`.
2. Mengubah konfigurasi MCP (`/home/aseps/.gemini/antigravity/mcp_config.json`) dan/atau `config/port-registry.json`.
3. Menentukan apakah integrasi cukup memakai mode **headless CLI + MCP (`deckcraft-cli mcp`)** atau juga membutuhkan **mode GUI + `--connect <port>`**.
