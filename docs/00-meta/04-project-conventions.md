# 04-project-conventions — Konvensi Proyek

> Aturan teknis dan konvensi penamaan dalam ekosistem MCP Unified.

---

## 📂 Struktur Direktori

Seluruh komponen utama harus mengikuti struktur berikut:

- `mcp-unified/`: Core logic dan server.
- `docs/`: Dokumentasi sistem (Source of Truth).
- `scripts/`: Skrip otomasi, audit, dan maintenance.
- `integrations/`: Konektor layanan pihak ketiga.
- `knowledge/`: Repositori memori jangka panjang (LTM).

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
