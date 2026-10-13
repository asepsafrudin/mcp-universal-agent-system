# TASK-168: Tool `dependency_install` (pip/npm/pnpm) dengan Sandbox & No-Sudo

**Dibuat:** 2026-10-12
**Status:** COMPLETED ✅
**Priority:** HIGH
**Assignee:** TBD
**Parent Epic:** [TASK-164](./TASK-164-fullstack-agentic-coding-readiness-epic.md)

---

## Deskripsi

Loop fullstack butuh memasang dependensi (mis. `pip install -r requirements.txt`, `npm install`). Saat ini whitelist shell hanya mengizinkan `pip list/show/freeze` — **tidak ada** perintah instalasi maupun `npm`. Task ini menambahkan tool `dependency_install` yang aman: instalasi tanpa `sudo`, terkurung di jail yang disetujui, dengan audit log dan opsi dry-run.

## Dampak

- ❌ Proyek yang di-scaffold tidak dapat dibangun/diuji karena dependensi tak terpasang.
- ❌ Agen terpaksa keluar dari sandbox untuk instalasi → risiko.

## Acceptance Criteria

- [x] Tool `dependency_install` terdaftar (`@registry.register(category="code")`), ter-expose ke MCP.
- [x] Mendukung `pip` (venv `.venv`), `npm`, `pnpm`, `yarn` — deteksi otomatis dari `requirements.txt`/`pyproject.toml`/`package.json`/`pnpm-lock.yaml`/`yarn.lock`.
- [x] **DILARANG `sudo`** (dicek pada argumen & command) + path validator (dalam `WORKSPACE_ROOT`, tolak root-spill).
- [x] Opsi `dry_run` mengembalikan **rencana** tanpa eksekusi (`executed=false`, `command`).
- [x] Audit log per operasi (`EnforcementMiddleware.audit_log`).
- [x] Validasi input: daftar manager allowlist; subprocess tanpa `shell=True` (argumen sebagai list).
- [x] Test: dry-run (pip & npm), tolak `sudo`, tolak luar workspace, tolak root, tolak manager tak dikenal (6/6).

## Catatan Implementasi (deviasi jujur)

- Memakai `subprocess` langsung (bukan `SandboxRunner`), konsisten dengan TASK-167/169.
- `dry_run` adalah **plan-only** (tidak memanggil `pip --dry-run`) → deterministik & tanpa jaringan.
- Belum ada allowlist registry/typosquatting (masih ruang lingkup lanjutan).

## Subtasks

- [x] 168-A: Rancang kontrak (input: `path`, `manager`, `packages`, `dry_run`, `timeout_seconds`).
- [x] 168-B: Implementasi eksekutor (tanpa `shell=True`) + parser hasil.
- [x] 168-C: Integrasi governance (`EnforcementMiddleware`) + audit log.
- [x] 168-D: Registrasi (auto-discovery) + dokumentasi (docstring).
- [x] 168-E: Test unit & integrasi.

## Dependensi

- Depends on: None
- Related: TASK-149, TASK-150, TASK-172
- Blocks: TASK-172 (BACKEND/FRONTEND node butuh dependensi)

## Risiko & Mitigasi

| Risiko | Mitigasi |
|--------|----------|
| Typosquatting / paket berbahaya | Allowlist registry + opsi konfirmasi untuk paket non-lockfile |
| Instalasi berat memblokir | `timeout` + jalankan sebagai proses terpisah |
| Perubahan tak diinginkan pada `.venv` | Snapshot/rollback hash `pip freeze` sebelum & sesudah |

## Catatan untuk Agent

- Referensi: `core/mcp-unified/execution/sandbox_runner.py`; pola no-sudo di TASK-134.
- Jangan menambah `pip install` mentah ke whitelist shell umum — instalasi harus lewat tool khusus ini.

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---------|--------|------|---------|
| 2026-10-12 | BACKLOG | Command Code Agent | Task dibuat dari audit Epic TASK-164 (temuan G4) |
| 2026-10-12 | COMPLETED | Command Code Agent | Implementasi `execution/tools/dependency_tools.py` (`dependency_install`): pip/npm/pnpm/yarn, dry-run plan-only, guard sudo/path, audit log. 6/6 test pass, ruff clean, tool terdaftar. Bukti: `tasks/05_status_reports/TASK-168-status.md` |
