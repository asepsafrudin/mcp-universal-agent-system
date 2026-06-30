# Proposal: Semantic & Self-Healing Office Document Ecosystem (MCP Integration)

## 🎯 Visi & Relevansi MCP
Gagasan sistem manipulasi dokumen masa depan berbasis **AI-Agentic Ready** dengan pendekatan *self-healing* dan manipulasi semantik **sangat bisa dan relevan untuk diterapkan di dalam ekosistem MCP (Model Context Protocol) Unified saat ini**. 

Arsitektur MCP yang telah didekomposisi menjadi **4-Layer (Agents ➔ Skills ➔ Tools ➔ Core)** menyediakan fondasi modular yang sempurna untuk memisahkan logika kueri, eksekusi visual, koordinasi AI, dan memori jangka panjang (LTM).

---

## 🗺️ Pemetaan Roadmap 4 Fase ke Arsitektur 4-Layer MCP

Berikut adalah bagaimana gagasan empat fase Anda masuk ke dalam arsitektur MCP Unified:

```mermaid
graph TD
    subgraph Layer 4: Agents
        A1[Self-Healing Orchestrator Agent]
        A2[Document Generator Agent]
    end

    subgraph Layer 3: Skills
        S1[Semantic Alignment & Proximity Matcher]
        S2[Visual Audit & Layout Shift Detector]
        S3[RAG context-cross-reference]
    end

    subgraph Layer 2: Tools
        T1[docxtpl / openpyxl Tool]
        T2[LibreOffice PDF Converter Tool]
        T3[docTR / VLM OCR Engine Tool]
    end

    subgraph Layer 1: Core
        C1[PostgreSQL + pgvector LTM]
        C2[Task Registry & Workspace Hygiene]
    end

    A1 --> S1 & S2
    A2 --> S3
    S1 --> T1
    S2 --> T2 & T3
    S3 --> C1
    T3 --> C2
```

---

## 🛠️ Analisis Teknis dan Kesiapan Ekosistem Saat Ini

Dalam repositori ini, beberapa komponen dari gagasan Anda **sudah diimplementasikan** atau **memiliki fondasi yang kuat**:

### Fase 1: Standardisasi Layer Semantik (Clean Markdown)
*   **Status Kesiapan**: **Sangat Tinggi**.
*   **Fondasi yang Ada**:
    *   Sistem OCR kita telah bermigrasi dari Tesseract/Mindee docTR ke **Mindee docTR (v1.0.1)** yang diakselerasi GPU di Google Colab.
    *   Kita memiliki algoritma **Proximity & Semantic Weighted Matching** yang secara dinamis menyatukan teks terfragmentasi akibat pergeseran tata letak (*layout shifts*).
    *   *Next Steps*: Mengintegrasikan parser `Mammoth` (untuk docx) dan memperkuat penanganan XML (`lxml`) pada tingkat *Tools* untuk membersihkan tag `<w:t>` yang terfragmentasi (*split runs*) sebelum LLM memproses isi teks.

### Fase 2: Pipeline Otomatisasi (Generative Templates)
*   **Status Kesiapan**: **Tinggi**.
*   **Fondasi yang Ada**:
    *   Terdapat sub-folder `korespondensi-server/templates_doc/` yang berisi template korespondensi dinas.
    *   Saat ini kita menggunakan ekstraksi data terstruktur JSON (menggunakan Ollama Llama 3.2 lokal) untuk mengekstrak metadata dari naskah fisik.
    *   *Next Steps*: Mengembangkan *Skill* pengisi template otomatis menggunakan `docxtpl` yang mengambil data dari database PostgreSQL dan menyuntikkannya langsung ke template bersangkutan.

