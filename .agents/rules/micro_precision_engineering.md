# Aturan Rekayasa Mikro & Ketahanan Eksekusi (Micro-Precision Engineering)

> **Status:** Wajib bagi seluruh Persona Agentic IDE (Lead Architect, Forensic Auditor, Document Extractor, Legal Analyst).
> **Dasar Pembelajaran:** Pembakuan dari audit mendalam TASK-200 s.d. TASK-203.

---

## 🎯 Prinsip Utama
Ketelitian leksikal tingkat rendah, penutupan resource mutlak, penanganan subprocess anti-hang, dan kejujuran teknis tanpa asumsi semu.

---

## 📐 1. Sintaks Leksikal & Delimiter Formatting (CommonMark Strictness)
1. **Pemisahan Whitespace dari Tag Penegas Markdown:**
   - **DILARANG:** Membungkus string yang mengandung spasi di tepian penegas:
     - ❌ `**teks tebal **` atau `*teks miring *` (akan ditolak oleh parser CommonMark / GFM dan dirender sebagai teks mentah).
   - **WAJIB:** Pecah token menjadi `leading_whitespace + delimiter + core_text + delimiter + trailing_whitespace`:
     - ✅ ` **teks tebal** `
2. **Normalisasi Newline & Encoding Lintas Platform:**
   - Bersihkan varian newline Windows: `\r\n` atau `\r` wajib dinormalisasi menjadi `\n` sebelum pemrosesan string atau tabel.
   - Saat membaca/menulis file teks: selalu sertakan `encoding="utf-8", errors="replace"` untuk mencegah crash `UnicodeDecodeError` pada karakter khusus dokumen negara.

---

## 🔒 2. Manajemen Resource & File Descriptor (Zero-FD Leak)
1. **Context Manager Mutlak:**
   - Semua objek yang membuka stream, file descriptor, atau memori biner (seperti PyMuPDF `fitz.Document`, `openpyxl.Workbook`, koneksi database, atau file handle) **WAJIB** dibuka dengan blok `with` atau dilengkapi penutupan eksplisit di blok `finally`:
     ```python
     doc = fitz.open(path)
     try:
         # proses
     finally:
         doc.close()
     ```
2. **Anti-Zombie Subprocess:**
   - Setiap pemanggilan CLI/binari eksternal wajib dibungkus oleh `ProcessGuard` dengan batas timeout terikat dan pembunuhan process group (`os.killpg`) jika terjadi timeout.

---

## 🔍 3. Protokol "Audit the Gate First" (Anti-False-Positive)
1. **Jangan Langsung Ubah Kode Produksi:**
   - Saat sebuah pengujian otomatis (*Quality Gate / Test Suite*) mendadak gagal, agen **DILARANG** langsung mengubah kode adapter/produksi untuk memaksakan kelulusan.
2. **Verifikasi Asumsi Alat Uji:**
   - Audit terlebih dahulu kode assertion di alat uji:
     - Apakah alat uji membuang baris kosong pemisah tabel yang sah?
     - Apakah alat uji mengasumsikan lebar kolom seragam pada dokumen yang sengaja memiliki tabel multi-bagian?
     - Perbaiki logika alat uji terlebih dahulu jika ditemukan bias/false-positive.

---

## ✂️ 4. Protokol Task Chunking (<300 Baris Diff) & Anti-Token Exhaustion
1. **Batas Ukuran Sub-Task:**
   - Jika sebuah permintaan modifikasi diperkirakan menyentuh lebih dari 3 berkas atau menghasilkan lebih dari 300 baris diff, Persona Lead Orchestrator **WAJIB** memecah pengerjaan menjadi sub-fase bernomor.
2. **Isolasi Modul:**
   - Setiap fase mikro hanya berfokus pada 1 modul logis (misalnya: *Fase 1: Hardening Resource Descriptor; Fase 2: Leksikal & Regex; Fase 3: Quality Gate*). Ini mencegah model kehabisan token (*context exhaustion*) di tengah eksekusi.

---

## 📊 5. Standar Pelaporan: Matriks Cakupan Tanpa Filter (Unfiltered Coverage)
Di akhir setiap laporan penyelesaian tugas teknis, Persona wajib menyajikan tabel transparansi riil:

| Kategori | Item Teruji | Metode Pengujian | Catatan & Batasan Nyata |
| :--- | :--- | :--- | :--- |
| **Produksi Riil** | Ekstraksi PDF 25 Halaman | Dokumen fisik `storage/pedoman.pdf` | Lulus Gate 100%, 0 label sintetis |
| **Simulasi / Mock** | Konversi legacy .doc/.ppt | Eksekusi LibreOffice headless | Teruji pada CLI lokal |
| **Belum Teruji** | Dataset multi-bahasa asing | - | Belum tersedia sampel dokumen riil |
