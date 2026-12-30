# 33 — Proposal Adopsi `oar-ocr` (Rust + ONNX Runtime) untuk Penguatan Tier 2 OCR Lokal

> **Status:** Fase 1–4 Diimplementasikan (Opsi A: CLI On-Demand `services/ocr-worker`); daemon `doctr-ocr.service` resmi di-retire 2026-12-29 via PRD 41 Fase 0 / [`TASK-364`](../../tasks/02_completed/TASK-364-retire-doctr-worker-fase-0-prd-41.md)  
> **Tanggal:** 17 Desember 2026  
> **Laporan Benchmark:** [`storage/reports/benchmark-oar-ocr-vs-doctr.md`](../../storage/reports/benchmark-oar-ocr-vs-doctr.md)
> **Konteks:** Evaluasi pengganti/komplemen `doctr-ocr.service` (`http://127.0.0.1:8090/extract`) pada arsitektur OCR 4-Tier ([`vision-ocr-tiers`](../../.agents/skills/vision-ocr-tiers/SKILL.md)) di atas fondasi Cargo workspace ([`Cargo.toml`](../../Cargo.toml)).

---

## 1. Latar Belakang & Rumusan Masalah

1. **Tekanan Memori Host Lokal (`7.8 GiB RAM`):**
   - Host pengembangan/operasional (`Intel Core i7-13620H`, 8 logical CPU / 4 core) memiliki RAM total **7.8 GiB** dengan beban swap yang ketat.
   - Layanan OCR Tier 2 saat ini, `doctr-ocr.service` (Python + PyTorch di port `8090`), memang hanya mengonsumsi ~129 MiB saat *idle*, tetapi pada kondisi aktif tercatat mencapai **peak RAM 2.6 GiB + 2.2 GiB swap**.
2. **Kebutuhan Ekstraksi Struktur & Tabel Offline (Rp 0):**
   - Tool MCP [`ocr_extract_text.py`](../../servers/document/tools/ocr_extract_text.py) mendukung mode `fast`/`standard` (`text`) serta `deep`/`structured` (`layout`).
   - Alternatif Pure Rust ringan seperti `ocrs` (`0.14.0`, berbasis `rten`) belum mendukung deteksi layout dan struktur tabel, sedangkan VLM lokal berbasis Candle seperti `glm-ocr-rs` terlalu lambat (5–15 dtk/gambar) dan berat di CPU/RAM untuk host ini.
3. **Kesiapan Ekosistem Rust:**
   - Root [`Cargo.toml`](../../Cargo.toml) sudah memakai Cargo workspace (`edition = "2024"`, `rustc 1.100.1`, profil release `lto = "thin"`, `codegen-units = 1`, `strip = true`) dengan member `services/rust-crawler`, `services/ui-verifier`, dan `services/mcp-execution-engine`.

---

## 2. Profil Teknologi Target (`oar-ocr`)

Hasil verifikasi resmi terhadap `crates.io` (`cargo info oar-ocr`) dan source crate:

- **Crate & Versi:** `oar-ocr = "0.11.2"` (lisensi `Apache-2.0`, MSRV `1.95`, repo `https://github.com/greatv/oar-ocr`).
- **Engine Inferensi:** ONNX Runtime (`ort`) dengan feature default `[download-binaries, simd]` dan opsi `openvino` (relevan untuk CPU Intel) serta `auto-download`.
- **API Aktual (`oar_ocr::oarocr`):**
  - `OAROCRBuilder`: pipeline deteksi + rekognisi teks (`text_detection.onnx`, `text_recognition.onnx`, `character_dict.txt`), orientasi dokumen/baris teks, serta *in-memory bytes* (`include_bytes!`).
  - `OARStructureBuilder`: analisis layout dokumen (*PP-DocLayout* / *PP-StructureV3*), klasifikasi & rekognisi struktur tabel (*wired/wireless*), deteksi stempel, dan *reading order*.
- **Batasan Domain (Tetap di Tier 2):**
  - `oar-ocr` ditujukan untuk **teks cetak dan tabel terstruktur** (offline, Rp 0).
  - Untuk **tulisan tangan disposisi, paraf, dan stempel basah**, sistem tetap mengandalkan **Tier 1 VLM** (`google/gemini-2.5-flash` via OpenRouter).

---

## 3. Opsi Arsitektur Integrasi

