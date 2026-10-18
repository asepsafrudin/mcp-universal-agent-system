---
name: kl-revision-extractor
description: SOP dan Engine Ekstraksi Berpresisi Tinggi untuk Dokumen Saran/Masukan Kementerian/Lembaga (K/L) terhadap Revisi UU Nomor 23 Tahun 2014 tentang Pemerintahan Daerah. Menjaga semantik visual (teks merah usulan baru, strikethrough, underline, tebal), fusi tabel matriks konkuren, serta hierarki nested indentation.
---

# 📜 SKILL: KL Revision Document Extractor & Style Preserver

> [!NOTE]
> **TERINTEGRASI KE DALAM STANDAR UNIVERSAL (TASK-198):**  
> Skill ini kini telah diharmonisasikan dan diserap ke dalam **[`universal-document-extractor`](../universal-document-extractor/SKILL.md)** sebagai profil implementasi *Arketipe I (Naskah Dinas & Relasi Surat-Lampiran)* dan *Arketipe II (Matriks Komparasi 8 Kolom & Tipografi Merah)*. Untuk tugas ekstraksi dokumen universal lintas format (paparan, regulasi, laporan, spreadsheet, naskah dinas), prioritaskan rujukan kanonikal `universal-document-extractor`.

> **Otoritas Dokumen:** Korpus Saran & Masukan K/L Ditjen Otonomi Daerah & Ditjen Bina Pembangunan Daerah Kemendagri  
> **Standar Ekstraksi:** High-Fidelity Legal Layout & Typography Preservation  
> **Lokasi Engine:** `.agents/skills/kl-revision-extractor/scripts/kl_extractor_engine.py`  
> **MCP Tool Reference:** `mcp-unified` → `kl_extract_revision_document`  
> **Standar Induk:** `.agents/skills/universal-document-extractor/`

---

## 🎯 1. Tujuan & Lingkup Operasional

Skill ini digunakan oleh AI Agent saat melakukan ekstraksi, audit, dan rekonstruksi berkas usulan revisi Undang-Undang Nomor 23 Tahun 2014 tentang Pemerintahan Daerah yang berasal dari berbagai Kementerian dan Lembaga (K/L).

Skill ini menjamin:
1. **Preservasi Semantik Hukum**: Perubahan norma (frasa tambahan baru, pencabutan pasal) tidak hilang atau berubah makna.
2. **Rekonstruksi Tabel Matriks Bersih**: Fusi token kata terfragmentasi (*de-fragmentation*) dan kesinambungan baris tabel antarhalaman tanpa duplikasi header.
3. **Hirarki Indentasi Rigid**: Struktur penomoran bertingkat (*nested indentation*) terpelihara secara presisi.
4. **Relasi Antar-Berkas**: Menghubungkan secara otomatis surat pengantar dinas (*cover letter*) dengan lampiran teknisnya (*technical annex*).

---

## 🏛️ 2. Taksonomi 3 Arketipe Dokumen K/L

Setiap dokumen masukan K/L wajib diidentifikasi ke dalam salah satu atau kombinasi dari 3 arketipe berikut:

### Tipe A: Surat Dinas Pengantar (*Cover Letter*)
- **Ciri Fisik**: 1–2 halaman, memuat Kop Garuda/Lambang Kementerian, nomor surat resmi, sifat, hal, dan tanda tangan Pejabat Eselon I/II (Sekretaris Jenderal, Direktur Jenderal, atau Kepala Biro).
- **Format Output**:
  - Metadata frontmatter lengkap: nomor, tanggal, perihal, penandatangan, tujuan.
  - Teks narasi surat pengantar dengan identifikasi lampiran.
  - Tautan silang (*cross-reference*) ke berkas lampiran teknis terkait.

### Tipe B: Matriks Pembagian Urusan Konkuren (*Competency Matrix Table*)
- **Ciri Fisik**: Tabel komparasi kewenangan multi-kolom yang mengacu pada Lampiran UU 23/2014:
  - Format 1: `No | Sub Urusan | Pemerintah Pusat | Daerah Provinsi | Daerah Kab/Kota`
  - Format 2: `No | Ketentuan Eksisting (Semula) | Usulan Perubahan (Menjadi) | Keterangan/Urgensi`
