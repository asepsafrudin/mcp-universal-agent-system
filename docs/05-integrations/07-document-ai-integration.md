# Document AI Integration — Generic Multi-PDF Table Extraction

> **Service**: `core/mcp-unified/services/documentai/`
> **Runtime**: Dual-runtime (Google Colab untuk prototyping, MCP server untuk otomasi)
> **Dependency**: Google Cloud Document AI API

## Overview

Service ini mengekstraksi tabel dan data terstruktur dari **berbagai file PDF** (surat tagihan, rekapitulasi, kuitansi, faktur, dll.) menggunakan **Google Cloud Document AI API**, lalu mengekspor hasilnya ke Markdown (`.md`) dan JSON Lines (`.jsonl`).

Berbeda dengan [Vision OCR Processing](./03-vision-ocr-processing.md) yang menggunakan model lokal (Ollama), service ini menggunakan **Google Cloud Document AI** — proses AI terjadi di cloud, tidak butuh GPU lokal.

## Arsitektur Dual-Runtime

```
┌─────────────────────────────────────────────────────────────┐
│  SUMBER KEBENARAN (Source of Truth)                        │
│  core/mcp-unified/services/documentai/                     │
│  ├── engine.py          # DocumentAIEngine (API client)    │
│  ├── pdf_handler.py     # PDF slicer (pypdf)               │
│  ├── text_cleaner.py    # Data cleansing                   │
│  ├── exporter.py        # Export Markdown/JSONL            │
│  ├── config.py          # GCP config (env vars)            │
│  ├── tools.py           # @registry.register("docai_*")    │
│  └── notebooks/         # Colab prototyping notebook       │
└──────────────┬──────────────────────────────┬──────────────┘
               │                              │
    ┌──────────▼──────────┐        ┌──────────▼──────────┐
    │  RUNTIME A: Colab   │        │  RUNTIME B: MCP     │
    │  (prototyping)      │        │  (otomasi)          │
    │  - Manual/one-off   │        │  - @registry tools  │
    │  - Unduh .md/.jsonl │        │  - bootstrap hook   │
    │  - Eksperimen       │        │  - CLI/otomasi      │
    └─────────────────────┘        └─────────────────────┘
```

**Prinsip kunci**: Engine inti ditulis murni Python tanpa dependensi Colab — portable ke kedua runtime.

## Tools yang Tersedia (MCP)

| Tool | Deskripsi |
|------|-----------|
| `docai_extract_tables` | Ekstraksi tabel dari PDF via Document AI |
| `docai_get_processor_info` | Info konfigurasi processor |
| `docai_export_result` | Export ulang hasil ekstraksi (JSON) ke Markdown/JSONL |

### `docai_extract_tables`

**Parameter:**

| Parameter | Tipe | Wajib | Default | Deskripsi |
|-----------|------|:-----:|---------|-----------|
| `file_path` | string | ✅ | - | Path absolut ke file PDF |
| `pages` | string | ❌ | `"all"` | Rentang halaman (`"4-7"`, `"1,3,5"`, `"1"`) |
| `output_format` | string | ❌ | `"both"` | `"markdown"`, `"jsonl"`, atau `"both"` (markdown + jsonl) |
| `output_dir` | string | ❌ | `storage/raw_documents/processed/documentai/` | Direktori output (sesuai kebijakan isolasi data) |

**Contoh pemanggilan:**

```json
{
  "file_path": "/path/to/Surat BPJS-0726.pdf",
  "pages": "4-7",
  "output_format": "both"
}
```

**Response:**

```json
{
  "status": "success",
  "message": "Extracted 2 table(s) from Surat BPJS-0726.pdf",
  "tables_count": 2,
  "output_files": [
    "/path/to/storage/raw_documents/processed/documentai/Surat BPJS-0726_extracted.md",
    "/path/to/storage/raw_documents/processed/documentai/Surat BPJS-0726_extracted.jsonl"
  ],
  "tables_preview": {
    "headers": ["No", "Nama", "Jumlah"],
    "rows_preview": [["1", "John", "100000"]],
    "total_rows": 10
  }
}
```

## Konfigurasi GCP

