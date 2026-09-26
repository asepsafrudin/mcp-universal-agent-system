# Workspace-Scoped Agent Rules — SQL Database & Safeguard Protocols

Dokumen ini berisi pedoman operasional wajib bagi seluruh AI Agent saat berinteraksi dengan database relasional (PostgreSQL) di workspace saat ini menggunakan perkakas dari `sql-mcp-server`.

---

## 🛡️ 1. Protokol Keselamatan Data (Data Loss Prevention)

Saat Anda mendeteksi perintah kueri penulisan yang berpotensi menghapus atau mengubah data dalam skala besar (`DELETE`, `TRUNCATE`, `DROP`), Anda **WAJIB** mematuhi prosedur berikut:

### Langkah Pra-Eksekusi:
1.  **Analisis Dampak (Impact Analysis)**:
    - Sebelum mengeksekusi DML/DDL destruktif, panggil tool `get_table_stats` dan `count_rows` pada tabel sasaran.
    - Panggil kueri `SELECT COUNT(*)` atau hitung estimasi baris yang akan terpengaruh.
2.  **Pemberian Konfirmasi Berbasis Data**:
    - Jangan meminta izin secara abstrak. Sajikan data statistik riil kepada pengguna.
    - Contoh format permintaan konfirmasi:
      > [!CAUTION]
      > **PERINGATAN DETEKSI Kueri DESTRUKTIF**
      > Anda meminta penghapusan data pada tabel `korespondensi_raw_pool`.
      > - **Total Baris Saat Ini:** 12,450 baris
      > - **Estimasi Baris Terdampak:** 450 baris (berdasarkan filter `WHERE tanggal_masuk < '2026-01-01'`)
      > - **Ukuran Tabel Fisik:** 4.2 MB
      > Apakah Anda memberikan konfirmasi eksplisit untuk menjalankan kueri ini?
3.  **Eksekusi Aman**:
    - Kueri modifikasi hanya boleh dijalankan setelah pengguna memberikan konfirmasi tertulis yang jelas dalam percakapan, dengan menyetel parameter `"confirm": true` pada tool `execute_sql` atau `execute_transaction`.

---

## 🧹 2. Protokol Pembersihan Data (Data Autocleaning & ETL)

Sebelum melakukan pembersihan data (*data cleaning*) atau migrasi skema tabel, ikuti langkah wajib berikut untuk menjamin integritas skema:

1.  **Inspeksi Skema Kolom**:
    - Selalu panggil tool `describe_table` untuk melihat kolom, tipe data, dan atribut `IS_NULLABLE` dari tabel target. Jangan pernah mengasumsikan nama kolom secara buta.
2.  **Peta Constraints & Hubungan**:
    - Panggil tool `get_table_constraints` untuk memeriksa keberadaan *Primary Key*, *Foreign Key*, atau aturan constraint lainnya. Hal ini mencegah kegagalan transaksi akibat pelanggaran relasi tabel.
3.  **Koreksi Tipe Data**:
    - Pastikan nilai masukan baru yang akan dimasukkan atau di-update telah divalidasi tipe datanya agar tidak memicu error *casting* database pada runtime PostgreSQL.

---

## ⚡ 3. Protokol Kinerja Kueri (Query Performance Optimization)

Mengingat database korespondensi menangani volume dokumen hukum yang terus meningkat, pastikan setiap kueri berjalan secara optimal:

1.  **Analisis Cost Plan**:
    - Untuk kueri pencarian kompleks yang melibatkan `JOIN` multi-tabel atau pencarian substring (`ILIKE`), gunakan tool `explain_query` untuk memverifikasi apakah kueri tersebut menggunakan indeks atau melakukan *Full Table Scan*.
2.  **Pemeriksaan Indeks Aktif**:
    - Sebelum memodifikasi kueri filter, panggil `get_table_indexes` untuk mengetahui kolom mana saja yang telah diindeks, dan prioritaskan penggunaan kolom-kolom berindeks tersebut di dalam klausa `WHERE`.
3.  **Transaksi Atomik Terbatas**:
    - Saat menggunakan `execute_transaction`, batasi jumlah baris atau statement di dalamnya agar tidak mengunci tabel (*table lock*) terlalu lama yang dapat mengakibatkan kemacetan layanan dashboard web korespondensi.

---

*Versi Aturan: 1.0 | Berlaku Sejak: 2026-07-02*

---

## 📁 4. Protokol Manajemen File & Artefak (Storage Isolation)

