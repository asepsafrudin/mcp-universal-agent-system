
# GDrive OCR & AI Pipeline Configuration (2026-04-21)

## Overview
Pipeline integrasi antara Google Drive, OCR (Tesseract), dan AI (Ollama/Llama 3.2) untuk ekstraksi data naskah dinas secara otomatis.

## Technical Components
1. **Ingestor Script**: `/home/aseps/MCP/scripts/process_gdrive_to_vision.py`
   - Mendukung argumen `--folder_id` dan `--namespace`.
   - Mengambil `webViewLink` dari GDrive API.
   - Menjalankan OCR menggunakan `pytesseract` jika teks native tidak ditemukan.
2. **AI Service**: `/home/aseps/MCP/korespondensi-server/src/ollama_service.py`
   - Model: `llama3.2:3b`
   - Prompt khusus untuk ekstraksi metadata rujukan (Surat, Nomor, Tanggal, Hal) di paragraf pembuka.
   - Timeout: 60 detik (dioptimasi untuk PC non-GPU).
3. **Database Store**: PostgreSQL `vision_results` table
   - Field baru: `gdrive_url` (URL klik file) dan `summary_ai` (Rangkuman Substansi).

## How to Trigger
- Melalui Web UI: Halaman **Sync Center** (`/sync`).
- Melalui CLI:
  ```bash
  /home/aseps/MCP/mcp-unified/venv/bin/python /home/aseps/MCP/scripts/process_gdrive_to_vision.py --folder_id [ID] --namespace [NS]
  ```

## Maintenance Note
Jika WSL atau PC mengalami overload:
1. Matikan proses sinkronisasi background: `pkill -f process_gdrive_to_vision.py`.
2. Pastikan Ollama service aktif: `ollama list`.
3. Gunakan venv `mcp-unified` karena berisi dependensi OCR (`pytesseract`, `pdf2image`).
