# 04-project-conventions — Konvensi Proyek

> Aturan teknis dan konvensi penamaan dalam ekosistem MCP Unified.

> **🔗 Cross-Reference**: Dokumen ini fokus pada **struktur direktori, penamaan kode (Python/shell), env variables, dan storage isolation**. Untuk standar **format markdown, kebab-case untuk dokumentasi, dan numerical prefix folder**, lihat [`01-documentation-standards.md`](./01-documentation-standards.md).

---


## 📂 Struktur Direktori

Seluruh komponen utama harus mengikuti struktur berikut:

- `core/mcp-unified/`: Core logic, server, integrations, skills, tools, dan RAG/LTM. Ini adalah direktori fisik utama.
- `core/shared/`: Modul pustaka bersama (shared utilities).
- `mcp-unified`: Symlink (tautan simbolis) menunjuk ke `core/mcp-unified` untuk menjaga kompatibilitas mundur.
- `shared`: Symlink (tautan simbolis) menunjuk ke `core/shared` untuk menjaga kompatibilitas mundur.
- `docs/`: Dokumentasi sistem (Source of Truth).
- `scripts/`: Skrip otomasi, audit, dan maintenance.
- `storage/`: Penyimpanan terisolasi untuk data (laporan, dokumen biner/image, dataset ML, state JSON statis).

> [!IMPORTANT]
> **Kebijakan Isolasi Data (Code vs Data):**
> File output agen berupa laporan (`.md`, `.jsonl`), file biner gambar/PDF, dataset, atau file state/konfigurasi statis **WAJIB** disimpan ke dalam taksonomi direktori `storage/` (contoh: `storage/reports/`, `storage/admin_data/`).
> **DILARANG KERAS** menyimpan atau membiarkan *artifact* data tersebut berserakan di dalam `core/`, `scripts/`, atau akar proyek.

> [!IMPORTANT]
> **Kebijakan Virtual Environment Terpusat:**
> Ekosistem ini menggunakan satu virtual environment utama yang berlokasi di `/home/aseps/MCP/.venv/`.
> **DILARANG KERAS** membuat folder `.venv` lokal baru di sub-direktori manapun (seperti `korespondensi-server/`, `core/mcp-unified/`, dll) untuk menghindari pemborosan ruang penyimpanan (storage). Semua dependency harus diinstal di venv terpusat ini.

---

## 🏷️ Aturan Penamaan (Naming Conventions)

### File & Folder
- **Dokumentasi**: `kebab-case.md` (misal: `system-health.md`).
- **Python Files**: `snake_case.py` (misal: `mcp_server.py`).
- **Shell Scripts**: `kebab-case.sh` (misal: `run-api.sh`).
- **Folders**: `kebab-case` atau `snake_case` (konsisten per modul).

### Kode Python
- **Classes**: `PascalCase` (misal: `BaseSkill`).
- **Functions/Methods**: `snake_case` (misal: `execute_task`).
- **Variables**: `snake_case` (misal: `task_id`).
- **Constants**: `UPPER_SNAKE_CASE` (misal: `DEFAULT_TIMEOUT`).

---

## ⚙️ Environment Variables

Semua rahasia dan konfigurasi lingkungan harus dikelola melalui file `.env`.
- **DILARANG** melakukan hardcode API Keys atau kredensial di dalam kode.
- Gunakan variabel dengan prefix yang jelas (misal: `PG_*`, `GEMINI_*`, `WAHA_*`).

---

## 🛡️ Standar Keamanan

1.  **Input Validation**: Semua input dari user/external harus divalidasi sebelum diproses.
2.  **Path Sanitization**: Semua operasi file harus dipastikan berada di dalam area kerja yang diizinkan (Sandbox).
3.  **Tool Whitelist**: Hanya command yang terdaftar di whitelist yang boleh dieksekusi oleh Shell Tool.

---

## 🧪 Testing & Quality

1.  **Linting**: Selalu periksa dan perbaiki linting errors (Pyrefly/Ruff).
2.  **Docstrings**: Gunakan Google-style docstrings untuk fungsi dan kelas utama.
3.  **Logging**: Gunakan structured logging (observability) untuk melacak eksekusi agent.

---

*Last Updated: 2026-04-21*
