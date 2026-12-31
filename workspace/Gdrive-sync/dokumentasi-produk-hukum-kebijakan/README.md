# Dokumentasi Produk Hukum dan Kebijakan (Sinkronisasi GDrive)

Folder lokal ini merepresentasikan tautan langsung (melalui ID Folder) dengan folder Google Drive untuk **Dokumentasi Produk Hukum dan Kebijakan**.
ID Folder di Google Drive yang terikat dengan entitas ini adalah: `1eKdrcVBpTy53S6wGd20C2QZtAti0yuZy` (didefinisikan dalam variabel lingkungan `.env`).

## Logika Sistem Sinkronisasi & Ekstraksi

Sistem di balik folder sinkronisasi ini (berdasarkan `brother/scanner_pipeline.py`, `shared/gdrive_ops.py`, dan generator `build_index_readme.py`) melakukan pemrosesan otomatis (ETL, OCR, dan indeks) dengan tahapan berikut:

1. **Pemindaian Direktori (Drive Polling)**: Sistem mengambil daftar file dari Folder Google Drive secara berkala melalui Google Drive API menggunakan service account (`sa-new-mcp-unified.json`), dengan OAuth token sebagai fallback.
2. **Resolusi Shortcut & Deduplikasi**: Shortcut Drive (`application/vnd.google-apps.shortcut`) di-resolve ke `targetId`, lalu duplikat digabung berdasarkan `targetId` dan nama/konten ternormalisasi. Dokumen yang sudah tercatat di indeks Google Docs diabaikan.
3. **Pengunduhan & Ekstraksi Digital**: PDF diunduh ke cache lokal (`storage/admin_data/gdrive_index/files/`) dan dua halaman pertama diekstrak menggunakan **PyMuPDF**. Jalur ini dipakai lebih dulu karena cepat dan tidak membutuhkan OCR.
4. **Ekstraksi Teks (OCR) via MCP**: Jika PDF tidak memiliki lapisan teks (hasil scan), pemrosesan mengutamakan Tier lokal **Rust `oar-ocr`** (PP-OCRv5 + `OARStructureBuilder` melalui `gdrive_ocr_refresh` / `ocr_extract_text` dan `shared/ocr_worker.py`), sebelum fallback ke **RunPod Serverless GPU** melalui MCP Unified Hub:
   - `gdrive_ocr_refresh` / `ocr_extract_text` (`oar-ocr`) untuk ekstraksi teks dan layout tabel lokal (*zero idle RAM*),
   - `runpod_ocr_process` untuk dokumen standar di cloud bila jalur lokal tidak mencukupi,
   - `runpod_process_heavy_document` untuk PDF besar/ratusan halaman (triage cepat + pemrosesan paralel),
   - `runpod_vllm_vision_process` untuk tulisan tangan, stempel, dan disposisi,
   - `ocr_parse_document` bila struktur layout/tabel perlu dipertahankan.
     Google Cloud Vision dan `docTR :8090` bukan lagi jalur utama.
5. **Analisis & Klasifikasi Berbasis AI**: Teks hasil ekstraksi dinormalisasi dan dianalisis untuk menghasilkan metadata terstruktur: jenis dokumen, nomor, judul lengkap, tahun, ringkasan, dan status verifikasi. MCP menyediakan `legal_*` tools (mis. `legal_ast_parse`, `legal_anatomy_validate`, `legal_lint_editorial`) untuk validasi tambahan pada dokumen hukum.
6. **Penyimpanan Memori & Pengetahuan**: Hasil ekstraksi dapat disimpan ke MemForge melalui `agent_remember` dengan namespace resmi (`shared_legal` atau `puu:regulasi:pencari`), serta ke knowledge base melalui `knowledge_ingest_text` untuk pencarian semantik (`knowledge_search`). Namespace `default` dilarang.
7. **Pencatatan ke Indeks (Google Docs)**: Baris baru ditambahkan ke tabel Google Docs (Nama File, Jenis, Nomor, Judul, Intisari, URL) dan metadata disimpan ke cache lokal `storage/admin_data/gdrive_index/cache.json` agar pemrosesan ulang tidak mengulang OCR.
8. **Render README & Validasi**: `build_index_readme.py` menyusun blok indeks (`BEGIN:INDEX` … `END:INDEX`) di README secara idempoten, menggabungkan indeks Google Docs, hasil parser PDF, dan override terverifikasi. Laporan validasi ditulis ke `storage/reports/gdrive-index-validation-{tahun}.md`; item yang tidak lolos validasi ditandai `needs_review`, bukan dihapus.

> **Catatan migrasi:** `brother/scanner_pipeline.py` versi lama masih memakai Google Cloud Vision dan OpenAI GPT-4o-mini. Jalur MCP di atas adalah acuan baru; skrip legacy dipertahankan sebagai fallback sampai migrasi selesai.

## Arsitektur Alur Kerja

Berikut adalah skema visual dari logika operasional sinkronisasi dokumen ini:

```mermaid
sequenceDiagram
    participant Cron as Scheduler (Cron)
    participant Pipeline as Pipeline (scanner/index)
    participant GDrive as Google Drive
    participant GDocs as Google Docs
    participant MCP as MCP Unified Hub
    participant GPU as RunPod GPU
    participant Mem as MemForge / Knowledge

    Cron->>Pipeline: Trigger Sinkronisasi
    Pipeline->>GDocs: Baca tabel indeks
    Note right of GDocs: Validasi & deduplikasi
    GDocs-->>Pipeline: Daftar file terindeks

    Pipeline->>GDrive: list_files + resolve shortcut
    GDrive-->>Pipeline: Daftar file + targetId

    loop Untuk setiap PDF Baru
        Pipeline->>GDrive: Download PDF
        GDrive-->>Pipeline: PDF lokal (cache)

        Pipeline->>Pipeline: Ekstraksi 2 halaman (PyMuPDF)

        alt Teks kosong / dokumen scan
            Pipeline->>MCP: runpod_ocr_process / heavy / vLLM
            MCP->>GPU: OCR paralel
            GPU-->>MCP: Teks + tabel
            MCP-->>Pipeline: raw_text
        end

        Pipeline->>MCP: Klasifikasi & validasi (legal_* / LLM)
        MCP-->>Pipeline: JSON (jenis, nomor, judul, intisari)

        Pipeline->>MCP: agent_remember / knowledge_ingest_text
        MCP->>Mem: Simpan metadata (shared_legal)

        Pipeline->>GDocs: append_table_row(Nama, Link, Jenis, Nomor, Judul, Intisari)
    end

    Pipeline->>Pipeline: Render README (marker idempoten)
    Pipeline->>Pipeline: Tulis laporan validasi
    Pipeline-->>Cron: Proses Selesai
```

## Penggunaan Khusus

Meskipun logika pemindaian default saat ini difokuskan pada `TARGET_FOLDER_ID`, struktur `.env` telah disiapkan untuk mengakomodir folder-folder lainnya (termasuk folder ini). Apabila dibutuhkan eksekusi khusus untuk folder `DOKUMENTASI_PRODUK_HUKUM_KEBIJAKAN`, cukup tambahkan fungsi pemrosesan `config` pada script `scanner_pipeline.py` dan arahkan `folder_id` menggunakan `os.getenv('DOKUMENTASI_PRODUK_HUKUM_KEBIJAKAN_FOLDER_ID')`.

Untuk pembaruan indeks dari terminal lokal:

```bash
python3 build_index_readme.py --year 2026 --dry-run
python3 build_index_readme.py --year 2026
```

Mode `--dry-run` tidak mengubah README, tetapi dapat memperbarui cache dan laporan validasi. Generator memakai service account `config/credentials/google/asepsafrudin/sa-new-mcp-unified.json` (dapat dioverride dengan `--credentials`), membaca indeks Google Docs, mengekstrak dua halaman pertama PDF, memakai override terverifikasi untuk dokumen scan, lalu menulis blok indeks (`BEGIN:INDEX` … `END:INDEX`) saat apply. Cache PDF dan metadata disimpan di `storage/admin_data/gdrive_index/`.

**Eksekusi via MCP/MAF:**

- Pohon folder: `gdrive_tree_refresh(dry_run=true)` untuk pratinjau, lalu
  `dry_run=false` setelah hasil sesuai dan apply diizinkan.
- Indeks dokumen: `gdrive_index_refresh(year=2026, dry_run=true)` untuk pratinjau,
  lalu `dry_run=false` setelah hasil sesuai dan apply diizinkan.
- Kedua tool hanya menjalankan skrip tetap; path skrip dan argumen shell tidak
  dapat ditentukan pemanggil.
- MAF: `MAFCodeAgent(profile="gdrive-index")` atau `core/agent-framework/bidirectional_server.py --agent gdrive`.
- Playbook lengkap: `.commandcode/skills/gdrive-index/SKILL.md`.

### File Data Tahun 2026

File data spesifik untuk tahun 2026 memiliki ID berikut:

- **File ID**: `1kILOPTcDmx6aCQ8oEsg89Kb33w2WnWh19yb8UHU2mTU`

File ini dapat digunakan untuk referensi atau pemrosesan data tahun 2026 secara terpisah dari folder sinkronisasi utama. Dokumen ini dibaca otomatis oleh `build_index_readme.py` sebagai sumber metadata utama (jenis, nomor, judul, intisari) untuk tahun 2026.

<!-- BEGIN:INDEX -->

## Indeks Peraturan dan Kebijakan

> Dibuat otomatis oleh `build_index_readme.py`. Jangan edit manual; jalankan ulang generator setelah ada dokumen baru.
> Tahun 2026: 24 dokumen (10 duplikat konten digabung).

### Hirarki Peraturan Perundang-undangan

