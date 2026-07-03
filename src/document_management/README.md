# Document Management System (DMS/ECM)

Sistem manajemen dokumen terpadu untuk indexing, OCR, auto-labeling, dan pencarian dokumen dari multiple sources (OneDrive, Google Drive, Local).

## 📁 Struktur Folder

```
document_management/
├── core/                   # Core components
│   ├── config.py          # Konfigurasi sentral
│   ├── schema.sql         # Database schema (v1.1 — +ai_summary, +archive_code)
│   └── database.py        # Database manager + save/get_ai_summary()
├── connectors/            # Source connectors
│   ├── base_connector.py
│   ├── onedrive_connector.py
│   └── googledrive_connector.py
├── processors/            # Document processors
│   ├── classifier.py      # Auto-labeling (jenis, instansi, tahun, nomor)
│   ├── ocr_engine.py      # OCR & text extraction (PaddleOCR, pdfplumber, dll)
│   └── ai_summarizer.py   # 🆕 AI Summarizer — ringkasan + kode arsip via Gemini
├── telegram/              # Telegram bot
│   └── bot.py             # DocumentBot + /arsip command + AI integration
├── indexer.py             # CLI untuk sync, classify, stats
└── README.md
```

## 🚀 Quick Start

### 1. Setup Environment

### Prasyarat
- Python 3.12+
- `pip install python-doctr[torch] pdfplumber python-docx openpyxl pdf2image`
- System dependency: `sudo apt-get install poppler-utils`

### Fitur
- **OCR Engine**: Menggunakan Mindee docTR untuk ekstraksi teks tingkat tinggi dengan preservasi tata letak (layout-aware).
- **Hybrid Extraction**: Menggunakan pdfplumber untuk PDF berbasis teks dan fallback ke docTR untuk hasil scan/gambar.

### 2. Konfigurasi

Set environment variables:

```bash
export TELEGRAM_BOT_TOKEN="your_bot_token"
export TELEGRAM_ADMIN_IDS="your_chat_id"
export ONEDRIVE_PATH="/home/aseps/OneDrive_PUU"
```

### 3. Inisialisasi Database

```bash
cd src/document_management
python3 indexer.py --stats
```

### 4. Sync Dokumen

```bash
# Sync semua sources
python3 indexer.py --sync

# Sync specific source
python3 indexer.py --sync --source OneDrive_PUU

# Sync by type
python3 indexer.py --sync --type onedrive
```

### 5. Auto-Labeling

```bash
# Classify semua dokumen pending
python3 indexer.py --classify

# Limit jumlah dokumen
python3 indexer.py --classify --limit 50
```

### 6. Run Telegram Bot

```bash
python3 telegram/bot.py
```

## 📊 Database Schema

### Tabel Utama

| Tabel | Deskripsi |
|-------|-----------|
| `file_sources` | Konfigurasi sumber (OneDrive, Google Drive, Local) |
| `file_documents` | Index semua file |
| `document_content` | Hasil OCR & text extraction |
| `document_labels` | Auto-labeling (jenis, instansi, tahun, dll) |
| `government_metadata` | Metadata spesifik dokumen pemerintah |
| `telegram_uploads` | Log upload dari Telegram |
| `sync_log` | Log sinkronisasi |
| `document_fts` | Full-text search virtual table |

## 🔌 Connectors

### OneDrive Connector
- Index file lokal dari symlink / mount point (mendukung WSL path seperti `/mnt/c/Users/...`)
- Scope default: Direktori `PUU 2025` dan `PUU 2026`
- Auto-sync dengan hash checking (idempotent updates)

### Google Drive Connector
- Menggunakan Google Drive API v3
- Mendukung autentikasi via **Service Account** maupun **User OAuth**.
- Auto-export format Google Workspace (Docs, Sheets, Slides) ke format native (DOCX, XLSX, PPTX).
- Mendukung scope pencarian file yang dibagikan (`sharedWithMe=true`), sehingga Service Account dapat mengindeks dokumen dari Drive pengguna lain yang di-share kepadanya.

**Setup Google Drive (Service Account Mode):**
1. Buat Service Account di Google Cloud Console dan download JSON key.
2. Letakkan file JSON tersebut di direktori kredensial (misal: `config/credentials/google/mcp-gmail-*.json`).
3. Konfigurasikan `GOOGLE_DRIVE_CONFIG['credentials_path']` di `core/config.py` agar mengarah ke file JSON tersebut.
4. **PENTING**: Bagikan (Share) folder yang ingin diindeks dari Google Drive pribadi Anda ke alamat email Service Account tersebut dengan akses Viewer.

## 🏷️ Auto-Labeling

Sistem mendeteksi otomatis:

### Jenis Dokumen
- **UU** - Undang-Undang
- **PP** - Peraturan Pemerintah
- **PERPRES** - Peraturan Presiden
- **PERMEN** - Peraturan Menteri (PERMENKUMHAM, PERMENKEU, dll)
- **PERDA** - Peraturan Daerah
- **KEPMEN** - Keputusan Menteri
- **SE** - Surat Edaran
- **MOU** - Memorandum of Understanding
- **PKS** - Perjanjian Kerja Sama

### Instansi
- KEMENKUMHAM, KEMENKEU, KEMENPAN
- KOMINFO, SETNEG, BPK, OJK, KEMENDAGRI

