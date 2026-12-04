# Playbook Agent: Standar Operasional Baku Penyusunan Nota Dinas Laporan Rapat Ditjen Bina Bangda

> **Target Pembaca:** Seluruh AI Agent di lingkungan workspace MCP Unified yang bertugas menyusun naskah dinas, legal drafting, atau laporan rapat kedinasan.  
> **Otoritas Tata Naskah:** Permendagri tentang Tata Naskah Dinas & Golden Pattern `master ND Laporan Rapat.docx`.  
> **Studi Kasus Rujukan Emas:** Laporan Pembahasan Penyiapan Bahan DIM RUU tentang Daerah Kepulauan (30 Oktober 2026).  

---

## 🎯 1. Filosofi & Prinsip Pokok
Penyusunan Nota Dinas (ND) Laporan Hasil Rapat bukan sekadar membuat ringkasan bebas, melainkan **dokumen pertanggungjawaban yuridis dan administratif aparatur sipil negara**.

Tiga pilar yang wajib dipatuhi setiap AI Agent:
1. **Zero-Hallucination (Berbasis Bukti Otoritatif):** Seluruh nomor surat, tanggal, peserta, dan substansi harus bersumber dari berkas bukti fisik (Undangan resmi, Naskah DIM, Notulensi, Surat Kemenkeu/K/L).
2. **Preservasi Template Presisi (Golden Pattern):** DILARANG menghapus atau mengganti Kop Surat Vektor Kemendagri (`<w:drawing>`). Gunakan sistem injeksi placeholder atau edit run-level.
3. **Interactive Risk Gate (Penajaman Interaktif):** Sebelum menetapkan posisi final, ajukan pertanyaan terarah dengan *smart recommended options* kepada pimpinan/pengguna untuk mengunci pilihan kebijakan.

---

## 🔄 2. Siklus Alur Kerja 5 Tahap (5-Phase Pipeline)

```mermaid
flowchart TD
    A[Tahap 1: Penemuan Bukti Otoritatif<br/>Undangan, Naskah Isu, Dokumen K/L] --> B[Tahap 2: Pemetaan Master Template<br/>master ND Laporan Rapat.docx & 47 Placeholders]
    B --> C[Tahap 3: Sintesis Doktrin Yuridis<br/>Harmonisasi 4 Klaster Isu & 6 Baris Matriks Risiko]
    C --> D[Tahap 4: Klarifikasi Pilihan Kebijakan<br/>Decision Tree Pertanyaan & Opsi Rekomendasi]
    D --> E[Tahap 5: Injeksi Dual-Format & Storage Isolation<br/>Eksekusi Python DOCX & Simpan Markdown di docs/]
```

### Tahap 1: Penemuan Bukti Otoritatif (*Evidence Discovery*)
Sebelum menulis naskah, periksa repositori dokumen untuk menemukan:
- **Nomor & Tanggal Undangan:** Cari di berkas PDF/surat undangan (`storage/lampiran_arsip/`). Contoh: `500.5.1/9241/Bangda` tanggal 26 Oktober 2026.
- **Daftar Peserta & Tempat:** Ekstraksi dari surat tugas atau keterangan pengguna.
- **Isu Krusial:** Baca berkas telaah substansi (contoh: `Identifikasi DIM_koreksi 291026_spesifik issue.docx`).
- **Sikap Resmi Instansi Lain:** Cari penolakan/persetujuan resmi (contoh: Surat DJPK Kemenkeu No. S-12/2026, Telaahan Kemenlu atas UNCLOS).

### Tahap 2: Pemetaan Master Template (*Template Mapping*)
Buka `C:\Users\aseps\OneDrive\PUU BANGDA\PUU 2026\master ND Laporan Rapat.docx` menggunakan `python-docx`:
- **Tabel Atribut (Header):** 8 baris $\times$ 3 kolom borderless (`Yth.`, `Dari`, `Tembusan`, `Nomor`, `Tanggal`, `Sifat`, `Lampiran`, `Hal`).
- **Heading Seksi Utama (Clean Bold Heading):**
  - `Pelaksanaan Kegiatan`
  - `Hasil Pembahasan dan Pokok Pemaparan`
  - `Tanggapan dan Rekomendasi Ditjen Bina Pembangunan Daerah Kemendagri`
