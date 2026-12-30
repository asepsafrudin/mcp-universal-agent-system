# TASK-367: Fase B Proposal 42 — Integrasi Toolset `octofs` (`rust/fs-mcp`) sebagai Modul `fs` di `mcp-rust-hub`

**Dibuat:** 2026-12-30
**Status:** ✅ COMPLETED
**Priority:** HIGH
**Assignee:** Zed Agent
**Terkait:** [`Proposal 42 §6 Fase B`](../../docs/09-proposals/42-adopsi-selektif-repo-kimi-fs-mcp-cli-anything.md), [`PRD 41 Gelombang 2`](../../docs/09-proposals/41-prd-migrasi-komponen-berat-ram-ke-rust.md), [`TASK-365`](./TASK-365-eksekusi-fase-1-gelombang-1-server-mcp-rust.md)

---

## Deskripsi

Mengeksekusi **Fase B** Proposal 42 (keputusan K1): mengadopsi toolset **`octofs` (8 tool)** dari repo publik `multiple-mcp-server-by-kimi` (commit `d522be9`, `rust/fs-mcp`) sebagai modul aditif `fs` di `services/mcp-rust-hub` (`--module fs`), **tanpa mengganti** 22 tool `servers/core` Python yang lebih kaya (gdrive, web, shell terguard, dev_tasks, audit, security).

Latar belakang: hub belum punya toolset coding-agent (nomor baris, edit substring unik, unified diff tervalidasi, search ber-glob, git read-only, write atomik, symlink tidak ditelusuri). Repo menyediakan implementasi Rust lengkap + 69 unit test + contract test golden, tetapi integrasinya harus lewat kontrak dan keamanan hub (`servers/security_primitives.py`, audit JSONL `<MCP_ROOT>/logs/audit.log`).

**Delapan tool target:** `octofs_tree`, `octofs_read`, `octofs_write`, `octofs_edit`, `octofs_patch`, `octofs_search`, `octofs_find`, `octofs_git` — nama, parameter, default, dan bentuk respons (`{"status":"ok"|"error",...}`) mengikuti `rust/fs-mcp`/`servers/octofs`.

## Acceptance Criteria

- [x] **AC-B1:** Baseline kontrak `servers/tests/baselines/fs.json` (8 nama tool + skema parameter + default) terekam sebelum cutover.
- [x] **AC-B2:** Parity test hijau: 8 tool `octofs_*` vs golden Python (`servers/fs/engine.py` — port `servers/octofs/engine.py` repo); `servers/core` tidak disentuh (git status bersih, kontrak stdio core 22 tool tetap hijau).
- [x] **AC-B3:** Contract test keamanan lulus: sandbox path (symlink escape, prefix-match `allowed-evil`, `..`), mode `--read-only` menolak semua mutasi, audit JSONL tercatat dengan format sama dengan `shared/security.py` + `rust/mcp-core`.
- [x] **AC-B4:** `cargo fmt --check` + `cargo clippy -D warnings` bersih; RSS idle modul `fs` HTTP = **6,6 MiB** (target ≤ ~15 MiB).
- [x] **AC-B5:** Rollback satu langkah terverifikasi **dinamis** (2026-12-30): `mcp_servers.py stop fs` → **11/12 sehat**, PID 11 server lain tidak berubah, `core` tetap 22/22; `mcp_servers.py start fs` → PID baru, **8/8 tool**, **12/12 sehat**; proses Zed (Rust stdio) tidak tersentuh. Modul `fs` aditif (stateless, tanpa tabel/DB), unit systemd tetap hanya `core`, tidak ada data yang perlu dimigrasi.

## Subtasks

- [x] **367-A:** Baseline & inventarisasi kontrak `octofs` dari repo publik (`rust/fs-mcp/src/engine/*`, `src/toolsets/octofs.rs`, `OCTOFS.md`) → `servers/tests/baselines/fs.json`.
- [x] **367-B:** Lapisan bersama `modules/fs`: `sandbox.rs` (resolve symlink, `is_relative_to`, tolak `..`), ignore dirs, sniff biner, atomic write, `audit.rs` JSONL — port `rust/fs-mcp/src/sandbox.rs` + `audit.rs`, config via `envcfg` + `paths::repo_root`.
- [x] **367-C:** 8 tool `octofs_*` + dispatch di `modules/fs/tools.rs`; engine di-port ke `modules/fs/engine/*` (termasuk `octofs_git` read-only whitelist + validasi `ref` + timeout sinkron).
- [x] **367-D:** `servers/tests/test_rust_fs_parity.py` (5 test: baseline+payload parity, read-only, sandbox, audit, HTTP) + 44 unit test Rust modul `fs`; fallback Python `servers/fs/` (sandbox, engine, tools, main) dengan baseline sama.
- [x] **367-E:** Registrasi modul: `config/modular-servers.json` entri `fs` (`expected_tools: 8`, `runtime: rust`, port **8020**), `config/port-registry.json` (8020), `servers/orchestrator/config.py` `_DEFAULTS`, `deployments/modular-mcp/docker-compose.yml`, `docs/generated/mcp-stack.md`, update test manifest/health monitor (12 server).

