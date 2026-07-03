# Telegram Bot — Document Management (Sistem Arsip)
## Dokumentasi Teknis & Panduan Operasional

> **Terakhir diperbarui**: 2026-04-19
> **Status**: ✅ Production Ready — AI Summarizer Aktif

---

## Gambaran Fitur

```
✅ /search <keyword>    — Full-text search dokumen
✅ /find jenis=X        — Filter dokumen berdasarkan label
✅ /recent              — 10 dokumen terbaru
✅ /stats               — Statistik database
✅ /status              — Status sinkronisasi sistem
✅ /sync                — Trigger sync (admin only)
✅ /arsip <id>          — 🆕 Kode arsip + ringkasan AI dokumen
✅ Upload file           — OCR otomatis + AI classify & summarize
🚧 /ai <query>          — Placeholder (belum ke MCP memory_search)
🚧 /dashboard           — Data statis (belum live dari DB)
```

---

## Deployment

```bash
# Aktifkan venv
source /home/aseps/MCP/mcp-unified/venv/bin/activate

# Jalankan bot
cd /home/aseps/MCP
python3 src/document_management/telegram/bot.py

# Lihat log
tail -f /tmp/telegram_bot.log

# Restart via service controller
python3 mcp-unified/services/service_controller.py restart telegram
```

---

## Daftar Perintah

| Command | Akses | Deskripsi | Contoh |
|---------|-------|-----------|--------|
| `/start` | Semua | Sambutan & panduan | `/start` |
| `/help` | Semua | Daftar perintah lengkap | `/help` |
| `/search` | Semua | Full-text search FTS | `/search UU Kepolisian` |
| `/find` | Semua | Filter berdasarkan label | `/find jenis=UU tahun=2023` |
| `/recent` | Semua | 10 dokumen terbaru | `/recent` |
| `/stats` | Semua | Statistik database | `/stats` |
| `/status` | Semua | Status sync terakhir | `/status` |
| `/arsip <id>` | Semua | **Kode arsip + ringkasan AI** | `/arsip 42` |
| `/sync` | Admin | Trigger sinkronisasi dokumen | `/sync` |
| `/ai <query>` | Semua | Query AI (placeholder) | `/ai status PUU` |
| Upload file | Semua | OCR + AI summarize otomatis | Kirim file PDF/DOCX/dll |

---

## Alur Kerja Upload Dokumen

```
User kirim file
      │
      ▼
Validasi: ukuran (max 50MB) + tipe file (PDF/DOCX/XLSX/TXT/PNG/JPG)
      │
      ▼
Download dari Telegram → Simpan temp file
      │
      ▼
Ekstraksi Teks (process_document)
  ├── PDF teks → pdfplumber (cepat)
  ├── PDF gambar → Mindee docTR (fallback)
  ├── DOCX → python-docx
  ├── XLSX → openpyxl
  └── PNG/JPG → Mindee docTR
      │
      ▼
Simpan ke database (file_documents + document_content)
      │
      ▼
🧠 AI Summarizer (Gemini API)
  └── Output: ringkasan poin + kode arsip (Permendagri No 83/2022)
      │
      ▼
Simpan ai_summary + archive_code ke DB
      │
      ▼
Balas chat: info dokumen + ringkasan + kode arsip
```

---

## Integrasi AI Summarizer

**Model**: Gemini 2.0 Flash (default) / bisa diubah ke `gemini-1.5-flash`
**Sumber**: `src/document_management/processors/ai_summarizer.py`

**Output yang dihasilkan AI**:
- Kode arsip (contoh: `188.3`)
- Nama kategori arsip (contoh: `Peraturan Daerah`)
- Ringkasan poin-poin (maksimal 5 poin utama)

**Dependency**:
```bash
# Sudah tersedia di venv MCP
google-genai  # atau google-generativeai
python-dotenv
```

**Environment variable yang dibutuhkan** (di `.env`):
```bash
GEMINI_API_KEY=your_key_here
```

---

## Batas & Limitasi

| Parameter | Nilai |
|-----------|-------|
| Ukuran file maksimum | 50 MB |
| Teks dikirim ke AI | Maks 30.000 karakter pertama |
| Poin ringkasan AI | Maks 5 poin |
| Format yang didukung | PDF, DOCX, XLSX, TXT, PNG, JPG, JPEG |

---

## Error Handling

| Kondisi | Respons Bot |
|---------|-------------|
| File > 50MB | ❌ Pesan batas ukuran |
| Tipe file tidak didukung | ❌ Daftar format yang valid |
| OCR/ekstraksi gagal | ❌ Pesan error + log |
| Gemini API quota habis | ⚠️ Pesan warning, data tetap tersimpan tanpa AI |
| Gemini API key tidak ada | ⚠️ Bot berjalan, fitur AI dilewati |

---

## Konfigurasi Admin

**File**: `src/document_management/core/config.py`

```python
TELEGRAM_CONFIG = {
    'bot_token': os.getenv('TELEGRAM_BOT_TOKEN', ''),
    'admin_chat_ids': os.getenv('TELEGRAM_ADMIN_IDS', '').split(','),
}
```

**Command yang memerlukan admin**: `/sync`

---

## TODO Prioritas Lanjutan

1. **`/ai` → sambungkan ke MCP `memory_search`** — ganti placeholder di `cmd_ai()`
2. **`/dashboard` → data live dari DB** — query `government_metadata` per kode arsip
3. **Batch AI untuk dokumen lama** — buat `processors/batch_ai_processor.py`
4. **Tambah lookup tabel kode arsip** — validasi output AI di `config.py`

📄 **Panduan detail**: lihat [`document-management.md`](./document-management.md)

---

## Referensi File Utama

| File | Fungsi |
|------|--------|
| `src/document_management/telegram/bot.py` | Entry point bot |
| `src/document_management/processors/ai_summarizer.py` | Modul AI ringkasan |
| `src/document_management/processors/classifier.py` | Auto-labeling regex |
| `src/document_management/processors/ocr_engine.py` | OCR & text extraction |
| `src/document_management/core/database.py` | Database manager |
| `src/document_management/core/config.py` | Konfigurasi sentral |
| `storage/document_management/unified_index.db` | Database SQLite aktif |
