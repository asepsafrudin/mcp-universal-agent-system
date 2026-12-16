---
name: srikandi-automation
description: Panduan arsitektur dan SOP untuk agen saat menangani otomatisasi Srikandi (SPA React), auth_manager, CAPTCHA OCR (EasyOCR), dan jadwal cron scraper.
version: 1.0.0
---

# 📜 Srikandi Automation & Scraping Pipeline

Skill ini mendokumentasikan keseluruhan _pipeline_ otomasi persuratan digital nasional (SRIKANDI) versi SPA React, mulai dari metode login otomatis yang dilengkapi AI OCR hingga manajemen jadwal *cron job*.

---

## 1. Arsitektur Pipeline

Otomatisasi Srikandi bergantung pada tiga komponen utama:
- **`scraper.py`**: Skrip eksekusi utama yang menggunakan Playwright untuk menavigasi portal Srikandi (`https://srikandi.arsip.go.id`) secara headless (default `headless=True`; gunakan `SRIKANDI_HEADED=1` untuk debug visual). Terletak di `scripts/cron/scrape_srikandi.py` dan `core/shared/browser/srikandi/scraper.py`.
- **`auth_manager.py`**: Kelas manajer sesi (`core/shared/browser/srikandi/auth_manager.py`) yang menyimpan `storage_state` di `storage/admin_data/srikandi_sessions/session_default.json`, mengenkripsi kredensial profil dengan **Fernet** (`enc:fernet:...`), serta menyinkronkan profil `default` dari `.env.integrations`. 
- **Cron Job**: Skrip dijalankan otomatis dua kali sehari melalui entri di `config/cron-registry.json` dan *crontab* OS.

---

## 2. Autentikasi & AI CAPTCHA Solver

Login Srikandi memiliki rintangan berupa CAPTCHA visual berbasis `<canvas>` dan rendering SPA yang asinkron. Pipeline ini sudah mengimplementasikan _bypass_ sepenuhnya otomatis:

### Alur Login Otomatis (`login_headless`)
1. **Navigasi & Rendering Wait**: Menggunakan `wait_until="networkidle"` dan `page.wait_for_selector('input[type="text"]')` untuk memastikan form React termuat.
2. **Kredensial dari .env**: Username dan Password diam-diam ditarik dari `/home/aseps/MCP/config/env/.env.integrations` (`SRIKANDI_USER`, `SRIKANDI_PASS`).
3. **AI OCR CAPTCHA (Universal Singleton `browser_solve_captcha` / `core.browser.captcha_solver`)**:
   - Skrip mengekstrak elemen `<canvas>` menjadi Base64 string dengan injeksi background putih `#FFFFFF`.
   - Modul universal `solve_text_captcha` memproses gambar menggunakan `EasyOCR` instance singleton (< 50ms) dengan `allowlist` alfanumerik.
   - Tool MCP `browser_solve_captcha` juga tersedia di registry runtime untuk dipanggil oleh agen lain.
4. **Retry Loop (Attempt 1-3)**: Jika pembacaan OCR meleset atau login ditolak, skrip otomatis melakukan _refresh_ halaman (untuk mereset CAPTCHA) hingga 3 kali percobaan sebelum melempar _error_.

### Harness Operasional Teruji (Preflight → OTP → Sinkronisasi Incremental)
1. **Preflight & Cek Sesi**:
   ```bash
   /home/aseps/MCP/.venv/bin/python /home/aseps/MCP/scripts/cron/scrape_srikandi.py --profile default --check-session
   ```
2. **Re-login dengan OTP (bila sesi kedaluwarsa / redirect `/auth/login`)**:
   - Pastikan `SRIKANDI_USER` dan `SRIKANDI_PASS` di `/home/aseps/MCP/config/env/.env.integrations` mutakhir.
   - Jalankan mode `--wait-otp` terlebih dahulu agar halaman OTP siap sebelum meminta kode 6-digit (menghindari kedaluwarsa TOTP 30 detik):
     ```bash
     /home/aseps/MCP/.venv/bin/python /home/aseps/MCP/scripts/cron/scrape_srikandi.py --profile default --login --wait-otp
     ```
   - Setelah muncul `WAITING_FOR_OTP:...`, tulis kode 6-digit ke `/home/aseps/MCP/storage/admin_data/srikandi_sessions/otp_default.txt`.
3. **Ekstraksi Incremental (Headless Deterministik)**:
   ```bash
   /home/aseps/MCP/.venv/bin/python /home/aseps/MCP/scripts/cron/scrape_srikandi.py --profile default --module surat_masuk --pages 3 --download --sync-db
   /home/aseps/MCP/.venv/bin/python /home/aseps/MCP/scripts/cron/scrape_srikandi.py --profile default --module verifikasi_naskah --pages 3 --download --sync-db
   ```
   - Fallback CAPTCHA: EasyOCR lokal → setelah 2x gagal beruntun otomatis beralih ke **OpenRouter VLM (`google/gemini-3-flash-preview`)**.
   - SQLite lokal (`srikandi_korespondensi.db`) kini berjalan dalam mode **WAL** (`busy_timeout=5000`) dengan partisi `owner_profile_id`.