- **Kaidah Rekonstruksi**:
  - Baris penomoran berlanjut (*continuous numbering*) lintas halaman tidak boleh memecah tabel menjadi tabel-tabel terisolasi.
  - Header kolom berulang di halaman baru wajib diserap sebagai kelanjutan baris data.

### Tipe C: Naskah Telaah Akademik & Yuridis (*Legal Analysis Dossier*)
- **Ciri Fisik**: Naskah naratif berbab (Bab 1 s.d. 6) yang memuat argumen filosofis, sosiologis, yuridis, dasar UUD 1945, serta data empiris/survei lapangan.
- **Kaidah Rekonstruksi**:
  - Penomoran bertingkat (*nested indentation*) wajib menggunakan spasi gantung 4 spasi atau nested markdown list.
  - Kalimat terpotong antarhalaman (*cross-page break*) wajib disambungkan secara mulus tanpa kehilangan kata sambung.

---

## 🎨 3. Kaidah Semantik Visual & Tipografi Hukum

Agent dan Engine wajib menerapkan aturan representasi Markdown/HTML berikut:

| Simbol / Gaya di PDF | Makna Yuridis | Representasi Markdown Wajib | Contoh Output |
|:---|:---|:---|:---|
| **Teks Merah** (RGB `#FF0000` / `#C00000`) | Usulan norma/frasa baru dari K/L | `<span style="color:red">frasa baru</span>` | `izin usaha <span style="color:red">dan izin operasi</span>` |
| **Teks Dicoret** (*Strikethrough*) | Frasa eksisting yang diusulkan dihapus/dicabut | `~~frasa dihapus~~` | `~~pemberian izin mendirikan bangunan~~` |
| **Teks Tebal & Bergaris Bawah** | Tajuk sub-klaster kewenangan | `**<u>Judul Sub-Klaster:</u>**` | `**<u>Pembinaan dan Pengawasan:</u>**` |
| **Teks Miring** (*Italic*) | Istilah teknis / bahasa asing / asas | `*istilah*` | `*a contrario*`, `*wildlife hazard*` |

---

## 📐 4. Hierarki Indentasi Bertingkat (*Nested Indentation*)

Teks naratif hukum wajib mempertahankan tingkat kedalaman sebagai berikut:

```text
Level 1: BAB / ANGKA BESAR (1. JUDUL BAB UTAMA)
  Level 2: Angka Arab / Huruf Kecil (a. Sub-bahasan)
    Level 3: Paragraf Penjelas (Indentasi 4 spasi / 1 tab)
      Level 4: Angka dengan kurung tutup (1) Butir spesifik)
        Level 5: Huruf dengan kurung tutup (a) Sub-butir operasional)
          Level 6: Bullet / Dash (- Rincian teknis)
```

**DILARANG MERATAKAN (*FLATTENING*)** struktur hierarki ini ke dalam satu level paragraf polos.

---

## 🛠️ 5. Standard Operating Procedure (SOP) Eksekusi

Saat memproses berkas masukan K/L:

1. **Langkah 1: Triage Dokumen & Klasifikasi Arketipe**
   - Periksa jumlah halaman dan tentukan komposisi (apakah full tabel, cover + tabel, atau cover + tabel + telaah).
2. **Langkah 2: Ekstraksi Layout-Aware & Style Detection**
   - Jalankan engine `kl_extractor_engine.py` untuk mengekstrak teks dengan informasi warna font dan geometri koordinat.
3. **Langkah 3: Audit Visual Celah Antarhalaman (*Cross-Page Audit*)**
   - Periksa akhir halaman ganjil dan awal halaman genap: pastikan kalimat tersambung utuh.
4. **Langkah 4: Sinkronisasi Frontmatter & Relasi Berkas**
   - Pastikan field YAML `asal_lembaga`, `nomor_surat`, `tanggal_surat`, `perihal`, dan `relasi_berkas` terisi lengkap dan akurat.
