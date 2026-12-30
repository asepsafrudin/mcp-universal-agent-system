# TASK-370: Modul Rust `document` — Gelombang 2 PRD 41 (Pilot)

**Dibuat:** 2026-12-30
**Status:** COMPLETED
**Priority:** HIGH
**Assignee:** TBD
**Terkait:** [`PRD 41 Fase 2`](../../docs/09-proposals/41-prd-migrasi-komponen-berat-ram-ke-rust.md), [`TASK-365`](../02_completed/TASK-365-eksekusi-fase-1-gelombang-1-server-mcp-rust.md), laporan `storage/reports/prd41-wave2-assessment-2026-12-30.md`

---

## Deskripsi

Memindahkan server MCP `document` (2 tool: `ocr_extract_text`, `ocr_parse_document`) dari Python (`servers/document`) ke modul Rust `document` di `services/mcp-rust-hub`, sebagai pilot Gelombang 2 PRD 41. Kontrak tool wajib 100% identik dengan baseline beku `servers/tests/baselines/document.json`. OCR didelegasikan ke layanan existing `oar-worker` (D3); library Rust hanya untuk operasi murni (ekstraksi teks PDF digital, orkestrasi, validasi path).

## Acceptance Criteria

- [x] `tools/list` stdio identik `servers/tests/baselines/document.json` (2 tool, nama/description/inputSchema) dan `serverInfo.name = mcp-document-server` (diverifikasi stdio+HTTP; `test_rust_document_parity.py`).
- [x] Parity test `servers/tests/test_rust_document_parity.py` hijau untuk kedua tool + bentuk HTTP (`/health`, `/tools`, `/tools/call`, `/messages/`) — 7 passed.
- [x] Delegasi OCR `oar-worker` dan Ollama VLM (mode `vision`/`handwriting`) setara perilaku Python; error/fallback terkontrol (termasuk `vlm_unavailable`/`vlm_failed`, fallback teks lokal).
- [x] Gate Rust: `cargo fmt -p mcp-rust-hub -- --check`, `cargo clippy -p mcp-rust-hub --release --all-targets -- -D warnings`, `cargo test -p mcp-rust-hub --lib` (65 passed), `cargo build -p mcp-rust-hub --release` bersih.
- [x] Gate kontrak: `pytest servers/tests/test_contract_stdio_matrix.py -k document -q` & `pytest servers/tests/test_contract_http_matrix.py -k document -q` hijau; `mcp_servers.py status` 12/12 healthy.
- [x] Dual-run Python↔Rust, cutover `runtime: "rust"` di `config/modular-servers.json`, rollback `MCP_RUNTIME=python .venv/bin/python scripts/ops/mcp_servers.py restart document` 1 langkah teruji (cutover 2026-12-30: Rust pid 212344 di :8007; rollback ke Python pid 211645 lalu restore Rust terbukti; 12/12 healthy sepanjang proses).
- [x] RSS idle modul Rust `document` ≤ 8 MiB (idle startup 7,37–7,87 MiB; baseline Python 11,60 MiB); binary release ≤ 25 MB (16,85 MiB). *Catatan: steady-state pasca tool call OCR 9,20–9,44 MiB diterima owner (opsi a, 2026-12-30) — retensi ~1,4 MiB sekali saja, stabil; batas umum D2 ≤ 10–12 MiB terpenuhi; rincian `storage/reports/task-370-dualrun-2026-12-30.md` §5.6.*
- [x] Tidak menyentuh `servers/decision`, kontrak tool, atau fallback Python (`servers/document`, `config/modular-servers.json`, baseline utuh; `outcome.rs`/`http.rs` + literal `context: None` di bridge/orchestrator hanya menambah field opsional perilaku-nol).

## Subtasks