### Fase 3: Integrasi Audit Visual & Self-Healing (Loop Koreksi)
*   **Status Kesiapan**: **Sedang-Tinggi (Dalam Pengembangan)**.
*   **Fondasi yang Ada**:
    *   Pipeline Google Colab yang mengeksekusi docTR secara masif dan menyinkronkan data secara bertahap (*incremental sync*) ke server lokal.
    *   Penerapan model deteksi objek **YOLO11** di Colab yang dilatih khusus untuk mendeteksi elemen-elemen dokumen resmi kementerian.
    *   *Next Steps*:
        1.  Membangun *Tool* berbasis CLI `libreoffice --headless --convert-to pdf` di lingkungan server lokal atau Colab.
        2.  Membuat skrip *Skill* yang mengonversi dokumen hasil render ke PDF, memindainya dengan model vision (seperti VLM lokal / Google Vision / docTR), dan mendeteksi apakah ada teks yang melebihi batas koordinat (layout bleeding).
        3.  Jika terdeteksi kegagalan visual, **Self-Healing Agent** akan merevisi variabel template atau parameter spasi, lalu melakukan render ulang.

### Fase 4: Ekosistem Dokumen Cerdas Berbasis LTM
*   **Status Kesiapan**: **Tinggi (Infrastruktur Dasar Siap)**.
*   **Fondasi yang Ada**:
    *   Kita menggunakan database PostgreSQL 16 dengan ekstensi `pgvector` untuk menyimpan memori jangka panjang (*Long-Term Memory* / LTM) dari naskah dinas.
    *   Model AI lokal (Ollama) digunakan untuk mengekstrak pejabat penandatangan (*signer*) dan menghasilkan ringkasan eksekutif (*summary*) dari setiap naskah yang berhasil diproses.
    *   *Next Steps*: Menyediakan *Tool* embedding otomatis menggunakan model lokal (misal: HuggingFace/Ollama embeddings) yang melakukan *cross-reference* data historis di LTM saat dokumen baru sedang dalam rancangan di Fase 2 untuk mencegah inkonsistensi hukum atau anomali data keuangan.

---

## 📋 Rencana Aksi Integrasi bertahap (Implementation Plan)

### Fase 1: Pembuatan Tool Pengonversi Semantik
*   **Tindakan**: Buat file `mcp-unified/tools/document_converter_tool.py` yang membungkus pustaka `Mammoth` dan parser XML `lxml` untuk membersihkan dokumen mentah menjadi Clean Markdown.
*   **Skema Input**: Dokumen `.docx` / `.xlsx` mentah.
*   **Skema Output**: Clean Markdown dengan XML tag yang sudah dide-fragmentasi.

### Fase 2: Integrasi Template Engine
*   **Tindakan**: Implementasikan `mcp-unified/skills/template_injection_skill.py` menggunakan `docxtpl`. Pustaka ini memadukan data terstruktur JSON (hasil parsing LLM/Core) dengan file template `.docx` yang bersih.

### Fase 3: Engine Self-Healing (LibreOffice + Vision Check)
*   **Tindakan**:
    1.  Integrasikan perintah CLI `libreoffice --headless` sebagai bagian dari core tool eksekusi sistem.
    2.  Gunakan output koordinat spasial dari docTR/YOLO11 untuk memverifikasi posisi teks hasil render (apakah koordinat teks $\le$ batas margin halaman).
    3.  Terapkan logika evaluasi pada sub-agent untuk melakukan kompensasi spasi/font secara otomatis.

### Fase 4: Auto-Embed & Memory Sync
*   **Tindakan**: Hubungkan pipeline paska-validasi dengan PostgreSQL `pgvector` untuk otomatisasi indeksasi naskah yang lolos sensor visual langsung ke basis data LTM.

---

> [!IMPORTANT]
> Penerapan gagasan ini tidak memerlukan penggantian infrastruktur, melainkan **peningkatan fitur** pada layer-layer yang sudah ada. Framework MCP Unified didesain modular agar fungsionalitas visual audit (VLM) dan generator template (`docxtpl`) dapat dipasang sebagai *Tools* & *Skills* baru tanpa merusak sistem korespondensi yang sedang berjalan.
