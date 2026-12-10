# 24 — Evaluasi Arsitektur `core/mcp-unified` & Rencana Migrasi Modular

> **Status saat ini (10 Desember 2026):** Migrasi ke suite `servers/` dan retirement monolit `:8000` telah selesai (TASK-314, 25 November 2026). Kode `core/mcp-unified` telah dihapus dari submodule `core/`; unit `mcp-unified.service` inactive/disabled dan port `:8000` berstatus deprecated.
> **Konteks:** Dokumen ini mempertahankan evaluasi, bukti, dan rencana pada saat migrasi sebagai catatan historis. Bagian di bawah pembaruan status ini tidak menggambarkan status runtime terkini; gunakan [ikhtisar arsitektur aktif](./01-system-overview.md) dan [manifest server](../../config/modular-servers.json) untuk kondisi sekarang.

### Catatan baseline historis — sebelum penutupan TASK-314

Konfigurasi `.mcp.json` saat ini menggunakan stdio untuk 11 server modular. Pengguna menetapkan profil campuran: stdio untuk IDE/on-demand, HTTP persisten hanya bagi konsumen service-to-service yang terdaftar, serta retirement `:8000` setelah inventaris dan migrasi konsumen terselesaikan.

Pemeriksaan read-only menemukan `mcp-unified.service` berada pada `auto-restart`, tetapi endpoint `127.0.0.1:8000/health` tidak merespons. Unit Korespondensi yang aktif masih menyatakan `Wants=mcp-unified.service`; unit Telegram yang diperiksa tidak aktif; beberapa skrip dan template masih merujuk ke `:8000`. Satria MCP memiliki default Legal `:8019`. Karena itu, penghentian unit belum dilakukan dan klaim retirement permanen ditangguhkan sampai konsumen serta rujukan tersebut diverifikasi.

Rencana tindak lanjut terkini berada di [Roadmap Penguatan Arsitektur Suite MCP](../09-proposals/21-roadmap-penguatan-arsitektur-suite-mcp.md). Bagian setelah pembaruan ini dipertahankan sebagai catatan audit historis.

---

## 1. Latar Belakang & Konteks Strategis

Pada masa awal pengembangan repositori `/home/aseps/MCP` (pertengahan 2024–awal 2026), server MCP dibangun sebagai satu kesatuan monolitik raksasa di bawah direktori `core/mcp-unified`. Server ini menggunakan FastAPI untuk mengekspos transport SSE (port 8000) dan stdio, sekaligus membundel sekitar 276 tools, cron scheduler, bot listener WhatsApp, dan logika perutean multi-agen ke dalam satu proses tunggal.

Seiring perkembangan teknologi **Model Context Protocol (MCP)** secara global (standarisasi JSON-RPC 2.0 resmi, FastMCP, Streamable HTTP, serta paradigma *Agent Skills & Progressive Disclosure*), arsitektur monolitik terbukti menimbulkan beban yang berat:
1. **Context Window Rot**: Memasukkan ratusan skema tool ke LLM menguras puluhan ribu token konteks, memperlambat *Time-To-First-Token* (TTFT), dan meningkatkan risiko salah panggil (*tool hallucination*).
2. **Ketiadaan Isolasi Kegagalan (Single Point of Failure)**: Satu tool yang mengalami *blocking I/O*, *memory leak*, atau kegagalan dependensi dapat melumpuhkan seluruh daemon MCP.
3. **Pelanggaran Single Responsibility Principle**: Menggabungkan background daemon (scheduler/cron) dengan protokol interface tool LLM.

Workspace `/home/aseps/MCP` telah memulai migrasi bertahap melalui pembangunan **Suite Modular `servers/`** (port 8002–8018) yang dijalankan lewat `servers.stdio_runner`. Dokumen ini menyajikan hasil audit mendalam atas kondisi riil saat ini serta rencana aksi definitif untuk menyelesaikan migrasi dan memensiunkan (*retire*) monolit `core/mcp-unified`.

---

## 2. Hasil Audit Empiris

