# Workspace-Scoped Agent Rules — SQL Database & Safeguard Protocols

Dokumen ini berisi pedoman operasional wajib bagi seluruh AI Agent saat berinteraksi dengan database relasional (PostgreSQL) di workspace `/home/aseps/MCP` menggunakan perkakas dari `sql-mcp-server`.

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

Untuk mencegah pencemaran data di database `mcp_knowledge` (PostgreSQL + pgvector), seluruh agen **WAJIB** mematuhi aturan berikut saat menyimpan memori jangka panjang:

### 1. Isolasi Namespace (Wajib)
- **DILARANG** menggunakan namespace `default` kecuali untuk testing sementara.
- Gunakan parameter `namespace` secara eksplisit yang merepresentasikan nama project aktif Anda (misalnya: `korespondensi`, `dashtu_supd_ii`, `antigravity`).
- Untuk data/regulasi lintas-agen yang bersifat publik, gunakan namespace terbagi: `shared_legal`, `shared_admin`, `shared_tech`, atau `shared_general`.

### 2. Konsistensi Dimensi Vektor (Embedding Models)
Penyimpanan memori terbagi menjadi 2 standar model embedding:
- **Tabel `memories` (LTM / Pengalaman Agen):** Menggunakan model `all-minilm` (**384 dimensi**).
- **Tabel `knowledge_documents` (RAG / Dokumen UU & Arsip):** Menggunakan model `nomic-embed-text` (**768 dimensi**).
- **DILARANG** memasukkan dimensi vektor yang salah ke masing-masing tabel karena akan merusak HNSW Index pencarian semantik.

### 3. Skema Memory Quantization (Penyaringan Noise)
Sebelum menyimpan memori Short Term (percakapan aktif atau log pengerjaan yang panjang) ke dalam tabel `memories`, jalankan modul kompresi semantik terlebih dahulu:
- Gunakan model AI `gemini-2.0-flash` atau script [quantize_stm_to_ltm.py](file:///home/aseps/MCP/scripts/quantize_stm_to_ltm.py) untuk menyaring teks mentah.
- Format penyimpanan memori diwajibkan berupa JSON padat:
  ```json
  {
      "dense_content": "A high-density summary of what happened and what was learned.",
      "entities": ["list", "of", "key", "entities"],
      "facts": ["fact 1", "fact 2"],
      "outcome": "success|fail|in_progress"
  }
  ```
- **Robust Sanitization:** Sebelum mengirim data teks ke endpoint `/api/embed` Ollama, pastikan teks di-sanitize (hanya karakter alfanumerik & tanda baca dasar) dan dipotong maksimal **1000–2000 karakter** untuk mencegah error HTTP 400 Bad Request di Ollama.

### 4. Lokasi Penyimpanan File LTM (Wajib)
Setelah data memori dipadatkan menjadi format JSON, file JSON tersebut **WAJIB** disimpan di dalam satu-satunya lokasi yang diizinkan, yaitu:
📂 `/home/aseps/MCP/storage/admin_data/ltm_snapshots/`

- Gunakan format penamaan file: `{namespace}_{timestamp}.json` (misalnya: `dashtu_supd_ii_2026_07_16.json`).
- **DILARANG KERAS** menyimpan atau meninggalkan file LTM sementara di dalam *root directory* (seperti `/home/aseps/MCP/.ltm_memory.json`) maupun di folder `scratch/`. Semua harus tersentralisasi di dalam `ltm_snapshots/` agar dapat dibaca oleh cron *sync*.

---

*Versi Aturan: 2.1 | Diperbarui Sejak: 2026-07-16*

## 🔗 6. Protokol Integrasi MCP & Tiered Source of Truth (Wajib)

Pada setiap awal sesi atau saat mengerjakan task kompleks, Anda (Agent) WAJIB melakukan inisialisasi berikut:
1. Baca file `/home/aseps/MCP/cline_config.json` dan `/home/aseps/MCP/.clinerules` menggunakan tool `view_file`.
2. Patuhi hierarki kebenaran (Tiered Source of Truth) yang didefinisikan di dalam file tersebut, di mana memori Antigravity (Tier 1) dan direktori `docs/00-meta/` (Tier 2) memiliki prioritas referensi tertinggi.
3. Konfirmasi bahwa pengaturan seperti `ENFORCE_BLACKBOX_PROTOCOL` dan `ENFORCE_NAMESPACE` bernilai `true` dan harus selalu diterapkan di sesi ini.
