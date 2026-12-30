# TASK-373: Modul Rust `ula` — Gelombang 2 PRD 41

**Dibuat:** 2026-12-30
**Status:** BACKLOG
**Priority:** HIGH
**Assignee:** TBD
**Terkait:** [`PRD 41 Fase 2`](../../docs/09-proposals/41-prd-migrasi-komponen-berat-ram-ke-rust.md), [`TASK-365`](../02_completed/TASK-365-eksekusi-fase-1-gelombang-1-server-mcp-rust.md), laporan `storage/reports/prd41-wave2-assessment-2026-12-30.md`

---

## Deskripsi

Memindahkan server MCP `ula` (18 tool: intake/register/SLA/rekap/validasi, archive/SRIKANDI, korespondensi PG, srikandi profile/session, interactive form) ke modul Rust `ula` di `services/mcp-rust-hub`. Kontrak wajib 100% identik dengan baseline beku `servers/tests/baselines/ula.json`. Akses SQLite (`rusqlite`), PostgreSQL (`postgres`), Supabase HTTP (`reqwest`), OCR/PDF, dan sesi browser SRIKANDI didelegasikan/dipertahankan sesuai D3.

## Acceptance Criteria

- [ ] `tools/list` stdio identik `servers/tests/baselines/ula.json` (18 tool) dan `serverInfo.name = mcp-ula-server`.
- [ ] Parity test `servers/tests/test_rust_ula_parity.py` hijau untuk 18 tool (payload sukses/error) + bentuk HTTP (`/health`, `/tools`, `/tools/call`, `/messages/`); auth `X-User-Email`/`ULA_MCP_TOKEN` fail-closed setara.
- [ ] SQLite `storage/ula_discovery/ula_discovery.db` terbaca/tertulis kompatibel skema; PostgreSQL korespondensi dan Supabase REST setara; realtime dapat dinonaktifkan via `ULA_DISABLE_REALTIME`.
- [ ] PDF/OCR intake: ekstraksi teks + fallback OCR (`tesseract`/`oar-worker`/Vision opsional) didelegasikan (D3) dengan hasil setara.
- [ ] Tool `srikandi_*` (session/profile) berperilaku setara; sesi browser tetap memakai layanan existing (Playwright/auth manager) atau delegasi terkontrol.
- [ ] Gate Rust: `cargo fmt -p mcp-rust-hub -- --check`, `cargo clippy -p mcp-rust-hub --release --all-targets -- -D warnings`, `cargo test -p mcp-rust-hub --lib`, `cargo build -p mcp-rust-hub --release` bersih.
- [ ] Gate kontrak: `pytest servers/tests/test_contract_stdio_matrix.py -k ula -q`, `pytest servers/tests/test_contract_http_matrix.py -k ula -q`, `python scripts/ops/mcp_servers.py status` 12/12 healthy.
- [ ] Dual-run Python↔Rust, cutover `runtime: "rust"` di `config/modular-servers.json`, rollback `MCP_RUNTIME=python .venv/bin/python scripts/ops/mcp_servers.py restart ula` 1 langkah teruji.
- [ ] RSS idle modul Rust `ula` ≤ 12 MiB (baseline Python 14,45 MiB); binary release ≤ 25 MB.
- [ ] Tidak menyentuh `servers/decision`, kontrak tool, atau fallback Python.

## Subtasks

- [ ] 373-A: Skeleton modul `ula` + port DB SQLite (`db.py`, `discovery_tools`, `intake_tools`, `rekap_tools`, `sla_tools`, `validation_tools`, `register_engine`).
- [ ] 373-B: Port PostgreSQL korespondensi (`korespondensi_pg.py`, `korespondensi_tools`) + arsip SRIKANDI SQLite (`srikandi_archive.py`, `archive_tools`) + Supabase REST/Storage (`supabase_client.py`) + realtime toggle.
- [ ] 373-C: Port PDF/OCR intake (`pdf_extractor.py`, delegasi `tesseract`/`oar-worker`/Vision) + `srikandi_tools` (4) delegasi layanan existing + `interactive_form_tools`.
- [ ] 373-D: Parity test `servers/tests/test_rust_ula_parity.py` (fake PG/Supabase/OCR), contract matrix, dual-run, cutover, rollback, ukur RSS/latensi, laporan.

## Dependensi

- Depends on: TASK-370 (pola modul Gelombang 2), TASK-365, Gate 0 D1–D7
- Blocks: TASK-374

## Risiko & Mitigasi

| Risiko | Mitigasi |
|--------|----------|
| Skema/query SQLite & PostgreSQL berbeda perilaku | Parity test pada DB sementara + fixture skema; tidak migrasi data (schema shared) |
| Tool `srikandi_*` butuh sesi browser Playwright | Delegasi layanan existing (D3); jika tidak memungkinkan, pertahankan sidecar; jangan jadikan pure-Rust wajib |
| Supabase external/rate-limit | Fake HTTP parity test; timeout/error sama; realtime toggle |
| PDF/OCR kualitas berbeda | Delegasi `tesseract`/`oar-worker`/Vision; golden test fixture PDF |
| RSS > target karena beban DB/HTTP | Ukur RSS; hindari dependency berat; target ≤ 12 MiB |

## Catatan

Keputusan Gate 0 (2026-12-30, owner setuju semua rekomendasi): D1 urutan `document→core→legal→ula→office`; D2 PoC crate terpisah dulu, binary ≤ 25 MB; D3 delegasi layanan existing diizinkan (termasuk PostgreSQL/Supabase, browser SRIKANDI); D4 `core` utuh; D5 parity 100% + dual-run + flip + rollback 1 langkah; D6 fase internal boleh, flip hanya setelah paritas penuh; D7 gate di atas + RSS target `ula` ≤ 12 MiB.

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---------|--------|------|---------|
| 2026-12-30 | BACKLOG | agent | Task dibuat setelah Gate 0 D1–D7 disetujui owner |
