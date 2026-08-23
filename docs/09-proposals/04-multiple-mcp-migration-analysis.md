# 📊 Analisis & Skema Pertimbangan Migrasi: Monolitik `mcp-unified` ke Modular `multiple-mcp-server-by-kimi`

**Tanggal Audit & Analisis:** 2026-08-10  
**Analis:** Antigravity (Senior AI Dev Engineer)  
**Status Proposal:** Draft Usulan Arsitektur (Tier-2 Source of Truth)  
**Target Repository:** [asepsafrudin/multiple-mcp-server-by-kimi](https://github.com/asepsafrudin/multiple-mcp-server-by-kimi)

---

## 1. Pendahuluan (Executive Summary)

Saat ini, ekosistem MCP (Model Context Protocol) di `/home/aseps/MCP` menggunakan server monolitik terpadu bernama **`mcp-unified`**. Server ini mengintegrasikan seluruh fungsi memori, knowledge base (RAG), manajemen skill, integrasi bot (Telegram & WhatsApp), scheduler daemon, dan API internal dalam satu proses besar berbasis FastAPI/Starlette.

Repository target, **`multiple-mcp-server-by-kimi`**, menawarkan pendekatan alternatif yang **modular dan terisolasi**. Pendekatan ini membagi server menjadi 5 server mandiri berbasis framework **`FastMCP`** dan menggunakan **SQLite + sqlite-vec + FTS5 (Local-First)** sebagai penyimpanan utamanya.

Dokumen ini disusun untuk memberikan evaluasi mendalam mengenai pro, kontra, dampak sistem, dan rekomendasi strategi jika kita melakukan migrasi ke arsitektur modular tersebut.

---

## 2. Perbandingan Arsitektur & Fitur

| Dimensi Analisis | `mcp-unified` (Monolitik Saat Ini) | `multiple-mcp-server-by-kimi` (Modular Target) |
| :--- | :--- | :--- |
| **Arsitektur Kode** | Monolitik. Seluruh komponen berjalan dalam satu codebase dengan plugin terpadu. | Modular. Terbagi menjadi 5 server mandiri: `core`, `memory`, `knowledge`, `skills`, dan `bridge`. |
| **Framework SDK** | Low-level MCP Python SDK (FastAPI/Starlette integration). | High-level `FastMCP` (v3.0+), kode lebih ringkas menggunakan decorator `@mcp.tool()`. |
| **Penyimpanan Utama** | **PostgreSQL** + **pgvector** (Skema multi-namespace terpusat). | **SQLite** + **sqlite-vec** + **FTS5** (Local-first, per-database file). |
| **Embedding Model** | Ollama (`all-minilm` - **384 Dimensi** untuk memories). | Ollama (`nomic-embed-text` - **768 Dimensi** secara default). |
| **Integrasi Eksternal** | WhatsApp Gateway, Telegram Bot polling daemon, GDrive, Gmail. | Gmail, Telegram, Gemini, Vision (Hanya sebagai tool sekali panggil). |
| **Background Services** | Scheduler otonom (`mcp-scheduler`), web dashboard control (`/admin/services`). | Tidak ada daemon background otonom; murni dipicu oleh panggilan tool. |
| **Skalabilitas & Worker** | Mode terdistribusi dengan RabbitMQ + Celery/Worker Nodes. | Single-node, difokuskan pada penggunaan lokal/desktop IDE. |
| **Alokasi Port (SSE)** | Menggunakan 2 port utama: `8000` (SSE) dan `8001` (Dashboard UI). | Memerlukan 5 port berbeda jika semua dijalankan dalam mode SSE. |

---

## 3. Kelebihan Migrasi ke Modular Suite (Pros)

### 🟢 1. Isolasi Kegagalan (Fault Isolation)
Dalam sistem monolitik, jika terjadi kegagalan database PostgreSQL atau error runtime pada library pihak ketiga (misalnya kegagalan auth Gmail atau error WhatsApp Baileys), seluruh server `mcp-unified` dapat mengalami crash. Dengan arsitektur modular, jika `bridge` server mengalami masalah credential, 4 server lainnya (`core`, `memory`, `knowledge`, `skills`) akan tetap berfungsi normal tanpa mengganggu aktivitas IDE agent.

### 🟢 2. Efisiensi Resource (Resource Footprint)
`multiple-mcp-server-by-kimi` menggunakan SQLite lokal (`sqlite-vec`). Ini menghilangkan kewajiban menjalankan container PostgreSQL dan pgvector yang berat di mesin lokal. Penggunaan Redis bersifat opsional sebagai caching layer saja. Ini sangat cocok untuk lingkungan lokal dengan memori terbatas.

### 🟢 3. Penyederhanaan Kode (Code Maintainability)
Penggunaan framework `FastMCP` menyederhaan deklarasi alat. Tidak ada lagi mapping schema manual (Zod-like schema) dan parsing JSON-RPC yang rumit. Penulisan fungsi Python biasa didekorasi langsung dengan `@mcp.tool()`, membuat pemeliharaan kode baru jauh lebih cepat.

### 🟢 4. Kemudahan Integrasi Editor
Editor modern seperti Cline atau Cursor dapat mengelola server MCP secara independen. Kita dapat mengaktifkan `mcp-core-tools` and `mcp-memory-server` saja ketika memprogram secara offline, dan hanya mengaktifkan `mcp-bridge` ketika membutuhkan akses internet.

---

## 4. Tantangan & Risiko Migrasi (Cons / Risks)

> [!WARNING]  
> Migrasi penuh (Opsi A) secara langsung akan merusak fungsionalitas otonom dan integrasi aktif yang saat ini berjalan di server `/home/aseps/MCP`.

### 🔴 1. Kehilangan Fitur Otonom (Feature Parity Gap)
Sistem `mcp-unified` saat ini bukan sekadar MCP Server, melainkan **Central Agent Hub** yang memiliki:
*   **WhatsApp Gateway & Telegram Bot active polling**: Layanan background yang mendengarkan pesan masuk secara real-time untuk memicu agen AI.
*   **Systemd Scheduler**: Cron job daemon terintegrasi yang memicu tugas otomatis secara terjadwal.
*   **Admin UI Web Control**: Dashboard di port `8001` untuk melihat status, me-restart bot, dan memantau antrean RabbitMQ.
*   **Mode Terdistribusi (Worker Nodes)**: Pemrosesan tugas paralel di background.
Semua fitur ini **TIDAK ADA** di dalam suite modular `multiple-mcp-server-by-kimi`.

### 🔴 2. Perbedaan Dimensi Vektor (Vector Incompatibility)
Database PostgreSQL saat ini menggunakan model `all-minilm` dengan dimensi vektor **384** (tabel `memories`). Sedangkan modular suite menggunakan `nomic-embed-text` (**768 dimensi**). Jika kita bermigrasi, data memori jangka panjang (LTM) dan data RAG dokumen yang lama tidak dapat dipindahkan langsung secara biner. Kita harus melakukan proses **re-embedding ulang seluruh data** (LTM & RAG dokumen), yang memakan waktu dan kuota token LLM.

### 🔴 3. Rusaknya Dependensi Cron Job & ETL
Sistem kita saat ini mengandalkan 13+ cron job aktif (tercatat di [config/cron-registry.json](file:///home/aseps/MCP/config/cron-registry.json)):
*   `process_arsip_to_vision.py` (OCR arsip tiap jam).
*   `abstract_ltm_to_knowledge.py` (Destilasi LTM ke RAG tiap hari).
*   `generate_arsip_vectors.py` (Vektorisasi arsip).
Semua skrip ini terikat erat pada database PostgreSQL terpusat. Mengubah backend ke SQLite lokal per-server berarti kita harus menulis ulang seluruh script ETL pendukung ini agar sinkron dengan SQLite.

### 🔴 4. Kompleksitas Manajemen Port & Layanan
Jika dijalankan dalam mode SSE (Server-Sent Events), kita harus memantau 5 proses server Python sekaligus. Berdasarkan aturan **Port Registry** ([docs/04-operations/08-port-registry.md](file:///home/aseps/MCP/docs/04-operations/08-port-registry.md)), kita harus mengalokasikan 5 port berurutan (misal `8100-8104`) dan memperbarui registry agar tidak bentrok dengan port sistem lain (seperti WhatsApp Bot di `3001` atau OCR Server di `8090`).

---

## 5. Strategi Migrasi yang Diusulkan

Terdapat tiga skenario migrasi yang dapat dipertimbangkan:

### Opsi A: Migrasi Penuh (Clean Slate Migration)
*   **Deskripsi:** Menghapus `mcp-unified` lama dan menggunakan `multiple-mcp-server-by-kimi` sebagai tulang punggung baru.
*   **Dampak:** Kehilangan seluruh dashboard UI, sistem bot real-time, scheduler daemon, dan mode terdistribusi. Seluruh database PostgreSQL harus diekspor dan di-embed ulang ke SQLite.
*   **Rekomendasi:** ❌ **Sangat Tidak Direkomendasikan** karena menurunkan kapasitas operasional secara drastis.

### Opsi B: Migrasi Hybrid (Recommended) 🌟
*   **Deskripsi:** Memisahkan peran backend. 
    1.  **Monolitik `mcp-unified`** tetap berjalan di server sebagai background daemon untuk menangani: WhatsApp/Telegram bots listener, scheduler, web dashboard control, dan koneksi ke PostgreSQL.
    2.  **Modular MCP Suite** dipasang sebagai extension khusus untuk **Agent IDE (VSCode/Cursor/Cline)**. File konfigurasi `blackbox_mcp_settings.json` di-update untuk memetakan server modular (`mcp-core`, `mcp-memory`, `mcp-knowledge`, `mcp-skills`) untuk interaksi pair-programming sehari-hari.
*   **Dampak:** Kita mendapatkan keandalan dan kecepatan FastMCP di sisi IDE, sementara stabilitas bot real-time dan scheduler background di sisi server tetap terjaga.
*   **Sinkronisasi:** Kita menggunakan cron job harian untuk mensinkronkan SQLite memori lokal ke PostgreSQL pusat (atau sebaliknya).

### Opsi C: Refaktorisasi Bertahap (In-place Refactoring)
*   **Deskripsi:** Tetap mempertahankan satu server `mcp-unified`, namun melakukan refaktorisasi internal secara bertahap:
    1.  Mengganti parser manual dengan decorator `FastMCP` di dalam `mcp_server.py`.
    2.  Mempertahankan PostgreSQL sebagai Single Source of Truth, tetapi menambahkan SQLite fallback engine seperti pada kode target.
    3.  Membuat modul-modul tool di bawah folder `plugins/` terpisah dengan struktur domain yang bersih seperti di `servers/` target.
*   **Dampak:** Membutuhkan waktu development untuk memodifikasi server monolitik saat ini, tetapi tidak mengubah konfigurasi editor dan port sistem.

---

## 6. Pre-flight & Langkah Migrasi (Jika Opsi B/C Dipilih)

Jika pengguna memutuskan untuk melakukan integrasi/migrasi hybrid (Opsi B):

1.  **Pendaftaran Port Registry:**
    Daftarkan port baru untuk 5 modular server di [config/port-registry.json](file:///home/aseps/MCP/config/port-registry.json):
    *   `8100` -> `mcp-core-tools`
    *   `8101` -> `mcp-memory-server`
    *   `8102` -> `mcp-knowledge-server`
    *   `8103` -> `mcp-skills-server`
    *   `8104` -> `mcp-bridge-server`

2.  **Penyelarasan Skema SQLite & Postgres:**
    Modifikasi `shared/db.py` di repo modular agar dapat membaca dari PostgreSQL sebagai opsi konfigurasi `.env` (`DATABASE_URL`), sehingga kita tidak perlu kehilangan data memori lama dan dapat terus menggunakan tabel PostgreSQL `memories` yang sudah ada (dengan dimensi 384).

3.  **Refactoring Cron Jobs:**
    Pastikan script sinkronisasi seperti `sync_knowledge_to_ltm.py` and `abstract_ltm_to_knowledge.py` diubah untuk membaca dari DB SQLite lokal milik modular server jika SQLite diaktifkan.

---

## 7. Kesimpulan & Rekomendasi Antigravity
 
 > [!TIP]
 > **Rekomendasi Utama:** Jalankan **Opsi B (Hybrid)**.  
 > Jangan matikan `mcp-unified` saat ini karena ia bertindak sebagai pusat komunikasi real-time (WhatsApp/Telegram bot listener) dan scheduler operasional. Namun, untuk produktivitas development Anda di IDE (Cursor/Cline), gunakan modular server berbasis `FastMCP` untuk mempercepat pemanggilan tool (LTM, RAG workspace, dan core tools) secara local-first dengan SQLite.
 
---

## 8. Status Implementasi & Catatan Penyelesaian (Update 2026-08-10)

> [!NOTE]  
> **Status:** ✅ **COMPLETED & FULLY INTEGRATED**  
> Rekomendasi **Opsi B (Migrasi Hybrid)** telah disetujui oleh pengguna dan berhasil diimplementasikan penuh.

### Hasil Eksekusi & Integrasi:
1.  **Repository Setup & Isolation:** Repo `multiple-mcp-server-by-kimi` telah di-clone ke `/home/aseps/MCP/services/modular-mcp/` (git-ignored di repo utama) dan dikelola di branch khusus **`workspace-antigravity`** di GitHub Anda untuk menjaga kebersihan branch `main`.
2.  **Port Allocation:** Port **`8100-8107`** resmi dialokasikan untuk server modular dan dicatat di `port-registry.json`.
3.  **LTM Database & 768-dim Embedding Sync:** Skrip sinkronisasi [sync_postgres_to_sqlite.py](file:///home/aseps/MCP/services/modular-mcp/scripts/sync_postgres_to_sqlite.py) telah dijalankan. Semua **138 memori** dari PostgreSQL telah disalin ke database SQLite `memory_v2.db` lokal di folder `storage/admin_data/`, dengan embedding baru yang di-generate menggunakan model `nomic-embed-text` (768 dimensi) melalui Ollama lokal.
4.  **IDE Configuration (Cline & Blackbox):** Konfigurasi editor di `blackbox_mcp_settings.json` dan `.vscode/mcp.json`, serta pengaturan global/user di `.cursor-server` dan `.antigravity-server` (`cline_mcp_settings.json`) telah di-update secara native untuk memicu 4 server core modular (`core`, `memory`, `knowledge`, `skills`) via stdio.
5.  **Token Footprint Optimization:** Untuk menghemat jendela konteks dan mencegah bloat:
    *   Hanya 4 server modular penting (`core`, `memory`, `knowledge`, `skills`) yang diaktifkan di editor, sedangkan 4 server bridge lainnya dinonaktifkan dari IDE.
    *   Sebanyak 11 referensi keterampilan (skills) besar didaftarkan ke daftar `"exclude"` di `.agents/skills.json` untuk menghemat memori token.
    *   Server `mcp-unified` monolitik tetap berjalan stabil di latar belakang khusus untuk daemon WhatsApp/Telegram & scheduler berkala.
