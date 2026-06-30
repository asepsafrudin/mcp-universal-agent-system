# Long Term Memory (LTM): DDFS Pipeline & docTR OCR Integration (Juni 2026)

## 1. Latar Belakang & Konteks
Awalnya sistem mengandalkan Mammoth untuk `.docx` dan PaddleOCR/LLaVA untuk gambar/PDF. Namun, PaddleOCR di lingkungan WSL (CPU-only) sangat tidak stabil (sering *segmentation fault*) dan LLaVA memakan waktu serta komputasi yang terlalu berat untuk ekstraksi teks massal. 

Keputusan arsitektural akhir: **Bermigrasi sepenuhnya ke docTR (Document Text Recognition)** menggunakan model *pretrained* PyTorch (`db_resnet50` & `crnn_vgg16_bn`) yang diisolasi dalam satu layanan mikro (microservice) terpisah dengan Virtual Environment tersendiri (`doctr_env`, Python 3.10) agar tidak terjadi konflik *dependency* dengan *core* MCP (Python 3.12).

## 2. Arsitektur Komponen

### A. docTR FastAPI Worker (`services/doctr-worker/`)
- **Fungsi**: Mikroservis yang menerima *file upload* (PDF/PNG/JPEG) dan mengembalikan teks hasil ekstraksi OCR.
- **Port**: 8001
- **Lokasi Code**: `/home/aseps/MCP/services/doctr-worker/`
- **Setup Lingkungan**: Dijalankan via `run.sh` yang secara otomatis mengaktifkan *conda environment* `doctr_env`.

### B. DDFS Pipeline (`core/mcp-unified/knowledge/ingestion/ddfs_pipeline.py`)
- **Fungsi**: Orkestrator utama (End-to-End).
- **Alur Kerja**:
  1. Menerima `filepath` dan mendeteksi apakah butuh OCR (docTR) atau parsing docx langsung (Mammoth).
  2. Hasil teks lalu dilempar ke **Ollama (llama3.2:3b)** untuk proses peringkasan abstrak (*summarization*).
  3. Teks utuh di-*chunk* menjadi 1000 karakter, kemudian divektorisasi menggunakan **PGVector** (`nomic-embed-text` via Ollama).
  4. Menyuntikkan hasil *Summary* kembali ke *Relational Database* PostgreSQL.
- **Namespace & Routing DB**: 
  - Jika parameter `namespace="arsip_2025"`, hasil *summary* disimpan ke tabel `arsip.surat_masuk` (kolom `ringkasan_ai`).
  - Secara default (live system 2026), hasil *summary* dilampirkan ke kolom `catatan` pada tabel `surat_masuk_puu_internal`.

### C. GDrive Fetcher & Batch Processor (`batch_ddfs_processor.py`)
- Mengunduh otomatis dokumen langsung dari Google Drive (`export?format=pdf`).
- Disiapkan sebagai *Cron Job* harian pada pukul **21:00** untuk mengekstrak arsip lama (2025) tanpa mengganggu lalu lintas sistem harian.

## 3. Resolusi Masalah Kritis (*Gotchas*)
1. **Garbage Output docTR**: Awalnya docTR memberikan output *garbage* ("at at at..."). Masalah terselesaikan dengan memaksakan parameter `pretrained=True` dan mengabaikan model hasil *fine-tuning* lokal lama yang strukturnya *corrupt* atau tidak sesuai.
2. **Klarifikasi Database Surat Masuk**: Dikonfirmasi bahwa tabel `surat_masuk_puu_internal` adalah *Source of Truth* (Tabel Fisik Utama) persuratan 2026. Sementara spreadsheet `1Urs7J-2wJobuRXB-MG5syDKuYGhE4V-rT8XejO3Ublw` adalah arsip tahun 2025 yang disimpan ke `arsip.surat_masuk`.
3. **Format Download Google Docs**: GDrive Fetcher sebelumnya memaksa unduhan Docs menjadi `.docx`, yang menyebabkan API docTR tertolak (Error 400). Diubah ke `export?format=pdf` (atau `aiohttp` *direct fetch*) untuk keselarasan dengan *pipeline* OCR.

## 4. Status Sistem
- ✅ **docTR Worker** berjalan stabil (HTTP 200).
- ✅ **Ollama** berhasil meringkas dan membuat *embedding* dengan waktu eksekusi total ~45 detik/dokumen (End-to-End murni CPU).
- ✅ **Cron Job** dijadwalkan pukul 21:00 setiap hari untuk *ingestion* otomatis arsip lama.

---
*Catatan LTM dicetak otomatis oleh Agen AI pada Juni 2026 setelah kesuksesan integrasi.*
