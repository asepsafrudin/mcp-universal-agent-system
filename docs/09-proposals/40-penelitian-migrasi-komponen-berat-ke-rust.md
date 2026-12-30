# 40 — Penelitian Migrasi Komponen Berat RAM ke Rust (Repo & Crate Matang)

> **Status:** Riset (belum ada perubahan kode)
> **PRD Turunan:** [`41-prd-migrasi-komponen-berat-ram-ke-rust.md`](./41-prd-migrasi-komponen-berat-ram-ke-rust.md)
> **Tanggal:** 29 Desember 2026
> **Konteks:** Audit konsumsi RAM host WSL2 7.8 GiB + Swap 6.0 GiB (terpakai 4.4 GiB, swap 472 MiB)
> **Proposal Terkait:** [`33-adopsi-oar-ocr-rust.md`](./33-adopsi-oar-ocr-rust.md), [`28-pondasi-rust-dan-crawler-ekosistem-mcp.md`](./28-pondasi-rust-dan-crawler-ekosistem-mcp.md), [`32-adopsi-mcp-execution-engine-rust.md`](./32-adopsi-mcp-execution-engine-rust.md)
> **Sumber data:** `ps`/`/proc` RSS, `docker stats`, `systemctl`, GitHub REST API + crates.io API per 29 Desember 2026

---

## 1. Ringkasan Eksekutif

Hasil riset menemukan **tiga jalur penghematan nyata** dan **dua jalur yang tidak layak**:

| Prioritas | Target | Repo/Crate Rust | Potensi hemat RAM | Effort | Keputusan |
|---|---|---|---:|---|---|
| **P0** | `doctr-worker` (Python + PyTorch, `:8090`) | sudah ada `services/ocr-worker` (`oar-ocr`) | **~427 MiB baseline** (peak historis 2.6 GiB + 2.2 GiB swap) | Rendah (konfigurasi) | **Lakukan segera** — bukan migrasi baru |
| **P1** | 11 server MCP modular Python (`servers/*`, 106 tool, ~690 MiB) + 4 service HTTP pendukung (~300 MiB) | `rmcp` 3.17.1 + `axum` 0.8 | **~600–850 MiB** | Tinggi (bertahap) | **Layak, mulai dari server dependensi ringan** |
| **P2** | Browser headless (Playwright/Chromium: `ui-verifier`, Srikandi, JDIH) | `obscura` v0.3.0 atau `moli` v1.1.37 (CDP-compatible) | **~300–700 MiB per spike Chromium** → 39–102 MiB | Sedang (PoC) | **PoC dahulu, pertahankan fallback Chromium** |
| **P3** | `whatsapp-bot-ai` (Node/Baileys, ~373 MiB) | `whatsapp-rust` 0.9.0 | **~300 MiB** (estimasi) | Sedang–tinggi | **PoC opsional dengan nomor uji** |
| **P4** | Embedding via Ollama (`all-minilm` 120 MiB, `nomic-embed-text` 358 MiB saat aktif) | `fastembed` 8.1.2 (ONNX in-process) | ~30–150 MiB saat aktif + menghapus layanan Ollama idle 28 MiB | Rendah | **Opsional, bukan prioritas utama** |
| — | `services/ai-orchestrator` (~196 MiB, MAF) | `rig-core` 0.48 (masih RC), `mistral.rs` 0.8.1 | Rendah (MAF + ekosistem Python) | Sangat tinggi | **Tidak direkomendasikan** |
| — | Vane (Node/Next.js, 262 MiB) | tidak ada drop-in Rust matang | ~200–260 MiB via arsitektur (SearxNG + `rust-crawler`) | Tinggi | **Evaluasi terpisah, bukan migrasi langsung** |

**Total potensi penghematan realistis: ~1.3–1.6 GiB** (≈ 30–35% dari pemakaian aktif 4.4 GiB), tanpa menyentuh frontend Next.js/Vite maupun LibreChat.

