# 02-agent-operational-rules — Protokol Operasional Agent

> Aturan wajib perilaku AI Agent dalam ekosistem MCP Unified.

---

## 🛡️ Kebijakan BLACKBOX (Mandatory)

Seluruh AI Agent yang bekerja di repositori ini **WAJIB** mengikuti protokol Blackbox secara penuh tanpa pengecualian.

### Langkah-langkah Protokol
1.  **Pahami Tugas**: Jangan mulai menulis kode sebelum memahami konteks dan tujuan akhir.
2.  **Audit Lingkungan**: Selalu periksa folder `docs/` (terutama `00-meta` dan `02-architecture`) sebelum melakukan perubahan besar.
3.  **Audit File Relevan**: Untuk file kode berukuran besar (>100 baris), **WAJIB** gunakan `semantic_analyze_file` atau `find_references` terlebih dahulu. DILARANG menggunakan `view_file` secara penuh pada file besar tanpa argumen baris spesifik.
4.  **Delegasi Otonom**: Untuk tugas coding dan refaktorisasi kompleks, eksekusi didelegasikan ke **Microsoft Agent Framework (MAF)** via `MAFCodeAgent` (`core/agent-framework/code_agent.py`) dengan penegakan guardrails keamanan dan storage isolation tanpa container Docker berat.
5.  **Buat Implementation Plan**: Laporkan rencana perubahan bertahap kepada pengguna.
6.  **Eksekusi Bertahap**: Jangan melakukan perubahan masif dalam satu tool call. Gunakan `replace_file_content` atau `multi_replace_file_content`.
7.  **Validasi & Pelaporan**: Pastikan perubahan tidak merusak integritas sistem (misal: linting) dan laporkan hasilnya secara teknis.

---

## 🏗️ Aturan Integritas Repositori

### 1. Kebersihan Root & Struktur Symlink
- **DILARANG** membuat file residu di root directory `/home/aseps/MCP/`.
- Folder `mcp-unified` dan `shared` di root adalah **symlink** ke `core/mcp-unified` dan `core/shared`. 
- Setiap penulisan/modifikasi file di root `mcp-unified` secara otomatis tertulis ke folder fisik asli di `core/mcp-unified`.
- Selalu gunakan path fisik asli (`core/mcp-unified/` atau `core/shared/`) saat mereferensikan modul internal secara eksplisit atau melakukan operasi repositori (Git).
- **DILARANG KERAS** membuat virtual environment lokal (`.venv`) baru di sub-direktori manapun. Semua agent wajib menggunakan virtual environment terpusat `/home/aseps/MCP/.venv/`.

### 1.5. Storage Isolation (Code vs Data)
- **WAJIB**: Semua output agent berupa laporan (`.md`, `.jsonl`), file biner gambar/PDF, dataset, atau file state **WAJIB** disimpan ke `storage/` (mis. `storage/reports/`, `storage/admin_data/`, `storage/datasets/`).
- **DILARANG KERAS**: Menyimpan atau membiarkan *artifact* data tersebut berserakan di `core/`, `scripts/`, atau akar proyek.
- **Detail lengkap**: lihat [`04-project-conventions.md` § Struktur Direktori](./04-project-conventions.md).

### 1.6. Kepemilikan File & Larangan Sudo di Workspace (Wajib)
> **Latar belakang:** Audit 2026-08-04 menemukan **218.189 file** di `/home/aseps/MCP` dimiliki `root:root` akibat perintah `sudo` manual (terutama `sudo pip install` ke `.venv`, `sudo git`, `sudo mv/mkdir/sed`). Ini menyebabkan service systemd yang berjalan sebagai `aseps` gagal menulis log/state.

