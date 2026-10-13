# TASK-138: Patch Sandbox Path (`is_relative_to`) di Hub & Repo Publik Lineage

## Current Status: COMPLETED

> ℹ️ Header distandarkan oleh Supervisor Agent agar terparsing `task-manager.py`. Status deklaratif task file = BACKLOG; isi laporan menunjukkan pekerjaan selesai — reklasifikasi diusulkan via TASK-177.

## Status
✅ COMPLETED

## Ringkasan
Task ini menyelesaikan cacat keamanan kritis di mana path yang mirip awalan (seperti `allowed-evil`) bisa lolos dari validasi sandbox karena menggunakan `str().startswith()`. Patch menggantinya dengan `Path.is_relative_to()` yang lebih aman dan memvalidasi secara benar.

## Perubahan
- `shared/security.py`: Ganti `str().startswith()` dengan `Path.is_relative_to()` dan `==` untuk kasus direktori itu sendiri.
- `servers/core/shell.py`: Gunakan helper `is_path_allowed()` yang sama.
- `tests/shared/test_security.py`: Tambahkan test regresi untuk `allowed-evil`, `allowed-backup`, dan `allowed-x`.
- `tests/servers/core/test_shell.py`: Tambahkan test regresi untuk `allowed-evil` sebagai `cwd`.

## Hasil
- **Hub**: 22/22 test berhasil (termasuk regresi).
- **Repo Publik**: 22/22 test berhasil.
- PoC: `SafePath('/tmp/rev_sandbox/allowed-evil/secret.txt')` sekarang menghasilkan `UnsafePathError`.

## Referensi
- `tasks/04_backlog/TASK-138-patch-sandbox-path-is-relative-to.md`
- `docs/02-architecture/17-lineage-modular-mcp-vs-kimi.md`
- `services/modular-mcp/shared/security.py`
- `services/modular-mcp/servers/core/shell.py`
- `services/modular-mcp/tests/shared/test_security.py`
- `services/modular-mcp/tests/servers/core/test_shell.py`

## Catatan
- Patch disinkronkan ke repo publik `multiple-mcp-server-by-kimi`.
- Tidak ada perubahan di `tasks/tasks_manifest.json` (ranah Supervisor).
- Semua kredensial disimpan di `config/env/` dan tidak ditulis di laporan ini (`<REDACTED>`).
- Namespace LTM: `mcp-universal-agent-system`.