Fondasi Rust workspace sudah terbukti layak pakai: `rust-crawler`, `diagram-worker`, `ocr-worker`, `mcp-execution-engine`, dan `ui-verifier` sudah berjalan dengan `edition = "2024"`, `rustc 1.100.1`, profil release `lto = "thin"`.

---

## 2. Baseline Terukur (29 Des 2026)

| Komponen | RSS terukur | Catatan |
|---|---:|---|
| `doctr-worker` (`/home/aseps/doctr-env/doctr_server.py`) | **427–437 MiB** | Model PyTorch dimuat permanen; tidak lagi jalur utama (`OCR_LOCAL_BACKEND=oar`) |
| 11 server MCP modular (`servers/*`) | **~690 MiB** | core 51, memory 20, knowledge 18, skills 32, bridge 52, document 50, office 72, legal 60, ula 114, decision 154, orchestrator 64 |
| `satria-mcp` + `satria-canvas-sandbox` + `access_app` + 2× `serve_reports` | **~305 MiB** | 85 + 70 + 54 + 48 + 47 |
| Docker stack LibreChat (`web` 400, `vane` 262, `rag` 119, mongo 107, searxng 87, pgvector 36, postgres 43, redis 5) | **~1.06 GiB** | `satria-librechat-web` Next.js, `vane` Node/Next.js |
| `whatsapp-bot-ai` (`node api/server/index.js`) | **~373 MiB** | Baileys |
| `ghs-keuangan` backend (`--workers 4` + spawn) | **~280–370 MiB** | 4 worker Python |
| `ai-orchestrator` (`:8001`) | **~196 MiB** | MAF v1.19 |
| `korespondensi-server` web + vite, `next-server`, 3× vite lain | ~120 + ~100 + 220 + ~190 MiB | Frontend/Node, di luar cakupan Rust |
| Ollama | idle **28 MiB**; aktif `all-minilm` 120 MiB, `nomic-embed-text` 358 MiB | Runner di-unload otomatis (keep_alive) |
| `mongod` | 107 MiB | — |

Catatan penting: `services/ocr-worker` (Rust, `oar-ocr`) **sudah** menjadi backend lokal default (`OCR_LOCAL_BACKEND=oar`) dan sudah dinyatakan GO pada Proposal 33 (peak 417–447 MiB saat aktif, **0 MiB saat idle**). `doctr` hanya tersisa sebagai fallback HTTP.

---

## 3. Kriteria Kematangan yang Dipakai

Sebuah repo/crate dianggap "matang" bila memenuhi mayoritas kriteria:

1. Rilis/commit dalam ≤ 90 hari terakhir (data per 29 Des 2026).
2. Adopsi nyata: ≥ 500 GitHub stars atau ≥ 100 ribu unduhan crates.io (recent).
3. Lisensi permisif (MIT / Apache-2.0).
4. MSRV ≤ `rustc 1.100.1` atau kompatibel dengan `rust-toolchain.toml` (`channel = "stable"`).
5. Ada CI/tests dan tidak ada indikasi proyek stagnan/arsip.
6. API yang dibutuhkan tersedia tanpa fork internal.

---

## 4. Riset per Komponen

### 4.1 OCR — `doctr-worker` (P0, tanpa migrasi baru)

- **Kandidat:** `oar-ocr` **0.12.0** (dipakai 0.11.2 di `services/ocr-worker`).
  - Repo: https://github.com/greatv/oar-ocr — 243★, push 2026-12-28, Apache-2.0, MSRV 1.95, 471.6rb unduhan.
  - Fitur: PP-OCRv5, layout/table structure (`OARStructureBuilder`), ONNX Runtime `load-dynamic`.
