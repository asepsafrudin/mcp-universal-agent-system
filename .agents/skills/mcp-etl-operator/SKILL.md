---
name: mcp-etl-operator
description: Runbook operasional untuk mengeksekusi pipeline ETL (korespondensi, PUU, arsip, dan surat) secara aman. Mencakup inventaris pipeline, protokol eksekusi aman, dependency map, dan preflight checks.
---

# MCP ETL Operator Skill

Skill ini menjadi **runbook wajib** bagi setiap Agent yang perlu menjalankan pipeline ETL (Extract-Transform-Load) untuk sinkronisasi data antara Google Sheets, Google Drive, dan database PostgreSQL di ekosistem MCP.

> ⚠️ **JANGAN JALANKAN SCRIPT ETL** tanpa membaca skill ini terlebih dahulu. Pipeline ETL mengubah data di database produksi.

---

## 1. Inventaris Pipeline ETL

### Pipeline Utama

| Pipeline | Script | Sumber | Target | Frekuensi |
|----------|--------|--------|--------|-----------|
| Korespondensi | `scripts/etl_korespondensi_db_centric.py` | 6 Google Spreadsheet unit | PostgreSQL: `korespondensi_raw_pool`, `surat_masuk_puu_internal` | On-demand / Harian |
| Surat Luar 2026 | `scripts/etl_surat_luar_2026.py` | Google Spreadsheet | PostgreSQL: tabel surat luar | On-demand |
| Bangda ULA | `scripts/etl_bangda_ula_dedicated.py` | Google Spreadsheet | PostgreSQL: tabel bangda | On-demand |
| Arsip PUU | `scripts/extract_arsip_puu.py` | Google Drive folders | PostgreSQL: tabel arsip | Batch |

### Pipeline Pendukung

| Pipeline | Script | Fungsi |
|----------|--------|--------|
| GSheet Import Arsip | `scripts/import_gsheet_arsip.py` | Import data arsip dari GSheet |
| Export PUU ke Sheets | `scripts/export_puu_surat_to_sheets.py` | Export data PUU ke Google Sheets |
| Patch Tanggal Surat | `scripts/patch_tanggal_surat.py` | Perbaiki format tanggal di database |
| Sync Disposisi GDrive | `scripts/sync_disposisi_to_gdrive.py` | Sinkronisasi disposisi ke Google Drive |
| Update Export Sheet | `scripts/update_export_spreadsheet.py` | Update spreadsheet export |

### Pipeline OCR/Vision

| Pipeline | Script | Fungsi |
|----------|--------|--------|
| GDrive to Vision | `scripts/process_gdrive_to_vision.py` | OCR dokumen dari GDrive |
| PUU 2026 Recursive | `scripts/process_puu_2026_recursive.py` | Proses PUU 2026 secara rekursif |
| PUU 2026 to Vision DB | `scripts/process_puu_2026_to_vision_db.py` | Insert hasil vision ke database |
| Vision Sync | `scripts/sync_vision_to_unified.py` | Sinkronisasi vision results |

---

## 2. Protokol Eksekusi Aman

Agent **WAJIB** mengikuti langkah-langkah berikut sebelum menjalankan pipeline ETL:

### Langkah 1: Preflight Check
Jalankan preflight check untuk memastikan semua prerequisites terpenuhi:

```bash
/home/aseps/MCP/.agents/skills/mcp-etl-operator/scripts/etl_preflight_check.sh
```

### Langkah 2: Verifikasi State Database
```bash
# Cek jumlah row sebelum ETL
psql -h localhost -p 5433 -U mcp_user -d mcp_knowledge -c \
  "SELECT schemaname, tablename, n_live_tup FROM pg_stat_user_tables WHERE tablename LIKE '%korespondensi%' OR tablename LIKE '%surat%' ORDER BY tablename;"
```

### Langkah 3: Dry-Run (jika tersedia)
Beberapa script mendukung mode dry-run:
```bash
# Cek apakah script mendukung --dry-run
python3 scripts/etl_korespondensi_db_centric.py --help 2>/dev/null
```

### Langkah 4: Eksekusi
```bash
cd /home/aseps/MCP
python3 scripts/etl_korespondensi_db_centric.py
```

### Langkah 5: Validasi Pasca-Eksekusi
```bash
# Cek jumlah row setelah ETL
psql -h localhost -p 5433 -U mcp_user -d mcp_knowledge -c \
  "SELECT schemaname, tablename, n_live_tup FROM pg_stat_user_tables WHERE tablename LIKE '%korespondensi%' OR tablename LIKE '%surat%' ORDER BY tablename;"

# Cek log sync run (untuk ETL korespondensi)
psql -h localhost -p 5433 -U mcp_user -d mcp_knowledge -c \
  "SELECT * FROM korespondensi_sync_runs ORDER BY started_at DESC LIMIT 5;"
```

