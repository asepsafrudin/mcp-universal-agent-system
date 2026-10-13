# TASK-170: Tool `git_write` (commit/branch/push/PR) dengan Guardrails

**Dibuat:** 2026-10-12
**Status:** COMPLETED ✅
**Priority:** HIGH
**Assignee:** TBD
**Parent Epic:** [TASK-164](./TASK-164-fullstack-agentic-coding-readiness-epic.md)

---

## Deskripsi

Whitelist shell hanya mengizinkan git **read-only** (`status/log/diff/branch/remote/config/show`). Loop fullstack tidak dapat menutup siklus karena agen tak bisa `add`/`commit`/`branch`/`push`, apalagi membuat PR. Task ini menambahkan tool `git_write` dengan guardrails ketat (tanpa force-push, trailer co-author, pra-commit secret-scan).

## Dampak

- ❌ Hasil kerja agen tak dapat dikomit → tak ada jejak/PR.
- ❌ Alur "commit perbaikan mencantumkan `Refs: TASK-{NNN}`" pada task lain terhambat.

## Acceptance Criteria

- [x] Tool `git_write` terdaftar (kategori `code`), ter-expose ke MCP (auto-discovery `execution/tools/`).
- [x] Operasi didukung: `add`, `commit`, `branch`, `checkout` (tanpa `-f`), `push`, `create_pr` (via `gh` bila tersedia).
- [x] Guardrails wajib:
  - [x] **Dilarang** `push --force`/`--force-with-lease` — token force/destruktif ditolak.
  - [x] **Dilarang** operasi tulis tanpa guard secret-scan — commit dijalankan dengan hook pre-commit gitleaks (TASK-137) + `gitleaks protect --staged` eksplisit bila binary tersedia.
  - [x] Pesan commit **wajib** diakhiri trailer: `Co-authored-by: CommandCodeBot <noreply@commandcode.ai>` (auto-append).
  - [x] Mendukung `Refs: TASK-{NNN}` (caller menyertakan pada `message`).
- [x] `push`/`create_pr` bersifat **irreversible/publik** → wajib `confirm=True`.
- [x] Menolak `reset --hard`, `clean -fd`, `rebase`, dan force (tak ada di whitelist op; token destruktif ditolak).
- [x] Audit log tiap operasi tulis (trace_id + outcome) ke `logs/agent_audit.log`.
- [x] Unit test: penolakan force/op tak dikenal, penerapan trailer, gating konfirmasi (10 test).

## Subtasks

- [x] 170-A: Rancang kontrak (`op`, `path`, `message`, `branch`, `remote`, `confirm`).
- [x] 170-B: Implementasi eksekutor git (tanpa `shell=True`) + validasi subperintah.
- [x] 170-C: Integrasi secret-scan pre-commit (TASK-137) + GitHub PR bridge (`gh`).
- [x] 170-D: Registrasi (auto-discovery) + dokumentasi + guardrails.
- [x] 170-E: Test unit & integrasi (jalur penolakan; tanpa mutasi repo nyata).

## Dependensi

- Depends on: TASK-137 (guard gitleaks & secret-scanning repo publik) — **selesai**.
- Related: TASK-152 (deployment hardening), TASK-145 (CI), TASK-172
- Blocks: TASK-172 (langkah commit/push pada workflow)

## Risiko & Mitigasi

| Risiko | Mitigasi |
|--------|----------|
| Push tak diinginkan / bocor | Wajib `confirm=True` + secret-scan + larangan force-push |
| Commit kotor (memory/hook) | Hormati hook; **tidak** memakai `--no-verify` |
| Konflik branch | Batasi MVP ke branch baru; tidak menangani rebase otomatis |

## Catatan Implementasi

- Konfirmasi user diwujudkan sebagai parameter `confirm=True` pada kontrak tool (agen menyetelnya hanya setelah persetujuan user), sesuai kebijakan AGENTS.md §7.
- `create_pr` mengembalikan status `unavailable` bila `gh` tidak tersedia (fail-fast, bukan silent success).
- File: `core/mcp-unified/execution/tools/git_write_tools.py`.

## Catatan untuk Agent

- Referensi: `core/mcp-unified/execution/tools/shell_tools.py` (whitelist read-only), `scripts/run_github_mcp.sh`.
- Operasi tulis git menyentuh state bersama → ikuti kebijakan konfirmasi pada AGENTS.md §7.

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---------|--------|------|---------|
| 2026-10-12 | BACKLOG | Command Code Agent | Task dibuat dari audit Epic TASK-164 (temuan G5) |
| 2026-10-13 | COMPLETED | Command Code Agent | Implementasi `execution/tools/git_write_tools.py` (`git_write`) + guardrails (force/destruktif ditolak, trailer co-author, gating `confirm`, secret-scan pre-commit, audit log). 10/10 test lulus, ruff bersih, tool terdaftar. |