- **Alternatif lain:** `ocrs` 0.14.0 (1.940★, 1.03 juta unduhan, Apache-2.0, engine `rten` murni Rust). Ringan, **tetapi tidak mendukung layout/tabel** — sudah dievaluasi dan ditolak di Proposal 33.
- **Kesimpulan:** Jalur Rust untuk OCR **sudah ada**. Penghematan ~427 MiB didapat dengan **menghentikan `doctr-ocr.service`** dan mengubah fallback `ocr_client.py` (saat ini fallback ke docTR `:8090`) menjadi gagal-terkontrol / antrean ulang, atau menjalankan docTR hanya on-demand. Ini pekerjaan konfigurasi + test, bukan penulisan ulang.

### 4.2 Server MCP Modular — 15 proses Python, ~995 MiB (P1, layak)

- **Kandidat SDK:** `rmcp` **3.17.1** (official MCP Rust SDK)
  - Repo: https://github.com/modelcontextprotocol/rust-sdk — 4.292★, push 2026-12-28, Apache-2.0, MSRV 1.88, **73.1 juta unduhan** (42.4 juta recent).
  - Mendukung server/client MCP (stdio + Streamable HTTP), integrasi `tokio`.
  - Alternatif: `rust-mcp-sdk` 0.2x (207★, 2026-12-28) — lebih kecil komunitasnya.
  - HTTP layer: `axum` 0.8.9 (715 juta unduhan, MSRV 1.80).
- **Fondasi di repo:** `services/mcp-execution-engine` sudah menulis server MCP Rust via stdio + JSON-RPC (tanpa `rmcp`); standardisasi ke `rmcp` akan menyatukan pola.
- **Karakteristik porting:** Dari 106 file tool, dependensi eksternal sangat tipis — mayoritas hanya stdlib + `httpx` (6×), `psycopg2` (4×), `python-docx` (5×), `openpyxl` (1×); hanya `servers/decision` yang memakai `scikit-learn` (TF-IDF + LogisticRegression).
  - Padanan Rust: `reqwest`, `tokio-postgres`/`sqlx`, `docx-rs`/`calamine`/`rust_xlsxwriter`, `linfa` (atau implementasi TF-IDF/logreg ringan).
- **Estimasi hemat:** 11 server modular 690 MiB + 4 service pendukung 305 MiB. Satu binary `rmcp`+`axum` per domain realistis ~8–25 MiB RSS; konsolidasi multi-modul dalam satu binary bahkan lebih rendah. **Hemat ~600–850 MiB.**
- **Rekomendasi tahapan:**
  1. **Gelombang 1 (dependensi paling ringan):** `skills` (32 MiB), `knowledge` (18 MiB), `memory` (20 MiB), `bridge` (52 MiB), `orchestrator` (64 MiB) — total ~186 MiB, 42 tool. Risiko rendah.
  2. **Gelombang 2:** `core` (51), `document` (50), `legal` (60), `office` (72), `ula` (114) — butuh padanan `docx`/`xlsx`/`pdf` (`xberg`, `calamine`, `docx-rs`, `krilla`).
  3. **Gelombang 3 (opsional):** `decision` (154 MiB, sklearn) — nilai hemat besar tetapi butuh porting model ML; bisa ditunda atau tetap Python sebagai sidecar on-demand.
  4. Jalankan Python & Rust berdampingan (port terpisah, kontrak health/tool sama), lalu matikan unit Python per gelombang.

### 4.3 Browser Headless — `ui-verifier`, Srikandi/JDIH, Vane (P2, PoC)

Saat ini `ui-verifier` memakai `chromiumoxide` 0.9.1 (bindings CDP ke Chromium; 7.18 juta unduhan) dan scraping Srikandi memakai Playwright/Chromium. Biaya RAM melekat pada Chromium (~300–700 MiB per instance), bukan pada driver.

