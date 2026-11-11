# Workspace Agent Rules — Protokol Operasional MCP Unified Hub

> **Sumber aturan kanonik (Tier 2).** Rulebook lengkap 14 protokol wajib bagi seluruh
> AI Agent di workspace `/home/aseps/MCP`. Dipakai Cline/Kimi/Cursor via symlink
> (`AGENT_RULES.md`, `.kimi-code/AGENTS.md`, `.blackboxrules`), dan dimuat Command Code
> melalui loader root [`AGENTS.md`](../AGENTS.md) (`@`-inline). Jangan membuat
> salinan kelima.

Pedoman operasional wajib bagi seluruh AI Agent di workspace ini: interaksi database
relasional (PostgreSQL via `sql-mcp-server`), storage isolation, LTM/MemForge, port/cron
registry, larangan sudo, riset legal, dan OCR RunPod.

---

## 🛡️ 1. Protokol Keselamatan Data (Data Loss Prevention)

Saat Anda mendeteksi perintah kueri penulisan yang berpotensi menghapus atau mengubah data dalam skala besar (`DELETE`, `TRUNCATE`, `DROP`), Anda **WAJIB** mematuhi prosedur berikut:

### Langkah Pra-Eksekusi:
1.  **Analisis Dampak (Impact Analysis)**:
    - Sebelum mengeksekusi DML/DDL destruktif, panggil tool `get_table_stats` dan `count_rows` pada tabel sasaran.
    - Panggil kueri `SELECT COUNT(*)` atau hitung estimasi baris yang akan terpengaruh.
2.  **Pemberian Konfirmasi Berbasis Data**:
    - Jangan meminta izin secara abstrak. Sajikan data statistik riil kepada pengguna.
    - Contoh format permintaan konfirmasi:
      > [!CAUTION]
      > **PERINGATAN DETEKSI Kueri DESTRUKTIF**
      > Anda meminta penghapusan data pada tabel `korespondensi_raw_pool`.
      > - **Total Baris Saat Ini:** 12,450 baris
      > - **Estimasi Baris Terdampak:** 450 baris (berdasarkan filter `WHERE tanggal_masuk < '2026-01-01'`)
      > - **Ukuran Tabel Fisik:** 4.2 MB
      > Apakah Anda memberikan konfirmasi eksplisit untuk menjalankan kueri ini?
3.  **Eksekusi Aman**:
    - Kueri modifikasi hanya boleh dijalankan setelah pengguna memberikan konfirmasi tertulis yang jelas dalam percakapan, dengan menyetel parameter `"confirm": true` pada tool `execute_sql` atau `execute_transaction`.

---

## 🧹 2. Protokol Pembersihan Data (Data Autocleaning & ETL)

Sebelum melakukan pembersihan data (*data cleaning*) atau migrasi skema tabel, ikuti langkah wajib berikut untuk menjamin integritas skema:

1.  **Inspeksi Skema Kolom**:
    - Selalu panggil tool `describe_table` untuk melihat kolom, tipe data, dan atribut `IS_NULLABLE` dari tabel target. Jangan pernah mengasumsikan nama kolom secara buta.
2.  **Peta Constraints & Hubungan**:
    - Panggil tool `get_table_constraints` untuk memeriksa keberadaan *Primary Key*, *Foreign Key*, atau aturan constraint lainnya. Hal ini mencegah kegagalan transaksi akibat pelanggaran relasi tabel.
3.  **Koreksi Tipe Data**:
    - Pastikan nilai masukan baru yang akan dimasukkan atau di-update telah divalidasi tipe datanya agar tidak memicu error *casting* database pada runtime PostgreSQL.

---

## ⚡ 3. Protokol Kinerja Kueri (Query Performance Optimization)

Mengingat database korespondensi menangani volume dokumen hukum yang terus meningkat, pastikan setiap kueri berjalan secara optimal:

1.  **Analisis Cost Plan**:
    - Untuk kueri pencarian kompleks yang melibatkan `JOIN` multi-tabel atau pencarian substring (`ILIKE`), gunakan tool `explain_query` untuk memverifikasi apakah kueri tersebut menggunakan indeks atau melakukan *Full Table Scan*.
2.  **Pemeriksaan Indeks Aktif**:
    - Sebelum memodifikasi kueri filter, panggil `get_table_indexes` untuk mengetahui kolom mana saja yang telah diindeks, dan prioritaskan penggunaan kolom-kolom berindeks tersebut di dalam klausa `WHERE`.
3.  **Transaksi Atomik Terbatas**:
    - Saat menggunakan `execute_transaction`, batasi jumlah baris atau statement di dalamnya agar tidak mengunci tabel (*table lock*) terlalu lama yang dapat mengakibatkan kemacetan layanan dashboard web korespondensi.

---

*Versi Aturan: 1.0 | Berlaku Sejak: 2026-07-02*

---

## 📁 4. Protokol Manajemen File & Artefak (Storage Isolation)