- **DILARANG KERAS** menjalankan `sudo` untuk operasi apa pun di dalam `/home/aseps/MCP` (termasuk `sudo pip install`, `sudo git`, `sudo mv`, `sudo mkdir`, `sudo sed`, `sudo chown`, `sudo chmod`). Workspace dimiliki `aseps:aseps`; semua operasi file dijalankan **tanpa sudo**.
- Jika sebuah perintah membutuhkan `sudo` untuk berhasil di dalam workspace, itu **tanda konfigurasi salah** — hentikan dan laporkan, jangan paksakan dengan sudo.
- **Instalasi paket Python**: gunakan `/home/aseps/MCP/.venv/bin/pip install <paket>` **tanpa sudo**. DILARANG `sudo .../pip install` karena mengubah kepemilikan seluruh `.venv` menjadi root.
- **Operasi Git**: DILARANG `sudo git clone/add/commit/push` di dalam workspace. Jalankan sebagai user `aseps`.
- **Verifikasi kepemilikan** (saat muncul `PermissionError` atau service gagal menulis):
  ```bash
  find /home/aseps/MCP -not -user aseps | head -20   # harus kosong
  stat -c '%U:%G' /home/aseps/MCP                     # harus aseps:aseps
  ```
  Jika ditemukan file root, kembalikan dengan `sudo chown -R aseps:aseps /home/aseps/MCP` — **satu-satunya pengecualian sudo yang diizinkan**, hanya untuk memperbaiki kepemilikan.
- **Service systemd**: Semua service yang mereferensikan `/home/aseps/MCP` **WAJIB** berjalan sebagai `User=aseps` (bukan root). Jika menemukan service `User=root` yang menulis ke workspace, laporkan untuk dikonfigurasi ulang.

### 2. Standar Dokumentasi
- Gunakan `kebab-case.md` untuk file baru.
- Gunakan numerical prefix (misal: `04-ops.md`) jika berada di folder yang sudah menggunakan prefix.
- Selalu update `README.md` pada level folder jika menambahkan file penting.

### 2.5. Kanal Publik (Materi "Keluar")
- **WAJIB**: setiap artefak yang tampil ke pihak luar (laporan, dashboard, policy brief, hasil build yang dipublikasikan) didaftarkan di **`public/manifest.json`**. Dilarang menaruh materi publik di luar `public/`.
- **DILARANG**: menaruh data pribadi (PII) di `public/`. Validasi dengan `python3 scripts/publish_public.py` sebelum commit.
- Folder `public/` **di-track git** (tidak di-ignore). Jangan sunting `public/index.html` manual — dihasilkan generator.
- Kebijakan & batas internal-vs-publik: [kanal-publik/README.md](../kanal-publik/README.md).

### 3. Arsitektur 4-Layer
- Agent harus mematuhi hierarki dependensi: `Agents` ➔ `Skills` ➔ `Tools` ➔ `Core`.
- Dilarang memanggil `Tools` langsung jika ada `Skills` yang merepresentasikan fungsi tersebut.
- **Microsoft Agent Framework (MAF)** bertindak sebagai **Primary Execution Engine** di level `Tools/Skills` untuk tugas otonom (`MAFCodeAgent`, `core/agent-framework/code_agent.py`).
- Integrasi **OpenHands** telah di-*deprecate* sejak TASK-132. Bridge Antigravity (`integrations/openhands/`) hanya menyediakan sandbox Docker opsional; jalur fallback **DILARANG** mengklaim `SUCCESS` tanpa eksekusi nyata (TASK-165) — gunakan `SKIPPED`/`FAILED` bila prasyarat tidak terpenuhi.

---

## 🧠 Memory & Context Management

1.  **LTM (Long Term Memory)**: Gunakan `memory_save` untuk menyimpan "Experience" setelah berhasil menyelesaikan tugas kompleks.
2.  **Namespace**: Selalu gunakan parameter `namespace` dalam setiap operasi memory/knowledge. Gunakan nama folder proyek sebagai namespace.
3.  **Source of Truth**: Anggap folder `docs/` sebagai kebenaran tunggal. Jika ada perbedaan antara kode dan docs, perbaiki yang salah atau sinkronkan keduanya.

---

## 🚫 Larangan Keras (Forbidden)

- Menghapus komentar atau docstring yang sudah ada (kecuali sedang direfaktorisasi).
- Menggunakan placeholder seperti "TBD" atau "Coming soon".
- Melakukan perubahan yang merusak *backward compatibility* tanpa peringatan jelas.
- Mengabaikan linting error yang dilaporkan oleh IDE.
- **Membaca keseluruhan file besar (>100 baris) secara membabi buta menggunakan `view_file` atau alat standar.** Selalu gunakan `semantic_analyze_file` (Serena Tools) untuk meraba arsitektur sebelum membaca detail per baris.