- **`obscura`** — https://github.com/h4ckf0r0day/obscura
  - 46.051★ (dibuat 2026-04), push 2026-12-28, rilis terbaru **v0.3.0** (2026-12-27), Apache-2.0.
  - Engine Rust dengan **V8 tertanam**, mengekspos **CDP** sehingga bisa diakses `chromium.connectOverCDP` dari Playwright/Puppeteer; menyediakan CLI `fetch`/`scrape`, server MCP built-in, image Docker ~57 MB.
  - Catatan jujur dari README: *browser feature support varies* — dukungan fitur web belum setara Chromium.
- **`moli`** — https://github.com/lexmount/moli
  - 25.660★ (2026-08), push 2026-12-29, rilis **v1.1.37** (2026-12-27), Apache-2.0.
  - CDP + WebDriver BiDi. Klaim benchmark README (Webstone): Moli ~**73–102 MiB PSS** vs Chrome Headless ~**349–697 MiB**; Obscura ~39 MiB (pada benchmark `webfetch`).
- **Kandidat pendukung:** `spider` 2.55.2 (2.9k★, 2.16 juta unduhan, MIT) untuk crawling skala besar; `fantoccini` 0.22.2 (2.0k★, 4.5 juta unduhan) untuk WebDriver.
- **Relevansi di repo:** `rust-crawler` (axum + reqwest + scraper + Redis Lua) sudah ada untuk fetch statis; `ui-verifier` sudah `chromiumoxide`. Penggantian Chromium→obscura/moli menyasar **spike RAM** saat scraping Srikandi/JDIH/UI verifikasi, bukan baseline.
- **Risiko:** versi 0.x/1.x sangat muda (rilis 2026), belum tentu mendukung stealth/anti-bot, CAPTCHA, SPA kompleks, dan perilaku cetak/PDF identik. **Wajib PoC terukur** (golden pages Srikandi, halaman JDIH, form LibreChat) sebelum menyentuh jalur produksi. Sediakan fallback ke Chromium.

### 4.4 WhatsApp Bot — Node/Baileys (~373 MiB) (P3, opsional)

- **Kandidat:** `whatsapp-rust` **0.9.0** — https://github.com/oxidezap/whatsapp-rust
  - 1.298★, push 2026-12-28, rilis 2026-12-18, MIT, MSRV 1.95, 285.8rb unduhan.
  - Fitur: auth QR/pairing + sesi persisten, pesan E2EE langsung/grup, media, reaksi, receipt, history sync, grup/komunitas/newsletter/status, panggilan audio/video (fitur `voip` opsional), storage/transport/runtime dapat diganti (SQLite + Tokio default).
  - README menyatakan Windows/macOS *unqualified*, target Linux (host ini Linux/WSL2).
- **Estimasi hemat:** ~373 MiB → perkiraan 30–80 MiB (est. Rust + SQLite), hemat ~300 MiB.
- **Risiko:** library relatif baru; seluruh handler bot (`apps/satria-bot`, `whatsapp-bot-ai`) perlu ditulis ulang; aturan `wa_guard`, anti-blokir K1–K7, dan arsip auth harus dipertahankan. PoC harus memakai **nomor uji/perangkat tertaut terpisah** dan tidak mengganggu sesi produksi. Bukan kandidat sebelum P0/P1 stabil.

### 4.5 Embedding & Ollama (P4, opsional)

- **Kandidat:** `fastembed` **8.1.2** — https://github.com/Anush008/fastembed-rs
  - 1.079★, push 2026-12-25, Apache-2.0, MSRV 1.88, 7.9 juta unduhan (4.2 juta recent), ONNX in-process, mendukung embedding + reranker.
- **Konteks repo:** `shared/embedding_client.py` memakai Ollama (`all-minilm` untuk `servers/memory`, default `nomic-embed-text`; `EMBEDDING_DIM=384`). Runner Ollama saat ini transient: idle hanya 28 MiB, aktif 120 MiB (`all-minilm`) dan 358 MiB (`nomic-embed-text`) — sempat dua model co-resident.
- **Nilai:** menghilangkan server Ollama idle (28 MiB) dan duplikasi model aktif; model small seperti all-MiniLM L6 ≈ 80–130 MiB di proses Rust. **Hemat aktual modest (~30–150 MiB saat aktif)**. Perlu uji kesetaraan dimensi/model & kualitas retrieval. `satria-librechat-rag` (119 MiB Docker) bisa dipertimbangkan kemudian.

