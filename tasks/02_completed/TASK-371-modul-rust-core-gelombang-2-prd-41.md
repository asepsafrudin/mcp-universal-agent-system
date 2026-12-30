# TASK-371: Modul Rust `core` — Gelombang 2 PRD 41

**Dibuat:** 2026-12-30
**Status:** COMPLETED
**Priority:** HIGH
**Assignee:** TBD
**Terkait:** [`PRD 41 Fase 2`](../../docs/09-proposals/41-prd-migrasi-komponen-berat-ram-ke-rust.md), [`TASK-365`](../02_completed/TASK-365-eksekusi-fase-1-gelombang-1-server-mcp-rust.md), laporan `storage/reports/prd41-wave2-assessment-2026-12-30.md`

---

## Deskripsi

Memindahkan server MCP `core` (22 tool: file/grep/git/shell/security/web/dev_tasks/gdrive) ke modul Rust `core` di `services/mcp-rust-hub` secara **utuh** (D4), dengan toolset `fs` tetap modul terpisah. Kontrak wajib 100% identik dengan baseline beku `servers/tests/baselines/core.json`. Delegasi CLI existing (`git`, `ruff`, `npm`, `rust-crawler :8110`, script `apps/gdrive-index/*.py`) diizinkan (D3).

## Acceptance Criteria

- [x] `tools/list` stdio identik `servers/tests/baselines/core.json` (22 tool) dan `serverInfo.name = mcp-core-server`.
- [x] Parity test `servers/tests/test_rust_core_parity.py` hijau untuk 22 tool (payload sukses/error) + bentuk HTTP (`/health`, `/tools`, `/tools/call`, `/messages/`).
- [x] Guard keamanan setara Python: sandbox path, validasi command, rate limit, SSRF web, redaksi secret, guard `run_shell` (env minimal, killpg timeout).
- [x] Gate Rust: `cargo fmt -p mcp-rust-hub -- --check`, `cargo clippy -p mcp-rust-hub --release --all-targets -- -D warnings`, `cargo test -p mcp-rust-hub --lib`, `cargo build -p mcp-rust-hub --release` bersih.
- [x] Gate kontrak: `pytest servers/tests/test_contract_stdio_matrix.py -k core -q`, `pytest servers/tests/test_contract_http_matrix.py -k core -q`, `python scripts/ops/mcp_servers.py status` 12/12 healthy.
- [x] Dual-run Python↔Rust, cutover `runtime: "rust"` di `config/modular-servers.json`, rollback `MCP_RUNTIME=python .venv/bin/python scripts/ops/mcp_servers.py restart core` 1 langkah teruji.
- [x] RSS idle modul Rust `core` ≤ 10 MiB (baseline Python 12,29 MiB); binary release ≤ 25 MB.
- [x] Tidak menghapus/rename tool kontrak, tidak menyentuh `servers/decision`, fallback Python tetap tersedia.

## Subtasks

- [x] 371-A: Skeleton modul `core` + tool file murni (`read_file`, `write_file`, `list_dir`, `copy_file`, `move_file`, `delete_file`, `grep_files`, `validate_path`, `validate_command`, `check_rate_limit`) dengan security primitive setara.
- [x] 371-B: Tool jaringan/CLI (`http_request`, `rust_scrape_url` ke `rust-crawler :8110`, `run_shell`, `apply_patch`, `git_status`, `git_commit`, `run_lint`, `run_tests`).
- [x] 371-C: Tool `gdrive_*` (4) delegasi subprocess `apps/gdrive-index/*.py` dengan validasi argumen & redaksi output.
- [x] 371-D: Parity test `servers/tests/test_rust_core_parity.py`, contract matrix, dual-run, cutover, rollback, ukur RSS/latensi, laporan.

## Dependensi

- Depends on: TASK-370 (pola modul Gelombang 2), TASK-365, Gate 0 D1–D7
- Blocks: TASK-372, TASK-373, TASK-374

## Risiko & Mitigasi

| Risiko | Mitigasi |
|--------|----------|
| Perbedaan perilaku security `run_shell`/`http_request` (SSRF, timeout, killpg) | Port `security_primitives` + parity test kasus serangan (path traversal, sibling prefix, SSRF IP privat, timeout) |
| Tool `gdrive_*` bergantung script Python | Delegasi subprocess (D3), validasi path/argumen, parity error `RUNNER_NOT_FOUND` |
| Overlap dengan modul `fs` | `core` utuh sesuai D4; `fs` tetap modul terpisah; baseline masing-masing tidak berubah |
| RSS naik karena dependency | Hindari dependency baru berat; ukur RSS; target ≤ 10 MiB |

## Catatan

Keputusan Gate 0 (2026-12-30, owner setuju semua rekomendasi): D1 urutan `document→core→legal→ula→office`; D2 PoC crate terpisah dulu, binary ≤ 25 MB; D3 delegasi layanan existing diizinkan; D4 `core` 22 tool utuh sebagai modul `core` Rust, `fs` tetap terpisah, jangan hapus/rename tool kontrak; D5 parity 100% + dual-run + flip + rollback 1 langkah; D6 fase internal boleh, flip hanya setelah paritas penuh; D7 gate di atas + RSS target `core` ≤ 10 MiB.

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---------|--------|------|---------|
| 2026-12-30 | BACKLOG | agent | Task dibuat setelah Gate 0 D1–D7 disetujui owner |
| 2026-12-30 | COMPLETED | agent | Implementasi modul `core` (22 tool) di `services/mcp-rust-hub/src/modules/core/`, gate Rust (`fmt`/`clippy`/`test` 71 passed/`build` 18 MiB), parity (`test_rust_core_parity.py` 4 passed), contract stdio/http (`-k core` 2 passed), cutover `runtime: "rust"` di `config/modular-servers.json` (live pid 244669 di :8002, RSS idle 8,12–8,38 MiB, `/health` 0,7 ms, `/tools` 1,03 ms), 12/12 healthy. |