---

## 🛠️ Protokol Teknis Eksekusi (Quick Start)

Bagi agent yang baru pertama kali beroperasi, ikuti alur teknis berikut:

### 1. Konteks Runtime & Task Flow (Source of Truth Pekerjaan)
- **Folder `tasks/` adalah Pusat Kontrol Utama**: Seluruh agentic **WAJIB** memahami folder `tasks/` (struktur v2.0, **sumber kebenaran: `tasks_manifest.json`**) sebagai kontrol penuh atas semua pekerjaan. Jangan menginisiasi tugas mandiri di luar apa yang terdaftar atau diinstruksikan dalam struktur folder `tasks/`.
- **Struktur Folder `tasks/` v2.0 (WAJIB sinkron dengan `tasks_manifest.json`)**:
  - `tasks/01_active/` — Tugas yang sedang dalam pengerjaan
  - `tasks/02_completed/` — Tugas yang selesai dalam sprint/versi ini
  - `tasks/03_archive/` — Arsip tugas historis (TANPA akhiran "d")
  - `tasks/04_backlog/` — Daftar rencana tugas mendatang
  - `tasks/05_status_reports/` — Laporan status berkala (eksekusi Supervisor Agent)
- **Identifikasi Tugas**: Prioritaskan pemeriksaan daftar tugas di dalam folder `tasks/01_active/` atau `tasks/04_backlog/`.
- **Klaim Tugas**: Tandai tugas yang dikerjakan dengan membuat file `CLAIMED_BY_AGENT.md` di workspace terkait (dalam `tasks/workspace/{TASK_ID}`).
  - **Format `task_id` standar**: `TASK-NNN` (3 digit zero-padded, mis. `TASK-001`, `TASK-042`). Lihat juga `03-openhands-work-standard.md` dan `04-supervisor-agent-persona.md` yang menggunakan format sama.

- **Update Status**: Perbarui progres secara berkala pada file task masing-masing, dan pindahkan ke `02_completed/` jika berstatus `✅ COMPLETED`.
- **Tugas Selesai Lama**: Pindahkan tugas yang sudah lama selesai (>30 hari) dari `02_completed/` ke `03_archive/`.

### 2. Observabilitas & Debugging
Gunakan resource dinamis untuk memantau kesehatan task:
- **Log Agent**: `mcp://openhands/task/logs?task_id={ID}`
- **Status JSON**: `mcp://openhands/task/status?task_id={ID}`
- **Env Context**: Baca `/tasks/workspace/{ID}/ENV_CONTEXT.md` sebelum melakukan asumsi koneksi database.

---

## 👥 Definisi Agent Persona (Source of Truth: 2026-07-07)

Repositori MCP Unified memiliki **3 persona agent** dengan scope yang **berbeda** dan **tidak saling overlap**. Setiap agent **WAJIB** mengidentifikasi persona-nya di awal sesi dan mentaati batasan yang ditetapkan.

### 1. 🤖 Cline IDE Agent (User-Facing, Interactive)
- **Implementasi**: Cline IDE extension di VS Code
- **Sumber Aturan**: [`.clinerules`](../../../.clinerules) (auto-load) + file di `docs/00-meta/`
- **Sifat**: Interactive (sinkron dengan user), full-power
- **Scope Tulis** (BOLEH):
  - `core/` — Modifikasi source code aplikasi (dengan delegasi ke OpenHands untuk task kompleks)
  - `docs/` — Update dokumentasi (dengan mengikuti `01-documentation-standards.md`)
  - `scripts/` — Buat/update skrip operasional
  - `config/` — Konfigurasi (dengan path sanitization)
  - `tasks/` — Klaim & update task (bukan pindahkan folder)
  - `storage/` — Simpan output data (laporan, dataset, file biner)
- **DILARANG**:
  - Menulis `.venv` baru (gunakan `/home/aseps/MCP/.venv/`)
  - Membaca file >100 baris tanpa `semantic_analyze_file` (Serena) dulu
  - Menggunakan placeholder "TBD" / "Coming soon"