- **Sub-seksi Tanggapan:**
  - `a. Dukungan terhadap Kebijakan (Aspek Positif):`
  - `b. Catatan dan Rekomendasi Mitigasi Risiko bagi Pemerintah Daerah (Aspek Mitigasi):`
  - **Tabel 1 (Matriks Isu & Mitigasi):** Format 3 kolom (`No`, `Isu Strategis / Potensi Risiko`, `Rekomendasi Kebijakan & Langkah Mitigasi Kemendagri`).
  - `Posisi Strategis dan Tindak Lanjut Ditjen Bina Pembangunan Daerah:`
- **Blok Tanda Tangan:** **TIDAK MENGGUNAKAN TABEL**, melainkan indentasi paragraf kiri `288.0 pt`.

### Tahap 3: Sintesis Doktrin Yuridis & Sikap Kementerian
Saat merumuskan tanggapan Kemendagri, hubungkan isu teknis ke regulasi yang lebih tinggi (*Lex Superior* & *Lex Specialis*):
- **Urusan Konkuren:** Selalu rujuk ke Lampiran Pembagian Urusan Pemerintahan UU 23/2014. Jangan izinkan RUU sektoral menarik urusan konkuren daerah menjadi urusan absolut pusat tanpa dasar filosofis kuat.
- **Hukum Laut & Kedaulatan:** Uji kepatuhan terhadap UNCLOS 1982. Kewenangan daerah kepulauan maksimal 12 mil laut (Pasal 27 UU 23/2014) dan Pemda dilarang menarik garis pangkal lurus antarpulau (*archipelagic baseline* hanya milik negara kepulauan berdaulat).
- **Stabilitas Keuangan Daerah:** Uji terhadap UU 1/2022 (HKPD). Tolak pembentukan jenis dana baru di luar Transfer Ke Daerah (TKD) jika berpotensi membongkar formula DAU; gunakan solusi afirmasi melalui DAK Penugasan atau penyesuaian bobot luas laut.
- **Efisiensi Birokrasi:** Tolak pembentukan badan otorita/komite baru jika fungsinya telah dicakup oleh kementerian eksisting; dorong penguatan koordinasi antarlembaga.

### Tahap 4: Klarifikasi Pilihan Kebijakan (*Interactive Risk Gate*)
Saat ada dinamika atau ruang negosiasi kebijakan, buat daftar pertanyaan terstruktur:
- Sajikan pertanyaan per klaster (Fiskal, Kewenangan Laut, Kelembagaan, Prosedur).
- Berikan **Rekomendasi Opsi A (Solusi Rasional & Harmonis Regulasi Eksisting)**.
- Dapatkan konfirmasi tertulis pengguna sebelum mengunci naskah.

### Tahap 5: Injeksi Aman Python DOCX & Dual Delivery
Gunakan template skrip Python standar berikut untuk mengisi placeholder:

```python
import docx

doc = docx.Document("/path/to/master ND Laporan Rapat.docx")

def replace_text(container, replacements):
    for k, v in replacements.items():
        if k in container.text:
            for run in container.runs:
                if k in run.text:
                    run.text = run.text.replace(k, v)
            if k in container.text:
                container.text = container.text.replace(k, v)

# Iterasi paragraf
for p in doc.paragraphs:
    replace_text(p, replacements)

# Iterasi tabel
for t in doc.tables:
    for r in t.rows:
        for c in r.cells:
            for p in c.paragraphs:
                replace_text(p, replacements)

doc.save("/path/to/output.docx")
```

---

## 📂 3. Standar Penyimpanan & Storage Isolation
1. **Dokumen Binary Word (`.docx`):**
   - Simpan langsung di direktori kerja pengguna (misal: OneDrive `C:\Users\aseps\OneDrive\PUU BANGDA\PUU 2026\`).
   - Simpan cadangan di `storage/reports/` pada workspace proyek terkait.
2. **Dokumen Teks / Rekam Jejak (`.md`):**
   - Simpan salinan format Markdown di folder `docs/` workspace proyek bersangkutan (misal: `docs/nota_dinas_laporan_rapat_dim_30okt2026.md`).
   - DILARANG menaruh file output laporan mentah di folder kode `core/` atau `scripts/`.