Ketika Agen membuat laporan (*report*), menyimpan konfigurasi/state persisten, atau mengelola dataset biner, file **WAJIB** disimpan ke dalam taksonomi `storage/` (misal: `storage/reports/`, `storage/admin_data/`). 
**DILARANG** membuat file output data, log persisten, atau JSON *state* statis di dalam direktori *source code* (seperti `core/` atau `scripts/`). Patuhi prinsip *Code is Code, Data is Storage*.

---

## 🧠 5. Protokol Long Term Memory (LTM), MemForge Native & Memory Quantization

Untuk mencegah pencemaran data di database `mcp_knowledge` (PostgreSQL 16 + pgvector) serta SQLite lokal (`memory_v2.db` via `sqlite-vec`), seluruh agen **WAJIB** mematuhi aturan berikut saat menyimpan memori jangka panjang:

### 1. Standar Tools Agentic Memory (MemForge Native) — Wajib
Sejak integrasi **TASK-116**, operasi memori tingkat agen **WAJIB** menggunakan suite tools native MemForge di `mcp-unified`:
- `agent_remember`: Menyimpan observasi dengan kuantisasi otomatis JSON padat, scoring `importance` (0.0–1.0), dan embedding vector 384-dim (`all-minilm`).
- `agent_recall`: Mengambil memori relevan menggunakan strategi pencarian hybrid (cosine similarity + heuristic importance + keyword fallback) dengan batasan `token_budget`.
- `agent_forget`: Menghapus memori spesifik berdasarkan `memory_id` sekaligus membersihkan entitas graf terkait.
- `agent_memory_stats`: Memantau agregasi jumlah memori, rata-rata importance, dan distribusi tipe memori per namespace.

Untuk kode di dalam `services/ai-orchestrator`, gunakan wrapper resmi:
```python
from memory.native_memory_client import NativeMemoryClient
from memory.hooks import recall_context_sync, remember_result_background
```

### 2. Isolasi Namespace & Taksonomi Resmi Ditjen PUU/Bangda (Zero-Leakage Policy)
- **DILARANG KERAS** menggunakan namespace `default`.
- **Taksonomi Namespace Agen Resmi (`puu:{domain}:{agent}`):**
  - `puu:regulasi:pencari` — Agen Pencari & Analisis Regulasi (UU 23/2014, Permendagri)
  - `puu:dokumen:verifikator` — Agen Verifikasi & Uji Sahih Dokumen
  - `puu:naskah:penyusun` — Agen Perancang Naskah Dinas & Legal Drafter
  - `puu:korespondensi:koordinator` — Agen Tata Persuratan & Srikandi Bridge
  - `puu:legal:analyst` — Agen Ahli Hukum Madya (6 Dimensi BPHN & 7 Pilar DIM)
  - `puu:system:orchestrator` — AI Orchestrator Supervisor (akses supervisi lintas namespace)
- **Shared Namespaces (Lintas Agen):** `shared_legal`, `shared_admin`, `shared_tech`, `shared_general`.
- **Aturan Zero-Leakage (Isolasi Ketat):** Agen domain regulasi dilarang mengakses namespace korespondensi atau verifikator dokumen. Upaya akses lintas batas akan otomatis ditolak dengan status error.

### 3. Konsistensi Dimensi Vektor (Embedding Models)
Penyimpanan memori terbagi menjadi 2 standar model embedding karena beroperasi dalam **Mode Hybrid**:
- **Penyimpanan PostgreSQL (Background Daemon/Backup):**
  - **Tabel `memories` (LTM / MemForge):** Menggunakan model `all-minilm` (**384 dimensi**).
  - **Tabel `knowledge_documents` (RAG / Dokumen):** Menggunakan model `nomic-embed-text` (**768 dimensi**).
- **Penyimpanan SQLite + sqlite-vec (Active IDE native stdio):**
  - **Tabel `memories` & `knowledge`:** Menggunakan model `nomic-embed-text` (**768 dimensi**) secara default via Ollama.
- **DILARANG** memasukkan dimensi vektor yang salah ke masing-masing backend database karena akan merusak index pencarian.

### 4. Jembatan Sinkronisasi Hybrid (SQLite & PostgreSQL)
- Untuk menyelaraskan data memori dari PostgreSQL (384-dim) ke SQLite lokal (768-dim), jalankan skrip sinkronisasi berkala:
  `python3 /home/aseps/MCP/services/modular-mcp/scripts/sync_postgres_to_sqlite.py`
- Skrip ini otomatis men-generate ulang embedding 768 dimensi via Ollama untuk kompatibilitas SQLite-vec.

### 5. Skema Memory Quantization (Penyaringan Noise)
Sebelum menyimpan memori ke dalam database LTM, kuantisasi semantik wajib dijalankan:
- `agent_remember` secara otomatis mengompresi teks mentah menjadi JSON padat:
  ```json
  {
      "dense_content": "A high-density summary of what happened and what was learned.",
      "entities": ["list", "of", "key", "entities"],
      "facts": ["fact 1", "fact 2"],
      "outcome": "success|fail|in_progress"
  }
  ```