### 4.6 Ekstraksi Dokumen & Office (enabler, bukan penghematan langsung)

- **`xberg` 1.5.5** (sebelumnya `kreuzberg`) — https://github.com/xberg-io/xberg
  - 9.750★, push 2026-12-29, MIT, MSRV 1.99 (kompatibel `rustc 1.100.1`), 147rb unduhan.
  - 134 format / 165 ekstensi, OCR (Tesseract, PaddleOCR, Candle, VLM backend), tabel, metadata, transcription Whisper ONNX, embedding ONNX, 15 binding bahasa, ada MCP server/tool built-in.
  - Relevan untuk memindahkan `servers/document`, `servers/office`, `servers/ula` (OCR/PDF/DOCX/XLSX) ke Rust tanpa merakit banyak crate. Perlu evaluasi fitur yang dipakai (tata naskah Kemendagri, PDF geometry, slide) karena API-nya luas dan sebagian fitur berbayar-beban kompilasi.
- **Komponen Office murni Rust yang matang:**
  - `krilla` 0.8.2 (520★, 6.4 juta unduhan, MIT/Apache-2.0) — generasi PDF (sudah dirujuk TASK-308/WordCraft).
  - `docx-rs` 0.4.22 (4.39 juta unduhan) — baca/tulis DOCX; `calamine` 0.41.0 (26 juta unduhan) — XLSX baca; `rust_xlsxwriter` 0.107.0 (10 juta unduhan) — XLSX tulis; `pdf-extract` 0.12.1 (11,4 juta unduhan) / `pdfium-render` 0.9.8 (5,4 juta) — ekstraksi PDF; `lopdf` 0.48.0 (45 juta unduhan) — manipulasi PDF.
- **Nilai RAM:** kecil secara langsung (tool Python diimpor per server), tetapi **memungkinkan** migrasi P1 Gelombang 2.

### 4.7 Yang Tidak Direkomendasikan

- **`services/ai-orchestrator` (~196 MiB):** memakai MAF v1.19 + submodul domain + integrasi Python (OCR, document intelligence, satria). `rig-core` 0.48 masih RC dan tidak ada padanan langsung untuk MAF; `mistral.rs` 0.8.1 (7.9k★, Apache/MIT) terakhir dirilis April 2026 (stagnan ~8 bulan per data crates.io); `candle` 0.28 aktif tetapi framework ML, bukan pengganti orkestrator. Penghematan maksimal ~150 MiB vs risiko fungsional sangat tinggi → **jangan migrasi**.
- **Frontend Next.js/Vite** (`satria-librechat-web` 400 MiB, `next-server` 220 MiB, vite 3×) dan **Vane** (Node/Next.js 262 MiB): tidak ada drop-in Rust matang. Vane hanya bisa didekati lewat perubahan arsitektur (SearxNG sudah berjalan + `rust-crawler`/`spider`), butuh pemetaan fitur Perplexity-like yang tidak sepele.
- **`ghs-keuangan` backend (~280–370 MiB):** penghematan bisa didapat lebih murah dengan menurunkan `--workers 4` atau `MemoryMax` systemd sebelum mempertimbangkan porting FastAPI→axum.

---

## 5. Matriks Prioritas & Kumulatif Hemat