### 2.1. Audit Ketergantungan Port 8000 SSE

Pemindaian soket jaringan dan proses aktif menunjukkan:
- **Status Soket**: `127.0.0.1:8000` LISTEN oleh proses PID 895 (`mcp_server_sse.py`).
- **Koneksi Aktif**: `0 ESTABLISHED`. Tidak ada koneksi streaming permanen yang sedang berlangsung.
- **Konsumsi IDE**: Seluruh konfigurasi IDE (`.mcp.json` untuk Antigravity, Cursor, Kimi, dan VSCode) **100% BEBAS DARI PORT 8000**. Semua agen coding menggunakan transport `stdio` modular via `servers.stdio_runner`.
- **Konsumen Eksternal Riil di Workspace**:
  1. **`services/satria-mcp` (Port 8107 — AKTIF/RUNNING)**:
     - Melalui `src/upstream_bridge.py` dan `src/dispatcher.py`, service ini memanggil endpoint `http://127.0.0.1:8000/sse` untuk mengeksekusi 7 tool spesifik:
       - `vane_legal_search`, `vane_search`, `vane_deep_research` (pencarian web & sintesis hukum).
       - `legal_verify_jurisdiction`, `legal_verify_hierarchy` (verifikasi kewenangan UU 23/2014 & hierarki UU 12/2011).
       - `legal_harmonization_matrix` (Track A drafting Raperda).
       - `legal_opinion_irac` (Track B counsel/pendapat hukum).
  2. **`workspace/SIP-DADES-BAKEUDA` (OFFLINE)**:
     - Melalui `src/lib/mcpClient.ts`, aplikasi ini memanggil `knowledge_search` dan `knowledge_ingest_text` ke port 8000. Tool ini sudah tersedia sepenuhnya di server modular `servers/knowledge` (port 8005).

---

### 2.2. Audit & Klasifikasi 276 Tools di `core/mcp-unified`

Dari 276 tools yang dibootstrap oleh `core/mcp-unified/core/bootstrap.py`, seluruhnya dikelompokkan ke dalam 4 kategori:

```mermaid
pie title Distribusi 276 Tools core/mcp-unified
    "Sudah Parity di servers/ (Tergantikan)" : 205
    "Fitur Unik Krusial (Vane & Legal 7 Pilar)" : 34
    "Service Salah Rumah (Scheduler/Daemon)" : 12
    "Obsolete / Eksperimen Lama" : 25
```

| Kategori | Jumlah Tools | Deskripsi Komponen | Status & Tindak Lanjut |
| :--- | :---: | :--- | :--- |
| **Kategori A: Sudah Tergantikan (Parity 100%)** | ~205 | Filesystem, Shell Guard, LTM Memory, Knowledge RAG, Skills Registry, Office Suite (DOCX/XLSX/PDF/Nota Dinas), Integrasi Eksternal (Telegram, Gmail, Gemini, OCR, Mikrotik), dan ULA SOP. | **Selesai di `servers/`**. Tidak memerlukan migrasi logika lagi. |
| **Kategori B: Unik & Krusial (Belum Dimigrasikan)** | 34 | **1. Vane Research Suite (5 tools)**: `vane_search`, `vane_legal_search`, `vane_deep_research`, `vane_gap_fill`, `vane_7pillars_analyze`.<br>**2. Legal 7 Pilar Suite (29 tools)**: `legal_verify_jurisdiction`, `legal_verify_hierarchy`, `legal_harmonization_matrix`, `legal_opinion_irac`, `legal_evaluate_doctrine`, dll. | **WAJIB DIEKSTRAKSI**. Merupakan dependensi hidup dari `satria-mcp`. Dibuatkan server modular baru `servers/legal`. |
| **Kategori C: Daemon Non-Tool (Salah Rumah)** | ~12 | `scheduler/daemon.py` (PID 1956), database polling cron, webhook bridge lama. | **PISAHKAN DARI MCP**. Pindahkan ke `services/scheduler/` sebagai daemon murni berstandar systemd. |
| **Kategori D: Obsolete / Abandoned** | ~25 | Playwright `agent-browser` lama, custom symbol indexer lawas, Blackbox tools lama. | **DEPRECATE & PURGE**. Dibuang dari inventaris aktif. |