### Metadata yang Diekstrak
- Nomor dokumen
- Tahun
- Judul
- Tentang (subjek)

## 🤖 Telegram Bot Commands

| Command | Deskripsi |
|---------|-----------|
| `/start` | Mulai bot |
| `/help` | Bantuan |
| `/search <keyword>` | Full-text search |
| `/find jenis=X tahun=Y` | Filter search |
| `/stats` | Statistik database |
| `/recent` | 10 dokumen terbaru |
| `/status` | Status sistem |
| `/sync` | Trigger sync (admin only) |
| `/arsip <id>` | 🆕 Tampilkan kode arsip & ringkasan AI |

### Upload Dokumen
Kirim file langsung ke bot:
- PDF, DOCX, XLSX, TXT
- Gambar (PNG, JPG) — akan di-OCR
- **AI otomatis akan membuat ringkasan dan kode arsip (Permendagri No 83/2022)**

## 🔍 Pencarian

### Full-Text Search
```bash
# Via CLI
python3 -c "from core.database import get_db; db = get_db(); print(db.search_documents('kepolisian'))"

# Via Telegram
/search UU Kepolisian
/search "peraturan pemerintah"
```

### Filter Search
```bash
# Via Telegram
/find jenis=UU tahun=2023
/find instansi=KEMENKUMHAM
/find category=PUU_2024
```

## 📝 OCR Engine

### Supported Formats
- **Native extraction**: PDF (text-based), DOCX, XLSX, TXT
- **OCR**: PDF (image-based), PNG, JPG, TIFF, BMP, WEBP

### Smart Processing
1. Coba native text extraction dulu (lebih cepat)
2. Fallback ke OCR jika diperlukan
3. Auto-detect language (Indonesia)

## 📈 Monitoring

### Statistics
```bash
python3 indexer.py --stats
```

Output:
- Total dokumen
- Dengan konten / OCR
- By status, source, category
- Top jenis dokumen

### Sync History
```bash
# Via database query
sqlite3 storage/document_management/unified_index.db "SELECT * FROM sync_log ORDER BY started_at DESC LIMIT 5;"
```

## 🔧 Maintenance

### Reset Database
```bash
python3 indexer.py --reset
```

### Backup Database
```bash
cp storage/document_management/unified_index.db backup/$(date +%Y%m%d)_unified_index.db
```

## 🛠️ Development

### Menambah Connector Baru

1. Buat class di `connectors/` inherit dari `BaseConnector`
2. Implement method: `connect()`, `disconnect()`, `list_files()`, `get_file()`, `file_exists()`, `get_file_hash()`
3. Register di `connectors/__init__.py`

### Menambah Pattern Labeling

Edit `core/config.py`:
```python
GOVERNMENT_PATTERNS['NEW_TYPE'] = {
    'patterns': [r'pattern1', r'pattern2'],
    'jenis': 'Nama Jenis',
    'category': 'KATEGORI'
}
```

## 📚 Dependencies

```
paddleocr>=2.7.0
pdfplumber>=0.10.0
python-docx>=0.8.11
openpyxl>=3.1.0
pdf2image>=1.16.0
python-telegram-bot>=20.0
google-auth>=2.22.0
google-auth-oauthlib>=1.0.0
google-api-python-client>=2.95.0
```

## 📄 License

Private - For internal use only

## ⏰ Scheduled Tasks (Cron)

Sistem ini direkomendasikan untuk berjalan secara otomatis di *background* menggunakan `crontab` Linux.
Untuk menambahkan penjadwalan otomatis setiap jam:

```bash
crontab -e
```
Tambahkan baris berikut di bagian paling bawah:
```bash
0 * * * * cd /home/aseps/MCP/src/document_management && /home/aseps/MCP/.venv/bin/python indexer.py --sync >> /home/aseps/MCP/logs/document_sync.log 2>&1
```

## 💡 Catatan Pengembangan & Roadmap

**Panduan lengkap kelanjutan pengembangan**: lihat [`/docs/document_management_arsip.md`](../../docs/document_management_arsip.md)

### Fitur yang Sudah Selesai (Fase 1)
- ✅ Indexing multi-source (OneDrive, Google Drive, Local)
- ✅ OCR Engine (PaddleOCR + native fallback)
- ✅ Auto-labeling dokumen pemerintah
- ✅ Full-text search (FTS5 SQLite)
- ✅ Telegram Bot dengan upload handler
- ✅ **AI Summarizer** — ringkasan poin + kode arsip Permendagri No 83/2022
- ✅ Command `/arsip <id>` — query ringkasan dari DB

### Prioritas Fase 2
1. **Sambungkan `/ai` ke MCP `memory_search`** — hapus placeholder di `cmd_ai()`
2. **Dashboard live** — query `government_metadata` per kode arsip untuk `/dashboard`
3. **Batch AI Processor** — proses dokumen lama yang belum ada `ai_summary`
4. **Lookup table kode arsip** — validasi output AI di `core/config.py`

### Fase 3 (Future)
- Pencarian semantik via vector embedding (pgvector)
- RAG — tanya jawab isi dokumen via bot
- Webhook mode (ganti polling)
- Rate limiter untuk upload dokumen