5. **Langkah 5: Verifikasi Faktual**
   - Bandingkan output markdown terhadap tangkapan visual PDF menggunakan `view_file` atau visual inspector.

---

## 🔬 6. Kaidah Penanganan Pola Khusus (Update Hasil Evaluasi Dokumen Bappenas)

1. **Fusi Baris Horizontal (*Horizontal Baseline Grouper*)**:
   - Jika dokumen PDF digital memiliki perataan *full-justified* yang memecah kata satu-satu per baris, engine wajib mengelompokkan baris berdasarkan kesamaan $y_0$ ($\pm 3.0$ pt) dan mengurutkan secara horizontal berdasarkan $x_0$ sebelum dirangkai menjadi kalimat utuh.
2. **Pendeteksian Penandatangan Elektronik (*BSrE e-Sign Block*)**:
   - Tanda tangan elektronik kementerian yang tersimpan sebagai blok gambar pada Halaman 1 ($y > 500$) wajib diidentifikasi namanya (misal melalui inspeksi stempel visual/teks pengantar) agar metadata `penandatangan` tidak keliru menjadi *"Tidak disebutkan"*.
3. **Pembersihan Noise Penanda Markdown Berdekatan**:
   - Pola token terpisah seperti `**Urusan** **Pekerjaan**` wajib otomatis disatukan menjadi `**Urusan Pekerjaan**` menggunakan fungsi `ColorDetector.clean_adjacent_markdown` guna mencegah kegagalan regex penomoran sub-bab.
4. **Perlakuan Anomali Naskah Asli (*Drafter Artifact*)**:
   - Kalimat resmi yang memang terputus sejak naskah asli dari K/L (contoh: *"cenderung tidak"*) wajib diberi catatan pelindung: `*(catatan: sesuai naskah asli PDF)*` agar tidak dianggap kegagalan OCR pada tahap audit.
5. **Halaman Tumpahan Kalimat Tunggal (*Single-Sentence Overflow Page*)**:
   - Halaman terakhir yang hanya memuat 1–2 baris lanjutan kalimat wajib langsung dilekatkan pada butir induk di halaman sebelumnya tanpa memecah keutuhan konteks.
6. **Ekstraksi Matriks Landscape Multi-Halaman via Pemotongan Koordinat Kolom (*Coordinate-Based Column Slicing*)**:
   - Pada dokumen landscape ($842 \times 595$ pt) yang membentang multi-halaman dengan tabel matriks konkuren, library tabel standar (seperti `find_tables()`) rentan gagal mendeteksi batas kisi akibat garis sel terputus. Engine wajib menggunakan pemotongan koordinat $x$ bounding box (misal: Kolom 1 $x \in [30, 65]$, Kolom 2 $x \in [65, 172]$, Kolom 3 $x \in [172, 395]$, Kolom 4 $x \in [395, 600]$, Kolom 5 $x \in [600, 830]$) untuk memetakan teks ke kolom yang tepat secara konsisten.
7. **Segmentasi Matriks Sektoral per Unit Kerja Eselon I**:
   - Jika matriks pembagian urusan disusun berdasarkan klaster unit teknis pengampu (contoh: Ditjen Promosi, Ditjen Penempatan, Ditjen Pelindungan, Ditjen Pemberdayaan), representasi Markdown wajib disegmentasi menjadi sub-tabel per unit teknis ber-heading level 2 (`## [No]). Direktorat Jenderal...`) demi keterbacaan tinggi dan menjaga atribusi fungsional masing-masing kewenangan.
8. **Penyambungan Butir Sel Tabel Antarhalaman (*Cross-Page Table Cell Stitching*)**:
   - Bila uraian butir dalam sel tabel terbelah di dasar halaman (misal: baris terpotong di akhir Halaman 9 dan bersambung di baris awal Halaman 10), potongan teks di halaman baru wajib disambungkan kembali ke butir sel terkait di halaman sebelumnya, bukan dibiarkan menggantung atau dibuatkan baris tabel palsu.
