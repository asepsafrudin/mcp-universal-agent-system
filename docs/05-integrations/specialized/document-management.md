# Document Management — Sistem Arsip Cerdas
## Panduan Kelanjutan Pengembangan

> **Terakhir diperbarui**: 2026-12-15 (Catatan asli: 2026-04-19)
> **Status Modul**: **HISTORIS / SUPERSEDED** — referensi `src/document_management/...` adalah potret desain April 2026 sebelum konsolidasi `servers/document/` dan `services/telegram-bot/` (`FINDING-7`).

---

## 🗺️ Gambaran Besar Sistem

Sistem ini telah digeser paradigmanya dari **manajemen korespondensi** menjadi **Sistem Arsip Cerdas** berbasis standar nasional, dengan kemampuan:

1. **Indeksasi Dokumen** — dari OneDrive, Google Drive, dan upload Telegram
2. **Ekstraksi Teks** — via native text parser atau OCR (Mindee docTR)
3. **Auto-Labeling** — klasifikasi jenis dokumen, instansi, tahun dengan regex
4. **🆕 AI Summarizer** — ringkasan poin-poin + kode arsip via Gemini LLM
5. **Antarmuka Telegram** — query, upload, dan akses ringkasan arsip

---

## 📁 Struktur File

```
src/document_management/
├── core/
│   ├── config.py           # Konfigurasi: DB, Telegram, OneDrive, pattern regex
│   ├── schema.sql          # Schema SQLite (diperbarui: +ai_summary, +archive_code)
│   └── database.py         # DatabaseManager: CRUD, save_ai_summary(), get_ai_summary()
├── processors/
│   ├── ocr_engine.py       # OCREngine (Mindee docTR), TextExtractor, process_document()
│   ├── classifier.py       # DocumentClassifier: auto-label jenis, instansi, tahun, nomor
│   └── ai_summarizer.py    # 🆕 AISummarizer: ringkasan + kode arsip via Gemini API
├── connectors/
│   ├── base_connector.py
│   ├── onedrive_connector.py
│   └── googledrive_connector.py
├── telegram/
│   └── bot.py              # DocumentBot: semua command + integrasi AI
├── indexer.py              # CLI untuk sync, classify, stats
└── README.md
```

---

## 🗄️ Schema Database (Terkini)

### Kolom yang Ditambahkan di Sesi Ini

| Tabel | Kolom Baru | Tipe | Keterangan |
|-------|-----------|------|------------|
| `document_content` | `ai_summary` | `TEXT` | JSON array poin-poin ringkasan AI |
| `government_metadata` | `archive_code` | `VARCHAR(20)` | Kode klasifikasi arsip (mis: `188.3`) |
| `government_metadata` | `archive_category` | `VARCHAR(100)` | Nama kategori arsip |

### Cara Cek Kolom DB

```bash
python3 -c "
import sqlite3
conn = sqlite3.connect('/home/aseps/MCP/storage/databases/document_management/unified_index.db')
cur = conn.cursor()
cur.execute('PRAGMA table_info(document_content)')
print([r[1] for r in cur.fetchall()])
cur.execute('PRAGMA table_info(government_metadata)')
print([r[1] for r in cur.fetchall()])
conn.close()
"
```

---

## 🤖 AI Summarizer — `processors/ai_summarizer.py`

### Cara Kerja
1. Menerima teks dokumen + nama file
2. Mengirim ke Gemini API dengan system prompt sebagai **Arsiparis Profesional**
3. Output JSON wajib: `ringkasan_poin` (list), `kode_arsip`, `kategori_arsip`
4. Kode arsip mengikuti **Permendagri No 83 Tahun 2022**

### Konfigurasi
```bash
# Di .env (wajib ada)
GEMINI_API_KEY=your_key_here
# atau
GOOGLE_API_KEY=your_key_here
```

### Test Mandiri
```bash
cd /home/aseps/MCP
python3 src/document_management/processors/ai_summarizer.py
```

> ⚠️ **Perhatian Quota**: Jika menggunakan free-tier Gemini, ada batas request/hari.
> Gunakan `gemini-1.5-flash` (lebih hemat) atau aktifkan billing untuk production.
> Ubah model di `AISummarizer.__init__()` jika perlu:
> ```python
> self.model_name = "gemini-1.5-flash"  # lebih hemat quota
> ```

---

## 📱 Telegram Bot — Perintah Lengkap

| Command | Status | Deskripsi |
|---------|--------|-----------|
| `/start` | ✅ | Sambutan + panduan |
| `/help` | ✅ | Panduan perintah |
| `/search <keyword>` | ✅ | Full-text search FTS |
| `/find jenis=X tahun=Y` | ✅ | Filter berdasarkan label |
| `/recent` | ✅ | 10 dokumen terbaru |
| `/stats` | ✅ | Statistik database |
| `/status` | ✅ | Status sinkronisasi |
| `/sync` | ✅ Admin | Trigger sync |
| `/arsip <id>` | ✅ **Baru** | Tampilkan kode arsip + ringkasan AI |
| `/ai <query>` | 🚧 | Placeholder — belum ke MCP |
| `/dashboard` | 🚧 | Data statis (belum live) |

### Alur Upload Dokumen (Otomatis)
```
1. User kirim file ke bot
2. Bot validasi tipe & ukuran (max 50MB)
3. Download → ekstraksi teks (native/OCR)
4. Simpan ke database (file_documents + document_content)
5. 🆕 Trigger AI Summarizer → ringkasan + kode arsip
6. Simpan ai_summary + archive_code ke DB
7. Kirim ringkasan ke chat user
```

---

## 🔧 Cara Menjalankan

