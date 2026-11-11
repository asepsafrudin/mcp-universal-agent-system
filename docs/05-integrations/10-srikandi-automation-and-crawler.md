# 10-srikandi-automation-and-crawler — Integrasi & Otomatisasi Persuratan SRIKANDI

> Arsitektur resmi crawler SRIKANDI (SPA React), SOP multi-tenant, dan roadmap perbaikan integrasi chatbot web dengan akun personal klien.

---

## 1. Ikhtisar Arsitektur & Kebijakan Penempatan Proyek

### 1.1 Mengapa Crawler Tetap di Core (Bukan di `workspace/`)
Berdasarkan evaluasi arsitektur MCP Unified:
* **Core Service Terpusat**: Engine crawling persuratan nasional (SRIKANDI) ditempatkan pada infrastruktur bersama (`core/mcp-unified/core/browser/srikandi/`) dan dieksekusi melalui runner [`scripts/scrape_srikandi.py`](file:///home/aseps/MCP/scripts/scrape_srikandi.py).
* **Pencegahan Duplikasi Kode**: Menghindari redundansi logika penanganan SPA React MUI, bypass CAPTCHA berbasis AI OCR, dan manajemen sesi browser.
* **Integritas Konkurensi & Sesi**: Mencegah tabrakan sesi login antar-proses (*session kickout*) dan mengeliminasi risiko *locking* pada database lokal `storage/admin_data/srikandi_korespondensi.db`.
* **Peran `workspace/`**: Direktori `workspace/` diperuntukkan bagi proyek/aplikasi mandiri (seperti [`workspace/korespondensi-server`](file:///home/aseps/MCP/workspace/korespondensi-server) untuk dashboard visual), bukan untuk *background worker* duplikat.

---

## 2. Struktur Komponen Srikandi Saat Ini

```
/home/aseps/MCP/
├── core/mcp-unified/
│   ├── core/browser/srikandi/
│   │   ├── auth_manager.py     # Multi-account profiles, persistent storage_state, CAPTCHA solver
│   │   ├── scraper.py          # Playwright headless extractor untuk modul SPA Srikandi
│   │   ├── downloader.py       # Async document & attachment downloader
│   │   └── db_sync.py          # Sinkronisasi ke database lokal SQLite / PostgreSQL
│   └── tools/browser/
│       └── srikandi_tools.py   # MCP tools: fetch, download, sync, list profiles, check session
├── scripts/
│   └── scrape_srikandi.py      # Entry-point CLI untuk cron dan eksekusi batch
├── storage/
│   ├── admin_data/
│   │   ├── srikandi_accounts.json         # Konfigurasi profil multi-akun
│   │   ├── srikandi_sessions/             # Folder session storageState (JSON)
│   │   └── srikandi_korespondensi.db      # Database lokal naskah dinas
│   └── documents/srikandi/                # Arsip PDF lampiran terunduh
└── config/
    └── cron-registry.json                 # Jadwal sinkronisasi berkala (06:00 & 12:00)
```

---

## 3. SOP Penanganan Akun Pribadi Klien via Web Chatbot Interface

Ketika klien eksternal mengakses chatbot dan ingin melakukan *crawling* data persuratan Srikandi menggunakan akun pribadinya, alur kerja wajib mematuhi panduan berikut:

### 3.1 Pilihan Metode Autentikasi Klien
1. **Opsi Rekomendasi (Zero-Password / Session Injection)**:
   * Klien login mandiri di browser pribadi.
   * Klien mengunggah atau menempelkan file token/cookies sesi (`storageState`).
   * Bot menyimpannya langsung ke `storage/admin_data/srikandi_sessions/session_{client_id}.json`.
   * **Keuntungan**: Kredensial password ASN/klien tidak pernah terekspos ke riwayat chat maupun server.
2. **Opsi Headless Auto-Login**:
   * Klien memasukkan kredensial melalui form terenkripsi di interface chatbot.
   * `srikandi_auth_manager.save_profile()` mendaftarkan profil sementara dengan ID `client_{id}`.
   * Playwright mengeksekusi login otomatis di background dengan deteksi CAPTCHA OCR (EasyOCR / vLLM).
   * Password disamarkan (`mask_secret=True`) pada semua log dan output task.

### 3.2 Siklus Eksekusi Terisolasi
* **Pengecekan Pra-Ekstraksi**: Panggil `srikandi_check_session(profile_id=client_id)` untuk memastikan sesi aktif sebelum menjalankan scraping.
* **Ekstraksi Terarah**: Panggil `srikandi_fetch_surat(profile_id=client_id, module=..., max_pages=...)`.
* **Isolasi Berkas Lampiran**: Lampiran yang diunduh diarahkan ke folder terisolasi:
  `storage/documents/srikandi/clients/{client_id}/`.
* **Isolasi Database**: Setiap baris naskah dinas diberi tanda kepemilikan (`owner_profile_id = client_id`) agar data surat personal tidak tercampur dengan surat dinas instansi.

---

## 4. Rencana Peningkatan (Improvement Blueprint)

Berikut adalah daftar rencana perbaikan teknis (*backlog*) untuk memperkuat kapabilitas crawler Srikandi:

### 4.1 Modul Autentikasi & Multi-Tenancy
- [ ] **Tool MCP `srikandi_register_profile`**: Menyediakan tool resmi untuk menambah/memperbarui profil akun baru secara dinamis via API/chat tanpa manipulasi manual file JSON.
- [ ] **Ephemeral Sessions & Auto-Purge**: Opsi masa berlaku sesi (TTL). Sesi akun klien otomatis dihapus setelah 24 jam atau setelah sesi percakapan chat bot ditutup demi menjaga privasi.
- [ ] **In-Memory / Encrypted Credentials**: Kredensial profil klien dienkripsi menggunakan kunci simetris lokal (Fernet) saat disimpan di `srikandi_accounts.json`.

### 4.2 Optimasi Scraping & Ketahanan SPA
- [ ] **Network Request Interception**: Menggantikan scraping berbasis DOM dengan intersepsi langsung terhadap panggilan API internal backend Srikandi (`/api/v1/surat/...`) saat Playwright aktif, untuk mempercepat waktu respons hingga 3x lipat.
- [ ] **Adaptive CAPTCHA Fallback**: Jika EasyOCR lokal gagal membaca CAPTCHA 2 kali berturut-turut, fallback otomatis dialihkan ke endpoint vision serverless RunPod (`vllm_vision_processor`).

### 4.3 Database & Concurrency Safety
- [ ] **SQLite WAL Mode & Concurrency Handler**: Mengaktifkan `PRAGMA journal_mode=WAL;` dan retry-with-backoff pada `srikandi_korespondensi.db` untuk mencegah kegagalan `database is locked` saat cron background dan query klien berjalan simultan.
- [ ] **Skema Kolom `owner_profile_id`**: Menambahkan kolom partisi kepemilikan di tabel `srikandi_surat` dan indeks gabungan `(owner_profile_id, nomor_naskah)`.

---
*Dibuat: 2026-10-30 | Arsitektur MCP Unified Hub — Ditjen Bina Pembangunan Daerah*

