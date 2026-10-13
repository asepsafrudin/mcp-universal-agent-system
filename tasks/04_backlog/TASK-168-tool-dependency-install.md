# TASK-168: Tool `dependency_install` (pip/npm/pnpm) dengan Sandbox & No-Sudo

**Dibuat:** 2026-10-12
**Status:** BACKLOG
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

- [ ] Tool `dependency_install` terdaftar (kategori `code`) dan ter-expose ke MCP.
- [ ] Mendukung: `pip` (target `.venv`), `npm`, `pnpm`, `yarn` — dipilih otomatis dari berkas kunci (`requirements.txt`, `package.json`, `pnpm-lock.yaml`).
- [ ] **DILARANG `sudo`**; instalasi hanya ke `.venv` atau `node_modules` dalam `ALLOWED_DIRECTORIES`.
- [ ] Opsi `dry_run` yang mengembalikan rencana pemasangan tanpa eksekusi.
- [ ] Audit log ke `logs/` (patuh storage isolation) berisi perintah + ringkasan hasil.
- [ ] Validasi input kuat (nama paket/allowlist registry) untuk mencegah argumen berbahaya.
- [ ] Unit test: dry-run, penolakan `sudo`, dan penolakan path di luar allowlist.

## Subtasks

- [ ] 168-A: Rancang kontrak (input: `path`, `manager`, `packages`, `dry_run`, `timeout`).
- [ ] 168-B: Implementasi eksekutor (tanpa `shell=True`) + parser hasil.
- [ ] 168-C: Integrasi `SandboxRunner` + audit log.
- [ ] 168-D: Registrasi bootstrap + dokumentasi.
- [ ] 168-E: Test unit & integrasi.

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