### Environment Variables

```bash
export GCP_PROJECT_ID="your-project-id"
export DOCAI_LOCATION="asia-southeast1"      # lokasi processor (us, eu, atau regional)
export DOCAI_PROCESSOR_ID="your-processor-id"
export GOOGLE_APPLICATION_CREDENTIALS="/path/to/service-account.json"  # opsional
```

> **Catatan**: Gunakan `DOCAI_LOCATION` (khusus Document AI). `GCP_LOCATION` digunakan service lain dan bisa berbeda. Processor harus bertipe **FORM_PARSER** agar menghasilkan struktur tabel.

### Metode Auth

1. **Service Account JSON** — set `GOOGLE_APPLICATION_CREDENTIALS` ke path file kunci
2. **ADC (Application Default Credentials)** — `gcloud auth application-default login`
3. **Colab interactive** — `google.colab.auth.authenticate_user()`

## Penggunaan di Colab

Buka `core/mcp-unified/services/documentai/notebooks/documentai_prototype.ipynb` di Google Colab.

**Alur:**
1. Install dependencies (`!pip install google-cloud-documentai pypdf`)
2. Auth GCP (interactive atau service account)
3. Set konfigurasi GCP (project ID, location, processor ID)
4. Upload modul dari `services/documentai/`
5. Upload PDF yang akan diproses
6. Proses & export
7. Download hasil `.md` / `.jsonl`

## Penggunaan di MCP Server

Service diregistrasi otomatis saat MCP server start via `core/bootstrap.py` (hook 5k2).

```python
# core/bootstrap.py
# 5k2. Register Document AI tools (Optional)
try:
    from services.documentai.tools import register_tools as register_docai_tools
    register_docai_tools()
    logger.info("Registered Document AI tools (docai/extract_tables)")
except ImportError:
    logger.warning("Document AI dependencies missing. Skipping Document AI registration.")
```

## Error Handling

| Error | Penyebab | Solusi |
|-------|----------|--------|
| `ConfigError` | GCP config tidak lengkap | Set `GCP_PROJECT_ID` dan `DOCAI_PROCESSOR_ID` |
| `PDFProcessingError` | File tidak ditemukan / PDF rusak | Periksa path dan validitas file |
| `DocumentAIError` | API call gagal | Periksa kredensial, processor ID, dan koneksi |
| `ExportError` | Export gagal | Periksa izin direktori output |

## Dependencies

```bash
pip install -r core/mcp-unified/services/documentai/requirements.txt
```

Isi `requirements.txt`:
```
google-cloud-documentai>=2.20.0
google-cloud-storage>=2.10.0
pypdf>=4.0.0
```

> **Catatan**: Output hanya dalam format `.md` (Markdown) + `.jsonl` (JSON Lines) — sesuai kebijakan format file output di `docs/00-meta/04-project-conventions.md`. `openpyxl` dan `pandas` tidak lagi diperlukan.

## Pemisahan Source vs Output (Kebijakan Isolasi Data)

Sesuai [`docs/00-meta/04-project-conventions.md`](../00-meta/04-project-conventions.md):

| Jenis | Lokasi | Contoh |
|-------|--------|--------|
| **Source code** | `core/mcp-unified/services/documentai/` | `engine.py`, `tools.py`, dll. |
| **File PDF input** | `storage/raw_documents/input/` | `Surat BPJS-0726.pdf` |
| **File output (Markdown/JSONL)** | `storage/raw_documents/processed/documentai/` | `Surat BPJS-0726_extracted.md` |

> **DILARANG** menyimpan file output di dalam `core/`. Default `output_dir` sudah diatur ke `storage/raw_documents/processed/documentai/` dan bisa di-override via env `DOCAI_OUTPUT_DIR`.

## Referensi

- [Service README](../../core/mcp-unified/services/documentai/README.md)
- [Project Conventions](../00-meta/04-project-conventions.md) — kebijakan isolasi data
- [Vision OCR Processing](./03-vision-ocr-processing.md) — alternatif lokal (Ollama)
- [Google Cloud Document AI Documentation](https://cloud.google.com/document-ai/docs)