- **Sanitasi Masukan:** Teks di-sanitize dari karakter null/non-printable dan dipotong maksimal **2000 karakter** sebelum embedding guna mencegah error HTTP 400 di inference engine.

### 6. Lokasi Penyimpanan File LTM & Rutinitas Snapshot (Storage Isolation)
Penyimpanan persisten berkas cadangan memori wajib mengikuti prinsip *Storage Isolation* (AGENTS.md §4):
📂 `storage/admin_data/ltm_snapshots/`

- **Rutinitas Ekspor Snapshot:** Jalankan skrip ekspor berkala:
  `/home/aseps/MCP/.venv/bin/python scripts/export_ltm_snapshots.py`
- **Konvensi Penamaan:** `{namespace}_{timestamp}.json.gz` (misalnya: `puu_regulasi_pencari_20261001_102030.json.gz`).
- **Rotasi Otomatis:** File snapshot yang berusia lebih dari 30 hari otomatis dirotasi.
- **DILARANG KERAS** menyimpan file LTM sementara di root directory maupun di folder `scratch/`. Semua harus tersentralisasi di `ltm_snapshots/`.

---

*Versi Aturan: 2.8 | Diperbarui Sejak: 2026-10-01 (TASK-116: Integrasi Penuh MemForge Native Memory, Zero-Leakage Taxonomy & Storage Snapshots)*

## 🔗 6. Protokol Integrasi MCP & Tiered Source of Truth (Wajib)

Pada setiap awal sesi atau saat mengerjakan task kompleks, Anda (Agent) WAJIB melakukan inisialisasi berikut:
1. Periksa posisi branch aktif, status *working tree*, dan kronologi Git Graph terbaru dengan menjalankan `git status -sb && git log -n 8 --oneline`. Gunakan riwayat *atomic commits* tersebut sebagai basis pengetahuan episodik lintas-sesi.
2. Baca file `cline_config.json` dan `.clinerules` (opsional — jika file tidak ada, lanjutkan tanpa keduanya, jangan anggap gagal sebagai blocker diam-diam) menggunakan tool `view_file`.
3. Patuhi hierarki kebenaran (Tiered Source of Truth) yang didefinisikan di dalam file tersebut (jika ada), di mana memori Antigravity (Tier 1) dan direktori `docs/00-meta/` (Tier 2) memiliki prioritas referensi tertinggi.
4. Konfirmasi bahwa pengaturan seperti `ENFORCE_BLACKBOX_PROTOCOL` dan `ENFORCE_NAMESPACE` bernilai `true` dan harus selalu diterapkan di sesi ini.

### Stack MCP Aktif (Update 2026-08-11)
Konfigurasi MCP Cline saat ini menggunakan **`core/mcp-unified`** sebagai server utama, dengan 5 server aktif:
- `mcp-unified` (stdio) → `.venv/bin/python scripts/run_mcp_unified_stdio.py` (env di-load dari `config/env/`)
- `mcp-unified-sse` (sse) → `http://localhost:8000/sse` (persistent daemon)
- `symbol-indexer` & `semantic-tools` (native di `mcp-unified`) → menggantikan Serena untuk navigasi kode, definisi simbol, dan analisis AST
- `rust-mcp-filesystem` (stdio) → `npx @rustmcp/rust-mcp-filesystem`
- `mcp-github-bridge` (stdio) → `/bin/bash services/modular-mcp/scripts/run_github_bridge.sh` (15 tools GitHub)
- `mcp-supabase-bridge` (stdio) → `/bin/bash services/modular-mcp/scripts/run_supabase_bridge.sh` (10 tools Supabase)
*(Catatan: `serena` MCP telah dinonaktifkan/retired dari stack aktif)*

**Aturan:**
- **DILARANG** hardcode secret (POSTGRES_PASSWORD, GITHUB_PAT, dll) di `cline_mcp_settings.json` — gunakan wrapper scripts yang memuat dari `config/env/`.
- Untuk pemetaan lengkap & detail, baca `docs/audit-cline-mcp-settings.md`.
- Suite `services/modular-mcp` adalah **legacy/terpisah** dan tidak aktif di Cline.

---

## 🧑‍💻 7. Protokol Kepemilikan File & Larangan Sudo di Workspace (Wajib)

> **Latar belakang:** Audit 2026-08-04 menemukan **218.189 file** di `/home/aseps/MCP` dimiliki `root:root` akibat perintah `sudo` yang dijalankan manual (terutama `sudo pip install` ke `.venv`, `sudo git`, `sudo mv/mkdir/sed`). Ini menyebabkan service systemd yang berjalan sebagai `aseps` gagal menulis log/state.