9. **Dukungan Dokumen Non-PDF / DOCX (*Office OpenXML Native Matrix Parsing*)**:
   - Berkas usulan dari K/L tidak selalu berupa PDF; beberapa instansi melampirkan tabel matriks dalam format `.docx` (atau Google Docs). Parser berbasis PDF/OCR akan menghasilkan 0 halaman jika dipaksakan. Engine wajib mendeteksi tipe file: jika berformat `.docx`, engine langsung memanfaatkan `python-docx` untuk mengekstrak paragraf dan tabel sel native guna menjamin akurasi 100% tanpa distorsi visual.
10. **Rekonstruksi Metadata Lampiran Yatim (*Orphan Attachment Cross-Referencing*)**:
    - Dokumen matriks teknis (Tipe B) sering tidak memuat nomor surat, tanggal surat, atau instansi di badan tabelnya (hanya berupa judul *"MATRIKS USULAN..."*). Agen dilarang melabelinya sebagai *"Tidak ada informasi"*, melainkan wajib melakukan audit silang ke berkas dalam folder yang sama guna mengidentifikasi Surat Pengantar resminya (Tipe A). Field metadata diisi dengan relasi sah: `nomor_surat: "<no_surat> (Surat Pengantar Induk)"` serta ditautkan dua arah (*bi-directional cross-link*).
11. **Pembersihan Header Tabel Berulang di Tengah Dokumen DOCX**:
    - Tabel DOCX berukuran besar kerap menyisipkan baris header berulang di baris tengah atau terpisah menjadi beberapa objek tabel independen. Engine wajib mendeteksi pengulangan header kolom dan memanfaatkannya sebagai titik pisah klaster sub-bidang atau menghilangkannya demi menjaga kontinuitas data.
12. **Pola Redundansi GDrive Berpasangan (*GDrive Duplicate Pair Pattern*)**:
    - Sering ditemukan folder K/L di Google Drive yang mengekspor dua entri untuk file yang sama: satu entri berekstensi normal (`.pdf` atau `.docx`) dan satu entri tanpa ekstensi (hasil ekspor shortcut/link GDrive yang menghasilkan stub 0 halaman). Agen wajib mengidentifikasi pasangan duplikat ini, menandai entri tanpa ekstensi sebagai `[DUPLIKAT]`, dan menautkannya secara kanonikal ke berkas induknya tanpa membiarkan metadata dummy/kosong.
13. **Format Matriks 8 Kolom Komparasi Semula-Menjadi**:
    - Pada dokumen kementerian teknis (seperti KKP), tabel lampiran menyajikan pembagian urusan dalam 8 sub-kolom (`Sub Urusan | Pusat Semula | Pusat Menjadi | Provinsi Semula | Provinsi Menjadi | Kab/Kota Semula | Kab/Kota Menjadi | Masukan/Justifikasi`). Engine wajib mempertahankan pasangan komparasi *Semula vs Menjadi* per tingkatan pemerintahan agar usulan pergeseran kewenangan terlihat presisi.
14. **Pemisahan Entitas Disposisi Penerima vs Asal Lembaga Pembuat (*Routing Slip vs Issuing Entity Separation*)**:
    - Dokumen yang diterima melalui persuratan internal Ditjen Otonomi Daerah sering kali diawali dengan Lembar Disposisi 1–2 halaman (misalnya disposisi Sesditjen atau Dirjen Otda). Parser dilarang gegabah melabeli asal lembaga sebagai "Kementerian Dalam Negeri". Lembaga penerbit resmi diidentifikasi dari kepala surat / kop surat naskah pembawa yang melekat setelah lembar disposisi (misalnya Kementerian Perumahan dan Kawasan Permukiman).
15. **Penanganan Trinitas Dokumen Kebijakan Sektoral Berjenjang (*Multi-Stage Sectoral Policy Triad*)**:
    - Beberapa K/L menyampaikan usulan dalam beberapa fase waktu yang terpisah dalam subfolder berbeda (misal: Masukan 2024 usulan awal teknis $\rightarrow$ Masukan 2025 konsolidasi Setjen $\rightarrow$ Masukan 2026 hasil kesepakatan final). Ketiga dokumen ini membentuk satu rantai evolusi kebijakan (*genealogi regulasi*). Agen wajib menautkan ketiga berkas tersebut secara berjenjang dalam `relasi_berkas` agar pembaca memahami konteks transisi dari usulan awal Asta Cita hingga rumusan norma hukum final.
