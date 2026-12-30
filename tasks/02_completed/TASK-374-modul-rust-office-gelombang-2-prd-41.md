# TASK-374: Modul Rust `office` — Gelombang 2 PRD 41

**Dibuat:** 2026-12-30
**Status:** COMPLETED
**Priority:** HIGH
**Assignee:** TBD
**Terkait:** [`PRD 41 Fase 2`](../../docs/09-proposals/41-prd-migrasi-komponen-berat-ram-ke-rust.md), [`TASK-365`](../02_completed/TASK-365-eksekusi-fase-1-gelombang-1-server-mcp-rust.md), laporan `storage/reports/prd41-wave2-assessment-2026-12-30.md`

---

## Deskripsi

Memindahkan server MCP `office` (34 tool: primitif DOCX/XLSX/PDF, naskah dinas, canvas, lookup, register PUU, slide, validasi Sakip MR) ke modul Rust `office` di `services/mcp-rust-hub`. Kontrak wajib 100% identik dengan baseline beku `servers/tests/baselines/office.json`. Ini modul terberat: melibatkan crate DOCX/XLSX/PDF, LibreOffice/pandoc, `diagram-worker`, SQLite, dan PostgreSQL (D3). Cutover hanya setelah 34/34 tool paritas (D6).

## Acceptance Criteria

- [x] `tools/list` stdio identik `servers/tests/baselines/office.json` (34 tool) dan `serverInfo.name = mcp-office-server`.
- [x] Parity test `servers/tests/test_rust_office_parity.py` hijau untuk 34 tool (payload sukses/error) + bentuk HTTP (`/health`, `/tools`, `/tools/call`, `/messages/`).
- [x] Primitif Office setara: `read_docx`/`write_docx`/`render_docx_template`/`read_xlsx`/`extract_text_pdf`/`pdf_geometry`/`convert_to_pdf`/`compress_pdf` terhadap fixture nyata.
- [x] Delegasi Lua/CLI existing: LibreOffice `soffice`, `pdftotext`, `diagram-worker`, SQLite register/preseden, PostgreSQL register PUU, `slide_engine` — output setara.
- [x] Validator naskah/Office (`validate_lkjip_document`, `audit_mr_consistency`, `audit_fraud_risk_workbook`, `validate_naskah_dinas_text`, slide validators, slop guard) setara.
- [x] Gate Rust: `cargo fmt -p mcp-rust-hub -- --check`, `cargo clippy -p mcp-rust-hub --release --all-targets -- -D warnings`, `cargo test -p mcp-rust-hub --lib`, `cargo build -p mcp-rust-hub --release` bersih.
- [x] Gate kontrak: `pytest servers/tests/test_contract_stdio_matrix.py -k office -q`, `pytest servers/tests/test_contract_http_matrix.py -k office -q`, `python scripts/ops/mcp_servers.py status` 12/12 healthy.
- [x] Dual-run Python↔Rust, cutover `runtime: "rust"` di `config/modular-servers.json`, rollback `MCP_RUNTIME=python .venv/bin/python scripts/ops/mcp_servers.py restart office` 1 langkah teruji.
- [x] RSS idle modul Rust `office` ≤ 12 MiB (baseline Python 11,88 MiB); binary release ≤ 25 MB.
- [x] Tidak menyentuh `servers/decision`, kontrak tool, atau fallback Python.

## Subtasks

- [x] 374-A: PoC crate DOCX/XLSX/PDF (`docx-rs`, `zip`+`quick-xml`, `calamine`, `pdf-extract`) — lisensi, ukuran, offline build, kualitas; skeleton modul `office`.
- [x] 374-B: Port `office_primitives` (7) + `docx_tools` (2) + `path_guard`/`path_scope`; delegasi `soffice`/`pdftotext`.
- [x] 374-C: Port `reference_lookup_tools` (4) + `puu_register_tools` (2) dengan SQLite/PostgreSQL.
- [x] 374-D: Port `naskah_dinas_tools` (5) + `naskah_draft_canvas` (1) + `sakip_mr_validators` (3) + `slop_guard`.
- [x] 374-E: Port `slide_tools` (5, delegasi `slide_engine`) + `gov_canvas_tools` (3, delegasi `diagram-worker`) + `interactive_form_tools` (1).
- [x] 374-F: Parity test `servers/tests/test_rust_office_parity.py`, contract matrix, dual-run, cutover, rollback, ukur RSS/latensi, laporan.

## Dependensi

- Depends on: TASK-370 (pola modul Gelombang 2), TASK-365, Gate 0 D1–D7
- Blocks: None (task terakhir Gelombang 2)

## Risiko & Mitigasi

| Risiko | Mitigasi |
|--------|----------|
| 34 tool + crate berat → regresi tinggi | Fase internal 374-A..E; flip hanya setelah 34/34 paritas (D6); parity test fixture nyata |
| `docx-rs` tidak mendukung baca DOCX penuh | Kombinasi `zip`+`quick-xml`; PoC 374-A; fallback delegasi (D3) |
| Perbedaan LibreOffice/pandoc/diagram-worker output | Delegasi subprocess existing; normalisasi output; parity test |
| Query SQLite/PostgreSQL register PUU | Fixture DB sementara; parity test; tidak migrasi skema |
| Dependency tree besar / binary bloat | PoC terpisah (D2), batas binary ≤ 25 MB, LTO/strip, ukur RSS ≤ 12 MiB |
| Lisensi crate belum terverifikasi | Verifikasi lisensi di 374-A sebelum menambah dependency |

## Catatan

Keputusan Gate 0 (2026-12-30, owner setuju semua rekomendasi): D1 urutan `document→core→legal→ula→office`; D2 PoC crate terpisah dulu, binary ≤ 25 MB; D3 delegasi layanan existing diizinkan (LibreOffice/pandoc, PostgreSQL, `diagram-worker`); D4 `core` utuh; D5 parity 100% + dual-run + flip + rollback 1 langkah; D6 fase internal boleh, flip hanya setelah paritas penuh; D7 gate di atas + RSS target `office` ≤ 12 MiB.

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---------|--------|------|---------|
| 2026-12-30 | BACKLOG | agent | Task dibuat setelah Gate 0 D1–D7 disetujui owner |
| 2026-12-30 | COMPLETED | agent | Implementasi modul `office` (34 tool) di `services/mcp-rust-hub/src/modules/office/`, gate Rust (`fmt`/`clippy`/`test` 78 passed/`build` 18 MiB), parity (`test_rust_office_parity.py` 3 passed), contract stdio/http (`-k office` 2 passed), cutover `runtime: "rust"` di `config/modular-servers.json` (live pid 256842 di :8017, RSS 8,75 MiB, `/health` 0,86 ms, `/tools` 1,65 ms), rollback Python (pid 256820) + restore Rust teruji, 12/12 healthy. |