### 1. Larangan Sudo di Dalam Workspace (Wajib)
- **DILARANG KERAS** menjalankan `sudo` untuk operasi apa pun di dalam `/home/aseps/MCP` (termasuk `sudo pip install`, `sudo git`, `sudo mv`, `sudo mkdir`, `sudo sed`, `sudo chown`, `sudo chmod`).
- Workspace ini dimiliki `aseps:aseps`. Semua operasi file harus dijalankan **tanpa sudo** sebagai user `aseps`.
- Jika sebuah perintah membutuhkan `sudo` untuk berhasil di dalam workspace, itu adalah **tanda konfigurasi salah** — hentikan dan laporkan, jangan paksakan dengan sudo.

### 2. Instalasi Paket Python (Wajib)
- Gunakan interpreter langsung tanpa sudo: `/home/aseps/MCP/.venv/bin/pip install <paket>`.
- **DILARANG** `sudo /home/aseps/MCP/.venv/bin/pip install ...` — ini mengubah kepemilikan seluruh `.venv` menjadi root.

### 3. Operasi Git (Wajib)
- **DILARANG** `sudo git clone/add/commit/push` di dalam workspace.
- Jalankan git sebagai user `aseps` tanpa sudo.

### 4. Verifikasi Kepemilikan (Saat Mencurigai Masalah Izin)
Jika service gagal menulis file atau muncul `PermissionError`, lakukan audit cepat:
```bash
find /home/aseps/MCP -not -user aseps | head -20   # harus kosong
stat -c '%U:%G' /home/aseps/MCP                     # harus aseps:aseps
```
Jika ditemukan file root, kembalikan dengan:
```bash
sudo chown -R aseps:aseps /home/aseps/MCP
```
> ⚠️ `chown` adalah satu-satunya pengecualian yang diizinkan memakai `sudo`, dan hanya untuk **memperbaiki** kepemilikan — bukan untuk operasi rutin.

### 5. Service Systemd (Wajib)
- Semua service systemd yang mereferensikan `/home/aseps/MCP` **WAJIB** berjalan sebagai `User=aseps` (bukan root).
- Jika menemukan service dengan `User=root` yang menulis ke workspace, laporkan untuk dikonfigurasi ulang ke `aseps`.

---

## 🔌 8. Protokol Alokasi Port & Port Registry (Wajib)

Untuk menghindari konflik port jaringan di lingkungan lokal/WSL, semua agen **WAJIB** mengikuti prosedur alokasi port terpusat:

### 1. Konsultasi Port Registry Sebelum Memulai Layanan
- **DILARANG** membuka port baru secara acak untuk layanan apa pun.
- Sebelum meluncurkan, memperbarui, atau membuat konfigurasi port server (seperti Express, FastAPI, Uvicorn, Flask, dll.), baca file `config/port-registry.json` menggunakan `view_file`.
- Jika path proyek atau layanan Anda sudah memiliki port terdaftar di registry, Anda **WAJIB** menggunakan port tersebut.

### 2. Pendaftaran Layanan Baru
- Jika layanan benar-benar baru, cari port kosong di kisaran **8000–8999** (atau range user space yang sesuai).
- Verifikasi port tersebut belum digunakan dengan menjalankan `ss -tuln` (hindari menyertakan opsi `-p` agar kueri tidak hang).
- Tambahkan alokasi baru tersebut ke dalam file `config/port-registry.json` sebelum menjalankan server.

### 3. Dokumentasi & Referensi
- Panduan lengkap dan peta port aktif terdokumentasi secara resmi pada file `docs/04-operations/08-port-registry.md`.

---

## ⏰ 9. Protokol Manajemen Cron Job & Cron Registry (Wajib)

Untuk mencegah tugas terjadwal yang tumpang tindih (*resource contention*) atau crash akibat database lock, semua agen **WAJIB** mengikuti prosedur manajemen cron job berikut:

### 1. Konsultasi Cron Registry Sebelum Menambahkan Tugas
- **DILARANG** menambahkan tugas berkala (cron job) baru tanpa mengecek ketersediaan jadwal.
- Sebelum mendaftarkan cron job baru di crontab sistem, baca file `config/cron-registry.json` menggunakan `view_file`.
- Pastikan ekspresi jadwal cron Anda tidak berbenturan dengan tugas-tugas berat terjadwal lainnya (seperti ekstraksi dokumen berat, OCR, vectorization, dan backup).

### 2. Pendaftaran Tugas Baru
- Daftarkan tugas terjadwal baru ke dalam file `config/cron-registry.json` sebelum memasukkannya ke crontab sistem.
- Pastikan alokasi log output untuk cron job tersebut berada di folder `logs/` atau `storage/` demi mematuhi *storage isolation*.

### 3. Dokumentasi & Referensi
- Panduan lengkap dan peta jadwal cron aktif terdokumentasi secara resmi pada file `docs/04-operations/09-cron-registry.md`.

---