| No. | Nama Berkas | Jenis | Nomor | Judul Peraturan | Intisari/Pokok Substansi | Autentikasi (Jabatan; Nama Pejabat) | Tautan Google Drive |
|-----|-------------|-------|-------|----------------|--------------------------|----------------------------------------|---------------------|
| 1 | permendagri_no_14_tahun_2026_ttg_pedoman_umum_rkpd_20271.pdf | Peraturan Menteri | 14 Tahun 2026 | PEDOMAN PENYUSUNAN RENCANA KERJA PEMERINTAH DAERAH TAHUN 2027 | Menetapkan pedoman penyusunan RKPD Tahun 2027 untuk mewujudkan efektivitas dan efisiensi pembangunan daerah serta sinergi dan sinkronisasi perencanaan tahunan pusat, daerah, dan antardaerah (pelaksanaan Pasal 76 Permendagri 86/2017). | Menteri Dalam Negeri; Muhammad Tito Karnavian (Salinan: Kepala Biro Hukum; R. Gani Muhamad, SH., MAP.) | [Buka berkas](https://drive.google.com/file/d/1Z7WNJ49H9-j8_bv6iBS2ol4YT6qVe3ks/view?usp=drivesdk) |
| 2 | Salinan Permendagri No. 15 Tahun 2026.pdf | Peraturan Menteri | 15 Tahun 2026 | Penyerahan Prasarana, Sarana, dan Utilitas Umum Perumahan Kepada Pemerintah Daerah Kabupaten/Kota | Peraturan ini menetapkan ketentuan mengenai penyerahan prasarana, sarana, dan utilitas umum perumahan kepada pemerintah daerah kabupaten/kota, sebagai pelaksanaan dari ketentuan dalam Peraturan Pemerintah tentang Penyelenggaraan Perumahan dan Kawasan Permukiman. | Menteri Dalam Negeri; Muhammad Tito Karnavian (Salinan: Kepala Biro Hukum; R. Gani Muhamad, SH., MAP.) | [Buka berkas](https://drive.google.com/file/d/1PEU139WTkyKAIX3N3f92PIamyO7VDwxS/view?usp=drivesdk) |

### Produk Kebijakan

| No. | Nama Berkas | Jenis | Nomor | Judul Peraturan | Intisari/Pokok Substansi | Autentikasi (Jabatan; Nama Pejabat) | Tautan Google Drive |
|-----|-------------|-------|-------|----------------|--------------------------|----------------------------------------|---------------------|
| 1 | SK SEKRETARIAT BERSAMA SPM_260714_095815.pdf | Keputusan Menteri | 300.1.2/1096 Tahun 2026 | Tim Sekretariat Bersama Penerapan Standar Pelayanan Minimal Tingkat Pusat | Keputusan ini menetapkan pembentukan Tim Sekretariat Bersama untuk meningkatkan koordinasi lintas sektor dalam penerapan Standar Pelayanan Minimal di tingkat pusat, sesuai dengan ketentuan dalam Peraturan Menteri Dalam Negeri Nomor 59 Tahun 2021. | Menteri Dalam Negeri; Muhammad Tito Karnavian (Salinan: Kepala Biro Umum) | [Buka berkas](https://drive.google.com/file/d/1IdwuctK6frpPu-GEcdql0S9PJ0U0u5VO/view?usp=drivesdk) |
| 2 | kepmen pasca bencana.pdf | Keputusan Menteri | 300.2.8-2252 Tahun 2026 | PEDOMAN PELAKSANAAN PERCEPATAN REHABILITASI DAN REKONSTRUKSI PASCABENCANA ALAM DI PROVINSI ACEH, PROVINSI SUMATERA UTARA, DAN PROVINSI SUMATERA BARAT | Pedoman pelaksanaan percepatan rehabilitasi dan rekonstruksi pascabencana alam di Provinsi Aceh, Sumatera Utara, dan Sumatera Barat. | Menteri Dalam Negeri; Muhammad Tito Karnavian (Salinan: Kepala Biro Umum) | [Buka berkas](https://drive.google.com/file/d/1G8lAxyAovO63XibnXJ6QMyTfiK8FY1eD/view?usp=drivesdk) |
| 3 | salinan kepmen sarana prasarana olahraga.pdf | Keputusan Menteri | 400.2-1068 Tahun 2026 | Pembentukan Satuan Tugas Tingkat Pusat dalam Rangka Optimalisasi Pemanfaatan Sarana dan Prasarana Olahraga | Keputusan ini menetapkan pembentukan Satuan Tugas Tingkat Pusat untuk melaksanakan pemantauan dan evaluasi dalam optimalisasi pemanfaatan sarana dan prasarana olahraga, sebagai tindak lanjut dari Nota Kesepahaman antara beberapa kementerian terkait. | Menteri Dalam Negeri; Muhammad Tito Karnavian | [Buka berkas](https://drive.google.com/file/d/16GyZjShHXPTMOG7rFu3Jtdujqd0PqoUo/view?usp=drivesdk) |
| 4 | Salinan Kepmendagri satgas pusat kawasan stadion olahraga.pdf | Keputusan Menteri | 400.2-34 Tahun 2026 | PEMBENTUKAN SATUAN TUGAS TINGKAT PUSAT DALAM RANGKA OPTIMALISASI PEMANFAATAN STADION DAN KAWASAN STADION OLAHRAGA | Membentuk satuan tugas tingkat pusat untuk mengoordinasikan pelaksanaan, pemantauan, evaluasi, dan penanganan isu optimalisasi pemanfaatan stadion dan kawasan stadion olahraga. | Menteri Dalam Negeri; Muhammad Tito Karnavian | [Buka berkas](https://drive.google.com/file/d/1xy0FwQ9tA7edNdK-vrXfHRyffIv81Or9/view?usp=drivesdk) |
| 5 | 400.6-3666.A TAHUN 2026.pdf | Keputusan Menteri | 400.6-3666.A Tahun 2026 | TIM POSKO TERPADU NATAL TAHUN 2026 DAN TAHUN BARU 2027 KEMENTERIAN DALAM NEGERI | Membentuk Tim Posko Terpadu Natal Tahun 2026 dan Tahun Baru 2027 di lingkungan Kementerian Dalam Negeri untuk memantau kesiapsiagaan pemerintah daerah pada periode 18 Desember 2026 sampai dengan 6 Januari 2027. | a.n. Menteri Dalam Negeri, Sekretaris Jenderal; Tomsi Tohir | [Buka berkas](https://drive.google.com/file/d/1MBEe0pGPPqbP-7aKm2yB71ighYQhG-HX/view?usp=drivesdk) |
| 6 | PTLS.pdf | Keputusan Menteri | 600.3.3-296/Kep/Bangda/2026 | PEMBENTUKAN TIM VERIFIKASI LAPANGAN PROGRAM TATA KELOLA LINGKUNGAN DAN SOSIAL SEKTOR PERSAMPAHAN | Membentuk Tim Verifikasi Lapangan PTLS Sektor Persampahan pada klaster wilayah I-IV untuk memverifikasi kesiapan teknis dan administrasi daerah calon penerima program pengolahan sampah menjadi energi listrik. | a.n. Menteri Dalam Negeri, Dirjen Bina Pembangunan Daerah; Restuardy Daud | [Buka berkas](https://drive.google.com/file/d/1awmGDdVkYC_MEJIYBwg0h9rBqrL245G6/view?usp=drivesdk) |
| 7 | organisasi LSDP.pdf | Keputusan Menteri | 600.3.3-369/Kep/Bangda/2026 | PEMBENTUKAN ORGANISASI PELAKSANA PROGRAM PENINGKATAN PELAYANAN LOKAL PADA PROGRAM LOCAL SERVICE DELIVERY IMPROVEMENT PROJECT | Menetapkan organisasi pelaksana Program Local Service Delivery Improvement Project (LSDP) yang terdiri atas Dewan Pengarah, CPMU (Ditjen Bina Pembangunan Daerah), CPIU, dan LPIU untuk tata kelola persampahan daerah periode 2026-2031. | a.n. Menteri Dalam Negeri, Dirjen Bina Pembangunan Daerah; Restuardy Daud | [Buka berkas](https://drive.google.com/file/d/1zO-UQ1IauXOJVXzuoO0roaawqGTGEEb-/view?usp=drivesdk) |
| 8 | SK Tim Verifikasi LSDIP.pdf | Keputusan Menteri | 600.3.3-383/Kep/Bangda/2026 | PEMBENTUKAN TIM VERIFIKASI LAPANGAN DAN TEKNIS TERHADAP 37 DAERAH CALON PENERIMA PROGRAM LOCAL SERVICE DELIVERY IMPROVEMENT PROJECT | Membentuk Tim Verifikasi Lapangan dan Teknis terhadap 37 daerah calon penerima Program LSDP beserta indikator penilaian kesiapan lahan, dokumen teknis, lingkungan-sosial, kelembagaan, dan pendanaan. | a.n. Menteri Dalam Negeri, Dirjen Bina Pembangunan Daerah; Restuardy Daud | [Buka berkas](https://drive.google.com/file/d/1jiHEmEtrOYF4JLj9RL1tEcF98GYlooSJ/view?usp=drivesdk) |
| 9 | SALINAN RTRW SULUT.pdf | Keputusan Menteri | 600.5-886 Tahun 2026 | Evaluasi Rancangan Peraturan Daerah Provinsi Sulawesi Utara tentang Rencana Tata Ruang Wilayah Provinsi Sulawesi Utara Tahun 2025-2044 | Keputusan ini menetapkan evaluasi terhadap Rancangan Peraturan Daerah Provinsi Sulawesi Utara mengenai Rencana Tata Ruang Wilayah untuk memastikan kesesuaian dengan kepentingan umum dan peraturan perundang-undangan yang lebih tinggi. | Menteri Dalam Negeri; Muhammad Tito Karnavian | [Buka berkas](https://drive.google.com/file/d/1izHChQNgyV9m2DXsNHVC55gjfYSKKGjE/view?usp=drivesdk) |
| 10 | SALINAN RPJMD PAPUA.pdf | Keputusan Menteri | 600.5-917 Tahun 2026 | Evaluasi Rancangan Peraturan Daerah Provinsi Papua tentang Rencana Pembangunan Jangka Menengah Daerah Provinsi Papua Tahun 2025-2029 | Keputusan ini menetapkan evaluasi terhadap Rancangan Peraturan Daerah Provinsi Papua mengenai Rencana Pembangunan Jangka Menengah Daerah Tahun 2025-2029 untuk memastikan kesesuaian dengan RPJPD, RPJMN, dan peraturan perundang-undangan yang lebih tinggi. | Menteri Dalam Negeri; Muhammad Tito Karnavian | [Buka berkas](https://drive.google.com/file/d/1Xsh0LOWxTUGOd54_hS-PwQRWZ_-VIAXz/view?usp=drivesdk) |
| 11 | salinan SK Pejabat PBJ 2026 UEA perubahan.pdf | Keputusan Menteri | 900.1.5-415/KEP/BANGDA/2026 | Perubahan Kedua atas Keputusan Kuasa Pengguna Anggaran Nomor 900.1.5-016/KEP/Bangda/2024 tentang Penetapan Pejabat Pengadaan Barang/Jasa Pemerintah Pengelolaan Dana Hibah Pemerintah Persatuan Emirat Arab kepada Pemerintah Republik Indonesia untuk Pembiayaan Pembangunan Daerah Tahun 2025-2026 | Keputusan ini menetapkan perubahan kedua atas keputusan sebelumnya terkait penetapan pejabat pengadaan barang/jasa pemerintah untuk menjamin kelancaran pelaksanaan kegiatan pembangunan daerah tahun 2025-2026, sehubungan dengan perubahan data register hibah dan batas penarikan yang diperpanjang. | Kuasa Pengguna Anggaran; Drs. Maddaremmeng, M.Si | [Buka berkas](https://drive.google.com/file/d/1Nel4xbN4T1-nixWwQWG94hw-abZ2pQfW/view?usp=drivesdk) |
| 12 | SE inspeksi SPPG daerah.pdf | Surat Edaran | 400.5/8545/SJ | PELAKSANAAN INSPEKSI DAN PENILAIAN KESESUAIAN SATUAN PELAYANAN PEMENUHAN GIZI DI DAERAH | Mengatur peran pemerintah daerah dan Satgas MBG bersama unsur Badan Gizi Nasional dalam inspeksi kesesuaian SPPG, pemeriksaan indikator operasional dan menu, evaluasi sasaran penerima manfaat, dukungan daerah, serta pelaporan hasil. | Menteri Dalam Negeri; Muhammad Tito Karnavian | [Buka berkas](https://drive.google.com/file/d/1eVSxkWpWiQLhv2zqdcFyvP2ogYwvCCok/view?usp=drivesdk) |
| 13 | Salinan SE Pemda MBG.pdf | Surat Edaran | 400.5.7/1218/SJ | Peran Pemerintah Daerah Dalam Tata Kelola Penyelenggaraan Program Makan Bergizi Gratis | Surat edaran ini menginstruksikan Gubernur dan Bupati/Wali Kota di seluruh Indonesia untuk mendukung pelaksanaan Program Makan Bergizi Gratis (MBG) sesuai dengan Peraturan Presiden Nomor 115 Tahun 2025. Dukungan tersebut mencakup penyediaan lahan dan pembangunan sarana serta prasarana untuk Satuan Pelayanan Pemenuhan Gizi (SPPG). | Menteri Dalam Negeri; Muhammad Tito Karnavian | [Buka berkas](https://drive.google.com/file/d/1OHpe91cpygKwrj-DO4u1iuBgR21aTKSV/view?usp=drivesdk) |
| 14 | SE NATARU_261221_151900.pdf | Surat Edaran | 400.6/10219.A/SJ | KESIAPSIAGAAN PEMERINTAH DAERAH DALAM MENGHADAPI NATAL TAHUN 2026 DAN TAHUN BARU 2027 | Menginstruksikan Gubernur dan Bupati/Wali Kota untuk membentuk atau mengoptimalkan Posko Terpadu Natal 2026 dan Tahun Baru 2027, menjaga stabilitas harga dan pasokan energi, kelancaran transportasi, ketertiban umum, mitigasi bencana, serta melaporkan hasil evaluasi melalui Ditjen Bina Pembangunan Daerah. | Menteri Dalam Negeri; Muhammad Tito Karnavian (Salinan: Kepala Biro Hukum) | [Buka berkas](https://drive.google.com/file/d/1NdkW-eXVIvqYfSSTdCUQskSusTV5mc0F/view?usp=drivesdk) |
| 15 | SE KESIAPSIAGAAN PEMDA PADA PERAYAAN HARI RAYA IDUL FITRI 1447 H_260302_123720.pdf | Surat Edaran | 400.6/1071/SJ | Kesiapsiagaan Pemerintah Daerah pada Perayaan Hari Raya Idul Fitri 1447H/Tahun 2026 | Dokumen ini mengatur langkah-langkah terpadu yang perlu diambil oleh pemerintah daerah untuk memastikan keamanan, keselamatan, ketertiban, dan kelancaran transportasi serta layanan publik selama libur Perayaan Hari Raya Idul Fitri 1447H/Tahun 2026. | Menteri Dalam Negeri; Muhammad Tito Karnavian | [Buka berkas](https://drive.google.com/file/d/1HBmoG8NrDFq3dwllcHUTKsYkGiXbBTR6/view?usp=drivesdk) |
| 16 | Salinan SE perlindungan anak di era digital.pdf | Surat Edaran | 400.7/4803/SJ | DUKUNGAN PEMERINTAH DAERAH DALAM PELAKSANAAN PENGUATAN PELINDUNGAN ANAK DI ERA DIGITAL | Mengatur dukungan pemerintah daerah untuk melaksanakan PP Nomor 17 Tahun 2025 dan rencana aksi lintas kementerian guna memperkuat pelindungan anak di era digital. | Menteri Dalam Negeri; Muhammad Tito Karnavian | [Buka berkas](https://drive.google.com/file/d/19183GTkx5QisiWWyEUFeakW1htwJAiCT/view?usp=drivesdk) |
| 17 | Salinan SE Sensus Ekonomi 2026_260428_151501.pdf | Surat Edaran | 500.2/3811/SJ | DUKUNGAN PELAKSANAAN SENSUS EKONOMI 2026 | Surat edaran ini bertujuan untuk mendukung pelaksanaan Sensus Ekonomi 2026 (SE2026) oleh Badan Pusat Statistik (BPS) sebagai instrumen penting dalam menyediakan basis data akurat untuk mencapai target pembangunan. Ditekankan pentingnya peran Gubernur dan Bupati/Wali Kota dalam pembinaan, pengawasan, dan sosialisasi pelaksanaan SE2026 yang akan dilaksanakan dari Mei hingga Agustus 2026. | Menteri Dalam Negeri; Muhammad Tito Karnavian (Salinan: Kepala Biro Hukum) | [Buka berkas](https://drive.google.com/file/d/184MCsirf6e5IKL5UKevCfXinN7-LHPyj/view?usp=drivesdk) |
| 18 | Salinan SE Penyusunan dan Penetapan Perda ttg rencana perlindungan dan pengelolaan LH.pdf | Surat Edaran | 600.11.1/5019/SJ | Penyusunan dan Penetapan Peraturan Daerah Tentang Rencana Perlindungan dan Pengelolaan Lingkungan Hidup | Dokumen ini mengatur tentang penyusunan Rencana Perlindungan dan Pengelolaan Lingkungan Hidup (RPPLH) provinsi dan kabupaten/kota yang harus ditetapkan dengan peraturan daerah, sebagai tindak lanjut dari Peraturan Pemerintah Nomor 26 Tahun 2025. | Menteri Dalam Negeri; Muhammad Tito Karnavian | [Buka berkas](https://drive.google.com/file/d/18Xg11Umx_hHE1-BUhV6dDQPX3E5vb-s-/view?usp=drivesdk) |
| 19 | Salinan (Autentifikasi) SEB Kementan dan Kemendagri.pdf | Surat Edaran Bersama | 01/SE/SM.040/M/10/2026, 500.1/8157/SJ | PENGELOLAAN SARANA DAN PRASARANA, SERTA KETENAGAAN PENYULUHAN PERTANIAN DALAM RANGKA SWASEMBADA PANGAN BERKELANJUTAN | Mengatur dukungan pemerintah daerah atas kelembagaan dan operasional penyuluhan pertanian, termasuk pengelolaan Balai Penyuluhan Pertanian, sarana-prasarana, anggaran, koordinasi, serta pelaporan untuk mendukung swasembada pangan berkelanjutan. | Menteri Pertanian; Andi Amran Sulaiman / Menteri Dalam Negeri; Muhammad Tito Karnavian | [Buka berkas](https://drive.google.com/file/d/1Ww8s0GjG-d5a1lZSk5Hdx8hJeHwXusXc/view?usp=drivesdk) |
| 20 | SEB 4 Menteri tentang Kawasan Tanpa Rokok di Satuan Pendidikan (1).pdf | Surat Edaran Bersama | 3 Tahun 2026, 400.1/414/SJ Tahun 2026, 1 Tahun 2026, HK.02.01/Menkes/47/2026 | PENGUATAN IMPLEMENTASI KAWASAN TANPA ROKOK DI SATUAN PENDIDIKAN JENJANG PENDIDIKAN DASAR DAN PENDIDIKAN MENENGAH | Memperkuat koordinasi antara pemerintah pusat, pemerintah daerah, dan satuan pendidikan dalam pembinaan dan pengawasan penerapan Kawasan Tanpa Rokok serta menurunkan angka perokok pemula di lingkungan sekolah. | Mendikdasmen; Abdul Mu'ti / Mendagri; Muhammad Tito Karnavian / Menag; Nasaruddin Umar / Menkes; Budi Gunadi Sadikin | [Buka berkas](https://drive.google.com/file/d/1eRVRKMeXQkkz1DQ1CueI0zpgXVAbFVdo/view?usp=drivesdk) |
| 21 | SALINAN SEB KEMENDAGRI DAN KEMENKES TENTANG PERCEPATAN ELIMINASI MALARIA SELURUH WILAYAH PAPUA.pdf | Surat Edaran Bersama | 400.5/1154/SJ, HK.02.01/MENKES/175/2026 | PERCEPATAN ELIMINASI MALARIA SELURUH WILAYAH PAPUA | Dokumen ini mengatur upaya percepatan eliminasi malaria di wilayah Papua dengan menekankan pentingnya komitmen kepala daerah dalam kebijakan, program, dan anggaran. Terdapat 3 kabupaten yang telah mencapai status eliminasi malaria per 27 November 2025. | Menteri Kesehatan; Budi Gunadi Sadikin / Menteri Dalam Negeri; Muhammad Tito Karnavian | [Buka berkas](https://drive.google.com/file/d/1THQO5_pFJkHjngvDdjsGGexj_MiPTj_f/view?usp=drivesdk) |
| 22 | SEB TTG PELAKSANAAN PENGUATAN PELINDUNGAN PEKERJA RUMAH TANGGA DI DAERAH_261210_141224.pdf | Surat Edaran Bersama | 400.7.3/9924.A/SJ, I/MENPPA/SEB/XII/2026, M/10/HK.04/XII/2026 | PELAKSANAAN PENGUATAN PELINDUNGAN PEKERJA RUMAH TANGGA DI DAERAH | Mengarahkan pemerintah daerah mengintegrasikan pelindungan pekerja rumah tangga ke dalam perencanaan dan anggaran, mencegah diskriminasi dan kekerasan, memfasilitasi layanan, mendorong kepesertaan jaminan sosial, serta melakukan pendataan dan pemantauan. | Menaker; Yassierli / Menteri PPPA; Arifatul Choiri Fauzi / Mendagri; Muhammad Tito Karnavian (Salinan: Kepala Biro Hukum; R. Gani Muhamad, SH., MAP) | [Buka berkas](https://drive.google.com/file/d/1p9vIj8yDPL922oNeE_-4xUJdxQVfr7-N/view?usp=drivesdk) |

**Dikecualikan dari indeks:**

- `TOR TGM-BDYA_2027 -Ttd.pdf` — Dokumen non-regulasi (TOR), tidak dimasukkan ke indeks.
- `Kemenkeu.pdf` — Penerbit Kementerian Keuangan, di luar cakupan indeks yang khusus memuat produk hukum Ditjen Bina Pembangunan Daerah.

<!-- END:INDEX -->
## Indeks Surat Menteri

Folder Google Drive: [Surat Menteri](https://drive.google.com/drive/folders/1f6L6jxw3MZGhhlCLc5VouX6Rj-AWraDH) (ID: `1f6L6jxw3MZGhhlCLc5VouX6Rj-AWraDH`)  
Dokumen Acuan Google Docs: [index-drive-folder-Surat-Menteri (update)](https://docs.google.com/document/d/1QVyW9S38JRrANjOSaH-3ZdzAg0TNatrhHGOWPVDJ1HU/edit)

Berikut adalah daftar indeks lengkap berkas surat dinas, kebijakan, rekomendasi, dan tindak lanjut di lingkungan Kementerian/Ditjen Bina Pembangunan Daerah yang terorganisir per subfolder tahun (total 55 berkas PDF):

### Ringkasan Surat Menteri

| Subfolder Tahun | Jumlah Berkas | Topik Utama Kebijakan |
| :---: | :---: | :--- |
| **2020** | 16 | Penanganan Covid-19, SIPD, GDPK, PON XX Papua, Rembuk Stunting, OSS, dan Pilkada 2020 |
| **2021** | 2 | Penyaluran BLT Kemiskinan Ekstrem & Gelar Buah Nusantara ke-6 (Gernas BBI) |
| **2022** | 2 | Pemutakhiran Pendataan Keluarga & Basis Data Tunggal Koperasi/UMKM |
| **2025** | 1 | Universal Coverage Jamsostek (UCJ) bagi Tenaga Kerja Rentan ke Gubernur |
| **2026** | 34 | Konsultasi RTRW/RDTR 13 Daerah, DTSEN, STBM, Germas, Imunisasi, NUFReP, TAMASYA, KSP & Rakortekrenbang |
| **Total** | **55** | |

### Tahun 2020 (16 Berkas)

| No | Nama Berkas | Intisari / Pokok Substansi | Tautan Berkas |
| :-: | :--- | :--- | :-: |
| 1 | `Grand Design Pembangunan Kependudukan  Bupati Walikota.pdf` | Surat No. 470/3375/SJ (5 Jun 2020) ttg evaluasi 193 kab/kota yang belum menyusun Grand Design Pembangunan Kependudukan (GDPK) sesuai Perpres 153/2014 | [PDF](https://drive.google.com/file/d/1b0GdwixIYApZlFwqKNebqE1wZaDN_2ZA/view?usp=drivesdk) |
| 2 | `Grand Design Pembangunan Kependudukan gubernur.pdf` | Surat No. 470/3376/SJ ke 4 provinsi (Kaltara, Sumsel, Sulut, Papua Barat) ttg percepatan penyusunan GDPK Provinsi | [PDF](https://drive.google.com/file/d/1aw0kIowXaunmBx66zkNHoLCUfgWrU2CZ/view?usp=drivesdk) |
| 3 | `Pendataan Usaha (gubernur dan Bupati).pdf` | Surat Mendagri No. 440/2973/SJ (23 Apr 2020) meminta Gubernur/Bupati/Wali Kota mendata pelaku usaha ultra mikro terdampak pandemi Covid-19 | [PDF](https://drive.google.com/file/d/1QCbSew4NtH0t0v8Lc4E6sXYMI7zUk_qL/view?usp=drivesdk) |
| 4 | `RPJPD PROVINSI KABKOTA PILKADA SERENTAK TAHUN 2020 STEMPEL.pdf` | Surat Mendagri ke Ketua KPU RI (1 Jul 2020) ttg penyampaian dokumen RPJPD Provinsi/Kab-Kota bagi calon kepala daerah pada Pilkada Serentak 2020 | [PDF](https://drive.google.com/file/d/13ZEEWNx_mZ3_GHWbHXULwZG50wrj6kL7/view?usp=drivesdk) |
| 5 | `Ralat Implementasi SIPD.pdf` | Surat Ralat SE Mendagri No. 130/850/SJ (mengoreksi SE No. 130/736/SJ) terkait dasar hukum dan petunjuk teknis akses portal SIPD | [PDF](https://drive.google.com/file/d/1dyx-PiAS-S68GpHzSyth7RgW1QLgFHtt/view?usp=drivesdk) |
| 6 | `Surat Dukungan PON XX Bupati Walikota Cap.pdf` | Surat Mendagri No. 426.3/2326/SJ kepada Bupati/Wali Kota ttg dukungan persiapan penyelenggaraan PON XX 2020 di Provinsi Papua | [PDF](https://drive.google.com/file/d/1lBUV0evIkSrmsNgXacl3AoPtYfTQ2Pw-/view?usp=drivesdk) |
| 7 | `Surat Dukungan PON XX Gubernur Cap.pdf` | Surat Mendagri No. 426.3/2326/SJ kepada Gubernur ttg dukungan persiapan penyelenggaraan PON XX 2020 di Provinsi Papua | [PDF](https://drive.google.com/file/d/18gwGWtQrMGAvTcBFp1a0Rq1HN3YQNc47/view?usp=drivesdk) |
| 8 | `Surat Ke Daerah rembuk stunting.pdf` | Surat Kemendagri No. 440/2159 (26 Mei 2020) ttg petunjuk teknis tata cara pelaksanaan Rembuk Stunting secara daring selama masa pandemi | [PDF](https://drive.google.com/file/d/1kvc_RTOpKoBnY1KSF2qXiG083DCm10Tq/view?usp=drivesdk) |
| 9 | `Surat MDN Tindak Lanjut Percepatan Penetapan Perda RTRW dan RDTR OSS.pdf` | Surat Mendagri No. 103.34/1077 (24 Apr 2020) ttg percepatan penetapan Perda RTRW dan RDTR di kab/kota prioritas untuk integrasi OSS | [PDF](https://drive.google.com/file/d/1OdyB0dkxsXWV_SXlIVQWnX5WkoIRdFNW/view?usp=drivesdk) |
| 10 | `Surat Menteri Gernas BBI.pdf` | SE Mendagri No. 500/6144/SJ (11 Nov 2020) penegasan Gerakan Nasional Bangga Buatan Indonesia dan kampanye ketahanan pangan #MakananKangenan | [PDF](https://drive.google.com/file/d/1LunvkS8l-yf5jtYfzgGBhEbkAXGn7o0B/view?usp=drivesdk) |
| 11 | `Surat Penangguhan Sementara Program Bangda-Unicef 2020.pdf` | Surat Ditjen Bina Bangda No. 785/SD.I-DO.IV/III/2020 (18 Mar 2020) ttg penangguhan sementara program kemitraan RI–UNICEF di 11 provinsi akibat Covid-19 | [PDF](https://drive.google.com/file/d/1ZscZngk0cztP-cocQkqXh0wuRNiLtOLI/view?usp=drivesdk) |
| 12 | `Surat Penyusunan Dokumen sipd.pdf` | Surat Mendagri No. 050/3297/SJ (29 Mei 2020) ttg tata cara penyusunan dokumen rencana kerja pemerintah daerah melalui SIPD | [PDF](https://drive.google.com/file/d/1VEUXrzlZ2TECt80iomeOR2Phzx8AQecR/view?usp=drivesdk) |
| 13 | `dukungan perkembangan kehutanan sosial bupat walikota.pdf` | Surat Mendagri ttg dukungan percepatan program Perhutanan Sosial di daerah kepada Bupati/Wali Kota | [PDF](https://drive.google.com/file/d/1kjqDukZc-PW1Y9ggguBfd_wwliIrmH_f/view?usp=drivesdk) |
| 14 | `dukungan perkembangan kehutanan sosial gubernur.pdf` | Surat Mendagri ttg dukungan percepatan program Perhutanan Sosial di daerah kepada Gubernur | [PDF](https://drive.google.com/file/d/1WRUbQsACe30HtQc3dLJgs4z5mwwAt5A4/view?usp=drivesdk) |
| 15 | `penyusunan dokren pembangunan 2021 .pdf` | Surat Mendagri No. 050/3297/SJ ttg pedoman penyusunan dokumen rencana pembangunan daerah (Dokrenda) TA 2021 melalui SIPD | [PDF](https://drive.google.com/file/d/192V7Q1mMc4Sm5Bfqdr1M64NRou7R_AxS/view?usp=drivesdk) |
| 16 | `tim satgas percepatan pelaksanaan berusaha.pdf` | Surat Mendagri No. 500/1328/SJ ttg pembentukan dan optimalisasi Tim Satgas Percepatan Pelaksanaan Berusaha di kabupaten/kota | [PDF](https://drive.google.com/file/d/1gBuqp6d3V0sKYHCt0CnxUnI4QwT54FIC/view?usp=drivesdk) |

### Tahun 2021 (2 Berkas)

| No | Nama Berkas | Intisari / Pokok Substansi | Tautan Berkas |
| :-: | :--- | :--- | :-: |
| 1 | `Surat Mendagri - Penyediaan dan Penyaluran BLT untuk KPM Kemiskinan Ekstrem TA 2021.pdf` | Surat Mendagri ttg penyediaan dan percepatan penyaluran BLT bagi KPM kemiskinan ekstrem TA 2021 di 35 kab/kota percontohan | [PDF](https://drive.google.com/file/d/1G0ihAph1PTjtmkNOPiLiyCtW5_I5KQHo/view?usp=drivesdk) |
| 2 | `gbn_2.pdf` | SE Mendagri No. 003/4245/SJ (6 Agu 2021) ttg fasilitasi penyelenggaraan Gelar Buah Nusantara ke-6 Tahun 2021 mendukung Gernas BBI | [PDF](https://drive.google.com/file/d/1s-43kuwItO_tDavJircgA-fcYSJZSaH8/view?usp=drivesdk) |

### Tahun 2022 (2 Berkas)

| No | Nama Berkas | Intisari / Pokok Substansi | Tautan Berkas |
| :-: | :--- | :--- | :-: |
| 1 | `27 SURAT MDN 470 7446 TTG PEMUKTAHIRAN PENDATAAN KELUARGA 2022 1 SEPT 2022.pdf` | SE Kemendagri No. 470/7446/Bangda ttg pelaksanaan Pemutakhiran Pendataan Keluarga Tahun 2022 untuk integrasi data stunting dan kemiskinan ekstrem | [PDF](https://drive.google.com/file/d/1SKOV7D75s3kjYKs0Ves3wPbgHIQhmxGP/view?usp=drivesdk) |
| 2 | `28  SE 510 5896 DUKUNGAN PERCEPATAN PROGRAM NASIONAL BASIS DATA TUNGGAL KOPERASI DAN UMKM TAHUN (1).pdf` | SE Kemendagri No. 510/5896/Bangda (3 Agu 2022) ttg percepatan pengumpulan data lengkap Koperasi & UMKM sebagai basis data tunggal nasional | [PDF](https://drive.google.com/file/d/1mbewwIC0jWr8kBQUVsJuWcomkaabQklW/view?usp=drivesdk) |

### Tahun 2025 (1 Berkas)

| No | Nama Berkas | Intisari / Pokok Substansi | Tautan Berkas |
| :-: | :--- | :--- | :-: |
| 1 | `SRIKANNDI - SURAT UCJ KE GUB SELURUH INDONESIA.pdf` | Surat Resmi Kemendagri via Srikandi kepada Gubernur se-Indonesia ttg percepatan Universal Coverage Jamsostek (UCJ) bagi pekerja rentan daerah | [PDF](https://drive.google.com/file/d/10C5A6GGj4HpnxRJa9eNECTeYaMmcQSN8/view?usp=drivesdk) |

### Tahun 2026 (34 Berkas)

| No | Nama Berkas | Intisari / Pokok Substansi | Tautan Berkas |
| :-: | :--- | :--- | :-: |
| 1 | `ESIGN  Surat DJ - Permohonan Rekomendasi Pelaksanaan Bantuan P.pdf` | Surat Ditjen Bina Bangda ttg Permohonan Rekomendasi Pelaksanaan Bantuan Program Pembangunan | [PDF](https://drive.google.com/file/d/1efJJ7pHxGKgH-8839Q0ZcCuush2DlwnQ/view?usp=drivesdk) |
| 2 | `Esign Final Surat Dirjen ke Bupati - 11 TTIS.pdf` | Surat Ditjen Bina Bangda kepada Bupati terkait 11 Lokasi Target Tempat Tinggal & Infrastruktur Strategis (TTIS) | [PDF](https://drive.google.com/file/d/1pVuFRAUiFrd-Ut0DuNYxmACEfVzKF7ow/view?usp=drivesdk) |
| 3 | `Esign Surat DJ - Tanggapan Bupati Sikka Rumah Terkasih_preview.pdf` | Tanggapan Ditjen Bina Bangda kepada Bupati Sikka ttg Fasilitasi Layanan Kesejahteraan Sosial Yayasan Peduli Kasih/Rumah Terkasih | [PDF](https://drive.google.com/file/d/1X5bovPfqUa4qguYd_tQNnbhRvzXbFHaP/view?usp=drivesdk) |
| 4 | `Esign Surat konfirmasi penanggung jawaban PSN.pdf` | Surat Konfirmasi Penetapan Pejabat Penanggung Jawab Pelaksanaan Proyek Strategis Nasional (PSN) di Daerah | [PDF](https://drive.google.com/file/d/1zl9SKxBMhOP_J34nzd1gHHuqtZ4mWKI5/view?usp=drivesdk) |
| 5 | `SRIKANDI_Surat BPJS TK - HASIL MONEV UCJ_NOVEMBER-DESEMBER 2025.pdf` | Penyampaian Laporan Hasil Monitoring dan Evaluasi Universal Coverage Jamsostek (UCJ) Periode Nov-Des 2025 | [PDF](https://drive.google.com/file/d/16LIcDNa3pZgC4svKNS4ngho9FSbPKtJ9/view?usp=drivesdk) |
| 6 | `SURAT KE DAERAH PENILAIAN STBM 26_preview.pdf` | Surat ke Pemerintah Daerah terkait Pelaksanaan Penilaian Sanitasi Total Berbasis Masyarakat (STBM) Berkelanjutan 2026 | [PDF](https://drive.google.com/file/d/1Erm7vwtLlLd1zmd_kk_9eED1jAT1xKU8/view?usp=drivesdk) |
| 7 | `SURAT KEMENDAGRI HAL DUKUNGAN PELAKSANAAN IMUNISASI.pdf` | Surat Edaran Kemendagri terkait Dukungan dan Penganggaran Program Pekan Imunisasi Nasional di Daerah | [PDF](https://drive.google.com/file/d/1vR0US0pGlT5wL8rjmLwRLulVS069LBYa/view?usp=drivesdk) |
| 8 | `SURAT PELAKSANAAN GERMAS TAHUN 2025.pdf` | Surat Pedoman Pelaksanaan dan Pembudayaan Gerakan Masyarakat Hidup Sehat (Germas) di Tingkat Daerah | [PDF](https://drive.google.com/file/d/11uJs_QNLgX2wJfd6xgEmvwZTh86TRFYd/view?usp=drivesdk) |
| 9 | `Surat Hasil Konsultasi Evaluasi Rancangan Qanun RTRW Kab Aceh Utara.pdf` | Surat Hasil Konsultasi Evaluasi Rancangan Qanun Rencana Tata Ruang Wilayah (RTRW) Kabupaten Aceh Utara | [PDF](https://drive.google.com/file/d/1yEOPsVuZePGcGVTrLWxFN8p4r2160K69/view?usp=drivesdk) |
| 10 | `Surat Hasil Konsultasi Evaluasi Rancangan Qanun RTRW Kabupaten Bireuen.pdf` | Surat Hasil Konsultasi Evaluasi Rancangan Qanun Rencana Tata Ruang Wilayah (RTRW) Kabupaten Bireuen | [PDF](https://drive.google.com/file/d/1eWPXsiVAzCHehzJOhWuOudoW7qkOp-mr/view?usp=drivesdk) |
| 11 | `Surat Hasil Konsultasi Evaluasi Raperda RTRW Kab Barito Kuala.pdf` | Surat Hasil Konsultasi Evaluasi Raperda RTRW Kabupaten Barito Kuala | [PDF](https://drive.google.com/file/d/1G-G4pDesWlrDAM2hdeLaPU6oFwIMKpLA/view?usp=drivesdk) |
| 12 | `Surat Hasil Konsultasi Evaluasi Raperda RTRW Kab Dairi esign.pdf` | Surat Hasil Konsultasi Evaluasi Raperda RTRW Kabupaten Dairi | [PDF](https://drive.google.com/file/d/1DaxcaUN1wWyl4L4oAYcEIUnHcJltufIY/view?usp=drivesdk) |
| 13 | `Surat Hasil Konsultasi Evaluasi Raperda RTRW Kab Gresik.pdf` | Surat Hasil Konsultasi Evaluasi Raperda RTRW Kabupaten Gresik | [PDF](https://drive.google.com/file/d/1h1k5JXPVwoWshI1EtCIctT0t5WsueSNP/view?usp=drivesdk) |
| 14 | `Surat Hasil Konsultasi Evaluasi Raperda RTRW Kab Kepulauan Selayar.pdf` | Surat Hasil Konsultasi Evaluasi Raperda RTRW Kabupaten Kepulauan Selayar | [PDF](https://drive.google.com/file/d/1vkFFWGpqVyDakidET1moyYzXqFr-59yo/view?usp=drivesdk) |
| 15 | `Surat Hasil Konsultasi Evaluasi Raperda RTRW Kab Tana Toraja.pdf` | Surat Hasil Konsultasi Evaluasi Raperda RTRW Kabupaten Tana Toraja | [PDF](https://drive.google.com/file/d/1JG4kj2JEKmTEPVzTSw0HNl9DI93qkuh6/view?usp=drivesdk) |
| 16 | `Surat Hasil Konsultasi Evaluasi Raperda RTRW Kabupaten Banggai Laut.pdf` | Surat Hasil Konsultasi Evaluasi Raperda RTRW Kabupaten Banggai Laut | [PDF](https://drive.google.com/file/d/1wBOSZMqK-2X6OA2VyOAE8ZjEQnoYCAJl/view?usp=drivesdk) |
| 17 | `Surat Hasil Konsultasi Evaluasi Raperda RTRW Kabupaten Hulu Sungai Utara.pdf` | Surat Hasil Konsultasi Evaluasi Raperda RTRW Kabupaten Hulu Sungai Utara | [PDF](https://drive.google.com/file/d/1O0Miq5pPSOIIqn_uVIzLdllL0JhpS60c/view?usp=drivesdk) |
| 18 | `Surat Hasil Konsultasi Evaluasi Raperda RTRW Kabupaten Purwakarta.pdf` | Surat Hasil Konsultasi Evaluasi Raperda RTRW Kabupaten Purwakarta | [PDF](https://drive.google.com/file/d/15sN1pYCWnt1Z34RIdOZSdq22yngYJM92/view?usp=drivesdk) |
| 19 | `Surat Hasil Konsultasi Evaluasi Raperda RTRW Kabupaten Solok Selatan.pdf` | Surat Hasil Konsultasi Evaluasi Raperda RTRW Kabupaten Solok Selatan | [PDF](https://drive.google.com/file/d/18EsDsGuB7SnuB7AihSCuFYCLiSzliJjw/view?usp=drivesdk) |
| 20 | `Surat Hasil Konsultasi Evaluasi Raperda RTRW Kota Jayapura.pdf` | Surat Hasil Konsultasi Evaluasi Raperda RTRW Kota Jayapura | [PDF](https://drive.google.com/file/d/1XQ375sECl1d_MFHELbGaYcF2GgVJmh-Z/view?usp=drivesdk) |
| 21 | `Surat Hasil konsultasi Evaluasi Raperda RTRW Kota Tual.pdf` | Surat Hasil Konsultasi Evaluasi Raperda RTRW Kota Tual | [PDF](https://drive.google.com/file/d/1lDn7LeaK36m22EoP3LMnglIBwDAsiVjr/view?usp=drivesdk) |
| 22 | `Surat Mendagri (SE) ke daerah Perdagangan Antarpulau Barang.pdf` | Surat Edaran Mendagri terkait Tata Kelola dan Pengawasan Perdagangan Antarpulau Komoditas Barang Kebutuhan Pokok | [PDF](https://drive.google.com/file/d/1YhrPzLSAcAfzbNoTiYUqZxUBv1fv_SQS/view?usp=drivesdk) |
| 23 | `Surat Mobilisasi_Bantek TePIS NUFReP_Ke_bupatiwalkot.pdf` | Mobilisasi Bantuan Teknis TePIS Proyek Ketangguhan Banjir Perkotaan Nasional (NUFReP) kepada Bupati/Wali Kota | [PDF](https://drive.google.com/file/d/1FOvOoByGOM8eMRpqAcC21Jo-eGuHbi9u/view?usp=drivesdk) |
| 24 | `Surat PENYAMPAIAN RPKD 2025-2029 DAN PROGRESS DTSEN DI DAERAH1.pdf` | Penyampaian Rencana Aksi RPKD 2025-2029 dan Pelaporan Progres Pemanfaatan Data Tunggal Sosial Ekonomi Nasional (DTSEN) | [PDF](https://drive.google.com/file/d/16hkX5nErZPJl3-j48gbuiQY4bkex1CAR/view?usp=drivesdk) |
| 25 | `Surat Pembentukan TPA dan Pembinaan Penyelenggaraan TAMASYA.pdf` | SE Kemendagri No. 400.9.7/5659/Bangda ttg Pembentukan Tempat Penitipan Anak (TPA) & Pembinaan Taman Asuh Sayang Anak (TAMASYA) | [PDF](https://drive.google.com/file/d/13AG34r2NLnB40we9u5BgTaRpgflOFL_c/view?usp=drivesdk) |
| 26 | `Surat Pembentukan Tim Koordinasi program Ketangguhan Banjir Perkotaan pada Lokasi NUFReP.pdf` | Pembentukan Tim Koordinasi Program Ketangguhan Banjir Perkotaan (National Urban Flood Resilience Project / NUFReP) | [PDF](https://drive.google.com/file/d/15_sSZpGROmAMri4v6LRMlklAvTKexvU4/view?usp=drivesdk) |
| 27 | `Surat Pendataan Daycare revisi bersih.pdf` | Pendataan dan Pemetaan Fasilitas Tempat Pengasuhan Anak / Daycare di Instansi Pemerintah Daerah | [PDF](https://drive.google.com/file/d/1EP9kFqw4KGv4rX_f4kcWIw9FjIpu6d_Q/view?usp=drivesdk) |
| 28 | `Surat Penggunaan Data Tunggal Sosial Ekonomi Nasional-rev2_preview.pdf` | Penggunaan dan Pemanfaatan DTSEN sebagai Basis Data Tunggal Intervensi Program Pembangunan dan Bansos Daerah | [PDF](https://drive.google.com/file/d/1h30MfKjJ-ESKD2M5lquptjm483yMFiSg/view?usp=drivesdk) |
| 29 | `Surat Progress Permintaan DTSEN.pdf` | Surat Pemutakhiran Status dan Rekap Permintaan Hak Akses Data Tunggal Sosial Ekonomi Nasional (DTSEN) Daerah | [PDF](https://drive.google.com/file/d/1PdBmfAEQPjITabafjW_nuv6m5nFFNLLH/view?usp=drivesdk) |
| 30 | `Surat Tinjut Hasil Rakortekrenbang Urusan Tenaga Kerja - Gubernur.pdf` | Tindak Lanjut Hasil Rakortekrenbang Urusan Ketenagakerjaan kepada Para Gubernur | [PDF](https://drive.google.com/file/d/1DNsp5JbUe0pbSnM_6Oiw24fXLD3GhRhT/view?usp=drivesdk) |
| 31 | `Surat Tinjut Hasil Rakortekrenbang Urusan Tenaga Kerja - KL.pdf` | Tindak Lanjut Hasil Rakortekrenbang Urusan Ketenagakerjaan kepada Kementerian/Lembaga Terkait | [PDF](https://drive.google.com/file/d/1y5Im4nU16ihTpnNN3NlN_4IcUe4Qx1p_/view?usp=drivesdk) |
| 32 | `Surat Tinjut Hasil Rakortekrenbang Urusan Transmigrasi - Gubernur.pdf` | Tindak Lanjut Hasil Rakortekrenbang Urusan Ketransmigrasian kepada Para Gubernur | [PDF](https://drive.google.com/file/d/1pNAvf8vpwyrlp17f05Mq3YSEHJLD4ism/view?usp=drivesdk) |
| 33 | `Surat Tinjut Hasil Rakortekrenbang Urusan Transmigrasi - KL.pdf` | Tindak Lanjut Hasil Rakortekrenbang Urusan Ketransmigrasian kepada Kementerian/Lembaga Terkait | [PDF](https://drive.google.com/file/d/1FtMcHdOvhLu5xO9y-FROCbEtBUAEmWx9/view?usp=drivesdk) |
| 34 | `SuratDirjenkeDeputiIIIKSPRev2 (1).pdf` | Surat Direktur Jenderal Bina Pembangunan Daerah kepada Deputi III Kantor Staf Presiden (KSP) RI | [PDF](https://drive.google.com/file/d/1PElAVl8kkndFUrZt9m96ZWrZAaCjVCUx/view?usp=drivesdk) |

## Struktur Folder dan Dokumen (Indeks GDrive)

Berikut adalah peta lengkap folder dan file (indeks) yang ada di dalam Google Drive ini:

<details>
<summary><b>Klik untuk melihat Struktur Lengkap</b></summary>

```text
Dokumentasi Produk Hukum dan Kebijakan
├── INMENDAGRI
│   ├── 2018
│   │   └── maret 2018 stunting.pdf
│   ├── 2020
│   │   ├── Inmendagri 2 2020.pdf
│   │   └── inmendagri 6 2020 penegakan protokol.pdf
│   ├── 2021
│   │   ├── INMENDAGRI 70 2021
│   │   └── INMENDAGRI NO 33 THN 2021 TENTANG PENGELOLAAN LIMBAH MEDIS COVID 19.pdf
│   ├── 2025
│   │   ├── INMENDAGRI  2 TAHUN 2025.pdf
│   │   ├── INMENDAGRI NO 1 TAHUN 2025.pdf
│   │   └── SALINAN INMENDAGRI NO 1 TAHUN 2025.pdf
│   ├── INMENDAGRI  2 TAHUN 2025.pdf
│   ├── INSTRUKSI MENDAGRI 2018
│   ├── SALINAN INMENDAGRI NO 1 TAHUN 2025.pdf
│   └── SALINAN RPJMD PAPUA.pdf
├── KEPMENDAGRI
│   ├── 2009
│   │   └── jateng
│   │       └── P_JATENG_6_2010.pdf
│   ├── 2010
│   │   └── gorontalo
│   │       ├── P_GORONTALO_1_2008.doc
│   │       └── P_GORONTALO_4_2011.docx
│   ├── 2012
│   │   └── rtrw
│   │       └── sumbar
│   │           └── P_SUMBAR_13_2012.rtf
│   ├── 2017
│   │   ├── RPIP
│   │   ├── RPJMD
│   │   │   ├── SALINAN LAMPUNG
│   │   │   │   └── RPJMD PROV LAMPUNG 2021.pdf
│   │   │   ├── SALINAN RPJMD GORONTALO
│   │   │   │   └── SALINAN KEPMEN  RPJMD GORONTALO Nov 2017.pdf
│   │   │   ├── SALINAN RPJMD KALBAR
│   │   │   │   └── SALINAN KEPMEN RPJMD KALBAR 19 okt 2017.pdf
│   │   │   ├── SALINAN RPJMD KALSEL
│   │   │   │   ├── RPJMD KalSel.rar
│   │   │   │   └── rerpjmdperubahankalsel.zip
│   │   │   ├── SALINAN RPJMD SULBAR
│   │   │   │   └── SALINAN KEPMEN EVALUASI RPJMD SULBAR 28 nov 2017.pdf
│   │   │   ├── SALINAN SULTENG
│   │   │   │   └── RPJMD SULTENG 2021.PDF
│   │   │   └── salinan RPJMD SULSEL
│   │   │       ├── SALINAN KEPMEN EVALUASI RPJMD SULSEL  2017.pdf
│   │   │       └── Salinan Permendagri RPJMD SULAWESI SELATAN 2018 - 2023.pdf
│   │   ├── RPJPD
│   │   ├── RTRW
│   │   │   └── RTRW KALIMANTAN UTARA
│   │   │       └── PERDA-01-2017.pdf
│   │   ├── RZWP3K
│   │   │   ├── RZWP3K SULAWESI BARAT
│   │   │   │   └── Kepmendagri RZWP3K Prov Sulbar 2017-2037.pdf
│   │   │   └── RZWP3K SULAWESI TENGAH
│   │   │       └── Kepmendagri RZWP3K Prov Sulteng 2017.pdf
│   │   └── KEPMEN 2017
│   ├── 2018
│   │   ├── RPJMD
│   │   │   ├── SALINAN RPJMD DIY
│   │   │   │   └── SK mendagri RPJMD DIY 2017-2022.pdf
│   │   │   ├── SALINAN RPJMD DKI
│   │   │   │   └── SK Mendagri RPJMD DKI Jakarta 2017-2022.pdf
│   │   │   ├── SALINAN RPJMD JAMBI
│   │   │   │   ├── RZWP3K PROV JAMBI
│   │   │   │   └── Kepmendagri  PERUBAHAN RPJMD Prov Jambi 2016-2021.pdf
│   │   │   ├── SALINAN RPJMD KALTARA
│   │   │   │   ├── Lampiran SK Mendagri Kaltra 2016-2021 OKE.docx
│   │   │   │   ├── Lampiran SK Mendagri Kaltra 2016-2021 OKE.pdf
│   │   │   │   ├── RPJMD Kaltara 2016-2021_Edit Biro Hukum.pdf
│   │   │   │   └── RPJMD Kaltara 2016-2021_Edit Biro Hukum.rtf
│   │   │   ├── SALINAN RPJMD KALTARA
│   │   │   ├── SALINAN RPJMD KALTIM
│   │   │   │   └── SALINAN KEPMEN RPJMD-P KALTIM.2018.pdf
│   │   │   ├── SALINAN RPJMD KEPRI
│   │   │   │   └── Kepmendagri Prov Kepri 2016-2021.pdf
│   │   │   ├── SALINAN RPJMD NTB
│   │   │   │   ├── Batang Tubuh-Kepmendagri Hasil Evaluasi Ranperda RPJMD NTB 2018-2023.docx
│   │   │   │   ├── Lampiran-Kepmendagri Hasil Evaluasi Ranperda RPJMD NTB 2018-2023.docx
│   │   │   │   └── Ranperda RPJMD Provinsi NTB 2018-2023.pdf
│   │   │   ├── SALINAN RPJMD RIAU
│   │   │   │   └── SK Kepmendagri RPJMD Prov Riau 2018.pdf
│   │   │   ├── SALINAN RPJMD SULUT
│   │   │   │   └── SALINAN KEPMEN RPJMD-P  SULUT.2018.pdf
│   │   │   └── SALINAN RPJMD SUMATERA BARAT
│   │   │       └── Kepemendagri Prov Sumbar 2018.pdf
│   │   ├── RPJPD
│   │   │   └── SALINAN RPJPD RIAU
│   │   ├── RZWP3K
│   │   │   ├── DIY, KALBAR, JABAR
│   │   │   ├── RZWP3K DIY
│   │   │   │   └── RZWP3K DIY.pdf
│   │   │   ├── RZWP3K GORONTALO
│   │   │   │   └── Kepmendagri RZWP3K Prov Gorontalo 2018.pdf
│   │   │   ├── RZWP3K JABAR
│   │   │   │   └── RZWP3K JABAR.pdf
│   │   │   ├── RZWP3K JATENG
│   │   │   │   ├── Kepmendagri RZWP3K Prov Jateng 2018-2038.pdf
│   │   │   │   └── RZWP3K Prov Jateng 2018.pdf
│   │   │   ├── RZWP3K JATIM
│   │   │   │   ├── Kepmendagri RZWP3K Prov Jatim 2018.pdf
│   │   │   │   └── SALINAN KEPMEN RZWP3K JATIM LENGKAP.docx
│   │   │   ├── RZWP3K KALBAR
│   │   │   │   └── RZWP3K  KALBAR.pdf
│   │   │   ├── RZWP3K KALSEL
│   │   │   │   ├── Kepmendagri RZWP3K Prov Kalsel 2018-2038.pdf
│   │   │   │   └── SALINAN KEPMEN RZWP3K KALSEL LENGKAP.docx
│   │   │   ├── RZWP3K KALTARA
│   │   │   │   ├── Kepmendagri RZWP3K Prov Kaltara 2018-2038.pdf
│   │   │   │   └── SALINAN KEPMEN RZWP3K KALTARA.docx
│   │   │   ├── RZWP3K KALTENG
│   │   │   │   ├── Kepmendagri RZWP3K Prov Kalteng 2018-2038.pdf
│   │   │   │   └── Srt Sekda Prov Kalteng 20 Des 2018.pdf
│   │   │   ├── RZWP3K MALUKU
│   │   │   │   ├── Kepmendagri RZWP3K Prov Maluku 2018-2038.pdf
│   │   │   │   └── SALINAN KEPMEN RZWP3K MALUKU LENGKAP.docx
│   │   │   ├── RZWP3K MALUKU UTARA
│   │   │   │   └── Kepmendagri RZWP3K Prov Maluku Utara 2018-2038.pdf
│   │   │   ├── RZWP3K PROV LAMPUNG
│   │   │   │   ├── Kepmendagri RZWP3K Prov Lampung 2017-2037.pdf
│   │   │   │   └── SALINAN KEPMEN RZWP3K LAMPUNG LENGKAP.pdf
│   │   │   ├── RZWP3K SULTRA
│   │   │   │   └── Kepmendagri RZWP3K Prov Sultra 2018.pdf
│   │   │   ├── RZWP3K SUMBAR
│   │   │   │   ├── Kepmendagri RZWP3K Prov Sumbar 2017-2037.pdf
│   │   │   │   └── SALINAN KEPMEN  RZWP3K SUMBAR LENGKAP.docx
│   │   │   ├──  RZWP3K KALBAR (2018).pdf
│   │   │   ├── RZWP3K  KALTENG (2018).pdf
│   │   │   └── RZWP3K JABAR (2018).pdf
│   │   └── KEPMEN 2018
│   ├── 2019
│   │   ├── RPIP
│   │   │   ├── RPIP BENGKULU
│   │   │   │   ├── BT KEPMEN BENGKULU.pdf
│   │   │   │   ├── BT KEPMEN.doc
│   │   │   │   ├── BT KEPMEN.docx
│   │   │   │   ├── LAMP KEPMEN BENGKULU.pdf
│   │   │   │   ├── LAMP KEPMEN.doc
│   │   │   │   ├── LAMP KEPMEN.docx
│   │   │   │   └── RPIP BENGKULU LENGKAP.pdf
│   │   │   ├── RPIP DIY
│   │   │   │   ├── BT KEPMEN DIY.pdf
│   │   │   │   ├── BT KEPMEN.docx
│   │   │   │   ├── KEPMEN DIY LENGKAP.pdf
│   │   │   │   ├── LAMP KEPMEN DIY.pdf
│   │   │   │   └── LAMP KEPMEN.docx
│   │   │   ├── RPIP JATIM
│   │   │   │   ├── BARCODE_KEPMEN_EVALUASI_RPIP_JATIM_BT_060219.doc
│   │   │   │   ├── BARCODE_KEPMEN_EVALUASI_RPIP_JATIM_LMP_060219.doc
│   │   │   │   ├── BT RPIP JATIM.pdf
│   │   │   │   ├── KEPMEN_EVALUASI_RPIP_JATIM_BT_060219.doc
│   │   │   │   ├── KEPMEN_EVALUASI_RPIP_JATIM_LMP_060219.doc
│   │   │   │   ├── LAMPIRAN RPIP JATIM.pdf
│   │   │   │   └── RPIP JATIM LENGKAP.pdf
│   │   │   ├── RPIP KALTIM
│   │   │   │   ├── RPIP
│   │   │   │   │   └── RPIP KALTIM.pdf
│   │   │   │   ├── Lampiran evaluasi RPIP Kaltim 13 November 2019.doc
│   │   │   │   └── RPIP KALTIM.rtf
│   │   │   └── RPIP SULTRA
│   │   │       ├── RPIP SULTRA
│   │   │       │   ├── Kepmen EVALUASI RPIP Sultra.docx
│   │   │       │   ├── Kepmen EVALUASI RPIP Sultra.pdf
│   │   │       │   ├── Lampiran evaluasi RPIP Sultra rev 25 Oktober.doc
│   │   │       │   └── Lampiran evaluasi RPIP Sultra rev 25 Oktober.pdf
│   │   │       ├── Kepmen EVALUASI RPIP Sultra lengkap.pdf
│   │   │       ├── Kepmen EVALUASI RPIP Sultra.docx
│   │   │       ├── Kepmen EVALUASI RPIP Sultra.pdf
│   │   │       ├── Kepmen EVALUASI RPIP Sultra.rtf
│   │   │       └── Lampiran evaluasi RPIP Sultra rev 25 Oktober.pdf
│   │   ├── RPJMD
│   │   │   ├── SALINAN KALSEL
│   │   │   │   └── Kepmen Evaluasi RPJMD-P Kalsel 2016-2021.pdf
│   │   │   ├── SALINAN RPJMD ACEH
│   │   │   │   └── SK Mendagri RPJMD Konun Aceh 2017-2022.pdf
│   │   │   ├── SALINAN RPJMD MALUKU
│   │   │   │   ├── LAMPIRAN RPJMD MALUKU.docx
│   │   │   │   ├── LAMPIRAN RPJMD MALUKU.pdf
│   │   │   │   ├── SALINAN RPJMD MALUKU.pdf
│   │   │   │   └── SALINAN RPJMD MALUKU.rtf
│   │   │   ├── Salinan RPJMD BALI
│   │   │   │   └── Salinan Kepmendagri RPJMD SEMESTA BERENCANA BALI 2005 - 2025.pdf
│   │   │   ├── Salinan RPJMD BANTEN
│   │   │   │   ├── BT KEPMEN.doc
│   │   │   │   ├── LAMP KEPMEN.doc
│   │   │   │   ├── Salinan BT KEPMEN.doc
│   │   │   │   ├── Salinan BT KEPMEN.pdf
│   │   │   │   ├── salinan LAMP KEPMEN.doc
│   │   │   │   └── salinan LAMP KEPMEN.pdf
│   │   │   ├── Salinan RPJMD JABAR
│   │   │   │   ├── RPJMD JABAR DAN LAMPIRAN 2018 - 2023.pdf
│   │   │   │   ├── RPJMD JABAR LAMPIRAN.pdf
│   │   │   │   └── RPJMD JABAR.pdf
│   │   │   ├── Salinan RPJMD JATENG
│   │   │   │   └── Salinan Permendagri RPJMD JAWA TENGAH 2018 - 2023.pdf
│   │   │   ├── Salinan RPJMD JATIM
│   │   │   │   ├── BT KEPMEN[802] oke.docx
│   │   │   │   ├── Kepmendagri RPJMD Prov Jatim 2019.pdf
│   │   │   │   ├── LAMP KEPMEN[803].docx
│   │   │   │   ├── RPJMD JATIM PROGRES.pdf
│   │   │   │   ├── RPJMD JATIM.pdf
│   │   │   │   ├── SALINAN RPJMD JATIM.docx
│   │   │   │   ├── SALINAN RPJMD JATIM.pdf
│   │   │   │   ├── ~$ KEPMEN[802].docx
│   │   │   │   └── ~$MP KEPMEN[803].docx
│   │   │   ├── Salinan RPJMD KALBAR
│   │   │   │   └── Salinan Kepmendagri RPJMD KALIMANTAN BARAT 2018 - 2023.pdf
│   │   │   ├── Salinan RPJMD LAMPUNG
│   │   │   │   ├── BT KEPMEN.docx
│   │   │   │   ├── LAMP KEPMEN.docx
│   │   │   │   ├── Salinan RPJMD LAMPUNG (1).pdf
│   │   │   │   └── Salinan RPJMD LAMPUNG.pdf
│   │   │   ├── Salinan RPJMD NTT
│   │   │   ├── Salinan RPJMD RIAU
│   │   │   │   ├── RPJMD RIAU 2019 lampiran.docx
│   │   │   │   ├── SALINAN RPJMD RIAU 2019 batang tubuh.pdf
│   │   │   │   ├── SALINAN RPJMD RIAU 2019 lampiran.pdf
│   │   │   │   └── SALINAN RPJMD RIAU 2019.docx
│   │   │   ├── Salinan RPJMD SULTRA
│   │   │   │   └── Salinan Kepmendagri RPJMD SULAWESI TENGGARA 2018-2023.pdf
│   │   │   ├── SALINAN RPJMD NTT LAMPIRAN.docx
│   │   │   └── SALINAN RPJMD NTT.rtf
│   │   ├── RPJPD
│   │   │   ├── RPJPD BALI
│   │   │   │   └── HASIL EVALUASI RPJPD SEMESTA BERENCANA PROVINSI BALI TAHUN 2005-2025.pdf
│   │   │   └── RPJPD JABAR
│   │   │       └── salinan kepmendagri RPJPD JAWA BARAT 2005 - 2025.pdf
│   │   ├── RTRW
│   │   │   ├── DIY
│   │   │   │   ├── BT EVALUASI RTRW DIY.docx
│   │   │   │   ├── BT EVALUASI RTRW DIY.pdf
│   │   │   │   ├── LAMPIRAN SK EVALUASI RTRWP DIY.docx
│   │   │   │   └── LAMPIRAN SK EVALUASI RTRWP DIY.pdf
│   │   │   ├── JATENG
│   │   │   │   ├── BT KEPMEN (1).doc
│   │   │   │   ├── BT RTRW JATENG.docx
│   │   │   │   ├── BT RTRW JATENG.pdf
│   │   │   │   ├── LAMP KEPMEN.doc
│   │   │   │   ├── LAMP RTRW JATENG.docx
│   │   │   │   └── LAMP RTRW JATENG.pdf
│   │   │   └── LAMPUNG
│   │   │       ├── BT LAMPUNG.docx
│   │   │       └── LAMP LAMPUNG.docx
│   │   ├── RZWP3K
│   │   │   ├── RZWP3K BENGKULU
│   │   │   │   ├── 02. KEPMENDAGRI RZWP3K BENGKULU.docx
│   │   │   │   ├── 03. LAMPIRAN RZWP3K BENGKULU.docx
│   │   │   │   ├── BT KEPMEN[2031].pdf
│   │   │   │   ├── LAMP KEPMEN[2032].pdf
│   │   │   │   └── RAPERDA RZWP-3-K Bengkulu.pdf
│   │   │   ├── RZWP3K JAMBI
│   │   │   │   ├── RZWP3K JAMBI
│   │   │   │   │   ├── BT KEPMEN.doc
│   │   │   │   │   ├── BT KEPMEN.pdf
│   │   │   │   │   ├── LAMP KEPMEN.doc
│   │   │   │   │   └── LAMP KEPMEN.pdf
│   │   │   │   └── rzwp3k jambi.pdf
│   │   │   ├── RZWP3K SULAWESI SELATAN
│   │   │   └── RZWP3K Sumut
│   │   │       ├── 01. Surat Permohonan Gubernur.pdf
│   │   │       ├── 02. Berita Acara Evaluasi RZWP3K Sumut.pdf
│   │   │       ├── 02. KEPMENDAGRI RZWP3K SUMUT.docx
│   │   │       └── 03. LAMPIRAN RZWP3K SUMUT.docx
│   │   └── omnibuslaw
│   ├── 2020
│   │   ├── RPIP
│   │   │   ├── kepmendagri RPIP BANTEN.pdf
│   │   │   └── salinan kepmendagri RPIP Bali 2020-2040.pdf
│   │   ├── RPJMD
│   │   │   ├── RPJMD Prov, NTT.pdf
│   │   │   ├── SALINAN PERUB RPJMD PROV KEP BABEL THN 2017-2022-OK.pdf
│   │   │   ├── SALINAN RPJMD BABEL.pdf
│   │   │   ├── SK Mendagri Salinan Sulbar 050-325 Tahun 2020 9 Mar 2020.pdf
│   │   │   ├── kepmendagri rpjmd SULBAR.pdf
│   │   │   ├── kepmendagri rpjmd babel.pdf
│   │   │   └── rpjmd malut.pdf
│   │   ├── RZWP3K
│   │   │   ├── RZWP3K ACEH
│   │   │   │   ├── BT KEPMEN (1).doc
│   │   │   │   ├── BT KEPMEN rzwp3k aceh.pdf
│   │   │   │   ├── LAMP KEPMEN rzwp3k aceh.pdf
│   │   │   │   ├── LAMP KEPMEN.docx
│   │   │   │   └── rzwp3k aceh lengkap.pdf
│   │   │   ├── BT KEPMEN.doc
│   │   │   └── LAMP KEPMEN.docx
│   │   ├── KEPMENDAGRI 440-506 Tahun 2020 Tentang Gugus Tugas Pencegahan dan Percepatan Penanganan COVID-19 di Lingkungan Kemendagri.pdf
│   │   ├── Kepmen Perubahan Prosun 2020.pdf
│   │   ├── Kepmen Prosun 2021.pdf
│   │   ├── SK Covid-19 2 Okt 20.pdf
│   │   ├── kepmendagri SK satgas monitoring ketahanan pangan.pdf
│   │   ├── kepmendagri TIM SPM.pdf
│   │   ├── kepmendagri exit strategi.pdf
│   │   └── kepmendagri tim satgas pangan daerah1.pdf
│   ├── 2021
│   │   ├── RPIP
│   │   │   ├── RPIP JAMBI.pdf
│   │   │   ├── RPIP NTB
│   │   │   └── RPIP SULBAR 2020_20210104152132.pdf
│   │   ├── RPJMD
│   │   │   ├── KEPMEN RPJMD SUMATERA BARAT.pdf
│   │   │   ├── Kepmendagri RPJMD Kalimantan Tengah 2021-2026.pdf
│   │   │   ├── Kepmendagri RPJMD Kalimantan Tengah 2021-2026.pdf
│   │   │   ├── PROV SUMUT.pdf
│   │   │   ├── RPJMD JATIM 0504091 Tahun 2021 tentang Evaluasi Raperda Prov Jatim ttg Perubahan atas Perda No 7 Th 2011.pdf
│   │   │   ├── RPJMD KALTARA 188.42-3977 TAHUN 2021 Kaltara.pdf
│   │   │   ├── RPJMD KEP RIAU TAHUN 2021-2026.pdf
│   │   │   ├── RPJMD Kalbar 2018-2023.pdf
│   │   │   ├── RPJMD Perubahan Prov Jabar 2021.pdf
│   │   │   ├── RPJMD Prov NTB 2019-2023.pdf
│   │   │   ├── RPJMD Prov Sulsel 2018-2023.pdf
│   │   │   ├── RPJMD Prov, NTT.pdf
│   │   │   ├── RPJMD SULUT 188.42-3976 TAHUN 2021 Sultra.pdf
│   │   │   ├── SALINAN KEPMENDAGRI RPJMD PROVINSI BENGKULU TAHUN 2021-2026 1.pdf
│   │   │   └── Sumsel.pdf
│   │   ├── RZWP3K 
│   │   │   └── RZWP3K Kaltim 2021-2041.pdf
│   │   └── 14 KEPMEN PAK 7 OKTOBER 2021.pdf
│   ├── 2022
│   │   └── Rpjmd prov riau
│   ├── 2025
│   │   ├── RPJMD
│   │   │   ├── RPJMD BENGKULU_250822_212736.pdf
│   │   │   ├── RPJMD GORONTALO_250822_211153.pdf
│   │   │   ├── RPJMD JAWA BARAT_250822_212932.pdf
│   │   │   ├── RPJMD JAWA TENGAH_250822_212429.pdf
│   │   │   ├── RPJMD KALIMANTAN BARAT_250822_221058.pdf
│   │   │   ├── RPJMD KALIMANTAN UTARA_250822_214606.pdf
│   │   │   ├── RPJMD KALTIM_250822_212047.pdf
│   │   │   ├── RPJMD MALUKU UTARA.pdf
│   │   │   ├── RPJMD MALUKU.pdf
│   │   │   ├── RPJMD PAPUA BARAT.pdf
│   │   │   ├── RPJMD PAPUA SELATAN.pdf
│   │   │   ├── RPJMD PAPUA TENGAH.pdf
│   │   │   ├── RPJMD PROV BALI.pdf
│   │   │   ├── RPJMD PROV BANTEN.pdf
│   │   │   ├── RPJMD PROV DKI JAKARTA.pdf
│   │   │   ├── RPJMD PROV JAMBI.pdf
│   │   │   ├── RPJMD PROV JAWA TIMUR.pdf
│   │   │   ├── RPJMD PROV KALTENG.pdf
│   │   │   ├── RPJMD PROV KEP RIAU.pdf
│   │   │   ├── RPJMD PROV LAMPUNG.pdf
│   │   │   ├── RPJMD PROV NTT.pdf
│   │   │   ├── RPJMD PROV SULAWESI BARAT.pdf
│   │   │   ├── RPJMD PROV SUMBAR.pdf
│   │   │   ├── RPJMD PROV SUMSEL.pdf
│   │   │   ├── RPJMD PROV SUMUT.pdf
│   │   │   ├── RPJMD PROV. NTB.pdf
│   │   │   ├── RPJMD PROV. RIAU.pdf
│   │   │   ├── RPJMD Papua Barat Daya.pdf
│   │   │   ├── RPJMD SULAWESI SELATAN_250822_212223.pdf
│   │   │   ├── RPJMD SULAWESI TENGAH_250822_211617.pdf
│   │   │   ├── RPJMD SULAWESI TENGGARA_250822_214432.pdf
│   │   │   ├── RPJMD SULAWESI UTARA_250822_213133.pdf
│   │   │   ├── Salinan RPJMD BABEL.pdf
│   │   │   ├── Salinan RPJMD PAPUA PEGUNUNGAN.pdf
│   │   │   └── Salinan RPJMD Prov Babel
│   │   ├── RTRW
│   │   │   ├── RTRW PROV. MALUKU.pdf
│   │   │   ├── RTRW PROV. MALUKU.pdf
│   │   │   ├── salinan rtrw papua selatan.pdf
│   │   │   └── salinan rtrw papua selatan.pdf
│   │   ├── Form SK Penetapan Pengguna MyIntress Perbaikan' dengan Anda
│   │   ├── Salinan Kepmendagri RTRW Papua Selatan.pdf
│   │   └── https://1drv.ms.txt
│   ├── 2026
│   │   ├── RPJMD
│   │   │   └── SALINAN RPJMD PAPUA.pdf
│   │   ├── RTRW
│   │   │   └── SALINAN RTRW SULUT.pdf
│   │   ├── 400.6-3666.A TAHUN 2026.pdf
│   │   ├── Dokumen dari Asep Safrudin.pdf
│   │   ├── Kemenkeu.pdf
│   │   ├── PTLS.pdf
│   │   ├── SK SEKRETARIAT BERSAMA SPM_260714_095815.pdf
│   │   ├── SK SEKRETARIAT BERSAMA SPM_260714_095815.pdf
│   │   ├── SK Tim Verifikasi LSDIP.pdf
│   │   ├── Salinan Kepmendagri satgas pusat kawasan stadion olahraga.pdf
│   │   ├── TOR TGM-BDYA_2027 -Ttd.pdf
│   │   ├── kepmen pasca bencana.pdf
│   │   ├── organisasi LSDP.pdf
│   │   ├── salinan Kepmendagri Satgas Stadion & Kawasan Stadion.pdf
│   │   ├── salinan Kepmendagri Satgas Stadion & Kawasan Stadion.pdf
│   │   ├── salinan SK Pejabat PBJ 2026 UEA perubahan.pdf
│   │   ├── salinan SK Pejabat PBJ 2026 UEA perubahan.pdf
│   │   ├── salinan kepmen sarana prasarana olahraga.pdf
│   │   └── salinan kepmen sarana prasarana olahraga.pdf
│   ├── Kepmendagri 450-1405 posko lebaran Thn 2018.pdf
│   ├── Kepmendagri 450-8743A Thn 2018.pdf
│   ├── LAMPIRAN PERDA RPIP KALTARA 2018-2038.pdf
│   ├── Lampiran Perda RPIP Jatim yang telah diundangkan.pdf
│   ├── Perda No. 3 Tahun 2019 tentang  RPIP Batang Tubuh.pdf
│   ├── Perda RPIP Kaltara 2018-2038 No. 10, tgl 11 Oktober 2018.pdf
│   ├── RPJMD BENGKULU_250822_212736.pdf
│   ├── RPJMD GORONTALO_250822_211153.pdf
│   ├── RPJMD JAWA BARAT_250822_212932.pdf
│   ├── RPJMD JAWA TENGAH_250822_212429.pdf
│   ├── RPJMD KALIMANTAN BARAT_250822_221058.pdf
│   ├── RPJMD KALIMANTAN UTARA_250822_214606.pdf
│   ├── RPJMD KALTIM_250822_212047.pdf
│   ├── RPJMD MALUKU UTARA.pdf
│   ├── RPJMD MALUKU.pdf
│   ├── RPJMD PAPUA BARAT.pdf
│   ├── RPJMD PAPUA SELATAN.pdf
│   ├── RPJMD PAPUA TENGAH.pdf
│   ├── RPJMD PROV BALI.pdf
│   ├── RPJMD PROV BANTEN.pdf
│   ├── RPJMD PROV DKI JAKARTA.pdf
│   ├── RPJMD PROV JAMBI.pdf
│   ├── RPJMD PROV JAWA TIMUR.pdf
│   ├── RPJMD PROV KALTENG.pdf
│   ├── RPJMD PROV KEP RIAU.pdf
│   ├── RPJMD PROV LAMPUNG.pdf
│   ├── RPJMD PROV NTT.pdf
│   ├── RPJMD PROV SULAWESI BARAT.pdf
│   ├── RPJMD PROV SUMBAR.pdf
│   ├── RPJMD PROV SUMSEL.pdf
│   ├── RPJMD PROV SUMUT.pdf
│   ├── RPJMD PROV. NTB.pdf
│   ├── RPJMD PROV. RIAU.pdf
│   ├── RPJMD Papua Barat Daya.pdf
│   ├── RPJMD SULAWESI SELATAN_250822_212223.pdf
│   ├── RPJMD SULAWESI TENGAH_250822_211617.pdf
│   ├── RPJMD SULAWESI TENGGARA_250822_214432.pdf
│   ├── RPJMD SULAWESI UTARA_250822_213133.pdf
│   ├── RTRW PROV. MALUKU.pdf
│   ├── SALINAN RTRW SULUT.pdf
│   ├── SK SEKRETARIAT BERSAMA SPM_260714_095815.pdf
│   ├── Salinan RPJMD BABEL.pdf
│   ├── Salinan RPJMD PAPUA PEGUNUNGAN.pdf
│   ├── salinan Kepmendagri Satgas Stadion & Kawasan Stadion.pdf
│   ├── salinan SK Pejabat PBJ 2026 UEA perubahan.pdf
│   ├── salinan kepmen sarana prasarana olahraga.pdf
│   └── ~$REKAP DOKUMEN RPJMD PROV WIL SUMATERA.xlsx
├── MOU
│   ├── 2016
│   │   └── addendum PKS Pokjanas TPID 4 Maret 2016 EDIT BHK (draft).pdf
│   ├── 2017
│   │   └── shat.pdf
│   ├── 2020
│   │   └── MOU MESDM, MENDAGRI, KAPOLRI tentang Pengawasan Bersama Penyediaan dan Pendistribusian BBM di Wilayah NKRI.pdf.pdf
│   └── 2021
│       └── integrasi rzwp3k rtrw rdtr KPK KDN ATR Apr 2021.pdf
├── NOTA KESEPAHAMAN
│   ├── 2016
│   │   └── 503 555 SJ PEMBINAAN PEMBERIAN IJIN UKM DAERAH.pdf
│   └── 2021
│       └── NK Kemendagri, BNPP dan KADIN (cap KADIN).pdf
├── PERJANJIAN KERJASAMA
│   ├── 2014
│   ├── 2015
│   ├── 2016
│   │   └── Addendum PKS Pokjanas TPID.pdf
│   ├── 2017
│   │   ├── GERAKAN PEDULI DAN BERBUDAYA LH
│   │   │   ├── PKS GERAKAN PEDULI DAN BERBUDAYA LH low.pdf
│   │   │   └── PKS GERAKAN PEDULI DAN BERBUDAYA LH.pdf
│   │   └── GERAKAN PEKERJA PEREMPUAN SEHAT PRODUKTIF
│   │       ├── PKS GERAKAN PEKERJA PEREMPUAN SEHAT PRODUKTIF low.pdf
│   │       └── PKS GERAKAN PEKERJA PEREMPUAN SEHAT PRODUKTIF.pdf
│   ├── 2018
│   │   └── PKS_SHAT_FINAL_090518.pdf
│   ├── 2019
│   └── 2020
│       └── ---SKB 3 Menteri Terkait Verval DTKS.pdf
├── PERMENDAGRI
│   ├── 2012
│   │   └── Permendagri 41 tahun 2012.pdf
│   ├── 2014
│   │   ├── PERMENDAGRI NO 8 2014
│   │   │   ├── KEMENDAGRI Nomor 8 Tahun 2014 (bn115-2014 pdf).pdf
│   │   │   └── PERMEN KEMENDAGRI Nomor 8 Tahun 2014 (bn115-2014 pdf).docx
│   │   ├── PMDN   9  2014 Pedoman Pengembangan Produk Unggulan Daerah.pdf
│   │   └── PMDN 27 2014-plus-Lampiran.pdf
│   ├── 2016
│   │   ├── PERMENDAGRI 13 TAHUN 2016
│   │   │   ├── LAMPIRAN PERMENDAGRI NO 13 TAHUN 2016 TTG EVALUASI RAPERDA TTG RTR DAERAH.doc
│   │   │   ├── LAMPIRAN PERMENDAGRI NO 13 TAHUN 2016 TTG EVALUASI RAPERDA TTG RTR DAERAH.pdf
│   │   │   ├── PERMENDAGRI NO 13 TAHUN 2016 TTG EVALUASI RAPERDA TTG RTR DAERAH.docx
│   │   │   └── PERMENDAGRI NO 13 TAHUN 2016 TTG EVALUASI RAPERDA TTG RTR DAERAH.pdf
│   │   └── PERMENDAGRI 2 TAHUN 2016
│   │       └── permendagri-2-2016.pdf
│   ├── 2017
│   │   ├── PERMENDAGRI 115 TAHUN 2017
│   │   │   └── permendagri_115.pdf
│   │   ├── PERMENDAGRI 116 TAHUN 2017
│   │   │   └── Permendagri_116.pdf
│   │   ├── PERMENDAGRI 19 TAHUN 2017
│   │   │   └── Permendagri_No_19_TH_2017.pdf
│   │   ├── PERMENDAGRI 32 TAHUN 2017
│   │   │   └── Permendagri_No_32_Tahun_2017.pdf
│   │   ├── PERMENDAGRI 55 TAHUN 2017
│   │   │   └── Permendagri_No_55_TAHUN_2017.pdf
│   │   ├── PERMENDAGRI 86 TAHUN 2017
│   │   │   └── BATANG_TUBUH_PERMENDAGRI_86_TAHUN_2017.pdf
│   │   ├── PERMENDAGRI 97 TAHUN 2017
│   │   │   └── Permendagri_No_97_Tahun_2017.pdf
│   │   └── PERMENDAGRI NO 117 TAHUN 2017
│   │       ├── Permen No. 117 TH 2017(Autosaved).pdf
│   │       └── Permen No. 117 TH 2017.pdf
│   ├── 2018
│   │   ├── PERMEN 100 2018 SPM
│   │   │   ├── Batang Tubuh RPMDN Penerapan Standar Pelayanan Minimal.doc
│   │   │   ├── LAMPIRAN I.docx
│   │   │   ├── LAMPIRAN II.docx
│   │   │   ├── Permendagri 100 Thn 2018.pdf
│   │   │   ├── permendagri 100 2018 A4.docx
│   │   │   ├── permendagri 100 2018 DUMMY.pdf
│   │   │   └── permendagri 100 2018.docx
│   │   ├── PERMEN 98 2018
│   │   │   ├── INPRES PTSL.pdf
│   │   │   ├── Permendagri 98 Thn 2018.pdf
│   │   │   ├── pdf.pdf
│   │   │   ├── permendagri 98 2018 dummy.docx
│   │   │   └── permendagri 98 2018.docx
│   │   ├── PERMEN RPIP 113 2018
│   │   │   ├── 2018-Permendagri Nomor 113 Tahun 2018
│   │   │   ├── 2018-Permendagri Nomor 113 Tahun 2018.pdf
│   │   │   └── 9. Perubahan   Permendagri_no.97_th_2017 Rev 9418. koreksi 24 Agustus 2018.docx
│   │   ├── permendagri 22 2018
│   │   │   ├── COVER PERMENDAGRI 221.psd
│   │   │   ├── Permendagri No 22 Tahun 2018 tentang RKPD 2019 A4.docx
│   │   │   ├── Permendagri No 22 Tahun 2018 tentang RKPD 2019.docx
│   │   │   ├── Permendagri No 22 Tahun 2018 tentang RKPD 2019.pdf
│   │   │   └── cover permendagri 22 2018.psd
│   │   ├── permendagri 41 2018
│   │   │   ├── PERMENDAGRI 41 2018 bookfold.docx
│   │   │   ├── PERMENDAGRI 41 2018 ebook.docx
│   │   │   ├── PERMENDAGRI 41 2018.docx
│   │   │   ├── PERMENDAGRI 41 2018.pdf
│   │   │   └── PMDN NO 41 TAHUN 2018.docx
│   │   ├── permendagri 7 2018
│   │   │   ├── 2018_04_27_14_05_59.pdf
│   │   │   ├── 2018_04_27_14_07_37.pdf
│   │   │   ├── 2018_04_27_14_10_05.pdf
│   │   │   ├── 2018_04_27_14_11_32.pdf
│   │   │   ├── 2018_04_27_14_13_04.pdf
│   │   │   ├── 2018_04_27_14_15_10.pdf
│   │   │   ├── 2018_04_27_14_17_10.pdf
│   │   │   ├── 2018_04_27_14_19_15.pdf
│   │   │   ├── 2018_04_27_14_21_38.pdf
│   │   │   ├── 2018_04_27_14_23_55.pdf
│   │   │   ├── 2018_04_27_14_25_54.pdf
│   │   │   ├── 2018_04_27_14_27_54.pdf
│   │   │   ├── 2018_04_27_14_30_06.pdf
│   │   │   ├── 2018_04_27_14_31_59.pdf
│   │   │   ├── 2018_04_27_14_36_09.pdf
│   │   │   ├── Lampiran PMDN No 7 klhs.pdf
│   │   │   ├── Lampiran PMDN No.docx
│   │   │   ├── PMDN No.docx
│   │   │   ├── PMDN No7 KLHS 2018 A4.docx
│   │   │   ├── PMDN No7 KLHS 2018 dummy.docx
│   │   │   └── PMDN No7 KLHS 2018.pdf
│   │   └── PERMENDAGRI 2018
│   ├── 2019
│   │   ├── Permendagri 31 2019
│   │   │   ├── Lampiran Permendagri 31 2019 RPMDN RKPD 2020.docx
│   │   │   ├── Permendagi No 31 Tahun 2019.pdf
│   │   │   ├── Permendagri 31 Tahun 2019 RPMDN RKPD 2020.docx
│   │   │   └── Permendagri 31 Tahun 2019 RPMDN RKPD 2020.pdf
│   │   ├── Permendagri 90 2019
│   │   │   ├── Pmdn No. 90 Thn 2019
│   │   │   │   ├── autentifikasi Lampiran PMDN NOMOR 90 TAHUN    2019.docx
│   │   │   │   ├── autentifikasi PMDN NOMOR 90 TAHUN 2019.docx
│   │   │   │   └── autentifikasi PMDN NOMOR 90 TAHUN 2019.pdf
│   │   │   └── Permendagri Nomor 90 Tahun 2019.pdf
│   │   ├── permendagri 4 2019
│   │   │   └── Permendagri No 4 Tahun 2019 Autentifikasi dan Cetak.docx
│   │   └── permendagri 70 2019
│   │       ├── PMDN NOMOR 70 TAHUN 2019  font 13 narrow.docx
│   │       ├── PMDN NOMOR 70 TAHUN 2019  updated.docx
│   │       ├── PMDN NOMOR 70 TAHUN 2019  updated.pdf
│   │       └── PMDN NOMOR 70 TAHUN 2019 .doc
│   ├── 2020
│   │   ├── PMDN No 40 Tahun 2020 tentang RKPD 2021
│   │   └── Permendagri 53 Tahun 2020'
│   ├── 2021
│   │   ├── PERMENDAGRI  59 Th 2021 .pdf
│   │   └── PERMENDAGRI-13-2021.pdf
│   ├── 2022
│   │   ├── Permendagri Nomor 81 Tahun 2022 Tentang Pedoman Penyusunan RKPD 2023.pdf
│   │   └── Permendagri Nomor 87 Tahun 2022.pdf
│   ├── 2023
│   ├── 2024
│   │   └── Permendagri No. 12 Tahun 2024.pdf
│   ├── 2025
│   │   └── SALINAN PEMENDAGRI Nomor 10 Tahun 2025 tentang RKPD Tahun 2026.pdf
│   └── 2026
│       ├── Salinan Permendagri No. 15 Tahun 2026.pdf
│       ├── Salinan Permendagri No. 15 Tahun 2026.pdf
│       ├── Salinan Permendagri No. 15 Tahun 2026.pdf
│       └── permendagri_no_14_tahun_2026_ttg_pedoman_umum_rkpd_20271.pdf
├── PP
│   ├── PP 24 2019
│   │   ├── PP Nomor 24 Tahun 2019
│   │   │   ├── F4
│   │   │   │   ├── PP Nomor 24 Tahun 2019-page-001.png
│   │   │   │   ├── PP Nomor 24 Tahun 2019-page-002.png
│   │   │   │   ├── PP Nomor 24 Tahun 2019-page-003.png
│   │   │   │   ├── PP Nomor 24 Tahun 2019-page-004.png
│   │   │   │   ├── PP Nomor 24 Tahun 2019-page-005.png
│   │   │   │   ├── PP Nomor 24 Tahun 2019-page-006.png
│   │   │   │   ├── PP Nomor 24 Tahun 2019-page-007.png
│   │   │   │   ├── PP Nomor 24 Tahun 2019-page-008.png
│   │   │   │   ├── PP Nomor 24 Tahun 2019-page-009.png
│   │   │   │   ├── PP Nomor 24 Tahun 2019-page-010.png
│   │   │   │   ├── PP Nomor 24 Tahun 2019-page-011.png
│   │   │   │   ├── PP Nomor 24 Tahun 2019-page-012.png
│   │   │   │   ├── PP Nomor 24 Tahun 2019-page-013.png
│   │   │   │   ├── PP Nomor 24 Tahun 2019-page-014.png
│   │   │   │   ├── PP Nomor 24 Tahun 2019-page-015.png
│   │   │   │   ├── PP Nomor 24 Tahun 2019-page-016.png
│   │   │   │   ├── PP Nomor 24 Tahun 2019-page-017.png
│   │   │   │   ├── PP Nomor 24 Tahun 2019-page-018.png
│   │   │   │   ├── PP Nomor 24 Tahun 2019-page-019.png
│   │   │   │   └── PP Nomor 24 Tahun 2019-page-020.png
│   │   │   ├── PP Nomor 24 Tahun 2019-page-001.jpg
│   │   │   ├── PP Nomor 24 Tahun 2019-page-002.jpg
│   │   │   ├── PP Nomor 24 Tahun 2019-page-003.jpg
│   │   │   ├── PP Nomor 24 Tahun 2019-page-004.jpg
│   │   │   ├── PP Nomor 24 Tahun 2019-page-005.jpg
│   │   │   ├── PP Nomor 24 Tahun 2019-page-006.jpg
│   │   │   ├── PP Nomor 24 Tahun 2019-page-007.jpg
│   │   │   ├── PP Nomor 24 Tahun 2019-page-008.jpg
│   │   │   ├── PP Nomor 24 Tahun 2019-page-009.jpg
│   │   │   ├── PP Nomor 24 Tahun 2019-page-010.jpg
│   │   │   ├── PP Nomor 24 Tahun 2019-page-011.jpg
│   │   │   ├── PP Nomor 24 Tahun 2019-page-012.jpg
│   │   │   ├── PP Nomor 24 Tahun 2019-page-013.jpg
│   │   │   ├── PP Nomor 24 Tahun 2019-page-014.jpg
│   │   │   ├── PP Nomor 24 Tahun 2019-page-015.jpg
│   │   │   ├── PP Nomor 24 Tahun 2019-page-016.jpg
│   │   │   ├── PP Nomor 24 Tahun 2019-page-017.jpg
│   │   │   ├── PP Nomor 24 Tahun 2019-page-018.jpg
│   │   │   ├── PP Nomor 24 Tahun 2019-page-018.png
│   │   │   ├── PP Nomor 24 Tahun 2019-page-019.jpg
│   │   │   └── PP Nomor 24 Tahun 2019-page-020.jpg
│   │   ├── COVER PP24 2019.png
│   │   ├── PP Nomor 24 Tahun 2019.pdf
│   │   └── PP Nomor 24 Tahun 2019.zip
│   ├── PP No. 24 TH 2019.zip
│   ├── PP Nomor 13 tahun 2017 tentang (atr).pdf
│   └── PP-Nomor-2-Tahun-2018.pdf
├── REKAPITULASI
│   ├── rekap
│   │   └── Rekap Peraturan dan Kebijakan 2024 Cetak buku
│   ├── APLIKASI REKAP
│   ├── APLIKASI REKAP.xlsx
│   ├── salinan.md
│   └── salinan.md
├── SE
│   ├── 2022
│   │   ├── 19 SE 500 913 SJ PELAKSANAAN BANGGA BUATAN INDONESIA 23 FEB 2022.pdf
│   │   ├── 20 SE 440 2530 SJ DUKUNGAN DAN ANTISIPASI WABAH PENYAKIT MULUT DAN KUKU PADA TERNAK 12 MEI 2022.pdf
│   │   ├── 21 SE 050 4890 PERCEPATAN PENURUNAN STUNTING DI DAERAH 24 AGS 2022.pdf
│   │   ├── 22  SE 700 6206 KOORDINASI PEMBINAAN DAN PENGAWASAN OBAT DAN MAKANAN DI DAERAH(1).pdf
│   │   ├── 23 SE 000 2 7 8299 SJ PENGGUNAAN KENDARAAN BERMOTOR LISTRIK BERBASIS BATERAI (BATERRY ELECTRIC VEHICLE) NOV 2022.pdf
│   │   ├── 24 SE 900 1 14 4 8469 SJ PERCEPATAN PENGALIHAN PERSONIL SARANA DAN PRASARANA PENDANAAN DAN DOKUMEN PENDIDI.PDF
│   │   ├── 25 SE 400.10 8922 SJ PENINGKATAN KESIAPSIAGAAN PEMERINTAH DAERAH PADA SAAT NATAL THN 2022 DAN THN BARU 2023 20 DES 2022.pdf
│   │   └── SE Gernas BBI 23 Feb 2022.pdf
│   ├── 2025
│   │   ├── SALINAN SE OPTIMALISASI PENCAPAIAN SASARAN KEPESERTAAN JKN.pdf
│   │   ├── SE NATARU.pdf
│   │   ├── Salinan SE Bahasa.pdf
│   │   ├── Salinan SE Dukungan Pelaksanaan Pemeriksaan Kesehatan Gratis 2025.pdf
│   │   ├── Salinan SE SPM 28 Mei 2025.pdf
│   │   ├── salinan SE PELAYANAN KELOMPOK RENTAN.pdf
│   │   ├── salinan SE PENYELENGGARAAN UPAYA KESEHATAN REPRODUKSI UNTUK MENDUKUNG PENURUNAN ANGKA KEMATIAN IBU_250821_111158.pdf
│   │   ├── salinan SE SINKRONISASI PENYELARASAN DOKUMEN KEBENCANAAN DENGAN PERENCANAAN PEMBANGUNAN DAERAH.pdf
│   │   └── salinan SE perlintasan sebidang_searchable.pdf
│   ├── 2026
│   │   ├── Dokumen dari Asep Safrudin.pdf
│   │   ├── SE KESIAPSIAGAAN PEMDA PADA PERAYAAN HARI RAYA IDUL FITRI 1447 H_260302_123720.pdf
│   │   ├── SE KESIAPSIAGAAN PEMDA PADA PERAYAAN HARI RAYA IDUL FITRI 1447 H_260302_123720.pdf
│   │   ├── SE KESIAPSIAGAAN PEMDA PADA PERAYAAN HARI RAYA IDUL FITRI 1447 H_260302_123720.pdf
│   │   ├── SE NATARU_261221_151900.pdf
│   │   ├── SE inspeksi SPPG daerah.pdf
│   │   ├── Salinan SE Pemda MBG.pdf
│   │   ├── Salinan SE Pemda MBG.pdf
│   │   ├── Salinan SE Pemda MBG.pdf
│   │   ├── Salinan SE Pemda MBG.pdf
│   │   ├── Salinan SE Penyusunan dan Penetapan Perda ttg rencana perlindungan dan pengelolaan LH.pdf
│   │   ├── Salinan SE Penyusunan dan Penetapan Perda ttg rencana perlindungan dan pengelolaan LH.pdf
│   │   ├── Salinan SE Penyusunan dan Penetapan Perda ttg rencana perlindungan dan pengelolaan LH.pdf
│   │   ├── Salinan SE Sensus Ekonomi 2026_260428_151501.pdf
│   │   ├── Salinan SE Sensus Ekonomi 2026_260428_151501.pdf
│   │   ├── Salinan SE Sensus Ekonomi 2026_260428_151501.pdf
│   │   ├── Salinan SE perlindungan anak di era digital.pdf
│   │   ├── salinan SE PENYUSUNAN DAN PENETAPAN PERATURAN DAERAH TENTANG RENCANA PERLINDUNGAN DAN PENGELOLAAN LINGKUNGAN HIDUP.pdf
│   │   ├── salinan SE PENYUSUNAN DAN PENETAPAN PERATURAN DAERAH TENTANG RENCANA PERLINDUNGAN DAN PENGELOLAAN LINGKUNGAN HIDUP.pdf
│   │   └── salinan SE PENYUSUNAN DAN PENETAPAN PERATURAN DAERAH TENTANG RENCANA PERLINDUNGAN DAN PENGELOLAAN LINGKUNGAN HIDUP.pdf
│   ├── SE 2018
│   │   ├── DUKUNGAN DAERAH DALAM ASEAN GAMES
│   │   │   ├── 20surat Mendagri Sosialisasi Logo Asian Games.pdf
│   │   │   ├── 23SE MDN DUKUNGAN ASIAN GAMEs 426.3 2467.pdf
│   │   │   ├── 24SE_Baru_Asian_games_Cap.pdf
│   │   │   └── 25SE_Baru_Asian_games_Cap - Copy.pdf
│   │   ├── DUKUNGAN KESELAMATAN PELAYARAN
│   │   │   ├── 17SE Dukungan Keselamatan Pelayaran.pdf
│   │   │   ├── SE Dukungan Keselamatan Pelayaran.docx
│   │   │   └── SE Dukungan Keselamatan Pelayaran.pdf
│   │   ├── EVALUASI UPAH MINIMUM 2019
│   │   │   └── SE evaluasi Upah Minimum.pdf
│   │   ├── PEDOMAN PEMBENTUKAN PERDA PASMAS
│   │   │   ├── 01747453043141829175.pdf
│   │   │   ├── SE 188 34 - 955 - SJ tgl 12 Des 18.pdf
│   │   │   ├── SE 188 34 - 956 - SJ tgl 12 Des 18.pdf
│   │   │   ├── SE 188 34 - 957 - SJ tgl 12 Des 18.pdf
│   │   │   ├── SE 188-34-955-SJ tgl 12 Feb 2018.pdf
│   │   │   ├── SE 188-34-956-SJ tgl 12 Feb 2018.pdf
│   │   │   ├── SE 188-34-957-SJ tgl 12 Feb 2018.pdf
│   │   │   └── SE 188-34-958-SJ tgl 12 Feb 2018.pdf
│   │   ├── PELAKSANAAN PENDIDIKAN LITERASI SEKOLAH
│   │   │   ├── 18SE 420-9239-SJ thn 2018 Gub.pdf
│   │   │   └── 19SE 420-9240-SJ thn 2018 Bupati.pdf
│   │   ├── PERSIAPAN PASKAH DAN IDUL FITRI
│   │   │   └── 14SE persiapan Pelak Paska Hari Raya Idul Fitri 2018.pdf
│   │   ├── RENCANA AKSI DAERAH PEMBANG BERKELANJ
│   │   │   ├── SE rencana aksi daerah
│   │   │   │   ├── export.pdf
│   │   │   │   └── permohonan perpanjang pajak.pdf
│   │   │   ├── 0207 Surat ke daerah RAD TPB-Dirjen.docx
│   │   │   ├── 0212 Lampiran SE RAD TPB.docx
│   │   │   ├── 0212 Surat Penyampaian SE RAD TPB.docx
│   │   │   ├── 26SE ttg Penyusunan Rencana Aksi Daerah 30 Apr 2018.pdf
│   │   │   └── 28SE ttg Penyusunan Rencana Aksi Daerah 30 Apr 2018.pdf
│   │   ├── SE KP2B
│   │   │   ├── 1. SE kpd Gub se-INA hal Penetapan KP2B pada Revisi RTRW Provinsi - Gub - asep safrudin.pdf
│   │   │   ├── 2. Lampiran Peninjauan Kembali Tahun 2017 - Gub - asep safrudin.pdf
│   │   │   └── 3. Lampiran Peninjauan Kembali Tahun 2018 - Gub - asep safrudin.pdf
│   │   ├── SE PENINGKATAN KUALITAS HIDUP PEREMPUAN
│   │   │   ├── 15SE Peningkatan Kualitas Hidup Perempuan.pdf
│   │   │   └── 16SE Peningkatan Kualitas Hidup Perempuan - Copy.pdf
│   │   ├── SE dan SK Tim DAK
│   │   │   ├── SE DAK  FIX.docx
│   │   │   └── SK TIM VERIFIKASI DAK FIX.docx
│   │   ├── SE kp2b bupati
│   │   │   ├── 001Lampiran PK RTRW Tahun 2017 - BupWal.pdf
│   │   │   ├── 001Lampiran PK RTRW Tahun 2018 - BupWal.pdf
│   │   │   └── 001SE kpd BupWal hal Penetapan KP2B pada revisi RTRW KabKota.pdf
│   │   ├── SE kp2b gubernur
│   │   │   ├── 1. SE kpd Gub se-INA hal Penetapan KP2B pada Revisi RTRW Provinsi - Gub.pdf
│   │   │   ├── 1. SE kpd Gub se-INA hal Penetapan KP2B pada Revisi RTRW Provinsi - Gub.pdf
│   │   │   ├── 2. Lampiran Peninjauan Kembali Tahun 2017 - Gub.pdf
│   │   │   ├── 2. Lampiran Peninjauan Kembali Tahun 2017 - Gub.pdf
│   │   │   ├── 3. Lampiran Peninjauan Kembali Tahun 2018 - Gub.pdf
│   │   │   └── 3. Lampiran Peninjauan Kembali Tahun 2018 - Gub.pdf
│   │   ├── SOSIALISASI LOGO ASIAN GAMES
│   │   │   └── 21surat Mendagri Sosialisasi Logo Asian Games - Copy.pdf
│   │   ├── TATA CARA KONSULTASI DAERAH KE KEMENDAGRI
│   │   │   ├── 05SE Tata cara konsutasi Pemerintahan daerah.pdf
│   │   │   └── 06SE Konsultasi Bupati_Walikota Stempel Kementerian.pdf.pdf
│   │   ├── TATA CARA KONSULTASI KE BANGDA
│   │   │   └── Srt 019-3-1023-Bangda tgl 22 Feb 2018.pdf
│   │   └── TATA CARA USULAN DAK FISIK 2019
│   │       ├── SE 906-1544-SJ tgl 12 Mar 2018.pdf
│   │       └── SE 906-1545-SJ tgl 12 Mar 2018.pdf
│   ├── SE 2019
│   │   ├── 01BUDAYA ANTIKOR
│   │   │   ├── SE Mendagri Budaya Antikorupsi - Bupati Walkot.pdf
│   │   │   └── SE Mendagri Budaya Antikorupsi - Gub.pdf
│   │   ├── 02ASPAL 2019
│   │   │   └── 02SE Aspal 2019.pdf
│   │   ├── 03PENERAPAN E PLANING SIPD
│   │   │   ├── SE 050-1330-SJ tgl 13 Feb 2019.pdf
│   │   │   └── SE 050-1331-SJ tgl 13 Feb 2019.pdf
│   │   ├── 04SE IDUL FITRI
│   │   │   ├── SE Mendagri Libur Idul Fitri 2019 - Bupati Walkot.pdf
│   │   │   └── SE Mendagri Libur Idul Fitri 2019 - Gub.pdf
│   │   ├── 05SE GERAKAN INDONESIA BERSIH
│   │   │   ├── SE GIB PENGANTAR.pdf
│   │   │   └── SE GIB.pdf
│   │   ├── 06FOKUS PRESIDEN
│   │   │   ├── fokus kerja presiden 2.pdf
│   │   │   └── fokus kerja presiden 2019-2024.pdf
│   │   ├── 07SE BLACKOUT
│   │   │   └── langkah pasca pemadaman listrik.pdf
│   │   ├── SE KUMHAM
│   │   │   └── SE menteri KUMHAM 2019.pdf
│   │   ├── SE NATARU
│   │   │   ├── SE NATARU Bupati 2019.pdf
│   │   │   └── SE NATARU Gubernur 2019.pdf
│   │   └── SE MENDAGRI UMP 2020 - 31 OKTOBER 2019.pdf
│   ├── SE 2021
│   │   ├── 01 SE penyusunan Dokrenbangda pasca pilkada 4 jan.pdf
│   │   ├── 02 SE 461-217-SJ Disabilitas Naker14 jan.pdf
│   │   ├── 03 SE Dukungan Pelaksanaan Pendataan Keluarga Tahun 2021 1 feb.pdf
│   │   ├── 04 SE Mendagri ttg Pengelolaan Pangan 1 Mar 2021.pdf
│   │   ├── 05 SE BANSOS 23 maret.pdf
│   │   ├── 06 SE percepatan Penyaluran bantuan Sosial 24 maret.pdf
│   │   ├── 07 SE BANGGA KENCANA29 april.pdf
│   │   ├── 08 SE KUR PERTANIAN 2 AGUSTUS 2021.pdf
│   │   ├── 09 SE RAD PERKEBUNAN KELAPA SAWIT BERKELANJUTAN 525-5133-SJ 20 Sep.pdf
│   │   └── 10 SE RENAKSI KELAPA SAWIT 20 SEPT 2021.pdf
│   ├── SE 2024
│   │   ├── SALINAN SE TENTANG RUMAH POTONG HEWAN.pdf
│   │   ├── SALINAN SE peran pemerintah daerah transformasi digital.pdf
│   │   ├── SALINAN SURAT EDARAN TENTANG PENINGKATAN TATA KELOLA  BUDI DAYA UDANG.pdf
│   │   ├── SE cadangan pangan pemerintah daerah_20240117_12192537.pdf
│   │   └── Salinan SE Stok Pangan Daerah20240130_14131919.pdf
│   ├── SE 2025
│   │   ├── Salinan SE SPM 28 Mei 2025.pdf
│   │   ├── Salinan SEB STIT 20250624.pdf
│   │   ├── salinan SE SINKRONISASI PENYELARASAN DOKUMEN KEBENCANAAN DENGAN PERENCANAAN PEMBANGUNAN DAERAH.pdf
│   │   └── salinan SE perlintasan sebidang.pdf
│   ├── SE-2015
│   │   ├── 0003 INSTRUKSI MENDAGRI NO 500 5940 SJ TTG PERCEPATAN PAKET KEBIJAKAN EKONOMI DAERAH.pdf
│   │   ├── 0004 INSTRUKSI MENDAGRI 582 476 SJ.pdf
│   │   ├── 0005 SE_120-253-P3D.pdf
│   │   ├── 0006 SE  120_5935_SJ Percepatan P3D 16102015.pdf
│   │   ├── 0007 SE 581 6871 SJ KUR 14 DES 2015.pdf
│   │   └── 0008 SE 500 071 7070 SJ SENSUS EKONOMI 2016 29 DES 2015.pdf
│   ├── SE-2016
│   │   ├── 0010 SE 050 795 SJ RPJMD RKPD 04 MARET 2016
│   │   │   └── 0010 SE 050 795 SJ RPJMD RKPD 04 MAR 2016.pdf
│   │   ├── 0009 SE 441 323 SJ ERADIKASI POLIO NASIONAL 2 FEB 2016.pdf
│   │   ├── 0011 SE 671 829 SJ Kebijakan Listrik 10 MAR 2016.pdf
│   │   ├── 0012 NOTA KESEPAHAMAN 503 555 SJ PEMBINAAN PEMBERIAN IJIN UKM DAERAH.pdf
│   │   ├── 0013 SURAT MENDAGRI 443 4499 SJ PERCEPATAN PENANGGULANGAN PENY MENULAR.pdf
│   │   ├── 0014 SURAT MENDAGRI 443 5530 SJ PENCANANGAN BELKAGA.pdf
│   │   ├── 0015 SURAT MENDAGRI 120 6942 SJ TTG P3D 16 OKT 2015 SALAH.pdf
│   │   ├── 0016 SURAT MENDAGRI PENGELOLAAN SAMPAH 660 16945 SJ 16 DES 2015.pdf
│   │   ├── 0017 SURAT MENDAGRI PENGELOLAAN SAMPAH 660 16947 SJ 16 DES 2015.pdf
│   │   ├── 0018 SURAT MENDAGRI 061 7083 SJ PENYUSUNAN SOP .pdf
│   │   └── 0019 SURAT MENDAGRI 648 7081 SJ TTG HARMONISASI PERATURAN IMB.pdf
│   ├── SE-2017
│   │   ├── 010SE Pelaksanaan Ujian Nasional TA 2016-2017-1.pdf
│   │   ├── 011SE 648 1062 sj 27 februari Percepatan Pembangunan Perumahan Bagi MBR.pdf
│   │   ├── 012SE 500 3231 sj tanggal 19 juli 2017 tinjut permendagri 19 tahun 2017.pdf
│   │   ├── 013SE 523 3316 sj 25 juli Percepatan Pembangunan Industri Perikanan.pdf
│   │   ├── 014SE 561 7721 sj UMP 2018     30  nov.pdf
│   │   ├── 015SEB no 557 76 10 januari SJ penyelenggaraan metrologi legal.pdf
│   │   ├── 016mou shat.pdf
│   │   └── SE_648_1062_sj_Percepatan_Pembangunan_Perumahan_Bagi_MBR2017.pdf
│   ├── SE-2020
│   │   ├── 01 SE Percepatan Implementasi SIPD 27 jan.pdf
│   │   ├── 02 SE pencegahan kekerasan perempuan dan anak bupati 20 jan.pdf
│   │   ├── 03 SE pencegahan KEKERASAN  perempuan dan anak gubernur 28 jan.pdf
│   │   ├── 04 SE Program KIP kuliah 2 maret.pdf
│   │   ├── 05 SE Pembatasan Kegiatan Mudik dan Pembentukan Posko 9  april.pdf
│   │   ├── 06 SE Pelayanan Pendaftaran Kartu Prakerja 13 april.pdf
│   │   ├── 07 SE Mendagri ttg intensifikasi Kampung KB 15 Apr 2020.pdf
│   │   ├── 08 SE stimulus listrik covid 19 5 mei.pdf
│   │   ├── 09 SE Pembentukan Satgas Ketahanan Pangan 14 mei.pdf
│   │   ├── 10 verifikasi dan validasi data dan percepatan BST BLT 18 MEI.pdf
│   │   ├── 11 SE Hari anak nasional 15 juli.pdf
│   │   ├── 12 SE pelaksanaan penanggulangan HIV AIDS dan Tuberkulosis selama pandemi covid 10 agust.pdf
│   │   ├── 13 SE peningkatan cakupan imunisasi nasional di daerah dalam adaptasi kebiasaan baru 10 agust.pdf
│   │   ├── 14 SE Mendagri Percepatan Implementasi Program Kendaraan Bermotor Listrik berbasis Baterai 27 agust.pdf
│   │   ├── 15 SE Mendagri Insentif dan Santunan Bagi Tenaga Kesehatan 15 sept.pdf
│   │   ├── 16 SE Tol Laut 21 oktober.pdf
│   │   ├── 17 peran pemerintah perhutanan sosial 18 nov.pdf
│   │   ├── 18 SE Penyelenggaran Pembelajaran pada Tahun Ajaran 2020_2021 dan Tahun Akademik 1 desem.pdf
│   │   └── bangga buatan indonesia.pdf
│   ├── subdit pora
│   │   └── Surat Torch Relay terbaru kumpulan.rar
│   ├── salinan SE PENYELENGGARAAN UPAYA KESEHATAN REPRODUKSI UNTUK MENDUKUNG PENURUNAN ANGKA KEMATIAN IBU_250821_111158.pdf
│   └── salinan SE perlintasan sebidang_searchable.pdf
├── SEB
│   ├── 2016
│   │   └── SEB MENDAGRI BAPENAS PENYELARASAN RPJMD DAN RPJMN 2016
│   │       ├── 001SEB Penyelarasan RPJMD dengan RPJMN 2015-2019.pdf
│   │       ├── 002Lampiran SEB Penyelarasan RPJMD dengan RPJMN 2015-2019.pdf
│   │       ├── 003Tabel Isu Strategis Nasional.pdf
│   │       ├── 004Tabel Sasaran dan Indikator Pembangunan Nasional.pdf
│   │       ├── 005Tabel Strategi dan Arah Kebijakan Pembangunan Nasional.pdf
│   │       ├── 006Tabel Prioritas Nasional Program Prioritas dan Kegiatan Prioritas_rev 24 Nov 2016.pdf
│   │       ├── 007Kegiatan Strategis Jangka Menengah Nasional.pdf
│   │       └── 008Bagan Prioritas Nasional Program Prioritas dan Kegiatan Prioritas_rev 24 Nov 2016.pdf
│   ├── 2017
│   │   └── SEB METEROLOGI LEGAL.pdf
│   ├── 2020
│   │   └── ---SKB 3 Menteri Terkait Verval DTKS.pdf
│   ├── 2021
│   │   ├── SEB PENYELERASAN RPJMD DENGAN RPJMN 2020-2024 16 JUNI 2021.pdf
│   │   └── integrasi rencana zonasi wilayah pesisir.pdf
│   ├── 2022
│   │   ├── 19 SE 500 913 SJ PELAKSANAAN BANGGA BUATAN INDONESIA 23 FEB 2022.pdf
│   │   ├── 20 SE 440 2530 SJ DUKUNGAN DAN ANTISIPASI WABAH PENYAKIT MULUT DAN KUKU PADA TERNAK 12 MEI 2022.pdf
│   │   ├── 21 SE 050 4890 PERCEPATAN PENURUNAN STUNTING DI DAERAH 24 AGS 2022.pdf
│   │   ├── 22  SE 700 6206 KOORDINASI PEMBINAAN DAN PENGAWASAN OBAT DAN MAKANAN DI DAERAH(1).pdf
│   │   ├── 23 SE 000 2 7 8299 SJ PENGGUNAAN KENDARAAN BERMOTOR LISTRIK BERBASIS BATERAI (BATERRY ELECTRIC VEHICLE) NOV 2022.pdf
│   │   ├── 24 SE 900 1 14 4 8469 SJ PERCEPATAN PENGALIHAN PERSONIL SARANA DAN PRASARANA PENDANAAN DAN DOKUMEN PENDIDI.PDF
│   │   └── 25 SE 400.10 8922 SJ PENINGKATAN KESIAPSIAGAAN PEMERINTAH DAERAH PADA SAAT NATAL THN 2022 DAN THN BARU 2023 20 DES 2022.pdf
│   ├── 2025
│   │   └── Salinan SEB STIT 20250624_searchable.pdf
│   ├── 2026
│   │   ├── SALINAN SEB KEMENDAGRI DAN KEMENKES TENTANG PERCEPATAN ELIMINASI MALARIA SELURUH WILAYAH PAPUA.pdf
│   │   ├── SEB 4 Menteri tentang Kawasan Tanpa Rokok di Satuan Pendidikan (1).pdf
│   │   ├── SEB TTG PELAKSANAAN PENGUATAN PELINDUNGAN PEKERJA RUMAH TANGGA DI DAERAH_261210_141224.pdf
│   │   └── Salinan (Autentifikasi) SEB Kementan dan Kemendagri.pdf
│   ├── SALINAN SEB KEMENDAGRI DAN KEMENKES TENTANG PERCEPATAN ELIMINASI MALARIA SELURUH WILAYAH PAPUA.pdf
│   ├── SEB 4 Menteri tentang Kawasan Tanpa Rokok di Satuan Pendidikan.pdf
│   └── Salinan SEB STIT 20250624_searchable.pdf
├── SK DIRJEN
│   └── 2026
│       ├── SK BP BPP TA 2026 PERUBAHAN.pdf
│       └── SK TIM PIPK 2026.pdf
├── Surat Menteri
│   ├── 2020
│   │   ├── Grand Design Pembangunan Kependudukan  Bupati Walikota.pdf
│   │   ├── Grand Design Pembangunan Kependudukan gubernur.pdf
│   │   ├── Pendataan Usaha (gubernur dan Bupati).pdf
│   │   ├── RPJPD PROVINSI KABKOTA PILKADA SERENTAK TAHUN 2020 STEMPEL.pdf
│   │   ├── Ralat Implementasi SIPD.pdf
│   │   ├── Surat Dukungan PON XX Bupati Walikota Cap.pdf
│   │   ├── Surat Dukungan PON XX Gubernur Cap.pdf
│   │   ├── Surat Ke Daerah rembuk stunting.pdf
│   │   ├── Surat MDN Tindak Lanjut Percepatan Penetapan Perda RTRW dan RDTR OSS.pdf
│   │   ├── Surat Menteri Gernas BBI.pdf
│   │   ├── Surat Penangguhan Sementara Program Bangda-Unicef 2020.pdf
│   │   ├── Surat Penyusunan Dokumen sipd.pdf
│   │   ├── dukungan perkembangan kehutanan sosial bupat walikota.pdf
│   │   ├── dukungan perkembangan kehutanan sosial gubernur.pdf
│   │   ├── penyusunan dokren pembangunan 2021 .pdf
│   │   └── tim satgas percepatan pelaksanaan berusaha.pdf
│   ├── 2021
│   │   ├── Surat Mendagri - Penyediaan dan Penyaluran BLT untuk KPM Kemiskinan Ekstrem TA 2021.pdf
│   │   └── gbn_2.pdf
│   ├── 2022
│   │   ├── 27 SURAT MDN 470 7446 TTG PEMUKTAHIRAN PENDATAAN KELUARGA 2022 1 SEPT 2022.pdf
│   │   └── 28  SE 510 5896 DUKUNGAN PERCEPATAN PROGRAM NASIONAL BASIS DATA TUNGGAL KOPERASI DAN UMKM TAHUN (1).pdf
│   ├── 2025
│   │   └── SRIKANNDI - SURAT UCJ KE GUB SELURUH INDONESIA.pdf
│   ├── 2026
│   │   ├── ESIGN  Surat DJ - Permohonan Rekomendasi Pelaksanaan Bantuan P.pdf
│   │   ├── Esign Final Surat Dirjen ke Bupati - 11 TTIS.pdf
│   │   ├── Esign Surat DJ - Tanggapan Bupati Sikka Rumah Terkasih_preview.pdf
│   │   ├── Esign Surat konfirmasi penanggung jawaban PSN.pdf
│   │   ├── SK Pendampingan PPSP 2026.pdf
│   │   ├── SRIKANDI_Surat BPJS TK - HASIL MONEV UCJ_NOVEMBER-DESEMBER 2025.pdf
│   │   ├── SURAT KE DAERAH PENILAIAN STBM 26_preview.pdf
│   │   ├── SURAT KEMENDAGRI HAL DUKUNGAN PELAKSANAAN IMUNISASI.pdf
│   │   ├── SURAT PELAKSANAAN GERMAS TAHUN 2025.pdf
│   │   ├── Surat Hasil Konsultasi Evaluasi Rancangan Qanun RTRW Kab Aceh Utara.pdf
│   │   ├── Surat Hasil Konsultasi Evaluasi Rancangan Qanun RTRW Kabupaten Bireuen.pdf
│   │   ├── Surat Hasil Konsultasi Evaluasi Raperda RTRW Kab Barito Kuala.pdf
│   │   ├── Surat Hasil Konsultasi Evaluasi Raperda RTRW Kab Dairi esign.pdf
│   │   ├── Surat Hasil Konsultasi Evaluasi Raperda RTRW Kab Gresik.pdf
│   │   ├── Surat Hasil Konsultasi Evaluasi Raperda RTRW Kab Kepulauan Selayar.pdf
│   │   ├── Surat Hasil Konsultasi Evaluasi Raperda RTRW Kab Tana Toraja.pdf
│   │   ├── Surat Hasil Konsultasi Evaluasi Raperda RTRW Kabupaten Banggai Laut.pdf
│   │   ├── Surat Hasil Konsultasi Evaluasi Raperda RTRW Kabupaten Hulu Sungai Utara.pdf
│   │   ├── Surat Hasil Konsultasi Evaluasi Raperda RTRW Kabupaten Purwakarta.pdf
│   │   ├── Surat Hasil Konsultasi Evaluasi Raperda RTRW Kabupaten Solok Selatan.pdf
│   │   ├── Surat Hasil Konsultasi Evaluasi Raperda RTRW Kota Jayapura.pdf
│   │   ├── Surat Hasil konsultasi Evaluasi Raperda RTRW Kota Tual.pdf
│   │   ├── Surat Mendagri (SE) ke daerah Perdagangan Antarpulau Barang.pdf
│   │   ├── Surat Mobilisasi_Bantek TePIS NUFReP_Ke_bupatiwalkot.pdf
│   │   ├── Surat PENYAMPAIAN RPKD 2025-2029 DAN PROGRESS DTSEN DI DAERAH1.pdf
│   │   ├── Surat Pembentukan TPA dan Pembinaan Penyelenggaraan TAMASYA.pdf
│   │   ├── Surat Pembentukan Tim Koordinasi program Ketangguhan Banjir Perkotaan pada Lokasi NUFReP.pdf
│   │   ├── Surat Pendataan Daycare revisi bersih.pdf
│   │   ├── Surat Penggunaan Data Tunggal Sosial Ekonomi Nasional-rev2_preview.pdf
│   │   ├── Surat Progress Permintaan DTSEN.pdf
│   │   ├── Surat Tinjut Hasil Rakortekrenbang Urusan Tenaga Kerja - Gubernur.pdf
│   │   ├── Surat Tinjut Hasil Rakortekrenbang Urusan Tenaga Kerja - KL.pdf
│   │   ├── Surat Tinjut Hasil Rakortekrenbang Urusan Transmigrasi - Gubernur.pdf
│   │   ├── Surat Tinjut Hasil Rakortekrenbang Urusan Transmigrasi - KL.pdf
│   │   └── SuratDirjenkeDeputiIIIKSPRev2 (1).pdf
│   └── index-drive-folder-Surat-Menteri (update)
└── UU
    ├── UU23-Tahun-2014-Tentang-Pemerintahan-Daerah.pdf
    └── undang undang no 1 2014.pdf
```

</details>
