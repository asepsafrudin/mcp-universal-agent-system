# Implementasi — Operasional ArtCraft (DeckCraft) pada `evaluasi-uu23-2014`

> **Status Pelaksanaan:** **BELUM DIEKSEKUSI** (menunggu persetujuan rencana pada [`docs/rencana-artcraft-deckcraft.md`](rencana-artcraft-deckcraft.md)).  
> Dokumen ini berfungsi sebagai *runbook* dan catatan implementasi per fase saat eksekusi dimulai.

---

## 1. Checklist Pelaksanaan Per Fase

### Fase 1 — Runtime `deckcraft-cli` & PoC 4 Slide (User-Space, Tanpa `sudo`)
- [x] Verifikasi URL rilis Linux terbaru dari repositori resmi `storytold/deckcraft` (`v0.18.1`, `deckcraft-0.18.1-linux-x86_64.tar.gz` + `SHA256SUMS.txt` terverifikasi `OK`).
- [x] Unduh arsip/binary dan pasang `deckcraft` serta `deckcraft-cli` ke `~/.local/bin/` tanpa `sudo`.
- [x] Uji eksekusi dasar: `~/.local/bin/deckcraft-cli --version` (`deckcraft-cli 0.18.1`) & `--help` sukses.
- [x] Jalankan **Uji Kelayakan (PoC 4 slide nyata)** ke `storage/reports/poc-deckcraft/poc_uu23.pptx` (sampul, KPI 778/814 pemda + chart, tabel 5x5, perbandingan 2 kolom):
  - Ekspor `.pptx` (29 KB) dan render PNG 1440×810 tiap slide (`png_deckcraft/slide-01.png` s.d. `slide-04.png`).
  - Uji konversi `.pptx` dengan `libreoffice --headless --convert-to pdf` + `pdftoppm` sukses (`png_libreoffice/poc_uu23.pdf` & `slide-1.png` s.d. `slide-4.png`).
  - Inspeksi visual PNG: sampul, kartu KPI, chart batang + data labels, dan panel perbandingan rapi & terbaca. Temuan minor untuk aturan Design System Fase 3: gunakan `table.columnWidth` agar label kolom pertama tidak ter-wrap, dan `shape.adjust`/`shape.smoothCorners` pada `roundRect` besar agar radius sudut proporsional.

### Fase 2 — Konfigurasi MCP & Port Registry
- [x] Tentukan mode MCP:
  - **Dipilih Opsi A (Headless stdio):** `deckcraft-cli mcp` dengan `--automation-read-root /home/aseps/MCP/workspace` dan `--automation-write-root /home/aseps/MCP/workspace/evaluasi-uu23-2014/storage` (penegakan *storage isolation* di level runtime; tanpa membuka port baru sehingga `config/port-registry.json` tidak perlu diubah).
- [x] Daftarkan entri `"deckcraft"` di `/home/aseps/.gemini/antigravity/mcp_config.json`.
- [x] Uji handshake MCP (`initialize` + `tools/list`) via stdio: sukses (`deckcraft` v0.18.1, **25 tools** tersedia: `list_commands`, `run_command`, `batch`, `new_presentation`, `open_presentation`, `save_presentation`, `export`, `inspect_document`, `inspect_slide`, `render_slide`, `add_slide`, `go_to_slide`, `add_shape`, `add_text_box`, `set_text`, dll.).

### Fase 3 — Agent Skill, Design System & Paparan Perdana `evaluasi-uu23-2014`
- [x] Buat Agent Skill operasional DeckCraft di `/home/aseps/MCP/.agents/skills/deckcraft-paparan/SKILL.md` (SOP Arsitektur 3 Lapis, Design System kanvas 960×540 pt, aturan `table.columnWidth` & `shape.smoothCorners`, storage isolation, dan Visual QA Gate).
- [x] Bangun generator deterministik `scripts/build_paparan_deckcraft.py` (Lapis 1 → Lapis 2) membaca langsung dari `storage/reports/dashboard_status.json`.
- [x] Bangkitkan paparan perdana `storage/reports/paparan/paparan_uu23_2014.pptx` serta render PNG 1440×810 (`storage/reports/paparan/png/slide-01.png` s.d. `slide-04.png`).
- [x] Jalankan Visual QA Gate pada PNG: sudut kartu `roundRect` (`radius: 8`) proporsional, seluruh label kolom tabel muat 1 baris tanpa pemotongan kata, nol overlap, dan angka cocok 100% dengan sumber.
- [x] Validasi storage isolation: seluruh artefak keluaran berada di `storage/reports/paparan/`; `inputs/` dan data master tidak berubah.

---

## 2. Catatan Perubahan File (Diisi Saat Eksekusi)

| Fase | Berkas / Lokasi | Jenis Perubahan | Status |
| :--- | :--- | :--- | :--- |
| Fase 0 (Observasi) | `docs/observasi-artcraft-deckcraft.md` | Dokumentasi observasi | Selesai |
| Fase 0 (Rencana) | `docs/rencana-artcraft-deckcraft.md` | Dokumentasi rencana | Selesai |
| Fase 0 (Implementasi) | `docs/implementasi-artcraft-deckcraft.md` | Runbook implementasi | Selesai |
| Fase 0 (Laporan) | `storage/reports/laporan-observasi-artcraft-deckcraft.md` | Laporan fase observasi | Selesai |
| Fase 1 | `~/.local/bin/deckcraft`, `~/.local/bin/deckcraft-cli`, `storage/reports/poc-deckcraft/` | Instalasi binary v0.18.1 & PoC 4 slide | **Selesai** |
| Fase 2 | `/home/aseps/.gemini/antigravity/mcp_config.json` | Registrasi MCP headless stdio (confined root) | **Selesai** |
| Fase 3 | `/home/aseps/MCP/.agents/skills/deckcraft-paparan/SKILL.md`, `scripts/build_paparan_deckcraft.py`, `storage/reports/paparan/*` | Skill, generator deterministik & Visual QA | **Selesai** |

---

## 3. Protokol Rollback (Jika Diperlukan)
- Hapus binary dari `~/.local/bin/deckcraft-cli`.
- Kembalikan entri pada `mcp_config.json` dan `port-registry.json` ke kondisi sebelum Fase 2.
- Hapus artefak uji di `storage/reports/`.