## 📊 10. Protokol Visualisasi Diagram & Artefak Canvas (Wajib)

Untuk menjaga kenyamanan visual pengguna dan mencegah tampilan kode mentah (*raw code*) di kolom chat IDE yang tidak mendukung rendering langsung:

### 1. Larangan Dump Kode Mentah Mermaid di Kolom Chat
- **DILARANG** mencetak diagram Mermaid kompleks sebagai kode mentah langsung di teks obrolan (*chat bubble*) tanpa menyediakan artefak canvas.
- Jika ringkasan alur dibutuhkan di teks obrolan, gunakan representasi visual **Unicode Box-Drawing Art** yang langsung terbaca.

### 2. Pembuatan Artefak Canvas Otomatis (Wajib)
- Setiap kali Agent menghasilkan laporan arsitektur, diagram alur (*flowchart*), ERD, urutan proses (*sequence diagram*), atau representasi grafis lainnya, Agent **WAJIB** membuat dokumen artefak markdown (`.md`) dengan metadata `UserFacing: true`.
- Lokasi artefak: `<appDataDir>/brain/<conversation-id>/<nama_diagram>.md`.
- File artefak tersebut akan otomatis membuka panel **Canvas / Artifacts** di IDE, sehingga diagram Mermaid ter-render secara grafis, interaktif, dan rapi.

### 3. Alternatif Viewer HTML Standar (Opsional)
- Untuk diagram interaktif mandiri yang memerlukan fitur *zoom/pan*, simpan salinan dokumen visual ke `storage/reports/<nama_diagram>.html` menggunakan pustaka Mermaid.js mandiri.

---

## 🛠️ 11. Protokol Ekosistem & Operasional MCP Unified (Native Awareness)

Agen **WAJIB** mengenali bahwa workspace ini ditenagai oleh **Hub MCP Unified** (`core/mcp-unified`) yang mengorkestrasi ±145 tools aktif dalam 16 domain kapabilitas:

### 1. Hierarki Eksekusi & Pemilihan Tool
- **Prioritaskan Tools Bawaan Ekosistem**: Sebelum menulis skrip ad-hoc atau memanggil CLI eksternal secara mentah, selalu periksa ketersediaan tool MCP yang sudah ada:
  - *Agentic Memory (MemForge Native)*: Gunakan `tools/agent_memory_tools.py` (`agent_remember`, `agent_recall`, `agent_forget`, `agent_memory_stats`) dengan isolasi namespace `puu:{domain}:{agent}`.
  - *Manipulasi Dokumen*: Gunakan suite `tools/office/` (42 tools DOCX, XLSX, PDF, PPTX, dan Jinja template).
  - *Analisis Yuridis/Regulasi*: Gunakan `tools/legal_tools.py` (16+ tools: 6 Dimensi BPHN & 7 Pilar DIM v2.0).
  - *Riset & Web*: Gunakan `tools/research_tools.py` (`vane_search`, `vane_deep_research`, `vane_legal_search`, `vane_gap_fill`, `vane_7pillars_analyze`).
  - *Persuratan Srikandi & Browser*: Gunakan `tools/browser/srikandi_tools.py` (list profile, fetch surat, download, DB sync) dan `browser_solve_captcha` (`core/browser/captcha_solver.py`) untuk pemecahan CAPTCHA universal instan (< 50ms).
  - *Vision & Media*: Gunakan `tools/media/` dan `tools/vision_queries.py`.
  - *Orkestrasi Coding*: Gunakan `call_ai_orchestrator_sync` / `run_ide_agent` atau OpenHands bridge.
  - *Background/GPU Job*: Gunakan suite `integrations/runpod/`.
- **Dilarang Duplikasi Logika**: Jangan membuat implementasi ulang dari fitur yang telah disediakan oleh service backend MCP.

### 2. Standar Operasional & Investigasi Runtime
- Saat mengecek status atau debugging server MCP:
  - **Status Stdio Server**: Periksa script runner di `scripts/run_mcp_unified_stdio.py`.
  - **Status SSE Daemon**: Layanan berjalan di `http://localhost:8000/sse` via systemd (`User=aseps`).
  - **Konfigurasi Environment**: Wajib membaca konfigurasi dari `config/env/` (`.env.workspace`, `.env.core`, `.env.ai`). Dilarang membaca/menulis secret langsung di root.
- **Cheatsheet & Prosedur Operasional Lengkap**: Rujuk skill `mcp-unified-operations` (`.agents/skills/mcp-unified-operations/SKILL.md`) dan Knowledge Item `mcp-unified-ecosystem`.

---

## 🔍 12. Protokol Agentic Web & Legal Research (Vane Engine & Dual-Track Synthesis) — Wajib

Sejak penyelesaian **TASK-155**, seluruh operasi pencarian web, temu-balik regulasi hukum, dan sintesis naskah legislatif **WAJIB** mematuhi standar arsitektur berikut:

