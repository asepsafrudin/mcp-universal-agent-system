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

Semua rahasia dan konfigurasi lingkungan dikelola melalui file `.env` di
`config/env/`. Urutan hierarki & prioritas ditetapkan oleh `scripts/load_env.py`.

- **DILARANG** hardcode API key atau kredensial di dalam kode, config yang
  di-commit (`cline_mcp_settings.json`), dokumentasi, atau commit message.
- **Nilai nyata hanya boleh berada di** `config/env/.env.<domain>` (gitignored,
  permission `600`). File `.env.example` adalah template yang **di-commit**.
- Gunakan variabel dengan prefix yang jelas sesuai domain (misal: `PG_*`,
  `GEMINI_*`, `WAHA_*`).

### 🔐 Aturan Operasi Kredensial (WAJIB)

> **Latar belakang.** 2026-09-29 (TASK-154) ditemukan `GITHUB_PAT` di
> `config/env/.env.workspace` berisi placeholder hasil rotasi (HTTP 401),
> sementara nilai yang valid hanya ada di root `.env` — karena root `.env`
> dimuat terakhir dan meng-override `config/env/`. Akibatnya `git push` gagal
> sepanjang satu sesi sebelum penyebabnya terdeteksi. Pada sesi yang sama,
> sebuah perintah `sed … | cat -A` pada file env membocorkan 5+ kredensial ke
> transkrip. Dua aturan di bawah lahir dari dua kesalahan tersebut.

1. **Backup wajib sebelum mengubah** file kredensial. Backup bertimestamp ke
   `config/env/.backup-YYYYMMDD_HHMMSS/` (atau `storage/backups/` untuk non-env),
   jangan dihapus sebelum perubahan terbukti benar.
2. **Verifikasi fungsional wajib setelah mengubah.** "File sudah ditulis" bukan
   bukti. Buktikan endpoint/koneksi benar-benar berhasil (HTTP 200, `PING`,
   query DB) dan tempel hasilnya di status report.
3. **Jangan pernah mencetak nilai rahasia** ke stdout, log, transkrip, commit
   message, atau laporan. Laporkan **nama kunci** + *masked preview*
   (mis. `ghp_…ab`, `len=40`) — bukan nilainya.
4. **DILARANG** membaca file kredensial **atau file konfigurasi yang mungkin
   memuat kredensial** dengan perintah yang mencetak isinya tanpa redaksi:
   `cat`, `sed`, `head`, `tail`, `grep -A/-B`, `diff`, `cat -A`, `printenv`,
   `env`, `git remote -v`, `git config --list`, `docker inspect`, `systemctl show`.
   Gunakan `python3 scripts/check_env_health_v2.py` — melaporkan hanya nama kunci,
   masked preview, deteksi placeholder, konflik duplikat, dan status
   `PASS` / `FAIL`. Opsi `--json` untuk konsumsi otomatis, `--offline` untuk
   melewati tes jaringan.
   Pola aman bila terpaksa memeriksa URL/konfigurasi:
   `git config --get remote.origin.url | sed -E 's#//[^/]*@#//<REDACTED>@#'`.
   *Dua insiden pada 2026-09-29: `sed … | cat -A` pada `.env.ai` membocorkan 5+
   kredensial, dan `git remote -v` mencetak token yang tertanam di URL remote.*
5. **Deteksi placeholder wajib.** Sebelum menyatakan config "siap", periksa pola
   `your-*`, `changeme`, `xxx`, `placeholder`, panjang yang mencurigakan, dan
   hilangnya prefix token sah (`ghp_`, `github_pat_`, `sk-`, `gsk_`, `hf_`,
   `sb_`, `xoxb-`). `check_env_health_v2.py` melakukan ini otomatis.
6. **Kredensial yang bocor WAJIB dirotasi** — bukan hanya dihapus dari dokumen.
   Catat insiden + daftar kunci terdampak di status report task terkait.
7. **Jangan biarkan dua file memuat kunci yang sama dengan nilai berbeda.**
   Duplikasi lintas file env adalah sumber bug senyap (root `.env` meng-override
   `config/env/` tanpa peringatan). Satu kunci, satu tempat.
8. **Agen DILARANG memakai `sudo`** untuk memperbaiki kepemilikan atau menulis
   ke `/etc/systemd/system`. Siapkan skrip helper + perintahnya, lalu **serahkan
   eksekusi ke user**. Lihat § Larangan Sudo di `.agents/AGENTS.md`.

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

*Last Updated: 2026-09-29*
