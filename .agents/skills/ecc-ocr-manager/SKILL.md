---
name: ecc-ocr-manager
description: "Arsitektur, panduan, dan best practices untuk mengeksekusi pipeline VLM / OCR (Google Vision & Doctr) beserta Active Learning Dataset Ingestion."
---

# ECC OCR Manager & Active Learning Protocol

Skill ini mendokumentasikan kapabilitas dan arsitektur OCR di lingkungan MCP untuk mengekstraksi teks dari PDF regulasi, hukum, atau arsip pemerintahan.

## Arsitektur Tiga Engine (Tri-Engine)

Sistem menggunakan tiga opsi pendekatan ekstraksi:
1. **OpenDataLoader (Primary Fast Engine)**
   - **Tool**: `extract_pdf_opendataloader`
   - **Tujuan**: Memparsing PDF *native* maupun standar secara 100% lokal, cepat, dan deterministik menggunakan engine Java.
   - **Keunggulan**: Gratis, sangat ringan di CPU, dan menghasilkan struktur Markdown yang presisi termasuk tabel. Ini harus menjadi opsi **pertama** untuk kebutuhan RAG dan ekstraksi dokumen legal/PUU standar.

2. **Google Cloud Vision (Secondary Heavy Engine)**
   - **Tujuan**: Menghasilkan ekstraksi layout (*Markdown*) dengan akurasi tinggi untuk dokumen regulasi *scanned* (gambar buram) atau dokumen kompleks lama.
   - **Metode**: Menerapkan *Semantic-Aware Smart Table Detection*. 
   - **Cara Kerja**: Kop Surat, Judul, dan Metadata akan dipisah dengan tab (`\t`), sedangkan blok data tabular (misal: "Daftar Penyaluran") akan dirender ke dalam tabel Markdown `|---|`.
   - **Batasan**: Rentan terkena *rate-limit* atau *timeout* dan berbayar untuk pemakaian besar.

3. **DocTR Global HTTP Service (Fallback & Offline OCR)**
   - **Tujuan**: Mesin OCR gratis berjalan secara mandiri di luar *thread* MCP untuk mencegah beban memori besar dari PyTorch/TensorFlow.
   - **Arsitektur Baru**: DocTR di-deploy sebagai layanan *background HTTP* (FastAPI) di port `8090` menggunakan `systemd` (`doctr-ocr.service`). `DoctrUniversalAdapter` di `mcp-unified` bertindak sebagai *thin-client* yang mengirimkan file (PDF/Gambar) ke API lokal ini via `requests.post`.
   - **Model**: Menggunakan *pretrained default weights* (`db_resnet50` dan `crnn_vgg16_bn`) untuk meminimalkan isu korupsi model kustom lokal.
   - **Batasan Asli**: Membutuhkan waktu pemrosesan lebih lama untuk PDF berukuran besar jika berjalan sepenuhnya di CPU.
   - **Solusi Akurasi**: *Active Learning / Fine-Tuning* menggunakan *training data* spesifik jika diperlukan untuk format kustom.

## Active Learning Pipeline (Dataset Ingestion)

Sistem MCP ini memiliki *tools* bawaan (`mcp-unified`) untuk terus meningkatkan akurasi model DocTR lokal secara mandiri:

### 1. Ingestion (`ocr_prepare_training_data`)
Fungsi ini memindai file PDF atau gambar. Setiap kata/karakter yang memiliki *confidence score* (tingkat keyakinan model) di bawah batas (misal: 85%) akan dipotong (*crop*) dan disimpan ke dalam folder dataset:
`core/mcp-unified/services/ocr/training_data/to_label/`

### 2. Anotasi Manual
Gunakan aplikasi pihak ketiga seperti **PPOCRLabel** untuk melabeli ulang secara manual file *crop* yang gagal dibaca tersebut.

### 3. Validasi (`ocr_visualize_dataset`)
Menampilkan kotak batas (Bounding Box) merah pada sampel untuk memverifikasi keakuratan koordinat *crop* dan label.

### 4. Augmentasi (`ocr_augment_data`)
Memperkaya dataset (*synthetic data*) dengan cara merotasi, membuat *blur*, atau mengubah kecerahan pada data yang sudah dianotasi, sehingga model DocTR lebih tahan terhadap hasil pemindaian (*scan*) yang buruk.

### 5. Ekspor Format Training (`ocr_split_dataset`, `ocr_export_yolo`, `ocr_export_coco`)
Membagi data ke dalam partisi *Train*, *Validation*, dan *Test*, lalu mengekspornya ke format YOLO atau COCO JSON agar siap diumpankan ke skrip *training* DocTR PyTorch/TensorFlow.

## Standar Operasional Eksekusi

1. **Gunakan 300 DPI**: Setiap ekstraksi PDF *wajib* dirender terlebih dahulu menjadi gambar beresolusi minimal 300 DPI (`fitz.get_pixmap(dpi=300)`).
2. **File Raksasa**: Dokumen >50 MB atau >200 halaman **WAJIB** diproses menggunakan *background bash script* dengan fitur `manage_task` agar tidak mengalami *timeout* pada *thread* utama IDE.
3. **Penyimpanan Dataset**: Jangan pernah menimpa atau menghapus sampel *training data* lama yang masih relevan. Data latih harus terus terakumulasi.