---

## 3. Ekstraksi Data (Deep Details Mode)

Srikandi mengadopsi _Single Page Application_ (SPA) (dibangun dengan MUI).
Agen tidak boleh menggunakan HTML parsers tradisional (seperti BeautifulSoup/Requests). Ekstraksi **wajib** menggunakan instans Playwright dengan `storage_state`.

Perintah eksekusi standar (`--sync-db` akan memicu injeksi data langsung ke PostgreSQL):
```bash
/home/aseps/MCP/.venv/bin/python /home/aseps/MCP/scripts/scrape_srikandi.py --profile default --module surat_masuk --pages 1 --download --sync-db
```

Modul yang didukung:
- `surat_masuk`
- `surat_keluar`
- `verifikasi_naskah`
- `penandatanganan_naskah`

---

## 4. Manajemen Jadwal & Konfigurasi (Cron)

Sistem bergantung pada *environment* untuk menjalankan operasi *background*.
- **Secret File**: `/home/aseps/MCP/config/env/.env.integrations`
- **Port/Cron Registry**: `config/cron-registry.json`

Pastikan cron terdaftar dan disinkronkan ke crontab (`scripts/sync_cron.py`) jika membuat perubahan jadwal (saat ini tersetel pada pukul 06:00 dan 12:00).

## 5. Struktur Database & Query

Semua data hasil _scraping_ disimpan ke dalam **SQLite Database** lokal (bukan PostgreSQL utama), yang terletak di:
`/home/aseps/MCP/storage/admin_data/srikandi_korespondensi.db`

Tabel utama yang menyimpan data naskah dinas adalah **`srikandi_surat`**.

### Panduan Query Data
Mengingat ini adalah file SQLite yang sering dikunci (locked) oleh daemon/proses sinkronisasi lain, agen **TIDAK BOLEH** mengeksekusi script Python yang melakukan _query_ langsung (seperti `sqlite3.connect('/home/aseps/MCP/.../srikandi_korespondensi.db')`) karena dapat hang dan terkunci.

**Prosedur Query yang Aman:**
1. Salin sementara file `.db` ke direktori lain (misalnya `/tmp/srikandi_copy.db`).
2. Jalankan query pada salinan tersebut.

Contoh Kolom Penting di `srikandi_surat`:
- `id` (Primary Key)
- `module_source` (misal: 'verifikasi_naskah', 'surat_masuk')
- `nomor_naskah`
- `tanggal_naskah`
- `pengirim`, `penerima`, `perihal`
- `lampiran_urls`, `local_file_path`
- `scraped_at`

Contoh script query:
```python
import sqlite3, json
# Pastikan menggunakan salinan database agar tidak terkunci!
conn = sqlite3.connect('/tmp/srikandi_copy.db')
conn.row_factory = sqlite3.Row
rows = conn.execute('SELECT nomor_naskah, tanggal_naskah, pengirim, perihal FROM srikandi_surat ORDER BY id DESC LIMIT 5').fetchall()
print(json.dumps([dict(r) for r in rows], indent=2))
```

---

## 6. Protokol Multi-Tenant & Klien Akun Pribadi (Web Chatbot)

Bila ada klien dari antarmuka Web Chatbot yang ingin melakukan crawling surat Srikandi menggunakan akun pribadinya:
1. **Pemisahan Identitas Profil**: Gunakan `profile_id` spesifik klien (contoh: `client_{user_id}`). Jangan pernah menimpa profil `default`.
2. **Prioritaskan Session Injection**: Sarankan klien mengunggah file token/sesi (`session_{client_id}.json`) untuk menghindari penyerahan password langsung di kolom obrolan.
3. **Auto-Login Headless**: Jika klien memberikan kredensial via form terproteksi, daftarkan profil via `srikandi_auth_manager.save_profile()` dan validasi dengan `srikandi_check_session(profile_id=client_id)`.
4. **Isolasi Berkas & Data**: Arahkan unduhan lampiran ke `storage/documents/srikandi/clients/{client_id}/` dan isolasi entri database dengan `owner_profile_id`.
5. **Pembersihan Sesi**: Berikan opsi penghapusan sesi setelah sesi obrolan berakhir guna melindungi kerahasiaan akun ASN.

---
*(Dokumentasi ini otomatis dipandu setiap kali agen dipanggil untuk mengawasi integrasi Srikandi).*