```bash
# Aktifkan venv
source /home/aseps/MCP/mcp-unified/venv/bin/activate

# Jalankan bot
cd /home/aseps/MCP
python3 src/document_management/telegram/bot.py

# Atau via service controller
python3 mcp-unified/services/service_controller.py restart telegram

# Lihat log
tail -f /tmp/telegram_bot.log
```

---

## 🚧 TODO — Pekerjaan yang Perlu Dilanjutkan

### Fase 2 — Prioritas Tinggi

#### 2.1 Integrasi `/ai` dengan MCP memory_search ⭐
**File**: `telegram/bot.py` → method `cmd_ai()`
**Yang perlu dilakukan**:
- Ganti konten placeholder dengan panggilan ke `memory_search` MCP tool
- Gunakan pola yang sama dengan `gemini-pro` CLI di `/home/aseps/MCP/mcp-unified/`
- Contoh query: cari dokumen arsip berdasarkan konten ringkasan yang sudah ada di DB

```python
# Contoh pola yang ingin dicapai:
async def cmd_ai(self, update, context):
    query = ' '.join(context.args or [])
    # Panggil MCP memory_search
    result = await mcp_session.call_tool("memory_search", {"query": query})
    await update.message.reply_text(result)
```

#### 2.2 Dashboard Live `/dashboard` 📊
**File**: `telegram/bot.py` → method `cmd_dashboard()`
**Yang perlu dilakukan**:
- Ubah data statis menjadi query live dari database
- Tampilkan: total arsip, distribusi per kode arsip, dokumen diproses AI vs belum
- Gunakan `db.get_stats()` dan query ke `government_metadata`

```python
# Contoh query yang dibutuhkan:
SELECT archive_code, archive_category, COUNT(*) as total
FROM government_metadata
WHERE archive_code IS NOT NULL
GROUP BY archive_code
ORDER BY total DESC
LIMIT 10
```

#### 2.3 Batch AI Processing untuk Dokumen Lama ⚡
**File baru**: `processors/batch_ai_processor.py`
**Yang perlu dilakukan**:
- Buat script untuk memproses dokumen yang sudah terindeks tapi belum punya `ai_summary`
- Tambahkan ke cron job atau jalankan manual
- Contoh query dokumen yang perlu diproses:

```sql
SELECT fd.id, fd.file_name, dc.extracted_text
FROM file_documents fd
JOIN document_content dc ON dc.document_id = fd.id
LEFT JOIN government_metadata gm ON gm.document_id = fd.id
WHERE gm.archive_code IS NULL
AND dc.extracted_text IS NOT NULL
AND LENGTH(dc.extracted_text) >= 50
```

### Fase 3 — Pengembangan Lanjutan

#### 3.1 Standar Kode Arsip yang Lebih Lengkap
- Tambahkan referensi kode arsip Permendagri ke `config.py` sebagai lookup table
- Sehingga AI bisa divalidasi output-nya sebelum disimpan
- Contoh struktur:

```python
# Di core/config.py — tambahkan:
ARCHIVE_CODE_REFERENCE = {
    "005":  "Perencanaan",
    "050":  "Organisasi dan Tata Laksana",
    "188":  "Produk Hukum",
    "188.3": "Peraturan Daerah",
    "188.34": "Peraturan Gubernur",
    "600":  "Pembangunan Daerah",
    # dst...
}
```

#### 3.2 Rate Limiter untuk Telegram Bot
- Install `python-telegram-bot[rate-limiter]`
- Cegah spam upload dokumen bersamaan yang bisa membebani API Gemini

#### 3.3 Webhook Mode (Menggantikan Polling)
- Lebih efisien untuk production
- Setup via `application.run_webhook()` + reverse proxy Nginx

#### 3.4 Pencarian Semantik (Vector Search)
- Simpan embedding ringkasan AI ke PostgreSQL pgvector
- Memungkinkan pencarian: `/search surat tentang pembangunan daerah`
  menemukan dokumen dengan konten serupa meski kata kunci berbeda

---

## 🐛 Known Issues

| Issue | Dampak | Solusi |
|-------|--------|--------|
| Quota Gemini free-tier habis | AI Summarizer gagal, bot tetap berjalan | Aktifkan billing atau ganti ke `gemini-1.5-flash` |
| `_find_with_filters()` menggunakan `?` (SQLite) bukan `%s` (PostgreSQL) | Error jika DB migrasi ke PostgreSQL | Ubah placeholder query saat migrasi |
| OCR Mindee docTR berat di memori | Proses lambat untuk PDF banyak halaman | Jalankan di background thread (sudah `asyncio.to_thread`) |

---

## ✅ Checklist Sebelum Melanjutkan

- [ ] Pastikan `GEMINI_API_KEY` aktif di `.env`
- [ ] Test import modul:
  ```bash
  cd /home/aseps/MCP
  python3 -c "import sys; sys.path.insert(0,'src'); from document_management.processors.ai_summarizer import AISummarizer; print('OK')"
  ```
- [ ] Verifikasi kolom baru di database:
  ```bash
  python3 -c "import sys; sys.path.insert(0,'src'); from document_management.core.database import get_db; db = get_db(); print(db.get_stats())"
  ```
- [ ] Jalankan bot dan test upload 1 dokumen PDF
- [ ] Cek respons `/arsip <id>` setelah upload

---

## 📚 Referensi

- **Standar Klasifikasi Arsip**: Permendagri No 83 Tahun 2022
- **Gemini API**: https://ai.google.dev/gemini-api/docs
- **python-telegram-bot**: https://docs.python-telegram-bot.org/
- **Mindee docTR**: https://github.com/docTRdocTR/Mindee docTR
- **Schema DB aktif**: `/home/aseps/MCP/src/document_management/core/schema.sql`
- **Database aktif**: `/home/aseps/MCP/storage/databases/document_management/unified_index.db`
