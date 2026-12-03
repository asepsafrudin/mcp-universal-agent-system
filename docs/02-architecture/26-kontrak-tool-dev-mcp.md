# 26 — Kontrak Tool Dev MCP (`servers/core/tools/dev_tasks.py`)

> **Status:** Kontrak Arsitektur Kanonik (TASK-345 Fase 1 — mendahului implementasi Fase 2 & Fase 3)
> **Domain Server:** `mcp-core-server` (`servers/core/main.py`, port `8002` / `servers.stdio_runner core`)
> **Rujukan Invariant:** `AGENTS.md` (#2, #3, #4, #8), `servers/security_primitives.py`, `servers/capability_guard.py`

---

## 1. Tujuan & Prinsip Non-Negotiable

Dokumen ini mengunci kontrak antarmuka, kode error, batas sumber daya, jejak audit, dan matriks otorisasi RBAC untuk 5 perkakas siklus koding (*dev tools*) di `mcp-core-server` sebelum kode produksi ditulis:

1. **Larangan Mutlak `shell=True`:** Seluruh eksekusi proses anak wajib memakai `run_exec_guarded(argv, cwd=..., timeout=..., max_output_bytes=...)` berbasis `asyncio.create_subprocess_exec` (`start_new_session=True`, terminasi grup proses `SIGTERM` → `SIGKILL` via `os.killpg`).
2. **Validasi Jalur Kanonik (`resolve_safe_path`):** Semua target berkas dan `cwd` wajib berada di bawah `WORKSPACE_ROOT` (atau `extra_allowed_roots` eksplisit untuk fixture `/tmp` saat pengujian). Pemeriksaan batas direktori wajib memakai `Path.is_relative_to`, bukan `str.startswith`.
3. **Isolasi Lingkungan & Redaksi Secret:** Subprocess hanya menerima environment minimal (`_minimal_env()` + `PYTHONPATH` workspace); variabel kredensial host (`POSTGRES_PASSWORD`, `GITHUB_PAT`, `*_API_KEY`, token) tidak pernah diteruskan. Seluruh `stdout`, `stderr`, dan pesan error wajib melewati `scrub_sensitive_data()`.
4. **Fail-Closed Default:** Operasi modifikasi patch bersifat `dry_run=True` secara bawaan; kegagalan validasi path, konteks hunk, atau identitas RBAC menghentikan eksekusi sebelum menyentuh disk/proses.

---

## 2. Spesifikasi Tool & Skema Parameter

Modul target: `servers/core/tools/dev_tasks.py` (didaftarkan pada `TOOL_MODULES` di `servers/core/main.py`).

| Nama Tool | Fase | Idempoten | Parameter (`name: type = default`) | Kembalian `ToolResult.data` |
|---|:---:|:---:|---|---|
| `run_tests` | 2 | `True` | `runner: string = "pytest"` (`pytest` \| `npm_test`)<br/>`targets: array[string] = ["shared/tests", "servers"]`<br/>`keyword: string = ""` (filter `-k` aman)<br/>`cwd: string = WORKSPACE_ROOT`<br/>`timeout_sec: integer = 120` (`1..300`) | `{"runner", "argv", "cwd", "returncode", "passed_run", "stdout", "stderr", "truncated", "elapsed_ms"}` |
| `run_lint` | 2 | `True` | `linter: string = "ruff"` (`ruff` read-only, tanpa `--fix`)<br/>`targets: array[string] = ["shared", "servers"]`<br/>`cwd: string = WORKSPACE_ROOT`<br/>`timeout_sec: integer = 60` (`1..300`) | `{"linter", "argv", "cwd", "returncode", "clean", "stdout", "stderr", "truncated", "elapsed_ms"}` |
| `apply_patch` | 3a | `False` | `patch: string` *(wajib, unified diff ≤ 256 KiB, ≤ 20 berkas)*<br/>`dry_run: boolean = True` *(default aman)*<br/>`cwd: string = WORKSPACE_ROOT` | `{"dry_run", "applied", "files_changed", "hunks"}` |
| `git_status` | 3b | `True` | `cwd: string = WORKSPACE_ROOT`<br/>`include_untracked: boolean = True` | `{"branch", "ahead", "behind", "staged", "modified", "untracked", "clean"}` |
| `git_commit` | 3b | `False` | `paths: array[string]` *(wajib, 1..50 path eksplisit)*<br/>`message: string` *(wajib, `tipe(area): ringkasan`)*<br/>`cwd: string = WORKSPACE_ROOT` | `{"commit_sha", "branch", "message", "files_committed"}` |

### Aturan Guard Spesifik Per Tool
- **`run_tests` & `run_lint`:** Menolak flag injeksi konfigurasi/eksekusi pada `targets` atau `keyword` (`-c`, `-o`, `--rootdir`, `--confcutdir`, `--import-mode`, `--config`). `returncode != 0` akibat kegagalan asersi tes/lint tetap mengembalikan `ToolResult.success` dengan `passed_run=False` / `clean=False` agar agen dapat membaca laporan kegagalan; kegagalan infrastruktur/guard mengembalikan `ToolResult.failure(..., error_code=...)`.
- **`apply_patch`:** Mengekstrak seluruh jalur `--- a/...` dan `+++ b/...`, menolak binary patch (`GIT binary patch`), symlink keluar root, rename lintas cakupan, `SECRET_PATH`, dan `PROTECTED_PATH` (`AccessMode.WRITE`). Validasi konteks wajib lulus `git apply --check` tanpa `--3way` dan tanpa `--reject` sebelum penerapan atomik (`dry_run=False`).
- **`git_commit`:** Hanya menjalankan `git add -- <paths>` diikuti `git commit -m <message>`. Wildcard staging (`.`, `-A`, `--all`), `--amend`, `--no-verify`, serta operasi `push`/`reset`/`rebase` **ditolak keras** (`ARGUMENT_NOT_ALLOWED`) agar hook pre-commit (`gitleaks`) selalu aktif. Pola pesan wajib: `^(feat|fix|docs|test|refactor|chore|perf|ci|build|security)\([a-z0-9._/-]+\): .{5,120}$`.

---

## 3. Taksonomi Kode Error (`ToolResult.error_code`)

| Kode Error | Kondisi Pemicu (Fail-Closed) |
|---|---|
| `TESTS_NOT_CONFIGURED` | Nilai `runner`/`linter` di luar allowlist, binary (`pytest`, `ruff`, `npm`) tidak ditemukan, atau `package.json` tidak memuat skrip `test`. |
| `SANDBOX_TIMEOUT` | Eksekusi melewati `timeout_sec` (maksimum `300` detik); seluruh process group telah dihentikan via `os.killpg`. |
| `PATCH_CONTEXT_MISMATCH` | Unified diff kosong/rusak, baris konteks tidak cocok dengan berkas target saat ini, hunk ambigu, atau memuat binary diff. |
| `PATH_NOT_ALLOWED` | Path kosong, NUL byte, keluar `WORKSPACE_ROOT`, menyentuh direktori sistem (`/etc`, `/proc`, dll.), atau `PROTECTED_PATH` (`.git/`, `.venv/`, `storage/admin_data/`, `ltm_snapshots`). |
| `SECRET_PATH` | Target baca/tulis/patch/commit menyentuh `config/env/**`, `.env*`, `services/modular-mcp/.env`, `*.pem`, `*.key`, `id_rsa*`, `id_ed25519*`, atau `.git/config`. |
| `ARGUMENT_NOT_ALLOWED` | Argumen/flag terlarang, `keyword` tidak valid, ukuran `patch` > 256 KiB / > 20 berkas, pesan commit melanggar konvensi, wildcard staging, atau `--no-verify`. |
| `CAPABILITY_DENIED` | Pemanggil HTTP/SSE tidak memiliki kapabilitas RBAC yang disyaratkan (`HTTP 403` / JSON-RPC error sebelum eksekusi tool). |

---

## 4. Batas Sumber Daya & Audit Log (*Storage Isolation*)

- **Batas Output Stream:** `MAX_OUTPUT_BYTES = 1_048_576` (1 MiB) per stream (`stdout` dan `stderr`) dibaca bertahap (`_read_capped`); pemotongan ditandai `truncated: true`.
- **Batas Waktu & Ukuran Input:** `MAX_DEV_TIMEOUT = 300.0` detik; `MAX_PATCH_BYTES = 262_144` (256 KiB); `MAX_PATCH_FILES = 20`; `MAX_COMMIT_PATHS = 50`.
- **Jejak Audit Deterministik:** Setiap pemanggilan salah satu dari 5 tool dev wajib menulis 1 baris JSONL ke `logs/devtools-audit.log` (bukan ke pohon kode `servers/` atau `scripts/`):
  `{"ts", "request_id", "tool", "caller", "cwd", "targets_count", "dry_run", "returncode", "success", "error_code", "elapsed_ms"}`
  tanpa menyimpan isi berkas, isi patch mentah, atau secret (melewati `scrub_sensitive_data`).

---

## 5. Matriks Kapabilitas RBAC (`TOOL_REQUIRED_CAPABILITY`)

Mengacu pada `servers/identity_rbac.py` dan `servers/capability_guard.py`:

| Kanal Transport | Identitas Pemanggil | Kapabilitas Wajib | Perilaku Penegakan |
|---|---|---|---|
| HTTP `/tools/call` & JSON-RPC `/messages/` | Header `X-User-Email` (terverifikasi server-side) | `admin_system` (`SUPERADMIN` / allowlist operator) | `enforce_capability` dijalankan **sebelum** `tool_registry.execute_tool`; `PUBLIC_RETAIL`, `STAF_UNIT`, `LOKET_ULA`, `PIMPINAN_UNIT`, dan email kosong/`{{...}}` ditolak `403`. |
| `stdio` lokal (`servers.stdio_runner core`) | Proses anak langsung sesi IDE lokal (`aseps`) | Konteks operator workstation lokal | Tetap menegakkan seluruh guard path, `SECRET_PATH`, argv allowlist, timeout `killpg`, dan penulisan `logs/devtools-audit.log`. |

Server pengujian HTTP wajib bind ke `127.0.0.1` / `localhost` (dilarang `0.0.0.0` tanpa `MCP_API_TOKEN` + `MCP_ALLOWED_HOSTS` sesuai `install_http_hardening`).

---

## 6. Verification Plan (Keamanan & Kontrak Fase 1–3)

- **Fase 1 (RED Contract Gate):** `servers/tests/test_dev_tools_contract.py` memverifikasi kelengkapan dokumen kontrak ini (hijau) sekaligus memuat spesifikasi kontrak runtime Fase 2 & Fase 3 sebagai `@pytest.mark.xfail(strict=True)` (terbukti gagal dengan `pytest --runxfail` sebelum kode produksi ada).
- **Fase 2 & Fase 3 (Security & Functional Gate):**
  - Pemeriksaan AST/sumber memastikan tidak ada `shell=True` maupun pemanggilan subprocess sinkron pemblokir di `servers/core/tools/dev_tasks.py`.
  - Uji negatif wajib mencakup percobaan akses `.env` / `config/env/` (`SECRET_PATH`), traversal `../` & prefix collision `/home/aseps/MCP_evil` (`PATH_NOT_ALLOWED`), timeout proses anak dengan verifikasi pembersihan grup proses (`SANDBOX_TIMEOUT`), konflik hunk diff (`PATCH_CONTEXT_MISMATCH`), penolakan `--no-verify` (`ARGUMENT_NOT_ALLOWED`), dan penolakan peran non-`SUPERADMIN` pada endpoint HTTP (`403`).
  - Pemindaian `make lint` (`scan_secrets.py` + `ruff`), `make contract-check`, `make dev-smoke`, dan pemeriksaan scanner keamanan dijalankan sebelum fase dinyatakan selesai.