- [x] 370-A: PoC terpisah crate `pdf-extract` (lisensi, ukuran/dependency, offline build) + skeleton modul `document` (enum `Module`, tools/list, http route). Laporan: `storage/reports/task-370-poc-2026-12-30.md`. **Berhenti di GATE 1 (E1–E4)** — belum ada dependency baru, logika OCR belum diport, manifest belum diubah.
- [x] 370-B: Port orkestrasi OCR (`ocr_client.py`, `ocr_extract_text.py`, `ocr_parse_document.py`, `path_guard.py`): chunking PDF besar, fallback teks digital, mode VLM Ollama, error `OcrServiceError` setara. Implementasi `services/mcp-rust-hub/src/modules/document/`; dependency `pdf-extract 0.12.1` + `lopdf 0.42` sesuai GATE 1 E1/E2; delegasi PDF-render via `shared.ocr_worker` subprocess Python sesuai E3.
- [x] 370-C: Parity test `servers/tests/test_rust_document_parity.py` (baseline + golden payload + HTTP shape) dan gate Rust (`cargo fmt`/`clippy`/`test`) — 7 passed; gate kontrak `-k document` hijau.
- [x] 370-D: Dual-run, cutover flip runtime, uji rollback 1 langkah, ukur RSS/latensi vs baseline, catat di laporan (`storage/reports/task-370-dualrun-2026-12-30.md` §5: RSS idle live 7,37–7,63 MiB; `/health` 0,63 ms; `/tools` 0,68 ms; tool call live sukses; gate ulang hijau).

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
| 2026-12-30 | IN_PROGRESS (GATE 1) | agent | 370-A selesai: PoC terpisah (`storage/poc/task-370-*`), lisensi MIT terverifikasi (pdf-extract 0.12.1, lopdf 0.48.0, xberg 1.5.5; catatan: pdf-extract tanpa berkas LICENSE), pengukuran build/binary/RSS/kualitas teks 17 fixture PDF, skeleton modul `document` (tools/list identik baseline, `mcp-document-server`, HTTP route hub, idle 7,25 MiB). Laporan `storage/reports/task-370-poc-2026-12-30.md`. Gate Rust hijau: fmt/clippy/test 56 passed/build 14,71 MiB. Menunggu jawaban owner GATE 1 E1–E4 sebelum 370-B; tidak ada dependency/manifest/layanan diubah. |
| 2026-12-30 | IN_PROGRESS (menunggu konfirmasi 370-D) | agent | GATE 1 dijawab owner: (1) tanpa berkas LICENSE pdf-extract diterima; (2) delegasi PDF-render via `shared.ocr_worker` Python diterima. 370-B/370-C selesai: modul `document` lengkap (`config`, `pathguard`, `pdftext`, `ocr_worker`, `ocr_client`, `doctr`, `tempfile`, `pyutil`, `tools`), dependency `pdf-extract 0.12.1` + `lopdf 0.42`; `test_rust_document_parity.py` 7 passed; gate Rust hijau (fmt/clippy/test 65 passed/build 17.669.112 B = 16,85 MiB); kontrak `-k document` hijau; status 12/12. Dual-run ephemeral: RSS idle 7,75 MiB (≤ 8 MiB), `/health` 1,05 ms, `/tools` 0,73 ms (Python 10,73 MiB, 1,79 ms, 1,30 ms). Laporan `storage/reports/task-370-dualrun-2026-12-30.md`. Belum flip/restart/commit — menunggu konfirmasi owner 370-D. |
| 2026-12-30 | COMPLETED | agent | 370-D dikonfirmasi owner (poin 1–4) & dieksekusi: flip `runtime: "rust"` entri `document`; restart → Rust live :8007; verifikasi `/health`/`/tools`/tool call live sukses; rollback 1 langkah `MCP_RUNTIME=python` terbukti (Python pid 211645) lalu restore Rust (pid 212344); 12/12 healthy sepanjang proses; gate ulang hijau (contract stdio/http `-k document`, parity 7 passed). RSS idle live 7,37–7,63 MiB (target ≤ 8 MiB), `/health` 0,63 ms, `/tools` 0,68 ms vs baseline Python 10,73 MiB / 1,79 ms / 1,30 ms. `docs/generated/mcp-stack.md` diperbarui; task dipindah ke `02_completed`; manifest disinkronkan; commit dibuat. |
| 2026-12-30 | COMPLETED | agent | Addendum RSS: pengukuran lanjutan menemukan steady-state pasca tool call OCR 9,20–9,44 MiB (retensi ~1,4 MiB sekali; bukan leak; idle startup 7,37–7,87 MiB). Mitigasi `malloc_trim(0)` diuji tidak efektif → di-revert (kode/binary tetap = commit 8b3eb282). Owner menerima opsi (a): steady-state diterima; addendum status report dicatat. |
