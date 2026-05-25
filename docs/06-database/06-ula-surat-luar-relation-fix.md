# 06 - Pemulihan Mandiri Relasi Surat Luar ULA (Self-Healing Fix)

> **Modul**: MCP Unified Korespondensi Server
> **Tanggal Kejadian & Perbaikan**: 18 Mei 2026
> **Penulis**: AI Coding Agent

---

## 📌 1. Deskripsi Masalah (Problem Statement)

Pada menu **Surat Masuk Eksternal (ULA)**, terdapat kegagalan penayangan data surat masuk pada filter **"Khusus Ditujukan ke PUU"** (`puu_only=1`). Meskipun secara fakta administratif surat tersebut didistribusikan ke Kelompok Substansi Perundang-undangan (PUU) di Google Sheets sumber, surat tersebut **tidak pernah tampil** di antarmuka khusus PUU.

Selain itu, tautan Google Drive untuk file PDF scan asli surat (**kolom Unggahan**) tidak terintegrasi ke dalam database, sehingga alur disposisi tidak memiliki bukti fisik surat.

---

## 🔍 2. Analisis Akar Masalah (Root Cause Analysis)

### A. Anomali Relasi "Data Yatim" (Orphaned Records)
*   Database menggunakan hubungan relasional **Parent-Child**:
    *   **Parent**: `surat_dari_luar_bangda` (menyimpan surat induk, kunci primer: `id`, kunci sekunder: `agenda_ula`).
    *   **Child**: `disposisi_distributions` (menyimpan log alur disposisi eselon, memiliki kunci asing: `surat_keluar_id` yang merujuk ke `surat_dari_luar_bangda.id`).
*   **Masalah Utama**: Skrip penarik ETL bawaan (`etl_surat_luar_2026.py`) hanya mengimpor baris data alur disposisi secara mentah ke tabel `disposisi_distributions` namun **tidak pernah mengisi** nilai kolom kunci asing `surat_keluar_id` (dibiarkan bernilai `NULL`).
*   **Akibat**: Seluruh log disposisi ke PUU terputus dari surat induknya. Saat filter query dijalankan (`WHERE d.kepada ILIKE '%PUU%'`), database tidak dapat mencocokkan surat induk ke log disposisi anak tersebut, sehingga surat disembunyikan dari daftar tersaring.

### B. Ketiadaan Kolom Lampiran (Unggahan)
*   Skema tabel `disposisi_distributions` sebelumnya tidak memiliki kolom `unggahan TEXT`.
*   Skrip ETL mengabaikan Kolom G (indeks 6) pada tab *Dispo DJ/TU Pim* dan Kolom H (indeks 7) pada tab *Dispo Ses*, padahal kolom tersebut berisi tautan vital dokumen scan PDF asli di Google Drive.

---

## 🛠️ 3. Solusi Pemulihan yang Diterapkan (Self-Healing Solution)

Tiga lapis perbaikan telah diterapkan untuk mengamankan keutuhan data:

### A. Migrasi Skema Database
Menambahkan kolom `unggahan` ke tabel tujuan secara aman:
```sql
ALTER TABLE disposisi_distributions ADD COLUMN IF NOT EXISTS unggahan TEXT;
```

### B. Otomatisasi Penghubung Relasi di Akhir ETL
Modifikasi script [etl_surat_luar_2026.py](file:///home/aseps/MCP/scripts/etl_surat_luar_2026.py) dengan menambahkan blok SQL *Post-Processing* sesaat sebelum transaksi dikomit:
```sql
-- Menghubungkan secara dinamis disposisi anak ke surat induk berdasarkan nomor agenda ULA
UPDATE disposisi_distributions d
SET surat_keluar_id = s.id
FROM surat_dari_luar_bangda s
WHERE d.nomor_disposisi = s.agenda_ula
  AND d.surat_keluar_id IS NULL;
```
*Dengan metode ini, setiap kali ETL berjalan (baik otomatis via cron maupun manual via Admin Control), relasi data yatim akan langsung dipulihkan secara otomatis.*

### C. Pemetaan Ulang Kolom ETL
Memperbarui pemetaan kolom pada `process_disposisi_distributions` di ETL:
*   **Tab Dispo Ses**: Memetakan indeks 6 sebagai `catatan` dan indeks 7 sebagai `unggahan`.
*   **Tab Dispo DJ/TU Pim**: Memetakan indeks 6 sebagai `unggahan`.
*   Menyertakan variabel `unggahan` ke dalam perintah `INSERT ... ON CONFLICT (unique_id) DO UPDATE SET unggahan = EXCLUDED.unggahan`.

---

## 🧪 4. Studi Kasus Verifikasi: Surat Kementan `0778/L`

Sebagai pembuktian keandalan perbaikan, surat dengan Agenda ULA **`0778/L`** (Nomor: `B-1785/SR.020/J.1/05/2026`) diaudit:
1.  **Sebelum Perbaikan**: Kolom `surat_keluar_id` bernilai `NULL` di tabel `disposisi_distributions` untuk nomor disposisi `0778/L`. Surat tidak muncul di filter PUU.
2.  **Setelah Perbaikan & Sinkronisasi**:
    *   Kolom `surat_keluar_id` otomatis terisi `10134` (menghubungkan ke `surat_dari_luar_bangda.id`).
    *   Kolom `unggahan` terisi `https://drive.google.com/open?id=1mK5SmjLzx1wamNHYXoN8kNH9LvjrC7nh`.
    *   Surat sukses muncul di urutan paling atas pada filter PUU, lengkap dengan rendering garis waktu alur disposisi dan tombol lampiran drive aslinya.

---

## 📈 5. Panduan Pemeliharaan untuk Pengembang Masa Depan
1.  **Jika Menambahkan Tab Disposisi Baru**: Pastikan kolom penanda nomor agenda dipetakan secara akurat ke kolom `nomor_disposisi` tabel anak.
2.  **Pemicu Sinkronisasi**: Jika database mengalami inkonsistensi relasi, cukup jalankan **"Force Sync"** dari Admin Control Panel web, atau eksekusi perintah manual:
    ```bash
    PYTHONPATH=/home/aseps/MCP/korespondensi-server python3 /home/aseps/MCP/scripts/etl_surat_luar_2026.py
    ```
