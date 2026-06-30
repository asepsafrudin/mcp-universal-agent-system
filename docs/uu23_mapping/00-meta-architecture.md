# Meta Arsitektur Pemetaan UU 23/2014

*Status: Terstandarisasi 100% (Tahap 1)*

Dokumen ini adalah "Kebenaran Tunggal" (Single Source of Truth) sekaligus panduan (*guideline*) metodologi bagi sistem atau agen apa pun di masa depan yang beroperasi pada repositori `uu23_mapping`. Mengingat besarnya volume data sektoral yang akan terus berkembang (NSPK, SIPD, Kodefikasi), konsistensi struktur file sangatlah krusial.

## 1. Desain Struktur *Live Map* (Matriks Pemetaan Entitas)

Semua dokumen rujukan bab di dalam direktori `uu23_mapping` **wajib** mengikuti struktur 4-bagian berikut:

1. **Bagian 1: Topik dan Tujuan**
   Berisi rangkuman singkat (konteks) mengenai apa yang diatur dalam bab tersebut (misal: Kewenangan Laut 12 mil, Perencanaan, dll).

2. **Bagian 2: Batang Tubuh Undang-Undang**
   Teks murni dari pasal-pasal relevan di UU 23/2014. Pasal **tidak boleh dihapus**, hanya di-_formatting_ cetak tebal pada *header* (contoh: `**Pasal X**`) untuk kemudahan keterbacaan (tanpa menggunakan hierarki `###` agar tidak merusak navigasi TOC).

3. **Bagian 3: Matriks Pemetaan Entitas & Ekstraksi Rujukan (Regulasi Turunan)**
   - **Tabel Matriks Pemetaan:** Wajib ada. Menghubungkan *Mandat UU (Pasal & Ayat)* ➔ *Pengaturan Teknis (Nama PP/Permendagri)*.
   - **Tagging Relasi:** Setiap ekstraksi regulasi (PP/Perpres/Permendagri) wajib diawali dengan *tag* relasi yang tegas, menggunakan format:
     `> 🔗 **Terkait dengan: [Substansi] (UU 23/2014 Pasal [X])**`
   - Ekstraksi pasal-pasal teknis tidak boleh sekadar hasil *dumping* mentah (seperti anomali PDF/JSON), melainkan harus difilter dan diringkas pada substansi kunci (kecuali jika instruksi khusus mensyaratkan pencantuman *full text*).

4. **Bagian 4: Lampiran Data Masif / Tabel Sektoral (Opsional)**
   - Khusus untuk dokumen yang memiliki data berukuran sangat besar (seperti 1.200 baris tabel NSPK dari Permendagri 90/2019), data tersebut wajib diamankan di **bagian paling bawah dokumen**. 
   - Hal ini memastikan bahwa bagian atas dokumen (Bagian 1-3) tetap ringan dan berfokus pada hierarki struktural hukum.

## 2. Inventaris Hierarki Regulasi yang Telah Dipetakan

Hingga saat ini, repositori telah menyinkronkan simpul-simpul hukum berikut:

- **Konkuren & NSPK (Bab IV):** Terhubung ke PP 2/2018 (SPM) dan kompilasi data sektoral NSPK 32 Urusan.
- **Dekonsentrasi & Tugas Pembantuan (Bab IV):** Terhubung ke PP 19/2022 (GWPP).
- **Kewenangan Kelautan (Bab V):** Terhubung ke PP 27/2021 (Pemanfaatan Laut), PP 21/2021 (Tata Ruang Laut), dan Perpres 16/2017.
- **Perangkat Daerah (Bab VIII):** Terhubung ke PP 18/2016 (Tipologi/Skor) dan Permendagri 90/2019 (Nomenklatur Dinas).
- **Perencanaan, Keuangan, SIPD (Bab X - XIII):** Terhubung ke Permendagri 86/2017 (Siklus), PP 17/2017 (Sinkronisasi Pusat), PP 12/2019 (Keuangan), serta Permendagri 70/2019 & 90/2019 (Digitalisasi SIPD).
- **Partisipasi Masyarakat (Bab XIV):** Terhubung ke PP 45/2017.

## 3. Protokol Penambahan Data di Masa Depan

Bila sistem di masa depan diinstruksikan untuk menambah regulasi turunan (misal Perpres baru atau Kepmendagri kodefikasi terbaru):
1. Lakukan ekstraksi *raw JSON/PDF* melalui *script* (seperti `pdfplumber`).
2. Jangan lakukan metode injeksi/penggantian mentah yang merusak struktur Matriks. 
3. *Parse* data tersebut, buat rangkuman ekstraksi esensial, dan sematkan di bawah Bagian 3 dokumen yang sesuai, lengkap dengan *Tagging Relasi*.
4. Jika ukuran data sektoral baru melebihi 100 baris, wajib diletakkan di Bagian 4 (paling bawah) dengan disisipkan peringatan pembaruan `> [!WARNING] Catatan Pemutakhiran`. 

*Dokumen ini merupakan LTM (Long Term Memory) dan Source of Truth bagi arsitektur proyek `uu23_mapping`.*
