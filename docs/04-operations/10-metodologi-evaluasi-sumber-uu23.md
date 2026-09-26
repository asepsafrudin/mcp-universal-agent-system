# 10. Metodologi Adaptif Ekstraksi & Evaluasi Sumber Masukan UU 23/2014

> **Status:** Standar Operasional Baku (SOP) Aktif | Tanggal: 14 September 2026  
> **Kategori:** Operasional Analisis PUU & Evaluasi UU 23/2014 Ditjen Bangda  
> **Komponen:** `mcp-unified` (LTM: `evaluasi_uu23`), `storage/reports/`, `workspace/korespondensi-server/`

---

## 🎯 1. Prinsip Pendekatan Adaptif Berbasis Format Sumber

Setiap instansi pengusul (Kementerian/Lembaga maupun Pemerintah Daerah) memiliki karakteristik dan konvensi penulisan naskah yang berbeda dalam menyampaikan matriks inventarisasi masalah dan rekomendasi revisi UU No. 23 Tahun 2014.

Agent atau sistem analitis **WAJIB** menerapkan langkah pra-analisis tipografi sebelum melakukan ekstraksi masif:

```
┌───────────────────────────────────────────────────────────────────────────────┐
│              TAKSONOMI PENANDAAN NASKAH USULAN REVISI UU 23                   │
├──────────────────────┬────────────────────────┬───────────────────────────────┤
│ Tipe Sumber          │ Metode Penandaan Usulan│ Badge Visual & Representasi   │
├──────────────────────┼────────────────────────┼───────────────────────────────┤
│ 1. Kementerian /     │ Teks Miring (Italic)   │ 🔵 KEWENANGAN BARU            │
│    Lembaga (K/L)     │                        │    (TEKS MIRING)              │
├──────────────────────┼────────────────────────┼───────────────────────────────┤
│ 2. Pemda Tipe A      │ Warna Teks Merah       │ 🔴 USULAN BARU                │
│    (Natuna, Sumbar)  │ (Red Font Color)       │    (TEKS MERAH)               │
├──────────────────────┼────────────────────────┼───────────────────────────────┤
│ 3. Pemda Tipe B      │ Teks Tebal (Bold)      │ 🟡 KLAUSUL BARU               │
│    (Pemprov Jatim)   │ (Font Weight: Bold)    │    (TEKS TEBAL / BOLD)        │
├──────────────────────┼────────────────────────┼───────────────────────────────┤
│ 4. Pemda Tipe C      │ Tabel Komparasi        │ 🟣 REFORMULASI TABULAR        │
│    (Teks Utuh Sanding│ Side-by-Side           │    (PERUBAHAN TOTAL)          │
└──────────────────────┴────────────────────────┴───────────────────────────────┘
```

---

## 🛠️ 2. Standar Protokol Ekstraksi PDF (PyMuPDF / OCR)

Sebelum memproses dokumen sumber baru di folder `storage/reports/gdrive_materi_uu23/`:

1. **Audit Font & Formatting Spans:**
   - Gunakan `page.get_text("dict")` untuk mendeteksi `flags`, `font`, `size`, dan `color`.
   - `flags & 2**1`: Italic.
   - `flags & 2**4` atau nama font mengandung `Bold/Black/Heavy`: Bold.
   - Deteksi RGB integer atau hex untuk teks berwarna.

2. **Pemetaan Kolom Berdasarkan Sumbu X (Bounding Box):**
   - Kolom 1: Nomor / Substansi / Pasal Rujukan.
   - Kolom 2: Permasalahan / Naskah Eksisting / Kendala Lapangan.
   - Kolom 3: Rekomendasi / Formulasi Usulan Redaksional (dengan penanda `**bold**` / `*italic*`).
   - Kolom 4: Keterangan / Dasar Hukum Sektoral / Argumentasi Analitis.

3. **Sinkronisasi ke Master JSON & Database:**
   - Masukkan ke `storage/reports/matriks_komparasi_lampiran_uu23.json` atau `matriks_komparasi_batang_tubuh_uu23.json`.
   - Set atribut: `is_usulan_baru_bold`, `is_usulan_baru_merah`, atau `is_usulan_baru_miring`.

---

## 💻 3. Standar Tampilan Portal PUU Korespondensi

Antarmuka frontend di [`/evaluasi-uu23?tab=matriks`](http://localhost:5173/evaluasi-uu23?tab=matriks) secara konsisten merender:
- **Badge Indikator Spesifik** pada header kartu usulan.
- **Render Format Markdown (`renderFormattedText`)** dengan latar sorot kontras (*soft amber highlight* untuk bold, *cyan highlight* untuk italic).
- **Tautan Berkas Sumber** yang menghubungkan langsung ke dokumen PDF / Google Drive resmi.
