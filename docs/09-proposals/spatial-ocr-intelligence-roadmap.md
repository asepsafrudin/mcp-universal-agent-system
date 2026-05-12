# Roadmap: Spatial OCR Intelligence & Reference Linking 2026

## 🎯 Visi
Mengubah sistem OCR dari sekadar "pembaca teks" menjadi "agen intelijen dokumen" yang mampu memahami konteks, struktur, dan hubungan antar-naskah dinas dalam ekosistem MCP Unified.

## 📈 Status Saat Ini (Fase 1 - Mei 2026)
*   **Dual-Profile Detection**: Automasi deteksi Nota Dinas vs Surat Dinas.
*   **Spatial Anchoring**: Ekstraksi metadata berdasarkan koordinat dan jangkar (*anchors*).
*   **Semantic Cleaning**: Perbaikan otomatis residu OCR dan pemotongan blok tanda tangan menggunakan *stop phrases*.
*   **High-Fidelity Engine**: Transisi dari Tesseract/Llama3.2 (Heuristik) ke Google Vision Spatial + Semantic Logic.

## 🚀 Rencana Pengembangan (Fase 2 - Future)

### 1. Hubungan Referensi (Reference Linking) ⭐
**Tujuan**: Menghubungkan surat yang sedang diproses dengan surat asal/referensi secara otomatis.
*   **Ekstraksi Referensi**: Mendeteksi pola nomor surat lain di dalam paragraf pembuka (misal: *"Menunjuk surat Saudara nomor B-123/..."*).
*   **Recursive Search**: Melakukan query otomatis ke tabel `vision_results` atau `mcp_korespondensi_unified` untuk mencari dokumen dengan nomor tersebut.
*   **Digital Thread**: Membangun *thread* percakapan surat-menyurat di database sehingga user bisa melihat histori "balas-berbalas" surat dalam satu tampilan.

### 2. NER (Named Entity Recognition) Enhancement
**Tujuan**: Klasifikasi entitas yang lebih dalam di dalam isi surat.
*   **Unit Kerja & Jabatan**: Mengidentifikasi unit kerja pengirim/penerima secara otomatis meskipun format penulisan bervariasi (Fuzzy matching terhadap Master Data Unit).
*   **Ekstraksi Nilai**: Menangkap entitas numerik seperti nilai anggaran, jumlah orang, atau tanggal kegiatan yang disebutkan di dalam isi surat.

### 3. Cross-Layer Data Synchronization
**Tujuan**: Menghilangkan sekat antara data fisik (OCR) dan data administratif (Spreadsheet/Staging).
*   **Auto-Linker**: Menggunakan *fuzzy logic* untuk mencocokkan hasil OCR `vision_results` (Layer 3) dengan entri di `korespondensi_raw_pool` (Layer 1) berdasarkan Nomor + Tanggal.
*   **Metadata Enrichment**: Mengisi kekosongan data di Layer 1 (misal: perihal yang terpotong di Excel) menggunakan hasil OCR yang lebih akurat dari dokumen fisik.

### 4. Vision-Language Integration (VLM)
**Tujuan**: Menggunakan model seperti Gemini 1.5 Pro untuk tugas yang sangat kompleks.
*   **Handwriting Interpretation**: Membaca disposisi tulisan tangan yang tumpang tindih dengan teks cetak.
*   **Visual Sentiment**: Mendeteksi urgensi dokumen dari elemen visual (stempel "SEGERA" warna merah atau paraf pimpinan).

## 📅 Timeline & Prioritas
1.  **Q2 2026**: Implementasi "Hubungan Referensi" (Reference Linking).
2.  **Q3 2026**: Penguatan Sinkronisasi Cross-Layer (Layer 1-3).
3.  **Q4 2026**: Integrasi VLM untuk interpretasi disposisi tulisan tangan.

---
*Dokumen ini merupakan pembaruan dari `docs/07-core-technical/gdrive-ocr-ai-pipeline.md` dan rencana strategis MCP Korespondensi.*