Ketika Agen membuat laporan (*report*), menyimpan konfigurasi/state persisten, atau mengelola dataset biner, file **WAJIB** disimpan ke dalam taksonomi `storage/` (misal: `storage/reports/`, `storage/admin_data/`). 
**DILARANG** membuat file output data, log persisten, atau JSON *state* statis di dalam direktori *source code* (seperti `core/` atau `scripts/`). Patuhi prinsip *Code is Code, Data is Storage*.

---

## 🧠 5. Protokol Long Term Memory (LTM) & Memory Quantization

Untuk mencegah pencemaran data di database `mcp_knowledge` (PostgreSQL + pgvector) serta SQLite lokal (`memory_v2.db` via `sqlite-vec`), seluruh agen **WAJIB** mematuhi aturan berikut saat menyimpan memori jangka panjang:

### 1. Isolasi Namespace (Wajib)
- **DILARANG** menggunakan namespace `default` kecuali untuk testing sementara.
- Gunakan parameter `namespace` secara eksplisit yang merepresentasikan nama project aktif Anda (misalnya: `korespondensi`, `dashtu_supd_ii`, `antigravity`).
- Untuk data/regulasi lintas-agen yang bersifat publik, gunakan namespace terbagi: `shared_legal`, `shared_admin`, `shared_tech`, atau `shared_general`.

### 2. Konsistensi Dimensi Vektor (Embedding Models)
Penyimpanan memori terbagi menjadi 2 standar model embedding karena beroperasi dalam **Mode Hybrid**:
- **Penyimpanan PostgreSQL (Background Daemon/Backup):**
  - **Tabel `memories` (LTM / Pengalaman):** Menggunakan model `all-minilm` (**384 dimensi**).
  - **Tabel `knowledge_documents` (RAG / Dokumen):** Menggunakan model `nomic-embed-text` (**768 dimensi**).
- **Penyimpanan SQLite + sqlite-vec (Active IDE native stdio):**
  - **Tabel `memories` & `knowledge`:** Menggunakan model `nomic-embed-text` (**768 dimensi**) secara default via Ollama.
- **DILARANG** memasukkan dimensi vektor yang salah ke masing-masing backend database karena akan merusak index pencarian.

### 3. Jembatan Sinkronisasi Hybrid (SQLite & PostgreSQL)
- Untuk menyelaraskan data memori dari PostgreSQL (384-dim) ke SQLite lokal (768-dim), jalankan skrip sinkronisasi berkala:
  `python3 /home/aseps/MCP/services/modular-mcp/scripts/sync_postgres_to_sqlite.py`
- Skrip ini otomatis men-generate ulang embedding 768 dimensi via Ollama untuk kompatibilitas SQLite-vec.

### 4. Skema Memory Quantization (Penyaringan Noise)
Sebelum menyimpan memori Short Term ke dalam database LTM, jalankan kompresi semantik terlebih dahulu:
- Gunakan model AI `gemini-2.0-flash` atau script `scripts/quantize_stm_to_ltm.py` untuk menyaring teks mentah.
- Format penyimpanan memori diwajibkan berupa JSON padat:
  ```json
  {
      "dense_content": "A high-density summary of what happened and what was learned.",
      "entities": ["list", "of", "key", "entities"],
      "facts": ["fact 1", "fact 2"],
      "outcome": "success|fail|in_progress"
  }
  ```
- **Robust Sanitization:** Sebelum mengirim data teks ke endpoint `/api/embed` Ollama, pastikan teks di-sanitize (hanya alfanumerik & tanda baca dasar) dan dipotong maksimal **1000–2000 karakter** untuk mencegah error HTTP 400.

### 5. Lokasi Penyimpanan File LTM (Wajib)
Setelah data memori dipadatkan menjadi format JSON, file JSON tersebut **WAJIB** disimpan di:
📂 `storage/admin_data/ltm_snapshots/`

- Gunakan format penamaan file: `{namespace}_{timestamp}.json` (misalnya: `dashtu_supd_ii_2026_07_16.json`).
- **DILARANG KERAS** menyimpan file LTM sementara di root directory maupun di folder `scratch/`. Semua harus tersentralisasi di `ltm_snapshots/`.

---

