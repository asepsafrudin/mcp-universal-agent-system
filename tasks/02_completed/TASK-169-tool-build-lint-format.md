# TASK-169: Tool `build_and_lint` (ruff/black/eslint/prettier/tsc/vite build)

**Dibuat:** 2026-10-12
**Status:** COMPLETED ✅
**Priority:** HIGH
**Assignee:** TBD
**Parent Epic:** [TASK-164](./TASK-164-fullstack-agentic-coding-readiness-epic.md)

---

## Deskripsi

Hub tidak mengekspos tool lint/format/build ke MCP, padahal repo punya `.pre-commit-config.yaml` & `Makefile`. Loop fullstack butuh langkah "build & lint" yang dapat dipanggil agen untuk memverifikasi kualitas kode dan membangun artefak frontend. Task ini menambahkan tool `build_and_lint` yang mengeksekusi toolchain dalam sandbox dan mengembalikan hasil terstruktur.

## Dampak

- ❌ Agen menghasilkan kode tanpa validasi gaya/tipe → regresi kualitas.
- ❌ Frontend tidak dapat dibangun (`vite build`/`tsc`) → tak ada artefak untuk QA.

## Acceptance Criteria

- [x] Tool `build_and_lint` terdaftar (`@registry.register(category="code")`), ter-expose ke MCP.
- [x] Mendukung aksi: `lint` (ruff/eslint), `format` (black/prettier, mode `check` default), `typecheck` (`mypy`/`tsc`), `build` (`npm run build`).
- [x] Deteksi otomatis toolchain (`pyproject.toml`/`setup.cfg`/`*.py` → Python; `package.json`/`tsconfig.json` → JS).
- [x] Eksekusi aman: subprocess **tanpa `shell=True`**, larangan `sudo`, audit log; output terstruktur `{status, action, tool, ok, issues, exit_code, duration_ms, summary, stdout_tail}`.
- [x] `format` hanya mengubah berkas bila `write=true` eksplisit (default `--check`).
- [x] Test: lint ok, lint issues, aksi invalid, tolak luar workspace, tolak root, **`no_files`** (anti false-OK).
- [x] Selaras dengan TASK-148/TASK-145 — tidak menduplikasi pipeline CI.

## Catatan Implementasi (deviasi jujur)

- Memakai `subprocess` langsung (bukan `SandboxRunner`), sama seperti TASK-167.
- **Anti false-OK:** bila tool mengembalikan "No files found" (mis. folder ter-ignore `.gitignore`), status = `no_files` dan `ok=false` — **bukan** "ok".
- Tool JS dijalankan via `npx --no-install` (tidak memasang apa pun; status `tool_unavailable` bila absen).

## Subtasks

- [x] 169-A: Rancang kontrak (input: `path`, `action`, `tool`, `write`, `timeout_seconds`).
- [x] 169-B: Implementasi eksekutor per toolchain + parser output.
- [x] 169-C: Integrasi governance (`EnforcementMiddleware`) + audit log.
- [x] 169-D: Registrasi (auto-discovery) + dokumentasi (docstring).
- [x] 169-E: Test unit & integrasi.

## Dependensi

- Depends on: None
- Related: TASK-145 (CI/CD), TASK-148 (ruff strict), TASK-150
- Blocks: TASK-172 (QA node)

## Risiko & Mitigasi

| Risiko | Mitigasi |
|--------|----------|
| `format` tak sengaja mengubah banyak berkas | Default `check`; `write=true` wajib eksplisit + tampilkan diff ringkas |
| Toolchain tidak terpasang | Kembalikan status "tool unavailable" (fail-fast), jangan pasang otomatis |
| Build frontend berat | `timeout` + jalankan background bila perlu |

## Catatan untuk Agent

- Referensi toolchain eksisting: `.pre-commit-config.yaml`, `Makefile`.
- **WAJIB** baca konfigurasi repo sebelum menetapkan default tool.

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---------|--------|------|---------|
| 2026-10-12 | BACKLOG | Command Code Agent | Task dibuat dari audit Epic TASK-164 (temuan G4) |
| 2026-10-12 | COMPLETED | Command Code Agent | Implementasi `execution/tools/build_lint_tools.py` (`build_and_lint`): ruff/black/mypy + npx eslint/prettier/tsc + npm build; deteksi toolchain; anti false-OK (`no_files`). 6/6 test pass, ruff clean, tool terdaftar. Bukti: `tasks/05_status_reports/TASK-169-status.md` |