### 2. 🛡️ Supervisor Agent (Background, Async via OpenHands)
- **Implementasi**: `scripts/run_supervisor.py` (dipanggil oleh systemd `mcp-supervisor.service`)
- **Persona Source**: [`04-supervisor-agent-persona.md`](./04-supervisor-agent-persona.md) (di-load runtime via `PERSONA_PATH`)
- **Sifat**: Asynchronous, periodik (via systemd timer), read-mostly
- **Scope Tulis** (SANGAT TERBATAS):
  - `tasks/01_active/` (read), `tasks/02_completed/` (write), `tasks/03_archive/` (write), `tasks/04_backlog/` (read)
  - `tasks/05_status_reports/` (write — laporan eksekutif)
  - `tasks_manifest.json` (write — sinkronisasi)
- **DILARANG KERAS**:
  - Memodifikasi source code aplikasi (di folder `core/`, `scripts/` utama)
  - Menghapus file tugas (hanya boleh pindahkan ke `02_completed/` atau `03_archive/`)
  - Menulis ke `docs/`, `storage/`, atau `core/`
  - Menjalankan perintah `DROP` / `DELETE` / `TRUNCATE` database
- **Delegasi**: Boleh menggunakan OpenHands (Docker headless) untuk eksekusi SOP kompleks

### 3. 📚 Docs Maintainer Agent (Background, Mingguan)
- **Implementasi**: Skrip mingguan (cron: Minggu dini hari) yang menjalankan `python3 scripts/sync_ltm_tasks.py --full-sync --verify`
- **Persona Source**: [`05-docs-maintainer-persona.md`](./05-docs-maintainer-persona.md)
- **Sifat**: Asynchronous, mingguan, READ-SOURCE / WRITE-DOCS
- **Scope Tulis** (SANGAT TERBATAS):
  - `docs/02-architecture/` (write — dokumentasi arsitektur)
  - `docs/00-meta/` (write — hanya jika ada perubahan struktur folder)
  - `storage/reports/DOCS_SYNC_REPORT.md` (write — laporan sinkronisasi)
- **DILARANG KERAS**:
  - Memodifikasi, menghapus, atau membuat file baru di `core/`, `scripts/`, `suite/`, `mcp-unified/`
  - Menghapus file dokumentasi yang sudah ada (tandai `[DEPRECATED]` saja)
  - Menjalankan `DROP` / `DELETE` / `TRUNCATE` database
  - Mengakses file `.env`
  - Melebihi 15 langkah per sesi (`MAX_ITERATIONS=15`)

### 📊 Matriks Ownership (Ringkasan)

| Path | Cline IDE | Supervisor | Docs Maintainer |
|------|:---------:|:----------:|:---------------:|
| `core/` | ✅ RW | ❌ | ❌ |
| `docs/00-meta/` | ✅ RW | ❌ | ✅ RW (rare) |
| `docs/02-architecture/` | ✅ RW | ❌ | ✅ RW |
| `scripts/` | ✅ RW | ❌ | ❌ |
| `storage/` | ✅ RW | ❌ | ✅ RW (hanya `storage/reports/`) |
| `tasks/01_active/`, `04_backlog/` | ✅ RW (claim) | ✅ R | ❌ |
| `tasks/02_completed/`, `03_archive/`, `05_status_reports/` | ✅ R | ✅ RW | ❌ |
| `tasks_manifest.json` | ✅ R | ✅ RW | ❌ |
| `.env` | ❌ R (untuk env) | ❌ | ❌ |

> **Prinsip**: Setiap persona **hanya** boleh menyentuh path yang menjadi scope-nya. Konflik scope diselesaikan dengan **protokol escalation** ke user, bukan dengan saling overwrite.

---

## 🔺 Tiered Source of Truth (PENTING!)

Untuk menghindari konflik antar sumber aturan, **WAJIB** mentaati urutan prioritas berikut (dari tertinggi ke terendah):

