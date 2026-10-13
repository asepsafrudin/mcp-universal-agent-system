# TASK-170: Tool `git_write` (commit/branch/push/PR) dengan Guardrails

**Dibuat:** 2026-10-12
**Status:** BACKLOG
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

- [ ] Tool `git_write` terdaftar (kategori `code`), ter-expose ke MCP.
- [ ] Operasi didukung: `add`, `commit`, `branch`, `checkout` (tanpa `-f`), `push`, `create_pr` (via GitHub bridge bila tersedia).
- [ ] Guardrails wajib:
  - [ ] **Dilarang** `push --force`/`--force-with-lease` kecuali flag khusus dengan konfirmasi eksplisit.
  - [ ] **Dilarang** operasi tulis pada repo publik tanpa guard secret-scan (gantungkan pada TASK-137).
  - [ ] Pesan commit **wajib** diakhiri trailer: `Co-authored-by: CommandCodeBot <noreply@commandcode.ai>`.
  - [ ] Pesan commit berbahasa Indonesia; mendukung `Refs: TASK-{NNN}`.
- [ ] `push`/`create_pr` bersifat **irreversible/terlihat publik** → wajib konfirmasi user sebelum eksekusi.
- [ ] Menolak `git reset --hard`, `clean -fd`, `rebase` publik, dan operasi destruktif lain pada MVP.
- [ ] Audit log setiap operasi tulis (perintah + outcome) ke `logs/`.
- [ ] Unit test: cek penolakan force-push, penerapan trailer, dan gating konfirmasi.

## Subtasks

- [ ] 170-A: Rancang kontrak (input: `op`, `path`, `message`, `branch`, `remote`, `confirm`).
- [ ] 170-B: Implementasi eksekutor git (tanpa `shell=True`) + validasi subperintah.
- [ ] 170-C: Integrasi secret-scan pre-commit (TASK-137) + GitHub PR bridge.
- [ ] 170-D: Registrasi bootstrap + dokumentasi + guardrails.
- [ ] 170-E: Test unit & integrasi (repo sandbox).

## Dependensi

- Depends on: TASK-137 (guard gitleaks & secret-scanning repo publik)
- Related: TASK-152 (deployment hardening), TASK-145 (CI), TASK-172
- Blocks: TASK-172 (langkah commit/push pada workflow)

## Risiko & Mitigasi

| Risiko | Mitigasi |
|--------|----------|
| Push tak diinginkan / bocor | Wajib konfirmasi user + secret-scan + larangan force-push |
| Commit kotor (memory/hook) | Hormati hook; jangan pakai `--no-verify` sebagai jalan pintas |
| Konflik branch | Batasi MVP ke branch baru; tidak menangani rebase otomatis |

## Catatan untuk Agent

- Referensi: `core/mcp-unified/execution/tools/shell_tools.py` (whitelist read-only saat ini), `scripts/run_github_mcp.sh`.
- Operasi tulis git menyentuh state bersama → ikuti kebijakan konfirmasi pada AGENTS.md §7.

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---------|--------|------|---------|
| 2026-10-12 | BACKLOG | Command Code Agent | Task dibuat dari audit Epic TASK-164 (temuan G5) |