16. **Koreksi Karakter Noise OCR pada Kode Klasifikasi Surat KPKP**:
    - Modul OCR sering salah membaca kode tata naskah dinas KPKP (misal `HK.01.01-Sj/1285` terbaca `HKO101-Sj/1285`, atau `HK.01.02-Sj/632` terbaca `HP7Iq2 - 5; (362`, dan `HK.01.01-Pd/05` terbaca `#v | 1oi ~ Pa /o5`). Pola baku kode tata naskah dinas KPKP mengikuti format `HK.01.01-[Kode Eselon I]/[Nomor]` (di mana `Sj` = Sekretariat Jenderal, `Pd` = Perumahan Perdesaan). Engine dan agen wajib memulihkan kode klasifikasi resmi ini berdasarkan pola tata naskah dinas kementerian terkait.
17. **Kaidah Rekonstruksi Dual-Sheet OpenPyXL (*Dual-Sheet Cross-Referencing for Rich Regulatory Matrix*)**:
    - Dokumen matriks usulan K/L berbasis spreadsheet (seperti BPOM) kerap memisahkan struktur tabel matriks usulan di Sheet 1 (*Rekap usulan*) dan justifikasi/penjelasan empiris di Sheet 2 (*Rekap Usulan & penjelasan*). Agen dilarang mengekstrak hanya salah satu sheet secara parsial. Engine wajib menggabungkan komparasi regulasi dari Sheet 1 dengan justifikasi empiris/data lapangan dari Sheet 2 ke dalam satu tabel terintegrasi yang kaya (*rich legal matrix*).
18. **Kaidah Tautan Simbiotik Surat Pengantar dan Spreadsheet (*Letter-Spreadsheet Symbiotic Attachment*)**:
    - Ketika K/L menyampaikan usulan matriks dalam format spreadsheet eksternal (`.xlsx` atau link bit.ly pada surat resmi) bersamaan dengan surat dinas pembawa (`.pdf`), metadata naskah spreadsheet yang biasanya tidak memiliki kop/nomor surat wajib dipasangkan secara kanonikal ke Surat Pengantar pembawanya dengan status `nomor_surat: "<no_surat> (Surat Pengantar Induk)"` serta ditautkan secara dua arah (*bi-directional cross-link*).
19. **Deteksi & Koreksi Orientasi Landscape Tersembunyi (*Hidden Landscape Page Auto-Rotation*)**:
    - Dokumen lampiran matriks K/L yang di-scan kerap kali tersimpan di dalam berkas PDF dengan bounding box vertikal (portrait) tanpa flag rotasi resmi, padahal naskah aslinya diketik melintang (landscape). Hal ini memicu kegagalan fatal pada modul OCR yang membaca baris secara terbalik atau menghasilkan deretan karakter sampah vertikal (misal pada Berkas 33 Halaman 3–7). Engine wajib menjalankan pra-analisis OSD (*Orientation and Script Detection*) menggunakan `pytesseract.image_to_osd()`. Jika terdeteksi orientasi miring $90^\circ$ atau $270^\circ$, engine wajib merotasi gambar kanvas sebelum proses ekstraksi teks/tabel guna memulihkan 100% keterbacaan data.
20. **Trinitas Regulasi Bundel Kebijakan (*Composite Regulatory Dossier Triad*)**:
    - Pada kementerian yang mengusulkan perubahan substansi hukum tingkat tinggi (seperti usulan Kemendukbangga/BKKBN menaikkan urusan ke Pelayanan Dasar Pasal 12), berkas usulan terbagi menjadi 3 komponen simbiotik:
      1) *Surat Pengantar Kedinasan* (Surat Induk + Tim Penyusun)
      2) *Bundel Lampiran Regulasi* (Usulan Pasal 12, Standar Pelayanan Minimal/SPM, Matriks Lampiran N)
      3) *Naskah Akademik Komprehensif* (landasan sosiologis dan yuridis ratusan halaman)
      Agen wajib menghubungkan ketiga dokumen ini secara kohesif, membersihkan metadata dummy hasil triage awal, dan mempertahankan relasi kanonikal antarberkas.
