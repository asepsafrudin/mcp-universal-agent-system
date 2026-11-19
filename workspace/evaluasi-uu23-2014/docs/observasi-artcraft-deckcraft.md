# Observasi — Kesiapan Operasional ArtCraft (DeckCraft) untuk Paparan `evaluasi-uu23-2014`

> **Tanggal Observasi:** 2026-11-19  
> **Ruang Lingkup:** `/home/aseps/MCP/workspace/evaluasi-uu23-2014` dan lingkungan host `/home/aseps/MCP`  
> **Status:** Selesai (fase observasi saja; belum ada instalasi atau perubahan konfigurasi)

---

## 1. Tujuan Observasi

Memetakan kesiapan teknis, ketersediaan perangkat lunak, struktur data sumber paparan, serta batasan aturan proyek sebelum membangun kemampuan mengoperasikan **ArtCraft (DeckCraft)** untuk membuat paparan pada proyek `evaluasi-uu23-2014`.

---

## 2. Temuan Lingkungan & Perangkat Lunak

| Komponen | Hasil Pemeriksaan | Lokasi / Keterangan |
| :--- | :--- | :--- |
| Binary `deckcraft` / `deckcraft-cli` | **Belum terpasang** | Tidak ditemukan di `PATH`, `~/.local/bin`, `~/.cargo/bin`, `/opt`, `/usr/local` |
| Toolchain Rust (`cargo`, `rustc`) | **Belum terpasang** | Tidak ditemukan di `PATH` maupun `~/.cargo/bin` |
| Referensi `artcraft` / `deckcraft` di repo & konfigurasi | **Belum ada** | Pencarian di `/home/aseps/MCP` dan `/home/aseps/.gemini` menghasilkan 0 kecocokan |
| Konfigurasi MCP aktif | **Tersedia** | `/home/aseps/.gemini/antigravity/mcp_config.json`, `config/modular-servers.json` |
| Registry port | **Tersedia** | `config/port-registry.json` |
| Alat/pustaka presentasi & dokumen terpasang | **Tersedia** | `python-pptx` (`1.0.2` di `.venv`), `pandoc` (`~/.local/bin/pandoc`), `libreoffice`/`soffice` (`/usr/bin/libreoffice`), `pdftoppm` (`/usr/bin/pdftoppm`) |

---

## 3. Profil Teknis ArtCraft / DeckCraft (Hasil Penelusuran Web)

- **Identitas:** **DeckCraft** (`storytold/deckcraft`) adalah aplikasi presentasi open-source berbasis Rust dari suite **ArtCraft** yang mendukung format `.pptx` secara native.
- **Antarmuka Otomasi Agen:**
  - **`deckcraft-cli`**: utility CLI untuk operasi headless (membuat/mengubah slide, render preview PNG, dan ekspor `.pptx`).
  - **MCP Server Bawaan**: `deckcraft-cli mcp` (mode headless) dan `deckcraft-cli mcp --connect <port>` (terhubung ke instance GUI aktif melalui port kontrol).

---

## 4. Kesiapan Data & Batasan Workspace `evaluasi-uu23-2014`

### 4.1 Bahan Data Paparan Tersedia
Merujuk pada `PROJECT.md` dan isi `storage/`:
- **Cakupan Substansi:** 778 record masukan pemda terkurasi untuk Evaluasi & Revisi UU 23/2014.
- **Artefak Data Siap Olah:**
  - `storage/reports/dashboard_status.json`
  - `storage/reports/strict-final-preview.json`
  - `storage/reports/strict-matrix-preview.json`
  - `storage/reports/strict-presentasi.jsonl`
  - `storage/reports/decision-sheet.md`
  - `storage/reports/insight-riwayat.md`
  - `storage/insights/answers.jsonl`

### 4.2 Batasan & Invariant Proyek (`AGENTS.md`)
1. `inputs/` bersifat **beku** (tidak boleh dimodifikasi).
2. **Storage isolation:** seluruh keluaran paparan (`.pptx`, `.pdf`, render slide PNG, laporan) wajib masuk ke `storage/` (mis. `storage/reports/`), bukan ke `scripts/`, `review/`, atau `tools/`.
3. **Dilarang `sudo`** di dalam `/home/aseps/MCP`.
4. **Persetujuan eksplisit** wajib sebelum instalasi paket/binary baru, perubahan `config/`, atau pembukaan port baru.
5. **Port terdaftar:** jika memakai mode remote control (`--connect <port>`), port wajib didaftarkan di `config/port-registry.json`.
6. **Pembakuan alur:** alur kerja berulang dibakukan menjadi **Agent Skill**.

---

## 5. Analisis Celah (*Gaps*) & Risiko Kualitas

### 5.1 Celah Teknis
1. **Runtime belum ada:** Binary `deckcraft-cli` (dan/atau `deckcraft`) belum terpasang di user-space (`~/.local/bin`).
2. **Integrasi MCP belum ada:** `deckcraft-cli mcp` belum terdaftar di konfigurasi MCP maupun didokumentasikan di registry/skill proyek.
3. **SOP & Skill belum ada:** Belum ada Agent Skill yang membakukan tata cara konversi data `evaluasi-uu23-2014` menjadi slide deck `.pptx` serta verifikasi visualnya.
4. **Pipeline data-ke-paparan belum ada:** Belum ada skrip/templat pemetaan dari `storage/reports/` (`dashboard_status.json`, `strict-presentasi.jsonl`, dll.) ke struktur slide DeckCraft.

### 5.2 Risiko Menuju Mesin Paparan yang "Handal dan Premium"
1. **Kematangan fitur pada data kebijakan (belum teruji):** Data `evaluasi-uu23-2014` memuat matriks konkuren, perbandingan pasal, klaster, dan grafik agregat. Perlu uji langsung seberapa rapi DeckCraft merender tabel padat, chart, *text-wrapping* naskah hukum, dan kompatibilitas `.pptx` saat dibuka di PowerPoint/LibreOffice.
2. **Desain premium memerlukan *Design System*:** Tool render apa pun tidak otomatis menghasilkan slide rapi tanpa aturan tipografi, palet warna, grid margin, *action-title*, dan batas kepadatan kata per slide.
3. **Mitigasi hibrida tersedia:** Lingkungan sudah memiliki `python-pptx` (`1.0.2`), `libreoffice`, dan `pdftoppm` yang dapat menjadi pelengkap atau *fallback* teruji jika ada fitur spesifik yang belum matang di rilis DeckCraft saat ini.
