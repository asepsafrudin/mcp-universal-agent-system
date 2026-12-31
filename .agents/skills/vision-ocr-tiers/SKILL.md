---
name: vision-ocr-tiers
description: >-
  Hierarki OCR hemat biaya: PyMuPDF lossless -> Google Vision/Gemini Flash ->
  docTR lokal -> RunPod GPU.
---
# Vision & OCR Multi-Tier Resiliency Guide (Cost-Optimized)

Arsitektur baku analisis visi dan OCR di lingkungan MCP Unified Hub. Bertujuan memaksimalkan akurasi dan kecepatan sembari menekan biaya komputasi GPU cloud (RunPod) menjadi seminimal mungkin ($0.00 pada kondisi normal/idle).

## 1. Hierarki Eksekusi 4-Tier

### Tier 0 — Lossless Digital Native (Rp 0 / Instan < 0.5 dtk)
Gunakan modul digital native saat file input adalah dokumen digital asli (bukan hasil scan bitmap):
- **PyMuPDF (`fitz`) & `pdfplumber`**: Ekstraksi teks digital dan bounding box instan tanpa OCR.
- **OpenDataLoader PDF (`extract_pdf_opendataloader`)**: Java engine untuk konversi struktur dokumen/tabel PDF ke Markdown.
- **Wordcraft CLI (`storage/bin/wordcraft-cli`)**: Konversi naskah DOCX ke PDF dan inspeksi halaman.
- **Office Tools (`tools/office/`)**: Pustaka murni Python (`python-docx`, `openpyxl`, `python-pptx`).

### Tier 1 — Cloud API Hemat Biaya & Ringan (Primary Cloud)
- **Google Cloud Vision API (`services/ocr/service.py`)**:
  - Pilihan utama untuk pembacaan teks cetak surat masuk, naskah dinas, formulir, dan tabel cetak.
  - Latensi: ~2.5–5 detik.
  - Biaya: Gratis 1.000 halaman pertama per bulan, selanjutnya ~$0.0015/halaman. Rp 0 saat idle.
  - Kredensial: Otomatis membaca `sa-new-mcp-unified.json` melalui `services/ocr/config.py`.
- **OpenRouter Multimodal Vision (`google/gemini-2.5-flash`)**:
  - Pilihan utama untuk analisis visual (VLM), pembacaan tulisan tangan pimpinan pada lembar disposisi, stempel basah, paraf, dan visual QA.
  - Latensi: ~2.0–3.9 detik.
  - Biaya: Pay-per-token (~$0.0004/gambar). Rp 0 saat idle.
  - Terintegrasi di `VLLMVisionProcessor._call_openrouter_vision_sync()`.

### Tier 2 — Local Specialized & Daemon Fallback (Rp 0 / Offline-Ready)
- **Rust `oar-ocr` Worker (`services/ocr-worker` → `target/release/ocr-worker`)**:
  - Engine lokal utama *on-demand* (ONNX Runtime `load-dynamic`), diakses melalui klien tunggal [`shared/ocr_worker.py`](../../../shared/ocr_worker.py) oleh `servers/document`, `servers/core/tools/gdrive_ocr.py`, `servers/ula/tools/pdf_extractor.py`, `apps/satria-bot`, dan `services/ai-orchestrator`.
  - Mode `text` (`fast`/`standard`): PP-OCRv5 mobile (`oar-ocr:pp-ocrv5_mobile`), ~417–444 MiB saat aktif, ~1.4–1.8 dtk/halaman.
  - Mode `layout` (`deep`/`structured`): `OARStructureBuilder` (`pp-doclayout_plus-l.onnx` + `slanet_plus.onnx`), ~961 MiB saat aktif, ~3.9–5.4 dtk/halaman; otomatis mengonversi tabel sederhana ke **GFM Markdown table** agar hemat token bagi model AI kecil.
  - Mode `geometry`: mengembalikan bounding box + skor confidence per baris teks.
  - Konsumsi RAM saat idle = **0 MiB**; seluruh model disimpan terisolasi di `storage/models/oar-ocr/`.
- **Mindee `docTR` (`services/ocr/doctr_engine.py`, *Retired Default* per PRD 41 Fase 0)**:
  - Daemon `doctr-ocr.service` (`http://127.0.0.1:8090/extract`) berstatus *retired* secara default; hanya diaktifkan sebagai fallback eksplisit bila `OCR_ALLOW_DOCTR_FALLBACK=true` atau `OCR_LOCAL_BACKEND=doctr`.
- **EasyOCR Singleton (`core/browser/captcha_solver.py`)**:
  - Dikhususkan untuk pemecahan CAPTCHA alfanumerik (mis. portal Srikandi).
  - Warm latency: < 90 ms.
- **Tesseract 5.3.4 (`ind`+`eng`+`osd`)**:
  - Digunakan untuk deteksi orientasi/rotasi halaman (`--psm 0` di `servers/ula/tools/pdf_extractor.py`) dan fallback ekstraksi teks cepat bila `oar-ocr` tidak tersedia.

### Tier 3 — RunPod Serverless GPU (Fallback Terakhir / Heavy Burst)
- **Endpoint OCR (`RUNPOD_OCR_ENDPOINT_ID="s1dfdtqol2p7ix"`)**:
  - Disediakan untuk beban chunk dokumen tebal ratusan halaman atau jika Google Cloud Vision tidak tersedia.
- **Endpoint vLLM Vision (`RUNPOD_VLLM_VISION_ENDPOINT_ID="qi2tml56v6cf1p"`)**:
  - Menjalankan model `qwen/qwen2.5-vl-7b-instruct`.
  - Menggunakan API key khusus `RUNPOD_VLLM_API_KEY` dari `config/env/.env.cloud`.
  - **Catatan Operasional**: Hanya diakses jika Tier 1 & Tier 2 gagal, atau jika disetel `RUNPOD_FORCE_PRIMARY=1`.
  - Pastikan dashboard RunPod menyetel `Min Workers = 0` dan `Idle Timeout = 5s` agar tidak menimbulkan biaya sewa GPU berjalan saat tidak ada job.

## 2. Praktik Penggunaan Tool MCP
- Untuk ekstraksi gambar/surat umum: Panggil `ocr_extract_text` atau `runpod_ocr_process` (keduanya kini otomatis menggunakan urutan Tier 1 -> Tier 2 -> Tier 3).
- Untuk analisis visi interaktif: Panggil `analyze_image` atau `runpod_vllm_vision_process`.
- Untuk PDF tebal: Panggil `runpod_process_heavy_document` yang melakukan triage digital (Tier 0) sebelum OCR.

