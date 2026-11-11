# Laporan Analisis & Rencana Detil Navigasi Left Panel Bagian K3 dan Bagian K4

**Nomor Registrasi Dokumen:** REG-NAVIGASI-K3-K4-2026-V1  
**Lokasi Berkas:** `workspace/evaluasi-uu23-2014/docs/rencana-detil-navigasi-k3-k4.md`  
**Target Komparasi:** [arsip_html_publik/matriks-komparasi-perubahan-uu23-redline.html](file:///home/aseps/MCP/storage/reports/arsip_html_publik/matriks-komparasi-perubahan-uu23-redline.html)  
**Terkait:** [laporan-dan-rencana-detil-navigasi-leftpanel-k1.md](file:///home/aseps/MCP/workspace/evaluasi-uu23-2014/docs/laporan-dan-rencana-detil-navigasi-leftpanel-k1.md) & [justifikasi-taksonomi-matriks-komparasi-uu23.md](file:///home/aseps/MCP/workspace/evaluasi-uu23-2014/docs/justifikasi-taksonomi-matriks-komparasi-uu23.md)  
**Status Naskah:** USULAN RENCANA KERJA (Menunggu Konfirmasi & Persetujuan Pengguna)

---

## 1. Latar Belakang & Urgensi Kebutuhan Temu Kembali (*Information Retrieval*)

Menyusul keberhasilan restrukturisasi navigasi bertingkat pada:
1. **Bagian II** (32 Urusan Konkuren, Huruf A s.d. FF)
2. **Bagian K1** (Kajian Akademik Lampiran Urusan, Klaster 1 s.d. 3 + Lintas)
3. **Bagian K2** (Inventarisasi Masalah Empiris: Kelompok A Batang Tubuh [94 butir] dan Kelompok B Lampiran Urusan [22 butir, 7 sub-bidang])

Saat ini **Bagian K3 (99 butir)** dan **Bagian K4 (91 butir)** masih disajikan masing-masing dalam **1 tabel HTML tunggal** tanpa sub-kelompok di panel navigasi kiri (`nav#toc`).

Bagi analis hukum, perancang perundang-undangan (Ditjen PUU / Ditjen PP), maupun pejabat teknis pembina urusan (Ditjen Bina Bangda Kemendagri), ketiadaan sub-navigasi pada K3 dan K4 menimbulkan kendala:
- **Pencarian Putusan MK:** Sulit memisahkan secara cepat 4 butir krusial pengujian materiil Mahkamah Konstitusi (Pasal 251 pembatalan Perda) dari 74 butir harmonisasi undang-undang sektoral.
- **Pencarian Harmonisasi Sektoral Lampiran:** Sulit mencari pasal/lampiran yang bersinggungan dengan UU sektoral tertentu (seperti UU 17/2023 Kesehatan atau regulasi perhubungan/kehutanan).
- **Pencarian Status Disposisi K4:** Analis sulit menyaring usulan mana yang masuk kategori *Restrukturisasi Sub-Bidang* (43 butir), mana yang diputuskan *Status Quo / Tetap Dipertahankan* (31 butir), mana yang berupa *Relokasi Urusan* (10 butir), dan mana yang masuk *Konsiderans Preamble* (7 butir).

---

## 2. Analisis Data & Desain Taksonomi Detil

### 2.1 Bagian K3 — Harmonisasi Hukum & Sinkronisasi Regulasi (Total: 99 Butir)

Setelah dilakukan audit semantik dan lokus terhadap 99 butir pada `strict-presentasi.jsonl`, materi K3 terdistribusi secara sangat terstruktur ke dalam **4 Kelompok Yuridis**:

```text
⚖️ BAGIAN K3 — HARMONISASI HUKUM & SINKRONISASI REGULASI (99 Butir)
│
├── 🏛️ KELOMPOK A — KEPATUHAN PUTUSAN MAHKAMAH KONSTITUSI (4 Butir)
│   └── Pengujian Materiil Pasal 251 (Kewenangan Pembatalan Perda pasca Putusan MK 137/2015 & 56/2016)
│
├── ⚖️ KELOMPOK B — HARMONISASI REGULASI SEKTORAL BATANG TUBUH (53 Butir)
│   └── Sinkronisasi norma pasal/BAB Batang Tubuh terhadap UU Cipta Kerja, UU HKPD 1/2022, UU Minerba, dll.
│
├── 📑 KELOMPOK C — HARMONISASI REGULASI SEKTORAL LAMPIRAN URUSAN (21 Butir)
│   ├── Huruf B. Urusan Bidang Kesehatan (4 butir - sinkronisasi UU 17/2023 Kesehatan & PP 28/2024)
│   ├── Huruf F. Urusan Bidang Sosial (1 butir - UU PUB & perizinan sosial)
│   ├── Huruf G. Urusan Bidang Tenaga Kerja (1 butir - kepulangan PMI & rehabilitasi)
│   ├── Huruf J. Urusan Bidang Pertanahan (1 butir - sinkronisasi reforma agraria)
│   ├── Huruf K. Urusan Bidang Lingkungan Hidup (2 butir - persetujuan lingkungan pasca Cipta Kerja)
│   ├── Huruf L. Urusan Bidang Administrasi Kependudukan (1 butir)
│   ├── Huruf N. Urusan Bidang Pengendalian Penduduk & KB (1 butir)
│   ├── Huruf O. Urusan Bidang Perhubungan (2 butir - perizinan helipad & angkutan jalan)
│   ├── Huruf V. Urusan Bidang Kebudayaan (1 butir - registrasi cagar budaya)
│   ├── Huruf AA. Urusan Bidang Pertanian (1 butir - sarana prasarana pertanian)
│   ├── Huruf BB. Urusan Bidang Kehutanan (2 butir - perencanaan & pengelolaan hutan)
│   ├── Huruf DD. Urusan Bidang Perdagangan (1 butir - standardisasi perlindungan konsumen)
│   └── Urusan Penunjang / Ekonomi Kreatif & Keamanan Siber (3 butir)
│
└── 🔍 KELOMPOK D — KLARIFIKASI PENAFSIRAN NORMA & KETENTUAN TRANSISI (21 Butir)
    └── Klarifikasi otentik batas kewenangan, ambang kuota/waktu, struktur kelembagaan siber, dan aturan transisi
```

> **Verifikasi Integritas Data K3:** 4 + 53 + 21 + 21 = **99 butir** (*Zero-Entity-Loss*).

---

### 2.2 Bagian K4 — Status Rekomendasi & Tindak Lanjut Regulasi (Total: 91 Butir)

Materi 91 butir pada K4 mencerminkan lembar akuntabilitas disposisi legislatif yang dikelompokkan berdasarkan **4 Kategori Tindak Lanjut Resmi**:

```text
🗂️ BAGIAN K4 — STATUS REKOMENDASI & TINDAK LANJUT REGULASI (91 Butir)
│
├── 🔄 KELOMPOK A — RESTRUKTURISASI SUB-BIDANG & NOMENKLATUR URUSAN (43 Butir)
│   └── Penataan pergeseran dan penyesuaian fungsi teknis sub-urusan internal K/L
│
├── ⏸️ KELOMPOK B — STATUS QUO / TETAP DIPERTAHANKAN (31 Butir)
│   └── Ketentuan eksisting UU 23/2014 dinilai masih memadai, adaptif, dan direkomendasikan tidak diubah
│
├── ↔️ KELOMPOK C — RELOKASI MATERI MUATAN & PENGATURAN ANTAR-KLASTER (10 Butir)
│   └── Usulan pemindahan klasifikasi urusan (persampahan ke PU, pangan ke pelayanan dasar, keamanan siber)
│
└── 📜 KELOMPOK D — KONSIDERANS PREAMBLE & ASPIRASI MAKRO EKSEKUTIF (7 Butir)
    └── Aspirasi bagian Menimbang/Mengingat, paradigma jaringan (*network governance*), & regulasi operasional
```

> **Verifikasi Integritas Data K4:** 43 + 31 + 10 + 7 = **91 butir** (*Zero-Entity-Loss*).

---

## 3. Rumusan Justifikasi Birokrasi Baku per Kelompok

### 3.1 Justifikasi Khusus Bagian K3

```markdown
### 🏛️ KELOMPOK A — KEPATUHAN PUTUSAN MAHKAMAH KONSTITUSI (4 Butir Usulan)
> ℹ️ **Dasar Penelaahan & Justifikasi Yuridis:**  
> Menghimpun materi muatan Batang Tubuh yang bersinggungan langsung dengan putusan pengujian materiil Mahkamah Konstitusi (khususnya Pasal 251 UU 23/2014 terkait pembatalan Peraturan Daerah oleh Pemerintah Pusat/Gubernur yang telah dinyatakan bertentangan dengan UUD 1945 melalui Putusan MK No. 137/PUU-XIII/2015 dan No. 56/PUU-XIV/2016). Kelompok ini diposisikan prioritas guna menjamin kepatuhan konstitusional perancangan undang-undang.

### ⚖️ KELOMPOK B — HARMONISASI REGULASI SEKTORAL BATANG TUBUH (53 Butir Usulan)
> ℹ️ **Dasar Penelaahan & Justifikasi Yuridis:**  
> Menghimpun usulan penyesuaian pasal Batang Tubuh yang memerlukan sinkronisasi horizontal terhadap undang-undang sektoral pasca-2014 (antara lain UU Cipta Kerja, UU Hubungan Keuangan Pusat-Daerah No. 1/2022, UU Pertambangan Mineral dan Batubara, dll.) demi menegakkan asas kepastian hukum dan ketiadaan tumpang tindih regulasi nasional.

### 📑 KELOMPOK C — HARMONISASI REGULASI SEKTORAL LAMPIRAN URUSAN (21 Butir Usulan)
> ℹ️ **Dasar Penelaahan & Justifikasi Yuridis:**  
> Menghimpun usulan pembagian urusan konkuren pada Lampiran yang terdampak oleh terbitnya undang-undang sektoral baru, antara lain transformasi sektor kesehatan (UU 17/2023 yang menghapus kelas rumah sakit), penataan izin angkutan/helipad (sektor perhubungan), perizinan lingkungan hidup terintegrasi, serta pengelolaan kehutanan dan sumber daya alam. Disajikan per bidang urusan untuk memudahkan temu kembali data.

### 🔍 KELOMPOK D — KLARIFIKASI PENAFSIRAN NORMA & KETENTUAN TRANSISI (21 Butir Usulan)
> ℹ️ **Dasar Penelaahan & Justifikasi Yuridis:**  
> Menghimpun materi muatan yang membutuhkan penafsiran resmi (*authentieke interpretatie*), penegasan ambang batas angka/waktu operasional, usulan struktur kelembagaan baru (keamanan siber), serta perumusan aturan peralihan (*transitional provisions*) guna mencegah kekosongan hukum selama masa penyesuaian regulasi.
```

### 3.2 Justifikasi Khusus Bagian K4

```markdown
### 🔄 KELOMPOK A — RESTRUKTURISASI SUB-BIDANG & NOMENKLATUR URUSAN (43 Butir Usulan)
> ℹ️ **Dasar Penelaahan & Justifikasi Yuridis:**  
> Menghimpun usulan yang merekomendasikan penataan kembali, pemekaran, atau penyesuaian nomenklatur sub-urusan pada kementerian/lembaga teknis. Materi ini dipilah tersendiri karena penyelesaiannya tidak selalu menuntut revisi pasal undang-undang, melainkan dapat diakomodasi melalui revisi peraturan pelaksana sektoral.

### ⏸️ KELOMPOK B — STATUS QUO / TETAP DIPERTAHANKAN (31 Butir Usulan)
> ℹ️ **Dasar Penelaahan & Justifikasi Yuridis:**  
> Menghimpun pasal atau sub-urusan yang diusulkan oleh pihak tertentu namun berdasarkan hasil telaah mendalam disimpulkan bahwa norma eksisting UU 23/2014 masih sangat relevan, efektif, dan memadai (*status quo dipertahankan*). Dokumentasi ini penting sebagai pertanggungjawaban publik atas alasan penolakan perubahan norma.

### ↔️ KELOMPOK C — RELOKASI MATERI MUATAN & PENGATURAN ANTAR-KLASTER (10 Butir Usulan)
> ℹ️ **Dasar Penelaahan & Justifikasi Yuridis:**  
> Menghimpun usulan perubahan struktur makro yang menghendaki pemindahan klausul kewenangan antar-bagian, antar-klaster pelayanan (misalnya usulan memasukkan persampahan ke urusan pekerjaan umum, atau memindahkan pangan menjadi pelayanan dasar). Memerlukan koordinasi kebijakan makro pada tingkat menteri koordinator.

### 📜 KELOMPOK D — KONSIDERANS PREAMBLE & ASPIRASI MAKRO EKSEKUTIF (7 Butir Usulan)
> ℹ️ **Dasar Penelaahan & Justifikasi Yuridis:**  
> Menghimpun masukan yang menyangkut filosofi bagian Menimbang (*considerans*) dan Mengingat (*desiderans*), serta rekomendasi manajerial eksekutif makro (seperti adopsi tata kelola berbasis jejaring dan simplifikasi pelaksanaan tanpa menunggu petunjuk teknis kementerian).
```

---

## 4. Rencana Kerja Bertahap (Fase Pelaksanaan)

| Fase | Uraian Kegiatan | Target Keluaran |
| :---: | :--- | :--- |
| **Fase 1** | **Pembaruan Fungsi Generator Hulu K3 & K4**<br>Memodifikasi fungsi `k3_table()` dan `k4_table()` di `generate_matriks_komparasi_redline_v4.py` agar merender heading level 3 (`###`) dan level 4 (`####`) beserta sub-tabel per kelompok, dengan nomor indeks urut global terjaga (`K3-001` s.d. `K3-099` dan `K4-001` s.d. `K4-091`). | Berkas generator hulu diperbarui |
| **Fase 2** | **Penyesuaian Test Suite & Guardrail Kontrak**<br>Memperbarui asersi pada `test_strict_presentation.py` (`test_k3_matriks_5_kolom` dan `test_k4_matriks_5_kolom`) untuk memastikan jumlah sub-tabel dan baris tabel konsisten 100%. | 19/19 pengujian pytest lulus |
| **Fase 3** | **Kompilasi Markdown, Rendering HTML & Publikasi**<br>Menjalankan pipeline kompilasi `render_matriks_html.py`, `publish_public.py`, dan `build_arsip_uu23.py`. | HTML publik diperbarui di `/arsip/` |
| **Fase 4** | **Verifikasi Panel Kiri Navigasi (`nav#toc`) & Audit Visual**<br>Memverifikasi pertambahan tautan TOC (estimasi bertambah menjadi ±105 tautan) dan memastikan scroll-spy aktif mulus. | Navigasi interaktif teruji sempurna |

---

## 5. Ringkasan Manfaat bagi Pengguna Akhir

1. **Efisiensi Akses Putusan MK:** Perancang undang-undang dapat menemukan 4 butir krusial pembatalan Perda oleh MK dalam 1 kali klik di panel kiri tanpa harus menyusuri 99 baris K3.
2. **Keteraturan Telaah Sektoral:** Analis urusan (seperti kesehatan atau perhubungan) langsung melihat sub-tabel yang relevan dengan regulasi kementerian mereka.
3. **Kejelasan Akuntabilitas Disposisi (K4):** Menjawab pertanyaan instansi pengusul ("Mengapa usulan kami tidak masuk draf RUU?") dengan membuka langsung kategori disposisi terkait (*Restrukturisasi*, *Status Quo*, atau *Relokasi*).
4. **Zero-Entity-Loss Terjamin:** Seluruh 769 butir aktif tetap terpelihara utuh dan terhubung secara transparan dengan dokumen sumber.

