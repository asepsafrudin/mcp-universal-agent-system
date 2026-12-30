# TASK-372: Modul Rust `legal` — Gelombang 2 PRD 41

**Dibuat:** 2026-12-30
**Status:** COMPLETED
**Priority:** HIGH
**Assignee:** TBD
**Terkait:** [`PRD 41 Fase 2`](../../docs/09-proposals/41-prd-migrasi-komponen-berat-ram-ke-rust.md), [`TASK-365`](../02_completed/TASK-365-eksekusi-fase-1-gelombang-1-server-mcp-rust.md), laporan `storage/reports/prd41-wave2-assessment-2026-12-30.md`

---

## Deskripsi

Memindahkan server MCP `legal` (12 tool: verification 4, bphn 1, dim audit 2, vane research 5) ke modul Rust `legal` di `services/mcp-rust-hub`. Kontrak wajib 100% identik dengan baseline beku `servers/tests/baselines/legal.json`. Porting mencakup logika `shared/legal` (~6,8k LOC): parsing regulasi, harmonisasi, uji hierarki, IRAC, 7 Pilar DIM, evaluasi BPHN 6 Dimensi, audit DIM DOCX. Panggilan jaringan (Vane/SearxNG/Exa/Tavily/Groq/Ollama/RunPod) didelegasikan via HTTP `reqwest` (D3).

## Acceptance Criteria

- [x] `tools/list` stdio identik `servers/tests/baselines/legal.json` (12 tool) dan `serverInfo.name = mcp-legal-server`.
- [x] Parity test `servers/tests/test_rust_legal_parity.py` hijau untuk 12 tool (payload sukses/error) + bentuk HTTP (`/health`, `/tools`, `/tools/call`, `/messages/`).
- [x] Tool DOCX (`legal_audit_dim_docx`, `legal_compare_dim_versions`, `legal_evaluate_bphn_6d` untuk input `.docx`) membaca DOCX dengan hasil setara (paragraf/tabel/metadata, diff sel, anomali).
- [x] Tool `vane_*` memakai HTTP client Rust dengan timeout/fallback setara; tidak ada kebocoran credential di error/log (`scrub`).
- [x] Gate Rust: `cargo fmt -p mcp-rust-hub -- --check`, `cargo clippy -p mcp-rust-hub --release --all-targets -- -D warnings`, `cargo test -p mcp-rust-hub --lib`, `cargo build -p mcp-rust-hub --release` bersih.
- [x] Gate kontrak: `pytest servers/tests/test_contract_stdio_matrix.py -k legal -q`, `pytest servers/tests/test_contract_http_matrix.py -k legal -q`, `python scripts/ops/mcp_servers.py status` 12/12 healthy.
- [x] Dual-run Python↔Rust, cutover `runtime: "rust"` di `config/modular-servers.json`, rollback `MCP_RUNTIME=python .venv/bin/python scripts/ops/mcp_servers.py restart legal` 1 langkah teruji.
- [x] RSS idle modul Rust `legal` ≤ 10 MiB (baseline Python 11,73 MiB); binary release ≤ 25 MB.
- [x] Tidak menyentuh `servers/decision`, kontrak tool, atau fallback Python.

## Subtasks

- [x] 372-A: PoC/pemilihan crate baca DOCX (`zip`+`quick-xml` vs pembaca lain) + skeleton modul `legal`; port `verification_tools` (4 tool pure logic).
- [x] 372-B: Port `bphn_tools` (1) dan `dim_audit_tools` (2) termasuk parser DOCX/tabel/diff.
- [x] 372-C: Port `research_tools` (5 `vane_*`) dengan HTTP `reqwest` (Vane/SearxNG/Exa/Tavily/Groq/Ollama/RunPod) + redaksi secret.
- [x] 372-D: Parity test `servers/tests/test_rust_legal_parity.py` (golden fixture DOCX + HTTP fake), contract matrix, dual-run, cutover, rollback, ukur RSS/latensi, laporan.

## Dependensi

- Depends on: TASK-370 (pola modul Gelombang 2), TASK-365, Gate 0 D1–D7
- Blocks: TASK-373, TASK-374

## Risiko & Mitigasi

| Risiko | Mitigasi |
|--------|----------|
| Regresi logika `shared/legal` 6,8k LOC | Port fungsi-per-fungsi + golden test Python↔Rust; fase internal 4→3→5; flip hanya setelah 12/12 paritas (D6) |
| Keterbacaan DOCX Rust tidak lengkap (`docx-rs` writer-only) | Gunakan `zip`+`quick-xml`; uji fixture DOCX DIM nyata; fallback delegasi bila perlu (D3) |
| Perbedaan output HTTP provider eksternal | Fake HTTP server parity test; normalisasi timestamp/urutan; timeout/fallback sama |
| Credential bocor ke log | Redaksi `scrub`; test payload error |
| RSS > target | Ukur RSS; hindari dependency berat tidak perlu; target ≤ 10 MiB |

## Catatan

Keputusan Gate 0 (2026-12-30, owner setuju semua rekomendasi): D1 urutan `document→core→legal→ula→office`; D2 PoC crate terpisah dulu, binary ≤ 25 MB; D3 delegasi layanan existing diizinkan; D4 `core` utuh; D5 parity 100% + dual-run + flip + rollback 1 langkah; D6 fase internal boleh, flip hanya setelah paritas penuh; D7 gate di atas + RSS target `legal` ≤ 10 MiB.

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---------|--------|------|---------|
| 2026-12-30 | BACKLOG | agent | Task dibuat setelah Gate 0 D1–D7 disetujui owner |
| 2026-12-30 | COMPLETED | agent | Implementasi modul `legal` (12 tool) di `services/mcp-rust-hub/src/modules/legal/` (`zip`+`roxmltree`+`sha2`), gate Rust (`fmt`/`clippy`/`test` 74 passed/`build` 18 MiB), parity (`test_rust_legal_parity.py` 3 passed), contract stdio/http (`-k legal` 2 passed), cutover `runtime: "rust"` di `config/modular-servers.json` (live pid 249724 di :8019, RSS 8,0–8,12 MiB, `/health` 0,78 ms, `/tools` 0,88 ms), rollback Python (pid 249651) + restore Rust teruji, 12/12 healthy. |