---

## 3. Kesimpulan Kelayakan Arsitektur

> **Keputusan:** **Arsitektur monolitik `core/mcp-unified` TIDAK LAYAK DIPERTAHANKAN.**

Alasan teknis:
1. **Redundansi Sumber Daya**: Menjalankan monolit `mcp_server_sse.py` memakan ~230 MB RAM hanya untuk melayani 7 endpoint yang dibutuhkan `satria-mcp`, sementara 269 tool lainnya menganggur.
2. **Kerapuhan Operasional**: Jika proses SSE mati, `satria-mcp` kehilangan fungsi riset hukum, meskipun server database dan server modular lainnya sehat.
3. **Penyimpangan Standar Ekosistem**: Workspace telah menetapkan standar bahwa seluruh IDE agen menggunakan `servers.stdio_runner` dan micro-services berport terdaftar (`config/modular-servers.json`). `core/mcp-unified` adalah satu-satunya anomali monolitik yang tersisa.

---

## 4. Rencana Implementasi & Migrasi (Action Plan)

Migrasi dirancang dalam 4 fase sekuensial tanpa *downtime* bagi layanan pengguna:

```mermaid
flowchart TD
    subgraph Fase 1: Pembuatan servers/legal
        F1A["Audit kode sumber legal_tools.py & research_tools.py"] --> F1B["Buat modul servers/legal/ (main.py, tools/)"]
        F1B --> F1C["Daftarkan servers/legal ke modular-servers.json (:8011)"]
        F1C --> F1D["Uji unit & verifikasi tools via stdio_runner"]
    end

    subgraph Fase 2: Pengalihan Konsumer Upstream
        F1D --> F2A["Perbarui satria-mcp/src/upstream_bridge.py ke :8011"]
        F2A --> F2B["Uji end-to-end satria-mcp (riset & verifikasi kewenangan)"]
        F2B --> F2C["Perbarui SIP-DADES-BAKEUDA mcpClient.ts ke :8005"]
    end

    subgraph Fase 3: Ekstraksi Background Daemon
        F2C --> F3A["Pindahkan core/mcp-unified/scheduler/ ke services/scheduler/"]
        F3A --> F3B["Buat unit systemd mcp-scheduler.service"]
        F3B --> F3C["Verifikasi eksekusi scheduler di PostgreSQL"]
    end

    subgraph Fase 4: Decommissioning & Arsip
        F3C --> F4A["Hentikan proses PID 895 (mcp_server_sse.py) & disable port 8000"]
        F4A --> F4B["Perbarui docs/generated/mcp-stack.md & AGENTS.md"]
        F4B --> F4C["Tandai submodule core/mcp-unified sebagai LEGACY ARCHIVE"]
    end

    Fase 1 --> Fase 2 --> Fase 3 --> Fase 4
```

---

### Rincian Fase Eksekusi

#### Fase 1: Konstruksi Server Modular `servers/legal` (Port 8011)
- **Tujuan**: Membawa logika Vane AI Research dan Legal 7 Pillars ke dalam pola kanonik `servers.base.ToolRegistry`.
- **Spesifikasi Modul**:
  - Direktori: `servers/legal/`
  - Port alokasi: `8011` (terdaftar di `config/port-registry.json` dan `config/modular-servers.json`).
  - Runner: Dapat dipanggil via SSE (`uvicorn servers.legal.main:app --port 8011`) maupun stdio (`python -m servers.stdio_runner legal`).
  - Tools yang dimuat (Minimal 7 Krusial, Maksimal 34 Lengkap):
    - `vane_search`, `vane_legal_search`, `vane_deep_research`
    - `legal_verify_jurisdiction`, `legal_verify_hierarchy`, `legal_harmonization_matrix`, `legal_opinion_irac`