| Aspek | Opsi A: CLI / Subprocess On-Demand *(Direkomendasikan untuk 7.8 GiB RAM)* | Opsi B: Daemon HTTP Lokal (`:8090`) |
|---|---|---|
| **Mekanisme** | Binary Rust `services/ocr-worker` dipanggil per job oleh `servers/document/tools/` lalu keluar | Service systemd user `oar-ocr.service` menggantikan `doctr-ocr.service` di `:8090` |
| **RAM Saat Idle** | **0 MiB** (memori langsung dilepas ke OS) | ~150–400 MiB (tergantung model yang dipertahankan di memori) |
| **Cold Start** | ~0.5–1.5 dtk untuk load model ONNX per pemanggilan | ~0 dtk (model sudah hangat di RAM) |
| **Kesesuaian** | Cocok untuk tugas ad-hoc / halaman satuan di mesin ber-RAM ketat | Cocok untuk batch tinggi jika peak RAM terbukti rendah (< 1 GiB) |

**Aturan Penyimpanan Model (Storage Isolation):**
- Fitur `auto-download` tidak dipakai di jalur produksi tanpa kontrol direktori; seluruh file model ONNX & kamus karakter ditempatkan secara eksplisit di `storage/models/oar-ocr/`.

---

## 4. Rencana Implementasi Berfase

### Fase 1 — Sandbox PoC & Model Lokal (Terisolasi)
- Membuat crate eksperimen terpisah di `storage/tmp/poc-oar-ocr/` (belum masuk member [`Cargo.toml`](../../Cargo.toml) root).
- Mengompilasi `--release` dengan `oar-ocr = "0.11.2"` dan menyiapkan model ONNX di `storage/models/oar-ocr/`.
- Memverifikasi eksekusi `OAROCRBuilder` (teks) dan `OARStructureBuilder` (layout/tabel) pada CPU dengan pembatasan thread (`2` dan `4`).

### Fase 2 — Benchmark Head-to-Head vs `docTR (:8090)`
- Menguji sampel nyata di workspace:
  - Halaman surat/dokumen scan: `storage/tmp_disposisi_kpa/0004-1.png`, `storage/tmp_disposisi_kpa/0005-1.png`
  - Tabel: `storage/tmp_disposisi_kpa/table_crop.png`
- Mengukur 4 metrik:
  1. **Latensi** (detik/gambar, termasuk cold-start vs warm).
  2. **Peak RSS RAM** (`/usr/bin/time -v` vs `doctr-ocr.service`).
  3. **Akurasi teks Bahasa Indonesia** (nomor surat, tanda baca, ejaan).
  4. **Kualitas struktur tabel** pada `table_crop.png`.

### Fase 3 — Evaluasi Keputusan (`Go / No-Go`)
- Menyimpan laporan hasil uji di `storage/reports/benchmark-oar-ocr-vs-doctr.md`.
- **Kriteria Go:**
  - Peak RSS RAM < **1.0 GiB** (penghematan signifikan dibanding peak `docTR` 2.6 GiB + 2.2 GiB swap).
  - Latensi CPU ≤ **3 detik/halaman** untuk teks standar.
  - Akurasi teks Bahasa Indonesia & struktur tabel minimal setara dengan `docTR (:8090)`.

### Fase 4 — Adopsi Produksi *(Diimplementasikan — Opsi A + Konsolidasi Konsumen)*
- Crate [`services/ocr-worker/`](../../services/ocr-worker/Cargo.toml) didaftarkan sebagai member [`Cargo.toml`](../../Cargo.toml) root.
- Mendukung 3 mode:
  - `text` (`OAROCRBuilder`, PP-OCRv5 mobile)
  - `layout` (`OARStructureBuilder`, `pp-doclayout_plus-l.onnx` + `slanet_plus.onnx` + `table_structure_dict_ch.txt`, otomatis mengonversi `<table>` HTML sederhana menjadi **GFM Markdown table** yang ringkas untuk model LLM kecil)
  - `geometry` (daftar `regions` dengan `text`, `bbox`, dan `confidence`)
- Klien tunggal [`shared/ocr_worker.py`](../../shared/ocr_worker.py) dipakai bersama oleh:
  - [`servers/document/tools/ocr_client.py`](../../servers/document/tools/ocr_client.py) & [`ocr_parse_document.py`](../../servers/document/tools/ocr_parse_document.py) (`OCR_LOCAL_BACKEND=oar`, fallback `docTR :8090`)
  - [`apps/satria-bot/src/handlers/ocr_handler.py`](../../apps/satria-bot/src/handlers/ocr_handler.py) (Tier 2 PDF & gambar)
  - [`services/ai-orchestrator/document_intelligence.py`](../../services/ai-orchestrator/document_intelligence.py) (Tier 2 PDF & gambar)
- Dokumentasi [`vision-ocr-tiers`](../../.agents/skills/vision-ocr-tiers/SKILL.md) dan [`servers/README.md`](../../servers/README.md) diperbarui.
