# LTM: Pipeline OCR & Vektorisasi Arsip 2025
*Tanggal Dicatat: 22 Juni 2026*
*Namespace: MCP Unified / Knowledge Database*

## 1. Konteks Masalah
- **Kegagalan OCR Ollama Timeout**: Pipeline sebelumnya `scripts/process_gdrive_to_vision.py` sering gagal dengan pesan `Read timed out` akibat timeout *default* pada integrasi Llama/Ollama yang terlalu cepat (60 detik).
- **Inkonsistensi Nama File GDrive**: Upaya sebelumnya menautkan dokumen Google Drive ke tabel `arsip.surat_masuk` berbasis kemiripan nama *file* gagal total karena konvensi penamaan yang sangat beragam di lapangan.
- **Kualitas Database AI**: Agen pengetahuan membutuhkan pemisahan antara data OCR berkualitas (confidence tinggi) dan hasil *garbage/failed*.

## 2. Resolusi yang Diimplementasikan

### 2.1 Perbaikan Timeout Ollama
- File yang dimodifikasi: `korespondensi-server/src/ollama_service.py`
- Tindakan: Parameter `requests.post(..., timeout=120)` dinaikkan dari 60 menjadi 120 detik, sehingga model OCR/Vision yang lambat memiliki cukup waktu untuk memberikan respons yang utuh. Hal ini menghentikan rentetan eror gagal *processing*.

### 2.2 Ekstraksi Link Langsung dari Spreadsheet (Single Source of Truth)
- Skrip Baru: `scripts/link_from_gsheet.py`
- Deskripsi: Alih-alih melakukan *query* ke API Google Drive untuk mencari *file*, skrip ini membaca metadata "hyperlink" secara internal (`sheets.data.rowData.values.hyperlink`) langsung dari *tab-tab* Google Spreadsheet utama pengguna.
- Hasil: 760 data dari `arsip.surat_masuk` berhasil dipasangkan (`file_link`) dengan *file* PDF tanpa kegagalan (100% *exact match*).

### 2.3 Penjadwalan OCR Berkala (Resource Friendly)
- Perubahan: Crontab di-update agar pemrosesan dokumen baru berjalan bertahap di latar belakang.
- Jadwal: `0 * * * *` (setiap jam menit 00)
- Command: `/home/aseps/MCP/.venv/bin/python3 /home/aseps/MCP/scripts/process_gdrive_to_vision.py --limit 35`
- Rasionalisasi: Menjaga ketersediaan kapasitas PC (*Resource Sharing*) sembari mencicil pemrosesan lebih dari 700+ *file*.

### 2.4 Injeksi pgvector Anti-Garbage
- Skrip Baru: `scripts/generate_arsip_vectors.py`
- Deskripsi: Menjahit data administrasi dari `arsip.surat_masuk` (Tanggal, Pengirim, Perihal, Disposisi) dengan substansi dokumen hasil OCR di `vision_results` (Summary AI dan Teks Asli).
- Kontrol Kualitas: Menggunakan filter *anti-garbage*, hanya memasukkan dokumen dengan `confidence_score >= 0.85` dan *summary_ai* valid (tanpa pesan eror seperti *timeout/failed/unavailable*).
- Penjadwalan: Skrip dijadwalkan secara *cron* setiap jam pada menit 30 (`30 * * * *`), tepat 30 menit setelah ekstraksi OCR dilakukan, sehingga *knowledge database* terupdate secara kontinu.

### 2.5 Integrasi Real-time (Telegram)
- Skrip ditambahkan *handler* `requests.post` ke Telegram (memanfaatkan kredensial yang tersedia di `.env` yaitu `TELEGRAM_BOT_TOKEN` dan `TELEGRAM_CHAT_ID`) untuk mengirimkan *summary* hasil injeksi (*success*, *failed*, *filtered*) secara langsung (M2M) ke *smartphone* pengguna setiap jamnya.

## 3. Catatan Operasional ke Depan
- Jika *limit* OCR ingin ditambah seiring kestabilan PC, Anda cukup memperbesar nilai parameter `--limit 35` pada crontab untuk laju pemrosesan yang lebih agresif.
- Pencarian (*Semantic Search*) oleh agen sekarang dapat menjawab secara natural dengan substansi plus metadata administrasi.

*(LTM File tersimpan untuk referensi agent dan developer berikutnya)*