### 1. Eksekusi Asinkron Non-Blocking (Strictly Non-Blocking Async)
- Semua fungsi riset web di level controller atau MCP tools (`vane_search`, `vane_deep_research`, `vane_legal_search`, `vane_gap_fill`, `vane_7pillars_analyze`) **WAJIB** beroperasi secara asinkron murni menggunakan `httpx.AsyncClient`.
- **DILARANG KERAS** menggunakan modul sinkron (`requests.get`, `requests.post`) di dalam perutean utama event-loop karena dapat memicu blocking I/O pada server MCP atau fastAPI daemon. Wrapper sinkron (`_run_sync`) hanya diperkenankan sebagai *fallback adapter* bagi skrip legacy cron jobs.

### 2. Upstream Alignment & Multi-Provider Search
- **Mode Dual-Engine**: Konektor Vane secara default memprioritaskan endpoint resmi Vane Next.js (`/api/search`) dengan parameter `optimizationMode` (`speed` untuk respon cepat, `balanced` untuk default, `quality` untuk analisis naskah hukum).
- **Fallback Otomatis**: Jika endpoint Vane down atau mengembalikan status 5xx, sistem otomatis melakukan *failover* transparan ke SearxNG internal port `8091`.
- **Neural LLM Search**: Konektor mendukung provider neural (Exa AI & Tavily AI) jika API key terkonfigurasi, dengan fallback berjenjang ke SearxNG.

### 3. Ketahanan Sintesis 3-Tier (3-Tier LLM Resiliency Chain)
Dalam merangkum hasil pencarian web dan menyusun analisis yuridis, seluruh agen dilindungi oleh rantai sintesis 3-Tier:
1. **Tier 1 (Cloud Primary)**: Groq API (`openai/gpt-oss-120b` / `qwen/qwen3-32b`) dengan latensi ultra-rendah.
2. **Tier 2 (GPU Serverless)**: RunPod Serverless vLLM (`Qwen/Qwen2.5-32B-Instruct` / `deepseek-ai/DeepSeek-R1-Distill-Qwen-32B`) saat terjadi rate-limit pada cloud publik.
3. **Tier 3 (Local Edge)**: Ollama runtime lokal (`qwen2.5:14b` / `qwen2.5:7b`) untuk ketersediaan 100% offline.

### 4. Integrasi MemForge Native & Zero-Leakage Namespace
- Setiap hasil riset yang disimpan ke database pengetahuan (`save_to_kb=True`) **WAJIB** dialirkan melalui `agent_remember` (MemForge Native).
- **Sanitasi Kuantisasi**: Teks dipangkas dan dikuantisasi menjadi JSON padat berukuran maksimal **2.000 karakter** sebelum proses embedding guna mencegah error over-quota atau HTTP 400.
- **Larangan Keras Namespace Legacy**: Namespace `legal_research_deep` atau `default` **DILARANG DIGUNAKAN**. Seluruh data riset wajib disalurkan ke namespace resmi PUU/Bangda (`puu:regulasi:pencari`, `puu:legal:analyst`, atau `shared_legal`).

### 5. Dual-Track Legal: 7 Pilar DIM v2.0 & Matriks Disposisi DIM
- Untuk evaluasi rancangan regulasi daerah (Perda/Perkada) pada **Track A (Ditjen PP & Ditjen Bangda)**, agen **WAJIB** memanfaatkan MCP tool `vane_7pillars_analyze` atau Layer 3 Skill `VaneResearchSkill(action="7pillars")`.
- Evaluasi wajib mencakup 7 pilar legislatif:
  1. *Kewenangan & Yurisdiksi* (Urusan Konkuren UU 23/2014 & Ultra Vires Check)
  2. *Kelembagaan & Tata Kelola* (Struktur OPD Pelaksana)
  3. *Hierarki Peraturan* (Kesesuaian UU 12/2011 jo UU 13/2022)
  4. *Personil & SDM Aparatur* (Kesiapan PPNS & Pejabat Pengawas)
  5. *Finansial & Beban APBD* (Kepatuhan UU HKPD 1/2022)
  6. *Sarana & Prasarana* (Kesiapan SPBE & Fasilitas Standar)
  7. *Prosedur & SPM* (Standar Pelayanan Minimal & Sanksi Bertahap)
- Output sintesis wajib disertai **Matriks Disposisi DIM** menggunakan 6 kode resmi:
  `APPROVED`, `PARKING_LOT`, `ENCLAVE`, `ALTERNATIVE_VEHICLE`, `OUT_OF_SCOPE`, `FUTURE_AGENDA`.

---

*Versi Aturan: 2.9 | Diperbarui Sejak: 2026-10-01 (TASK-155: Integrasi Vane Agentic Search Engine v2, 7 Pilar DIM v2.0 & MemForge Native)*

## 👁️ 13. Protokol Analisis Visi & OCR (RunPod Default & Multi-Tier Resiliency) — Wajib

