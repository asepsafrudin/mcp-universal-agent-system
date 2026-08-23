# 09-cron-registry — Protokol Penjadwalan & Cron Job Registry

> **Status**: Aktif sejak 2026-08-07
> **Owner**: 🤖 Antigravity Agent
> **Kategori**: 04 — Operations
> **Lokasi terkait**: [`config/cron-registry.json`](../../config/cron-registry.json), [`scripts/cron_registry_audit.py`](../../scripts/cron_registry_audit.py)

Dokumen ini menjelaskan **Protokol Cron Job Registry** yang wajib dipatuhi oleh seluruh developer dan AI Agent untuk mengelola, mendaftarkan, dan merencanakan tugas berkala (cron jobs) di dalam ekosistem MCP Unified guna menghindari beban kerja tumpang tindih (*resource contention*) dan kegagalan database lock.

---

## 1. Latar Belakang

Ekosistem MCP Unified menjalankan berbagai tugas berkala (seperti sinkronisasi dokumen Google Drive, pembuatan embedding pgvector, pemadatan memori LTM, backup database, dll.). Jika penjadwalan dilakukan tanpa koordinasi, dapat terjadi:
1. **Database Lock**: Dua proses secara bersamaan memodifikasi baris yang sama.
2. **Resource Exhaustion**: CPU/Memory melonjak akibat proses OCR berat yang berjalan bersamaan dengan pembuatan vektor.
3. **API Rate Limiting**: Batas panggilan API Google Drive atau Google Vision terlampaui.

---

## 2. Peta Penjadwalan Aktif (Cron Job Map)

Tugas terjadwal terdaftar resmi saat ini dapat dilihat pada file [`config/cron-registry.json`](../../config/cron-registry.json). Berikut adalah ringkasan pembagian waktu eksekusi:

| Waktu Eksekusi | Jadwal (Cron) | Layanan / Script | Tujuan & Output |
| :--- | :--- | :--- | :--- |
| **Setiap Jam (:00)** | `0 * * * *` | `indexer.py --sync` | Sinkronisasi metadata dokumen |
| **Setiap Jam (:00)** | `0 * * * *` | `process_arsip_to_vision.py` | Ingest arsip & OCR (max 35) |
| **Setiap Jam (:30)** | `30 * * * *` | `generate_arsip_vectors.py` | Update indeks vektor pgvector |
| **Harian (00:00)** | `0 0 * * *` | `rotate_logs.sh` | Rotasi log server |
| **Harian (00:00)** | `0 0 * * *` | `abstract_ltm_to_knowledge.py` | Pemadatan memori LTM ke RAG |
| **Harian (02:00)** | `0 2 * * *` | `backup_to_supabase_storage.py` | Backup data harian ke cloud |
| **Harian (02:00)** | `0 2 * * *` | `cron_daily_docs_ingest.sh` | Ingest regulasi baru |
| **Harian (03:00)** | `0 3 * * *` | `abstraction_layer2_v1.py` | Distilasi knowledge RAG |
| **Harian (09:00)** | `0 9 * * *` | `check_baileys_islatest.sh` | Cek update library WhatsApp |
| **Semi-Harian** | `15 8,13 * * *` | `finalize_to_unified_db.py` | Sinkronisasi vault (08:15 & 13:15) |
| **Malam (Hari Kerja)** | `0 21 * * 1-5` | `scanner_pipeline.py` (Gdrive) | Ingest pindaian scanner |
| **Mingguan (Jumat)** | `0 21 * * 5` | `serena-mcp-server` | Pemeliharaan server Serena |

---

## 3. Protokol & SOP Agen (Cron Management Protocol)

Setiap kali AI Agent atau developer ingin menambahkan cron job baru, **WAJIB** mengikuti prosedur berikut:

### Langkah 1: Konsultasi Jadwal Terdaftar
- Baca file [`config/cron-registry.json`](../../config/cron-registry.json) untuk menganalisis beban kerja yang sudah ada.
- **Hindari menumpuk tugas berat di jam yang sama**. Misalnya, jangan menjadwalkan ekstraksi OCR baru tepat di jam `00:00` atau `02:00` karena jam tersebut sudah dialokasikan untuk tugas pemadatan memori dan backup data.

### Langkah 2: Lakukan Audit Sebelum Perubahan
- Jalankan tool audit cron untuk mendeteksi deviasi:
  ```bash
  /home/aseps/MCP/.venv/bin/python /home/aseps/MCP/scripts/cron_registry_audit.py
  ```

### Langkah 3: Daftarkan ke Cron Registry
- Tambahkan entri baru ke file [`config/cron-registry.json`](../../config/cron-registry.json). Format entri wajib mencantumkan:
  - `schedule`: Ekspresi cron standar.
  - `command`: Command lengkap yang dijalankan.
  - `cwd`: Working directory untuk eksekusi.
  - `log_path`: Lokasi file log output (wajib disimpan di folder `logs/` atau `storage/` sesuai aturan *storage isolation*).
  - `description`: Penjelasan rinci fungsi tugas tersebut.

### Langkah 4: Terapkan ke Crontab Sistem
- Terapkan ke crontab user `aseps` tanpa `sudo`:
  ```bash
  crontab -e
  ```
- Lakukan commit perubahan file registry JSON ke git.

---

*Last Updated: 2026-08-07*