| Tahap | Aksi | Hemat estimasi | Kode baru? | Kriteria lolos (gate) |
|---|---|---:|---|---|
| F0 | Hentikan `doctr-ocr.service`, ubah fallback OCR | **~427 MiB** | Tidak | Semua mode `ocr_extract_text` lulus test via `oar-ocr`; gagal-terkontrol saat worker tidak ada |
| F1 | Porting Gelombang 1 server (`skills`, `knowledge`, `memory`, `bridge`, `orchestrator`) ke `rmcp`+`axum` | ~170–185 MiB | Ya | Kontrak tool identik, health gate lolos, test golden call lulus |
| F2 | Porting Gelombang 2 (`core`, `document`, `legal`, `office`, `ula`) | ~300–350 MiB | Ya | 100% test tool hijau + verifikasi naskah dinas/PDF/OCR |
| F3 | PoC browser `obscura`/`moli` untuk `ui-verifier` + scraping | 0 baseline; ~300–700 MiB per spike | Ya | Golden page Srikandi/JDIH/SPA lulus, fallback Chromium tersedia |
| F4 | PoC `whatsapp-rust` (nomor uji) | ~300 MiB | Ya | Kirim/terima E2EE, media, grup, wa_guard, arsip auth lulus |
| F5 | `fastembed` menggantikan embedding Ollama (opsional) | ~30–150 MiB aktif | Ya | Dimensi & kualitas retrieval setara, re-embed teruji |

Kumulatif F0–F2 saja (murni Rust migration) memperkirakan penghematan **~0.9–1.0 GiB**; dengan F3–F5 hingga **~1.3–1.6 GiB**.

---

## 6. Risiko & Mitigasi

1. **Toolchain/MSRV:** `xberg` butuh MSRV 1.99; host sudah `rustc 1.100.1` (aman). Pertahankan `rust-toolchain.toml` stable + gate CI `cargo clippy -- -D warnings` seperti layanan Rust eksisting.
2. **Regresimu behavioral pada 106 tool:** migrasi bertahap per gelombang, jalankan dua layanan berdampingan (port berbeda), bandingkan output `golden calls` sebelum mematikan unit Python.
3. **Kematangan repo muda (obscura 0.3.0, moli 1.1.37, whatsapp-rust 0.9.0):** jangan pernah menjadi satu-satunya jalur produksi; wajib feature flag/fallback dan PoC terukur di mesin ini sebelum adopsi.
4. **WhatsApp ban risk:** tidak berubah dari Baileys, tetapi sesi baru = QR ulang. Gunakan nomor uji, dan patuhi K1–K7 + `wa_guard`.
5. **Kompilasi & ukuran:** `oar-ocr`, `xberg`, `fastembed` menarik `ort`/ONNX Runtime; gunakan `load-dynamic` seperti `ocr-worker` agar binary tetap kecil dan `libonnxruntime.so` dikelola terpusat.
6. **SSRF & keamanan:** semua porting tool web/HTTP wajib melewati guard SSRF & path canonicalization seperti standar `rust-engineering`/`tool-implementer-standards`.
7. **Kontainer & compose:** perubahan hanya menyentuh layanan dalam repo; LibreChat tetap Docker. Tidak ada port baru tanpa entri `config/port-registry.json`.

---

## 7. Lampiran — Metode Verifikasi Ulang

```sh
# RSS per proses (top)
ps -eo pid,pcpu,rss,etime,args --sort=-rss --no-headers | head -30

# RSS kontainer
docker stats --no-stream --format '{{.Name}}\t{{.CPUPerc}}\t{{.MemUsage}}'

# Status layanan/timer
systemctl list-units --type=service --state=running --no-pager | grep -iE 'mcp|ocr|ollama'

# Kematangan kandidat (contoh)
curl -s https://api.github.com/repos/modelcontextprotocol/rust-sdk
curl -s https://crates.io/api/v1/crates/rmcp
```

Verifikasi PoC wajib mengukur **peak RSS aktif** dan **RSS idle** dengan `/usr/bin/time -v` atau `ps`, sekaligus latensi pada sampel nyata — mengikuti pola laporan [`storage/reports/benchmark-oar-ocr-vs-doctr.md`](../../storage/reports/benchmark-oar-ocr-vs-doctr.md).