Mulai sekarang, untuk setiap permintaan analisis gambar, ekstraksi teks, pembacaan dokumen, atau OCR di *workspace* ini, seluruh AI Agent **WAJIB** menjadikan **RunPod OCR** (`runpod_ocr_process`, `runpod_process_heavy_document`, atau `runpod_vllm_vision_process`) sebagai metode default Cloud-First dengan rantai ketahanan (*multi-tier resiliency chain*) terverifikasi berikut:

1. **Efisiensi Cloud-First**: DILARANG keras memuat model penglihatan VLM lokal (seperti `llava:latest` pada Ollama CPU lokal) untuk tugas produksi berat guna mencegah kelebihan beban CPU/Memori lokal (~2,5 menit/gambar di CPU), kecuali jika secara eksplisit diminta oleh pengguna untuk *fallback* 100% *offline*.
2. **Kesesuaian Endpoint & Multi-Key**:
   - `RUNPOD_OCR_ENDPOINT_ID` (`s1dfdtqol2p7ix`, `RUNPOD_API_KEY`) untuk OCR dokumen standar & *heavy document chunking*.
   - `RUNPOD_VLLM_VISION_ENDPOINT_ID` (`qi2tml56v6cf1p`, `RUNPOD_VLLM_API_KEY` di `.env.cloud`) untuk ekstraksi VLM (`qwen/qwen2.5-vl-7b-instruct`).
3. **Hierarki Ketahanan 4-Tier (Verified Resiliency Chain)**:
   - **Tier 0 — Lossless Digital Native (Tanpa GPU/OCR)**: Gunakan `PyMuPDF` (`fitz`) + `pdfplumber`, `OpenDataLoader PDF` (`extract_pdf_opendataloader` Java engine), `wordcraft-cli` (`storage/bin/wordcraft-cli`), serta `python-docx`/`openpyxl`/`python-pptx` untuk PDF/dokumen digital asli.
   - **Tier 1 — Cloud GPU Primary (RunPod Serverless)**: Gunakan `runpod_ocr_process` / `runpod_process_heavy_document` (`s1dfdtqol2p7ix`) atau `runpod_vllm_vision_process` (`qi2tml56v6cf1p`).
   - **Tier 2 — Cloud Multimodal & Vision Failover (Otomatis)**: Jika worker GPU RunPod vLLM mengalami *throttling* (`throttled > 0, ready == 0`) atau timeout, `VLLMVisionProcessor` dan `OCREngine` otomatis melakukan *failover* ke **OpenRouter Multimodal Vision (`google/gemini-2.5-flash`)** dan **Google Cloud Vision API** (`services/ocr/service.py`, kredensial `sa-new-mcp-unified.json`).
   - **Tier 3 — Local Specialized & Daemon Fallback**:
     - **Mindee `docTR`**: Daemon HTTP lokal `http://127.0.0.1:8090/extract` (`doctr-ocr.service`) dengan *automatic in-process fallback* ke `python-doctr` (`doctr.models.ocr_predictor`).
     - **EasyOCR Singleton**: Khusus untuk pemecahan CAPTCHA (`core/browser/captcha_solver.py`, warm latency < 90ms).
     - **Tesseract 5.3.4 (`ind`+`eng`+`osd`)**: Khusus untuk deteksi orientasi/rotasi halaman (`--psm 0`) dan fallback teks cepat.

*Versi Aturan: 3.1 | Diperbarui Sejak: 2026-11-11 (Verifikasi & Mitigasi Multi-Tier Vision/OCR Engine)*

## 🧩 14. Protokol Pembuatan Agent Skill (Open Standard) — Wajib Rujuk

