# TASK-370: Modul Rust `document` — Gelombang 2 PRD 41 (Pilot)

**Dibuat:** 2026-12-30
**Status:** BACKLOG
**Priority:** HIGH
**Assignee:** TBD
**Terkait:** [`PRD 41 Fase 2`](../../docs/09-proposals/41-prd-migrasi-komponen-berat-ram-ke-rust.md), [`TASK-365`](../02_completed/TASK-365-eksekusi-fase-1-gelombang-1-server-mcp-rust.md), laporan `storage/reports/prd41-wave2-assessment-2026-12-30.md`

---

## Deskripsi

Memindahkan server MCP `document` (2 tool: `ocr_extract_text`, `ocr_parse_document`) dari Python (`servers/document`) ke modul Rust `document` di `services/mcp-rust-hub`, sebagai pilot Gelombang 2 PRD 41. Kontrak tool wajib 100% identik dengan baseline beku `servers/tests/baselines/document.json`. OCR didelegasikan ke layanan existing `oar-worker` (D3); library Rust hanya untuk operasi murni (ekstraksi teks PDF digital, orkestrasi, validasi path).

## Acceptance Criteria

- [ ] `tools/list` stdio identik `servers/tests/baselines/document.json` (2 tool, nama/description/inputSchema) dan `serverInfo.name = mcp-document-server`.
- [ ] Parity test `servers/tests/test_rust_document_parity.py` hijau untuk kedua tool + bentuk HTTP (`/health`, `/tools`, `/tools/call`, `/messages/`).
- [ ] Delegasi OCR `oar-worker` dan Ollama VLM (mode `vision`/`handwriting`) setara perilaku Python; error/fallback terkontrol.
- [ ] Gate Rust: `cargo fmt -p mcp-rust-hub -- --check`, `cargo clippy -p mcp-rust-hub --release --all-targets -- -D warnings`, `cargo test -p mcp-rust-hub --lib`, `cargo build -p mcp-rust-hub --release` bersih.
- [ ] Gate kontrak: `pytest servers/tests/test_contract_stdio_matrix.py -k document -q`, `pytest servers/tests/test_contract_http_matrix.py -k document -q`, `python scripts/ops/mcp_servers.py status` 12/12 healthy.
- [ ] Dual-run Python↔Rust, cutover `runtime: "rust"` di `config/modular-servers.json`, rollback `MCP_RUNTIME=python .venv/bin/python scripts/ops/mcp_servers.py restart document` 1 langkah teruji.
- [ ] RSS idle modul Rust `document` ≤ 8 MiB (baseline Python 11,60 MiB); binary release ≤ 25 MB.
- [ ] Tidak menyentuh `servers/decision`, kontrak tool, atau fallback Python.

## Subtasks

- [ ] 370-A: PoC terpisah crate `pdf-extract` (lisensi, ukuran/dependency, offline build) + skeleton modul `document` (enum `Module`, tools/list, http route).
- [ ] 370-B: Port orkestrasi OCR (`ocr_client.py`, `ocr_extract_text.py`, `ocr_parse_document.py`, `path_guard.py`): chunking PDF besar, fallback teks digital, mode VLM Ollama, error `OcrServiceError` setara.
- [ ] 370-C: Parity test `servers/tests/test_rust_document_parity.py` (baseline + golden payload + HTTP shape) dan gate Rust (`cargo fmt`/`clippy`/`test`).
- [ ] 370-D: Dual-run, cutover flip runtime, uji rollback 1 langkah, ukur RSS/latensi vs baseline, catat di laporan.

## Dependensi

- Depends on: TASK-365 (Gelombang 1 selesai), Gate 0 D1–D7 disetujui (2026-12-30)
- Blocks: TASK-371 (pola modul Gelombang 2), TASK-372, TASK-373, TASK-374

## Risiko & Mitigasi

| Risiko | Mitigasi |
|--------|----------|
| Kualitas ekstraksi PDF digital berbeda (`pdf-extract` vs pypdf/pdf2image) | Golden test multi-PDF; fallback OCR `oar-worker`; PoC crate dulu (D2) |
| Perilaku error/fallback OCR tidak identik | Parity test payload error/timeout + env flag `OCR_LOCAL_BACKEND`/`DOCTR_*` |
| Lisensi crate belum terverifikasi | Verifikasi lisensi di 370-A sebelum menambah dependency |
| RSS melebihi target | Ukur `VmRSS`; hindari dependency berat; target ≤ 8 MiB |

## Catatan

Keputusan Gate 0 (2026-12-30, owner setuju semua rekomendasi): D1 urutan `document→core→legal→ula→office`; D2 PoC crate terpisah dulu, binary ≤ 25 MB; D3 delegasi layanan existing diizinkan (OCR `oar-worker`, LibreOffice, PostgreSQL/Supabase, browser SRIKANDI, `diagram-worker`); D4 `core` utuh; D5 parity 100% + dual-run + flip + rollback 1 langkah; D6 fase internal boleh, flip hanya setelah paritas penuh; D7 gate di atas + RSS target `document` ≤ 8 MiB.

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---------|--------|------|---------|
| 2026-12-30 | BACKLOG | agent | Task dibuat setelah Gate 0 D1–D7 disetujui owner |
