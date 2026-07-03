# 02-agent-operational-rules — Protokol Operasional Agent

> Aturan wajib perilaku AI Agent dalam ekosistem MCP Unified.

---

## 🛡️ Kebijakan BLACKBOX (Mandatory)

Seluruh AI Agent yang bekerja di repositori ini **WAJIB** mengikuti protokol Blackbox secara penuh tanpa pengecualian.

### Langkah-langkah Protokol
1.  **Pahami Tugas**: Jangan mulai menulis kode sebelum memahami konteks dan tujuan akhir.
2.  **Audit Lingkungan**: Selalu periksa folder `docs/` (terutama `00-meta` dan `02-architecture`) sebelum melakukan perubahan besar.
3.  **Audit File Relevan**: Untuk file kode berukuran besar (>100 baris), **WAJIB** gunakan `semantic_analyze_file` atau `find_references` terlebih dahulu. DILARANG menggunakan `view_file` secara penuh pada file besar tanpa argumen baris spesifik.
4.  **Delegasi Otonom**: Untuk tugas coding yang kompleks (pembuatan fitur baru, refaktorisasi besar, scaffolding), agent **WAJIB** mendelegasikan eksekusi ke OpenHands via `run_coding_task` sesuai standar [03-openhands-work-standard.md](./03-openhands-work-standard.md).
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

### 2. Standar Dokumentasi
- Gunakan `kebab-case.md` untuk file baru.
- Gunakan numerical prefix (misal: `04-ops.md`) jika berada di folder yang sudah menggunakan prefix.
- Selalu update `README.md` pada level folder jika menambahkan file penting.

### 3. Arsitektur 4-Layer
- Agent harus mematuhi hierarki dependensi: `Agents` ➔ `Skills` ➔ `Tools` ➔ `Core`.
- Dilarang memanggil `Tools` langsung jika ada `Skills` yang merepresentasikan fungsi tersebut.
- OpenHands bertindak sebagai **Primary Execution Engine** di level `Tools/Skills` untuk tugas otonom.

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
- **Folder `tasks/` adalah Pusat Kontrol Utama**: Seluruh agentic **WAJIB** memahami folder `tasks/` (dengan struktur v2.0: `01_active`, `02_completed`, dll) sebagai kontrol penuh atas semua pekerjaan. Jangan menginisiasi tugas mandiri di luar apa yang terdaftar atau diinstruksikan dalam struktur folder `tasks/`.
- **Identifikasi Tugas**: Prioritaskan pemeriksaan daftar tugas di dalam folder `tasks/01_active/` atau `tasks/04_backlog/`.
- **Klaim Tugas**: Tandai tugas yang dikerjakan dengan membuat file `CLAIMED_BY_AGENT.md` di workspace terkait (dalam `tasks/workspace/{TASK_ID}`).
- **Update Status**: Perbarui progres secara berkala pada file task masing-masing, dan pindahkan ke `02_completed/` jika berstatus `✅ COMPLETED`.

### 2. Observabilitas & Debugging
Gunakan resource dinamis untuk memantau kesehatan task:
- **Log Agent**: `mcp://openhands/task/logs?task_id={ID}`
- **Status JSON**: `mcp://openhands/task/status?task_id={ID}`
- **Env Context**: Baca `/tasks/workspace/{ID}/ENV_CONTEXT.md` sebelum melakukan asumsi koneksi database.

---

*Versi: 2.3 | Terakhir Diperbarui: 2026-04-28*