### Langkah 6: Catat ke LTM
```python
await memory_save(
    key=f"etl_run_{pipeline}_{timestamp}",
    content=f"ETL {pipeline} selesai. Rows before: {before}, after: {after}. Status: OK.",
    namespace="mcp_unified"
)
```

---

## 3. Dependency Map

Urutan eksekusi yang benar untuk pipeline yang saling bergantung:

```
┌─────────────────────────┐
│ 1. Google Sheets API    │  ← Harus punya credentials
│    authentication       │
└────────────┬────────────┘
             ▼
┌─────────────────────────┐
│ 2. ETL Korespondensi    │  ← Pipeline utama
│    (db_centric)         │
└────────────┬────────────┘
             ▼
┌─────────────────────────┐
│ 3. Patch Tanggal Surat  │  ← Normalisasi data
│    (opsional)           │
└────────────┬────────────┘
             ▼
┌─────────────────────────┐
│ 4. Export ke Sheets      │  ← Update spreadsheet output
│    (opsional)           │
└─────────────────────────┘
```

Untuk pipeline OCR:
```
Google Drive folders → process_gdrive_to_vision.py → Vision DB → sync_vision_to_unified.py
```

---

## 4. Environment Requirements

### Variabel Wajib (`.env`)
```bash
# Database
POSTGRES_SERVER=localhost
POSTGRES_PORT=5433
POSTGRES_DB=mcp_knowledge
POSTGRES_USER=mcp_user
POSTGRES_PASSWORD=<set_in_env>
DATABASE_URL=postgresql://mcp_user:<password>@localhost:5433/mcp_knowledge

# Google API
GOOGLE_SHEETS_CREDENTIALS=/path/to/credentials.json
GOOGLE_APPLICATION_CREDENTIALS=/path/to/service-account.json

# Atau OAuth2 token
GOOGLE_ACCESS_TOKEN=<set_at_runtime>
GOOGLE_REFRESH_TOKEN=<set_in_env>
GOOGLE_CLIENT_ID=<set_in_env>
GOOGLE_CLIENT_SECRET=<set_in_env>
```

### Python Dependencies
Pipeline ETL menggunakan dependencies berikut (sudah di virtual env):
```
psycopg (atau psycopg2)
google-api-python-client
google-auth-oauthlib
```

---

## 5. Integrasi dengan Core

### Korespondensi Integration Module
Pipeline ETL korespondensi menggunakan utilities dari core:
```python
from legacy_korespondensi_integration.utils import (
    extract_puu_received_date,
    determine_refined_status
)
```
Path: `core/mcp-unified/integrations/korespondensi/`

### Secrets Management
```python
from core.secrets import load_runtime_secrets
load_runtime_secrets()  # Memuat secrets dari vault atau .env
```

---

## 6. Guardrails & Keamanan

### DILARANG (Agent TIDAK BOLEH):
1. ❌ Menjalankan ETL tanpa preflight check
2. ❌ Menjalankan `DROP TABLE` atau `TRUNCATE` pada tabel data
3. ❌ Memodifikasi script ETL tanpa backup terlebih dahulu
4. ❌ Menjalankan pipeline di atas data yang belum di-backup
5. ❌ Mengabaikan error output — selalu periksa exit code

### WAJIB (Agent HARUS):
1. ✅ Jalankan preflight check sebelum setiap eksekusi
2. ✅ Catat jumlah row sebelum dan sesudah ETL
3. ✅ Simpan hasil ke LTM setelah selesai
4. ✅ Laporkan anomali (misal: row berkurang drastis) ke pengguna
5. ✅ Gunakan virtual env: `source /home/aseps/MCP/.venv/bin/activate`

---

## 7. Troubleshooting

### Google Sheets API Error: "Quota Exceeded"
```
HttpError 429: Rate limit exceeded
```
**Solusi:** Tunggu 60 detik, lalu retry. Atau kurangi batch size.

### Database Connection Refused
```
psycopg.OperationalError: connection refused
```
**Solusi:**
```bash
sudo systemctl status postgresql
sudo systemctl start postgresql
```

### Missing Credentials
```
FileNotFoundError: credentials.json not found
```
**Solusi:**
```bash
# Re-authenticate Google
python3 scripts/reauth_google.py
```

### Data Duplikasi
Pipeline menggunakan UPSERT (`ON CONFLICT ... DO UPDATE`), jadi re-run seharusnya aman. Jika tetap ada duplikat:
```sql
-- Cek duplikat berdasarkan unique key
SELECT key_column, COUNT(*) FROM table_name GROUP BY key_column HAVING COUNT(*) > 1;
```