Saat sebuah alur kerja berulang perlu dibakukan, seluruh AI Agent **WAJIB** mengabadikannya sebagai **Agent Skill** (standar terbuka https://agentskills.io), bukan menempelkan instruksi panjang di percakapan.

1. **Satu skill = satu pekerjaan.** `SKILL.md` berisi frontmatter (`name` = nama folder; `description` memuat *apa* + *kapan dipakai* dengan kata pemicu) + body imperatif. Materi panjang → `references/`; kode → `scripts/`.
2. **Lokasi & prioritas:** `.commandcode/skills/<nama>/` (proyek, prioritas tertinggi) · `.agents/skills/<nama>/` (lintas tool) · `~/.commandcode/skills` | `~/.agents/skills` (user). Mirror ke `.agents/` agar terdeteksi Cline/Kimi/Cursor.
3. **Nama wajib** lowercase-huruf-angka-tanda-hubung (≤64), tanpa `-` di ujung/ganda, **sama persis dengan nama folder**.
4. **Verifikasi sebelum selesai:** skill termuat tanpa warning, dipanggil minimal sekali, dan bila membawa `scripts/` jalankan uji nyata.
5. **Prosedur lengkap + tabel frontmatter + contoh:** [`docs/00-meta/08-agent-skill-authoring.md`](../docs/00-meta/08-agent-skill-authoring.md).

*Versi Aturan: 3.1 | Berlaku Sejak: 2026-10-13 (Protokol 14: Agent Skill Authoring)*

---

## 🏛️ 15. Protokol Ekstraksi & Rekonstruksi Dokumen Masukan Daerah (Wajib)

Saat memproses dokumen saran dan masukan revisi UU Pemerintahan Daerah dari Pemerintah Daerah (Provinsi, Kabupaten, atau Kota), seluruh AI Agent **WAJIB** mematuhi ketentuan berikut:

1. **Larangan Vektorisasi Prematur (Strict No-Naive-Vectorization)**:
   - **DILARANG KERAS** menjalankan sinkronisasi pgvector, embedding teks buta, atau menyimpan ke database pengetahuan sebelum seluruh isi dokumen selesai diekstraksi ke dalam berkas kanonik markdown yang bersih, human-readable, dan disetujui pengguna secara visual.
2. **Prinsip Schema Agility Multi-OPD**:
   - Sadari bahwa dokumen daerah adalah naskah hibrida multi-OPD. Agent wajib mendeteksi dan mengakomodasi pergeseran jumlah kolom (5, 6, atau 7 kolom) antar-bidang dinas pengusul tanpa memaksakan pemotongan atau penambahan kolom kosong secara seragam.
3. **Penyambungan Lintas Batas (Cross-Boundary Stitching)**:
   - Seluruh baris sel tabel dan kalimat naskah hukum yang terpotong garis halaman (*page break*) wajib disambungkan kembali menjadi satu entitas semantik yang utuh di baris/paragraf yang sama.
   - Paragraf yang menyeberang ke halaman berikutnya sebelum judul bab baru wajib diserap kembali ke bab asalnya.
4. **Preservasi Kata Asli & Otentisitas**:
   - Kesalahan ketik (*typo*) dari naskah asli birokrasi dipertahankan di dalam teks utama dengan penjelasan pada catatan kaki atau metadata, demi menjaga otentisitas dokumen resmi negara.
5. **Rujukan Prosedur Lengkap**:
   - Gunakan skill resmi `daerah-revision-extractor` (`.agents/skills/daerah-revision-extractor/SKILL.md`) untuk panduan 6 zona kanonik dan checklist verifikasi visual.

*Versi Aturan: 3.2 | Berlaku Sejak: 2026-10-15 (Protokol 15: Ekstraksi Dokumen Masukan Daerah)*

---

## 🔬 16. Protokol Rekayasa Mikro & Ketahanan Eksekusi (Micro-Precision Engineering) — Wajib

Berdasarkan audit empiris siklus kerja multi-model (TASK-200 s.d. TASK-203), seluruh AI Agent **WAJIB** menerapkan standar ketelitian mikroskopis dan pencegahan deadlock berikut:

1. **CommonMark Strict Whitespace Isolation**:
   - Dilarang membungkus teks dengan spasi di dalam tag penegas (misal: `**kata **` akan ditolak CommonMark). Selalu pisahkan spasi: `leading_ws + **kata** + trailing_ws`.
2. **Normalisasi Newline & Encoding Aman**:
   - Selalu bersihkan varian Windows newline (`\r\n` / `\r` $\rightarrow$ `\n`). Saat operasi file teks, gunakan `encoding="utf-8", errors="replace"`.
3. **Pencegahan Resource/FD Leak**:
   - Objek stream dokumen (PyMuPDF `fitz`, `openpyxl`, DB pool) wajib ditutup menggunakan context manager `with` atau blok `finally: obj.close()`.
4. **Subprocess Anti-Hang & Pre-flight Diagnostics**:
   - Eksekusi binari sistem eksternal wajib dibungkus `ProcessGuard` dengan batas timeout terikat dan pembunuhan process group (`os.killpg`) jika timeout.
   - Panggil `DependencyChecker.require()` sebelum menjalankan tool yang bergantung pada utilitas OS (seperti LibreOffice, OCR).
5. **Prinsip "Audit the Gate First" (Anti-False-Positive)**:
   - Jika gate/test suite gagal, jangan langsung memodifikasi kode produksi. Audit terlebih dahulu kode assertion alat uji untuk memastikan tidak ada asumsi yang keliru (seperti penghapusan baris kosong batas tabel).
6. **Task Chunking Protocol (<300 Baris Diff)**:
   - Jika modifikasi diperkirakan menyentuh >3 berkas atau >300 baris diff, pecah tugas menjadi sub-fase bernomor untuk mencegah *context exhaustion*.
7. **Rujukan Aturan Lengkap**:
   - Rujuk file kanonik [`.agents/rules/micro_precision_engineering.md`](rules/micro_precision_engineering.md).

*Versi Aturan: 3.3 | Berlaku Sejak: 2026-10-16 (Protokol 16: Micro-Precision Engineering)*