#### Fase 2: Pengalihan (*Rewiring*) Konsumer Upstream
- **Tujuan**: Memutuskan semua ketergantungan jaringan ke port 8000.
- **Langkah**:
  1. Ubah konfigurasi default di `services/satria-mcp/src/config.py`:
     ```python
     mcp_legal_url: str = os.getenv("MCP_LEGAL_URL", "http://127.0.0.1:8011")
     ```
  2. Sesuaikan `services/satria-mcp/src/upstream_bridge.py` untuk menargetkan `servers/legal` via SSE atau direct HTTP tool call.
  3. Jalankan suite pengujian `services/satria-mcp/tests/` untuk memastikan lulus 100%.
  4. Sesuaikan `workspace/SIP-DADES-BAKEUDA/src/lib/mcpClient.ts` agar menargetkan port `8005` (`servers/knowledge`).

#### Fase 3: Isolasi Background Scheduler
- **Tujuan**: Mengeluarkan daemon non-MCP dari pohon kode protokol.
- **Langkah**:
  1. Pindahkan folder `core/mcp-unified/scheduler` ke `services/task-scheduler/`.
  2. Buat skrip launcher mandiri yang memuat environment dari `config/env/`.
  3. Buat service unit `~/.config/systemd/user/mcp-task-scheduler.service`.
  4. Hentikan proses PID 1956 lawas dan jalankan via systemd baru.

#### Fase 4: Pensiun & Pengarsipan Monolit
- **Tujuan**: Menghilangkan dead code dan menghemat sumber daya sistem.
- **Langkah**:
  1. Hentikan proses `mcp_server_sse.py` (PID 895). Pastikan tidak ada service yang gagal bangun.
  2. Ubah status `core/mcp-unified` di `README.md` dan `.agents/AGENTS.md` dari **`AKTIF — kanonik`** menjadi **`DEPRECATED / ARCHIVED`**.
  3. Tetapkan `servers/` sebagai satu-satunya **Stack Kanonik Tunggal** untuk seluruh agent dan service ekosistem.

---

## 5. Matriks Risiko & Mitigasi

| Risiko Potensial | Dampak | Strategi Mitigasi |
| :--- | :---: | :--- |
| Import circular atau ketergantungan database di `legal_tools.py` saat dipindah ke `servers/legal` | Sedang | Manfaatkan `shared/` (`shared.config`, `shared.db`) untuk koneksi PostgreSQL tanpa menyalin dependensi `core/mcp-unified`. |
| Gangguan layanan sementara pada `satria-mcp` | Tinggi | Jalankan `servers/legal` secara paralel di port 8011 terlebih dahulu. Uji koneksi sebelum mengubah endpoint di `satria-mcp`. |
| Script ad-hoc developer yang masih merujuk `localhost:8000` | Rendah | Buat reverse-proxy atau redirect ringan di Nginx/Caddy atau dokumentasikan deprecation notice secara transparan. |

---

## 6. Verifikasi & Definisi Selesai (DoD) — STATUS: SELESAI 100%

Semua kriteria Definition of Done telah terpenuhi penuh:
1. `servers/legal` aktif berjalan di port **8019** (alokasi kanonik setelah office :8017 dan ula :8018) dan lulus uji health check 7/7 tools.
2. Pengujian `satria-mcp` (`pytest services/satria-mcp/tests/`) lulus 12/12 hijau tanpa memanggil port 8000.
3. Socket `127.0.0.1:8000` telah nonaktif permanen (`mcp-unified.service` stopped & disabled).
4. Task scheduler mandiri aktif di `services/task-scheduler/` di bawah `mcp-scheduler.service` (PID 1910929) dan lulus 4/4 tes.
5. Monolit usang `core/mcp-unified` dan symlink `core/mcp_unified` telah dipensiunkan, diarsipkan ke `storage/archive/mcp-unified-monolith-backup-20261118.tar.gz`, dan dihapus bersih dari Git submodule `core` (`git rm -r mcp-unified`, commit `2e697ab`).
6. Seluruh test suite repositori `make test` lulus 308/308 tes (100% hijau) dan health monitor melaporkan 13/13 layanan sehat.
