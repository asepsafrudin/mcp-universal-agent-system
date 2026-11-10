# Panduan Operasional Baris Perintah (CLI Guide)

Modul **`nspk-registry`** dilengkapi dengan perkakas CLI mandiri (`cli.py`) untuk memanen, mengunduh PDF, mengekstrak pasal, mencari data, dan mengaudit kepatuhan NSPK secara otomatis.

---

## 1. Lokasi & Lingkungan Eksekusi

Jalankan perintah dari root workspace menggunakan Python virtual environment:
```bash
cd /home/aseps/MCP/workspace/nspk-registry
/home/aseps/MCP/.venv/bin/python cli.py <perintah> [opsi]
```

---

## 2. Katalog Perintah Lengkap

### A. Memeriksa Status Basis Data (`status`)
Menampilkan ringkasan total dokumen terindeks, status koneksi database, dan daftar 5 regulasi terbaru.
```bash
python cli.py status
```

### B. Audit Kekosongan Hukum 32 Urusan (`gap-audit`)
Memindai seluruh 32 Urusan Pemerintahan Konkuren (Bidang A s.d. FF) untuk mendeteksi urusan mana yang berstatus `LENGKAP`, `PARSIAL`, atau `RAWAN_VACUUM`.
```bash
python cli.py gap-audit
```

### C. Memanen Regulasi via Lightpanda (`harvest`)
Melakukan crawling cepat (< 2 detik) ke portal JDIH BPK menggunakan engine Lightpanda V8 untuk mengambil metadata, nomor, tahun, status berlaku/dicabut, dan URL PDF resmi.
```bash
# Panen 5 regulasi untuk Bidang A (Pendidikan)
python cli.py harvest A --max 5

# Panen 5 regulasi untuk Bidang B (Kesehatan)
python cli.py harvest B --max 5

# Panen untuk Bidang C (Pekerjaan Umum dan Penataan Ruang)
python cli.py harvest C --max 5
```

### D. Ekstraksi Dokumen PDF ke Pasal & Lampiran (`extract-pdf`)
Mengunduh berkas PDF resmi ke `storage/pdfs/`, memverifikasi hash SHA-256, lalu membedah isi dokumen ke dalam tabel `nspk_klausul_pasal` dan `nspk_lampiran_tabel`.
```bash
# Ekstraksi regulasi berdasarkan ID di database
python cli.py extract-pdf 301   # Contoh: Permenkes 6/2024 (130 halaman)
python cli.py extract-pdf 1     # Contoh: UU 6/2023 Cipta Kerja (1.127 halaman)
```

### E. Ekstraksi Massal Seluruh PDF (`extract-all`)
Menjalankan ekstraksi otomatis untuk seluruh regulasi di database yang sudah memiliki tautan unduh PDF.
```bash
python cli.py extract-all --limit 10
```

### F. Temu-Balik Klausul & Kewenangan (`query-pasal`)
Mencari klausul pasal spesifik menggunakan Full-Text Search PostgreSQL (`tsvector`) dengan filter tingkat kewenangan.
```bash
# Cari klausul terkait balita dengan kewenangan Kabupaten/Kota
python cli.py query-pasal --keyword "balita" --kewenangan KABUPATEN_KOTA

# Cari klausul terkait RDTR atau tata ruang
python cli.py query-pasal --keyword "RDTR" --limit 5

# Cari klausul dalam satu regulasi tertentu (misal UU Cipta Kerja ID 1)
python cli.py query-pasal --keyword "pembagian urusan" --regulasi-id 1
```

### G. Pencarian Umum Regulasi (`query`)
Mencari regulasi berdasarkan kata kunci judul atau nama urusan.
```bash
python cli.py query --keyword "standar teknis" --bidang A
```

### H. Ingestion Ulang Data Baseline (`ingest-baseline`)
Mengimpor ulang data awal dari file `storage/reports/inventaris_nspk_terstruktur.json`.
```bash
python cli.py ingest-baseline
```