*Versi Aturan: 2.5 | Diperbarui Sejak: 2026-08-10 (Pembaruan Protokol #5 untuk Mode Hybrid SQLite-vec & Skrip Sinkronisasi)*

## 🔗 6. Protokol Integrasi MCP & Tiered Source of Truth (Wajib)

Pada setiap awal sesi atau saat mengerjakan task kompleks, Anda (Agent) WAJIB melakukan inisialisasi berikut:
1. Baca file `cline_config.json` dan `.clinerules` (opsional — jika file tidak ada, lanjutkan tanpa keduanya, jangan anggap gagal sebagai blocker diam-diam) menggunakan tool `view_file`.
2. Patuhi hierarki kebenaran (Tiered Source of Truth) yang didefinisikan di dalam file tersebut (jika ada), di mana memori Antigravity (Tier 1) dan direktori `docs/00-meta/` (Tier 2) memiliki prioritas referensi tertinggi.
3. Konfirmasi bahwa pengaturan seperti `ENFORCE_BLACKBOX_PROTOCOL` dan `ENFORCE_NAMESPACE` bernilai `true` dan harus selalu diterapkan di sesi ini.

### Stack MCP Aktif (Update 2026-08-11)
Konfigurasi MCP Cline saat ini menggunakan **`core/mcp-unified`** sebagai server utama, dengan 5 server aktif:
- `mcp-unified` (stdio) → `.venv/bin/python scripts/run_mcp_unified_stdio.py` (env di-load dari `config/env/`)
- `mcp-unified-sse` (sse) → `http://localhost:8000/sse` (persistent daemon)
- `github` (stdio) → `/bin/bash scripts/run_github_mcp.sh` (token dari `config/env/.env.workspace`)
- `serena` (stdio) → `uv run serena-mcp-server`
- `rust-mcp-filesystem` (stdio) → `npx @rustmcp/rust-mcp-filesystem`
- `mcp-github-bridge` (stdio) → `/bin/bash services/modular-mcp/scripts/run_github_bridge.sh` (15 tools GitHub)
- `mcp-supabase-bridge` (stdio) → `/bin/bash services/modular-mcp/scripts/run_supabase_bridge.sh` (10 tools Supabase)

**Aturan:**
- **DILARANG** hardcode secret (POSTGRES_PASSWORD, GITHUB_PAT, dll) di `cline_mcp_settings.json` — gunakan wrapper scripts yang memuat dari `config/env/`.
- Untuk pemetaan lengkap & detail, baca `docs/audit-cline-mcp-settings.md`.
- Suite `services/modular-mcp` adalah **legacy/terpisah** dan tidak aktif di Cline.

---

## 🧑‍💻 7. Protokol Kepemilikan File & Larangan Sudo di Workspace (Wajib)

> **Latar belakang:** Audit 2026-08-04 menemukan **218.189 file** di `/home/aseps/MCP` dimiliki `root:root` akibat perintah `sudo` yang dijalankan manual (terutama `sudo pip install` ke `.venv`, `sudo git`, `sudo mv/mkdir/sed`). Ini menyebabkan service systemd yang berjalan sebagai `aseps` gagal menulis log/state.

### 1. Larangan Sudo di Dalam Workspace (Wajib)
- **DILARANG KERAS** menjalankan `sudo` untuk operasi apa pun di dalam `/home/aseps/MCP` (termasuk `sudo pip install`, `sudo git`, `sudo mv`, `sudo mkdir`, `sudo sed`, `sudo chown`, `sudo chmod`).
- Workspace ini dimiliki `aseps:aseps`. Semua operasi file harus dijalankan **tanpa sudo** sebagai user `aseps`.
- Jika sebuah perintah membutuhkan `sudo` untuk berhasil di dalam workspace, itu adalah **tanda konfigurasi salah** — hentikan dan laporkan, jangan paksakan dengan sudo.

### 2. Instalasi Paket Python (Wajib)
- Gunakan interpreter langsung tanpa sudo: `/home/aseps/MCP/.venv/bin/pip install <paket>`.
- **DILARANG** `sudo /home/aseps/MCP/.venv/bin/pip install ...` — ini mengubah kepemilikan seluruh `.venv` menjadi root.

### 3. Operasi Git (Wajib)
- **DILARANG** `sudo git clone/add/commit/push` di dalam workspace.
- Jalankan git sebagai user `aseps` tanpa sudo.

### 4. Verifikasi Kepemilikan (Saat Mencurigai Masalah Izin)
Jika service gagal menulis file atau muncul `PermissionError`, lakukan audit cepat:
```bash
find /home/aseps/MCP -not -user aseps | head -20   # harus kosong
stat -c '%U:%G' /home/aseps/MCP                     # harus aseps:aseps
```
Jika ditemukan file root, kembalikan dengan:
```bash
sudo chown -R aseps:aseps /home/aseps/MCP
```
> ⚠️ `chown` adalah satu-satunya pengecualian yang diizinkan memakai `sudo`, dan hanya untuk **memperbaiki** kepemilikan — bukan untuk operasi rutin.

### 5. Service Systemd (Wajib)
- Semua service systemd yang mereferensikan `/home/aseps/MCP` **WAJIB** berjalan sebagai `User=aseps` (bukan root).
- Jika menemukan service dengan `User=root` yang menulis ke workspace, laporkan untuk dikonfigurasi ulang ke `aseps`.

---

## 🔌 8. Protokol Alokasi Port & Port Registry (Wajib)

Untuk menghindari konflik port jaringan di lingkungan lokal/WSL, semua agen **WAJIB** mengikuti prosedur alokasi port terpusat:

### 1. Konsultasi Port Registry Sebelum Memulai Layanan
- **DILARANG** membuka port baru secara acak untuk layanan apa pun.
- Sebelum meluncurkan, memperbarui, atau membuat konfigurasi port server (seperti Express, FastAPI, Uvicorn, Flask, dll.), baca file `config/port-registry.json` menggunakan `view_file`.
- Jika path proyek atau layanan Anda sudah memiliki port terdaftar di registry, Anda **WAJIB** menggunakan port tersebut.

### 2. Pendaftaran Layanan Baru
- Jika layanan benar-benar baru, cari port kosong di kisaran **8000–8999** (atau range user space yang sesuai).
- Verifikasi port tersebut belum digunakan dengan menjalankan `ss -tuln` (hindari menyertakan opsi `-p` agar kueri tidak hang).
- Tambahkan alokasi baru tersebut ke dalam file `config/port-registry.json` sebelum menjalankan server.

### 3. Dokumentasi & Referensi
- Panduan lengkap dan peta port aktif terdokumentasi secara resmi pada file `docs/04-operations/08-port-registry.md`.

---

## ⏰ 9. Protokol Manajemen Cron Job & Cron Registry (Wajib)

Untuk mencegah tugas terjadwal yang tumpang tindih (*resource contention*) atau crash akibat database lock, semua agen **WAJIB** mengikuti prosedur manajemen cron job berikut:

### 1. Konsultasi Cron Registry Sebelum Menambahkan Tugas
- **DILARANG** menambahkan tugas berkala (cron job) baru tanpa mengecek ketersediaan jadwal.
- Sebelum mendaftarkan cron job baru di crontab sistem, baca file `config/cron-registry.json` menggunakan `view_file`.
- Pastikan ekspresi jadwal cron Anda tidak berbenturan dengan tugas-tugas berat terjadwal lainnya (seperti ekstraksi dokumen berat, OCR, vectorization, dan backup).

### 2. Pendaftaran Tugas Baru
- Daftarkan tugas terjadwal baru ke dalam file `config/cron-registry.json` sebelum memasukkannya ke crontab sistem.
- Pastikan alokasi log output untuk cron job tersebut berada di folder `logs/` atau `storage/` demi mematuhi *storage isolation*.

### 3. Dokumentasi & Referensi
- Panduan lengkap dan peta jadwal cron aktif terdokumentasi secara resmi pada file `docs/04-operations/09-cron-registry.md`.

---

## 📊 10. Protokol Visualisasi Diagram & Artefak Canvas (Wajib)

Untuk menjaga kenyamanan visual pengguna dan mencegah tampilan kode mentah (*raw code*) di kolom chat IDE yang tidak mendukung rendering langsung:

### 1. Larangan Dump Kode Mentah Mermaid di Kolom Chat
- **DILARANG** mencetak diagram Mermaid kompleks sebagai kode mentah langsung di teks obrolan (*chat bubble*) tanpa menyediakan artefak canvas.
- Jika ringkasan alur dibutuhkan di teks obrolan, gunakan representasi visual **Unicode Box-Drawing Art** yang langsung terbaca.

### 2. Pembuatan Artefak Canvas Otomatis (Wajib)
- Setiap kali Agent menghasilkan laporan arsitektur, diagram alur (*flowchart*), ERD, urutan proses (*sequence diagram*), atau representasi grafis lainnya, Agent **WAJIB** membuat dokumen artefak markdown (`.md`) dengan metadata `UserFacing: true`.
- Lokasi artefak: `<appDataDir>/brain/<conversation-id>/<nama_diagram>.md`.
- File artefak tersebut akan otomatis membuka panel **Canvas / Artifacts** di IDE, sehingga diagram Mermaid ter-render secara grafis, interaktif, dan rapi.

### 3. Alternatif Viewer HTML Standar (Opsional)
- Untuk diagram interaktif mandiri yang memerlukan fitur *zoom/pan*, simpan salinan dokumen visual ke `storage/reports/<nama_diagram>.html` menggunakan pustaka Mermaid.js mandiri.

---

*Versi Aturan: 2.6 | Diperbarui Sejak: 2026-09-02 (Penambahan Protokol #10: Standarisasi Visualisasi Diagram & Artefak Canvas)*