21. **Rekonstruksi Geometris Hanging Indent untuk Penyambungan Butir Kalimat dan Nested List Multi-Level**:
    - Standar tata naskah dinas dan perancangan perundang-undangan (Permendagri 1/2023 & UU 12/2011) menerapkan prinsip *Hanging Indent* (*Lurus Huruf Pertama*): penanda butir berada di $x_0 = x_{\text{marker}}$, sedangkan kata pertama teks naskah dan **seluruh baris lanjutan (baris ke-2, ke-3, dst / turnover lines) terkunci lurus pada $x_0 = x_{\text{text}}$** (misal pada Kemendikdasmen Berkas 30: $x_{\text{marker}} = 95.1\text{ pt}$, $x_{\text{text}} = 113.1\text{ pt}$, $\Delta x = 18.0\text{ pt}$).
    - **Penerapan pada Engine Ekstraksi:**
      1) *Penyambungan Kalimat Deterministik:* Baris baru dengan koordinat $x_0 \approx x_{\text{text}}$ wajib disambungkan sebagai lanjutan kalimat langsung (*continuation line*) dari butir sebelumnya menjadi satu kalimat utuh tanpa terpotong (*no broken lines*).
      2) *In-Cell List Separation:* Di dalam sel tabel matriks, deteksi loncatan koordinat $x_0$ kembali ke $x_{\text{marker}}$ menjadi pemisah tegas antar-butir kewenangan (`a.`, `b.`, `c.`) untuk disisipkan pemisah baris `<br>`.
      3) *Kalkulasi Kedalaman Indentasi:* Kelipatan $\Delta x$ digunakan untuk memetakan level hierarki naskah ke standar 4 spasi per sub-level.
22. **Larangan Penggabungan Bullet dengan Penomoran Alfanumerik (*No Double-Marker Conflict*)**:
    - Format seperti `- a.`, `- 1.`, `* a.`, atau `• a.` **DILARANG KERAS**.
    - Penggabungan sintaks Markdown unordered list (`- ` atau `* `) dengan penanda alfanumerik (`a.`, `1.`, `(1)`) memicu mesin perender menampilkan tanda bullet bundar sekaligus huruf/angka penomoran secara bertumpuk (*double marker*), merusak keindahan naskah dinas resmi.
    - Setiap rincian alfanumerik wajib berdiri sendiri menggunakan penanda aslinya (`a.`, `b.`, `c.` atau `1.`, `2.`, `3.`) tanpa diawali tanda hubung (`- `).
23. **Struktur Semantik List Terstandar Pandoc (`markdown+fancy_lists+startnum`)**:
    - Agar dokumen Markdown dapat dikonversi secara mulus ke DOCX, Web, dan PDF, struktur daftar penomoran wajib mengikuti dialek Pandoc `fancy_lists`:
      1) *Baris Kosong Pemisah:* Selalu sisipkan **satu baris kosong** sebelum blok sub-list huruf (`a.`) setelah kalimat pengantar bertanda titik dua (`:`).
      2) *Indentasi 4 Spasi Sejajar Induk:* Butir huruf diindentasi **4 spasi** di bawah item bernomor induknya (`    a.`, `    b.`).
      3) *Kalimat Utuh Satu Baris:* Setiap butir ditulis sebagai kalimat utuh tanpa pemotongan baris buatan (*no artificial hard line-breaks*).