## Hasil (2026-12-30)

- **Kode Rust**: `services/mcp-rust-hub/src/modules/fs/{mod,config,sandbox,audit,tools,testutil}.rs` + `engine/{mod,read,tree,write,edit,patch,search,find,git}.rs`.
- **Kode Python fallback**: `servers/fs/{sandbox,engine,main}.py` + `tools/octofs.py` (8 tool).
- **Baseline & test**: `servers/tests/baselines/fs.json`; `servers/tests/test_rust_fs_parity.py` (5 passed); unit Rust modul `fs` 44 passed; `cargo fmt --check` + `clippy -D warnings` bersih; `ruff` bersih.
- **Registrasi**: `fs` port 8020 (`runtime: rust`, `expected_tools: 8`); 12 server modular; RSS idle **6,6 MiB**.
- **OQ-1 diputuskan**: modul `fs` di dalam `mcp-rust-hub --module fs` (bukan binary terpisah).
- **Batasan diketahui**: `octofs_search` Rust memakai crate `regex` (tanpa backreference/lookaround); `mcp-fs-server` kini terdaftar di `.mcp.json` dan `context_servers` Zed (Linux & WSL) memakai binary Rust `mcp-rust-hub --module fs --transport stdio` (RSS ~6,4 MiB; fallback Python tetap tersedia untuk HTTP/compose).

## Dependensi

- Depends on: Proposal 42 keputusan K1 (disetujui), TASK-365 (pola modul `mcp-rust-hub` selesai)
- Blocks: PRD 41 Gelombang 2 modul `core` (sebagian). (Fase C `cli-anything` tidak dilanjutkan — G1 tidak lulus, TASK-366)

## Risiko & Mitigasi

| Risiko | Mitigasi |
|--------|----------|
| Drift kontrak `octofs` Rust vs Python | Baseline `servers/tests/baselines/fs.json` + parity test wajib di CI |
| Duplikasi aturan sandbox/audit (3 implementasi) | Contract test lintas engine (golden operasi + escape path + audit) |
| Port tidak tersedia / bentrok | Alokasi resmi via `config/port-registry.json` sebelum registrasi manifest |
| `octofs_git` menyuntik opsi via `ref` | Whitelist subcommand read-only + validasi `ref` (`^-` & karakter tak aman ditolak) |
| Perbedaan regex Rust (`regex` crate) vs Python (backreference/lookaround) | Dokumentasikan batasan `octofs_search`; error jelas untuk pola tak didukung |
| Regresi `servers/core` | Modul aditif; tidak menyentuh kode `servers/core` |

## Catatan

- **Jangan mengganti** tool `servers/core` (22 tool: gdrive, web, shell terguard, dev_tasks, dll.) — adopsi bersifat **aditif**.
- Sumber port: `rust/fs-mcp` (engine & toolsets) di repo publik commit `d522be9`; lisensi MIT kompatibel.
- Catatan perilaku: `octofs_search` Rust tidak mendukung backreference/lookaround; `octofs_git` decode lossy.

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---------|--------|------|---------|
| 2026-12-30 | BACKLOG | Zed Agent | Task dibuat dari Proposal 42 §6 Fase B (K1–K4 disetujui) |
| 2026-12-30 | ✅ COMPLETED | Zed Agent | Modul `fs` (octofs 8 tool) terpasang di `mcp-rust-hub` + fallback Python `servers/fs`; baseline `fs.json`; parity test 5 passed + unit Rust 44 passed; fmt/clippy/ruff bersih; RSS idle 6,6 MiB; manifest 12 server (port 8020) |
| 2026-12-30 | ✅ COMPLETED | Zed Agent | Rollback live terverifikasi: stop fs → 11/12 sehat (PID lain tetap), start fs → 12/12 sehat & 8/8 tool; Zed reload memakai Rust stdio (~7,7 MiB/proses, sebelumnya ~84 MiB) |