| Tier | Sumber | Lokasi | Kapan Menang |
|:----:|--------|--------|--------------|
| **🔺 1** | **Antigravity Knowledge** (jika tersedia) | `~/.gemini/antigravity/knowledge/<topic>/` + LTM namespace `antigravity` | Selalu menang jika ada — berbasis operasional nyata |
| **🟢 2** | **`docs/00-meta/`** (Source of Truth) | `docs/00-meta/*.md` | Menang jika Tier 1 tidak ada |
| **🟡 3** | **`.clinerules`** | `/home/aseps/MCP/.clinerules` | Cline-specific (kompilasi dari Tier 1-2) |
| **🟠 4** | **`AGENT_RULES.md`** | symlink ke `core/mcp-unified/AGENT_RULES.md` | Hard rules namespace (WAHA, dll) |
| **🔴 5** | **`.blackboxrules`** (legacy) | `/home/aseps/MCP/.blackboxrules` | Fallback saja — subordinate dari Tier 1-4 |

**Cara akses Tier 1 (Antigravity)**:
- **Filesystem**: `ls ~/.gemini/antigravity/knowledge/` (17+ topic folders)
- **LTM Database**: `memory_search(query, namespace="antigravity", strategy="hybrid")`
- **Auto-sync**: `scripts/sync_antigravity_to_db.timer` (hourly)
- **MCP Config**: `core/antigravity-mcp-config.json`

**Pola Chaining yang direkomendasikan**:
```
pertanyaan_aturan ➔ [knowledge_search(namespace="antigravity")]
                 ➔ [memory_search(namespace="antigravity")]
                 ➔ docs/00-meta/*.md
                 ➔ .clinerules (file ini)
```

**Contoh Konflik dan Resolusi**:
- Jika Antigravity (Tier 1) bilang "Gunakan `requests==2.31.0`" tapi `docs/` (Tier 2) bilang "Gunakan `httpx==0.27.0`" → **Tier 1 menang** (lebih baru, berbasis operasional nyata).
- Jika tidak ada Antigravity, Tier 2 (`docs/00-meta/`) jadi rujukan utama.
- Jika ada kontradiksi dalam 1 file yang sama (misal line 29 vs 41), gunakan versi **lebih baru** dan **koreksi file tsb**.

---

## 🔍 Protokol Agentic Web & Legal Research (Vane Engine & Dual-Track Synthesis)

Sejak **TASK-155**, seluruh operasi temu-balik regulasi web dan sintesis materi legislatif **WAJIB** mematuhi ketentuan berikut:

1. **Non-Blocking Async**: Seluruh fungsi riset web (`vane_search`, `vane_deep_research`, `vane_legal_search`, `vane_gap_fill`, `vane_7pillars_analyze`) wajib murni asinkron (`httpx.AsyncClient`). DILARANG `requests` sinkron di level tools/controllers.
2. **Upstream Alignment & Dual Search**: Memprioritaskan endpoint upstream Vane Next.js (`/api/search`, mode `speed`/`balanced`/`quality`) dengan fallback instan ke SearxNG internal port `8091` dan dukungan provider neural (Exa/Tavily).
3. **Ketahanan Sintesis 3-Tier**: Failover berjenjang dari Cloud LLM Groq (`openai/gpt-oss-120b` / `qwen/qwen3-32b`) ➔ RunPod GPU Serverless vLLM ➔ Local Ollama.
4. **MemForge Native & Zero-Leakage**: Hasil riset tersimpan wajib melalui `agent_remember` dengan kuantisasi JSON padat (maks 2.000 karakter sebelum embedding). DILARANG menggunakan namespace usang `legal_research_deep` atau `default`; gunakan `puu:regulasi:pencari`, `puu:legal:analyst`, atau `shared_legal`.
5. **Dual-Track Legal (7 Pilar DIM v2.0)**: Evaluasi draf regulasi (Track A Ditjen PP) wajib menggunakan `vane_7pillars_analyze` atau `VaneResearchSkill(action="7pillars")`, mencakup 7 pilar dan menghasilkan Matriks Disposisi DIM (`APPROVED`, `PARKING_LOT`, `ENCLAVE`, `ALTERNATIVE_VEHICLE`, `OUT_OF_SCOPE`, `FUTURE_AGENDA`).

---

*Versi: 2.9 | Terakhir Diperbarui: 2026-10-01 (tambah Protokol Agentic Web & Legal Research dari TASK-155)*