24. **Pemisahan Mutlak Semantik Dokumen vs Mesin Penyaji (*Separation of Concerns: Markdown as Source of Truth, Pandoc for Typesetting*)**:
    - **Markdown `.md` adalah Single Source of Truth untuk Struktur Semantik:** DILARANG membebani file `.md` dengan peretasan tata letak visual (seperti *hard-wrap* manual dengan spasi gantung buatan) yang merusak keterbacaan teks oleh mesin pencarian RAG / AI chunking.
    - **Presentasi Visual Didelegasikan ke Mesin Render (Pandoc / WeasyPrint / Word):**
      1) *Target DOCX:* `pandoc file.md -f markdown+fancy_lists+startnum -o file.docx --reference-doc=template.docx` $\rightarrow$ Pandoc memetakan huruf ke objek penomoran asli Word (`<w:numPr>`), sehingga Word otomatis menghitung tab-stop dan hanging indent resmi.
      2) *Target Web HTML:* `pandoc file.md -f markdown+fancy_lists+startnum -s --css=legal.css -o file.html` $\rightarrow$ Menghasilkan `<ol type="a">` dengan aturan CSS minimal (`li { text-indent: 0; } ol { padding-left: 2em; }`).
      3) *Target Cetak PDF:* `pandoc file.md -f markdown+fancy_lists+startnum -s --css=legal.css --pdf-engine=weasyprint -o file.pdf` $\rightarrow$ Menjamin tampilan PDF 100% konsisten dengan versi web.
25. **Pemisahan Entitas Lembar Disposisi vs Instansi Pengusul Sah (*Routing Slip vs Issuing Entity Decoupling*)**:
    - Dokumen masukan yang diawali lembar disposisi internal pimpinan Ditjen Otonomi Daerah / Ditjen Bina Bangda Kemendagri dilarang dilabeli sebagai *"Kementerian Dalam Negeri"*.
    - Field `asal_lembaga`, `penandatangan`, dan `nomor_surat` wajib merujuk secara otentik pada kementerian/lembaga pengirim surat resmi yang tertera pada naskah dinas pembawa (misal: Kemensos Berkas 01, KPKP Berkas 27).
26. **Pemulihan Matriks Lampiran Rotasi 270° Tersembunyi (*Hidden 270° Landscape Recovery*)**:
    - Scanner otomatis instansi kerap menyisipkan halaman lampiran matriks berorientasi melintang (landscape) dengan bounding box tegak (portrait) tanpa metadata rotasi resmi (seperti pada Halaman 4 Berkas 27 KPKP).
    - Engine wajib menjalankan pra-inspeksi Tesseract OSD (`--psm 0`); jika terdeteksi orientasi 270°, lakukan rotasi kanvas 270° (atau 90° searah jarum jam) sebelum ekstraksi OCR guna mencegah kebocoran karakter sampah (*character garbage leakage*).
27. **Fusi Multi-Halaman Matriks 8-Kolom Komparasi Semula-Menjadi (*Full Stitching of 8-Column Comparative Matrix*)**:
    - Dokumen matriks multi-kolom yang membentang belasan halaman (seperti Berkas 24 KKP yang memuat 8 sub-urusan pembagian urusan konkuren) wajib disatukan ke dalam baris tabel definitif per sub-urusan.
    - Dilarang membiarkan baris kelanjutan (*continuation rows*) berdiri sebagai baris sel kosong `| | |` atau menduplikasi header tabel di setiap pergantian halaman fisik.
28. **Guard Kelengkapan Entitas Saat Atomisasi (*Zero Entity Loss Gate*)**:
    - Setiap baris bernomor Sub Urusan pada matriks lampiran wajib menghasilkan minimal satu butir output saat atomisasi; label entitas (Sub Urusan/Pasal) tidak boleh hilang meski butir dipadatkan (mis. restrukturisasi 10 sub-urusan ke satu butir).
    - DILARANG menulis butir atomik secara **hard-code manual** tanpa rujukan deterministik ke berkas sumber (kasus `build_anri` yang menghilangkan Sub Urusan #3 ANRI). Wajib menjalankan `scripts/lint_sarmak_atomik.py` (entity guard) sebelum ingest.
    - Rincian prosedur: [`.agents/skills/universal-document-extractor/references/atomization_quality_sop.md`](../universal-document-extractor/references/atomization_quality_sop.md).


