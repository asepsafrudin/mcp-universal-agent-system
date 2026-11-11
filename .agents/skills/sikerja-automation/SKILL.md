---
name: sikerja-automation
description: SOP, sinkronisasi data Google Spreadsheet ("Laporan sikerja 2026"), validasi batasan waktu WIB, dan pipeline otomatisasi pengisian laporan kinerja harian ke portal SIKERJA Kemendagri via Playwright.
version: 1.0.0
---

# 📋 SIKERJA Kemendagri Automation & Reporting Pipeline

Skill ini adalah panduan standar operasional (SOP) dan otomatisasi pengisian laporan harian pada portal **SIKERJA Kemendagri** (`https://sikerja.kemendagri.go.id/`).

---

## 1. Arsitektur & Komponen

1. **Sumber Data (Google Spreadsheet)**:
   - Nama Dokumen: `"Laporan sikerja 2026"`
   - Spreadsheet ID: `1Zqgs66mY8SR_5FYEWUcSDTB31M7P1h-eXTk-pgH42zk`
   - Tab Tersedia: `data`, `Mei`, `Juni`, `Juli`, `Agustus`, `September`, `Oktober`, `November`, `Desember`
   - Kredensial Akses: Service Account `sa-new-mcp-unified.json` (`new-mcp-unified@mcp-gmail-482015.iam.gserviceaccount.com`).
2. **Sinkronisasi Tab ke JSON**:
   - Skrip: `scripts/fetch_sikerja_sheet.py`
   - Output File: `workspace/sikerja_kemendagri/data/{nama_bulan}.json`

3. **Pipeline Injeksi / Automasi UI**:
   - Skrip: `scripts/sikerja_injector.py` (atau `workspace/sikerja_kemendagri/pipeline_sikerja.py`)
   - Engine: Playwright (Chromium Headless) + DOM jQuery injector.
   - Kredensial App: `SIKERJA_USER_ASEP` dan `SIKERJA_PASSWORD_ASEP` dimuat dari `config/env/.env.integrations`.

---

## 2. Struktur Data Entri (5 Kolom)

Setiap tab memiliki 5 kolom utama:
| No | Nama Kolom Header | Deskripsi & Format |
|---|---|---|
| 1 | `Uraian Tugas` | Teks butir kegiatan SKP/tupoksi yang mencocokkan `<select id="urtug">` |
| 2 | `Tanggal, Jam Mulai` | Format: `YYYY-MM-DD HH:mm:ss` (contoh: `2026-10-01 08:00:00`) |
| 3 | `Tanggal, Jam Selesai` | Format: `YYYY-MM-DD HH:mm:ss` (contoh: `2026-10-01 12:00:00`) |
| 4 | `Keterangan Pekerjaan` | Narasi ringkas mentah kegiatan / nomor surat / nama acara |
| 5 | `Perbaikan Keterangan Pekerjaan` | Narasi formal hasil kurasi PUEBI yang diinjeksikan ke `ket_pekerjaan` |

> [!IMPORTANT]
> **Aturan Integritas Data & Guard Waktu (Strict Ingestion Policy)**:
> 1. **Dilarang Mengisi Jika Sumber Data Kosong**: Jika kolom `Uraian Tugas` atau `Keterangan Pekerjaan` pada Google Sheet kosong, baris tersebut **WAJIB dilewati (SKIP)**. Tidak diperkenankan membuat narasi fallback bawaan atau placeholder sepihak tanpa data riil.
> 2. **Aturan Waktu Masa Depan (Future Date Guard)**: Jangan mengisi kegiatan dengan waktu selesai yang belum terjadi (`record_dt > now_wib`). Hanya entri yang telah selesai dilaksanakan yang diinjeksi ke SIKERJA.


---

## 3. Langkah Operasional (SOP)

### Langkah 1: Sinkronisasi Tab Bulan Berjalan dari Google Sheet
Untuk mengunduh dan memperbarui dataset JSON dari tab yang diinginkan (misalnya Oktober):
```bash
/home/aseps/MCP/.venv/bin/python /home/aseps/MCP/scripts/fetch_sikerja_sheet.py Oktober
```
Data otomatis tersimpan di `/home/aseps/MCP/workspace/Gdrive-sync/sikerja/oktober.json`.

### Langkah 2: Audit dan Verifikasi Data
Periksa apakah ada baris yang kosong atau format jam/tanggal yang tidak valid:
```bash
/home/aseps/MCP/.venv/bin/python -c "
import json
with open('/home/aseps/MCP/workspace/Gdrive-sync/sikerja/oktober.json') as f:
    d = json.load(f)
rows = [r for r in d['values'][1:] if len(r) >= 4 and r[0].strip()]
print(f'Total baris valid siap proses: {len(rows)}')
"
```

### Langkah 3: Eksekusi Injeksi SIKERJA
Set variabel lingkungan `SIKERJA_DATA_PATH` ke file JSON target, lalu jalankan:
```bash
SIKERJA_DATA_PATH="/home/aseps/MCP/workspace/sikerja_kemendagri/data/oktober.json" \
/home/aseps/MCP/.venv/bin/python /home/aseps/MCP/scripts/inject_oktober_sikerja.py
```

### Penanganan Kendala Server & Timeout
- Portal SIKERJA Kemendagri sering mengalami beban tinggi atau down pada awal/akhir bulan.
- Skrip dilengkapi `check_server_status(page)` dan jeda 4 detik antar pengiriman entri untuk mencegah pembatasan akses atau error 500.

---

## 4. AI Logbook Auto-Filler (Groq AI Engine)

Logika pemetaan SKP dan perumusan narasi formal birokrasi (EYD) dari script Google Apps Script (`script_sikerja.txt`) kini diboyong ke server lokal:
- File Engine: [`workspace/sikerja_kemendagri/groq_logbook_processor.py`](file:///home/aseps/MCP/workspace/sikerja_kemendagri/groq_logbook_processor.py)
- Model: `openai/gpt-oss-120b` via Groq API.
- Cara Menjalankan:
  ```bash
  # Mengisi baris Uraian Tugas (Kolom A) dan Perbaikan (Kolom E) yang kosong pada tab bulan tertentu:
  /home/aseps/MCP/.venv/bin/python /home/aseps/MCP/workspace/sikerja_kemendagri/groq_logbook_processor.py Oktober
  ```


---

## 4. MCP Tools Native (Tersedia di `mcp-unified`)

Sistem SIKERJA kini terintegrasi langsung sebagai suite tools MCP di `core/mcp-unified/tools/browser/sikerja_tools.py` dan `bootstrap.py`:

| Nama Tool MCP | Deskripsi Singkat | Parameter Utama |
|---|---|---|
| `sikerja_sync_sheet` | Mengunduh tab bulanan dari Google Spreadsheet `"Laporan sikerja 2026"` ke JSON lokal. | `tab_name` (wajib), `output_path` (opsional) |
| `sikerja_get_status` | Memeriksa status sesi login dan jumlah laporan per tab (*Belum diperiksa*, *Disetujui*, *Ditolak*). | - |
| `sikerja_inject_laporan` | Menginjeksi batch data laporan kegiatan dengan proteksi *Future-Date Guard* (WIB). | `json_path` (wajib), `dry_run` (opsional) |

