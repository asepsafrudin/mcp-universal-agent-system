# Prompt Sesi Baru — TASK-370: Modul Rust `document` (Pilot Gelombang 2 PRD 41)

> Berkas ini berisi prompt siap-paste untuk sesi baru. Tempel **hanya blok terfence di bawah** sebagai pesan pertama.
> Status per 2026-12-30: assessment Gelombang 2 selesai & Gate 0 D1–D7 disetujui owner; `TASK-370` berstatus BACKLOG (belum ada implementasi). Sesi ini mengeksekusi TASK-370: PoC crate + implementasi modul Rust `document` + parity/skema + dual-run/cutover/rollback. **Berhenti di GATE 1 setelah PoC 370-A** sampai owner menjawab E1–E4.

```text
BACA DULU (urut):
1. tasks/04_backlog/TASK-370-modul-rust-document-gelombang-2-prd-41.md (AC, subtask 370-A..D, risiko)
2. storage/reports/prd41-wave2-assessment-2026-12-30.md (§1.1–1.2 document, §2 baseline RSS/latensi, §3 crate, §5 Gate 0 D1–D7)
3. docs/09-proposals/41-prd-migrasi-komponen-berat-ram-ke-rust.md (Fase 2, Non-Tujuan §2.2, metrik §9)
4. services/mcp-rust-hub/src/modules/mod.rs + src/hub.rs + src/http.rs + src/main.rs + src/outcome.rs + src/envcfg.rs + src/paths.rs
5. services/mcp-rust-hub/src/modules/fs/{mod,config,tools,sandbox,audit}.rs + engine/* (pola modul Gelombang 2: baseline include_str, dispatch, structured error, env-driven config)
6. servers/document/* (main.py, tools/ocr_extract_text.py, tools/ocr_parse_document.py, tools/ocr_client.py, tools/path_guard.py) — kontrak perilaku Python yang harus paritas
7. servers/tests/baselines/document.json + servers/tests/test_rust_fs_parity.py + servers/tests/test_contract_stdio_matrix.py + servers/tests/test_contract_http_matrix.py
8. config/modular-servers.json (entri document: port 8007, expected_tools 2, runtime python) + config/port-registry.json + config/ollama.yaml (nomic-embed-text; VLM vision/handwriting) + shared/ocr_worker.py (protokol oar-worker) + services/ocr-worker (oar-worker)
9. tasks/template.md + tasks/tasks_manifest.json (sinkron via scripts/maintenance/sync_tasks_manifest.py)

KONTEKS TERVERIFIKASI (2026-12-30; HEAD 3e616bcc, main sinkron origin/main):
- Gate 0 Gelombang 2 (owner, 2026-12-30): D1 urutan document→core→legal→ula→office; D2 PoC crate terpisah dulu, binary release ≤ 25 MB, RSS idle per modul ≤ 10–12 MiB; D3 delegasi layanan eksternal existing diizinkan (OCR `oar-worker`, Ollama VLM, LibreOffice, PostgreSQL/Supabase, browser SRIKANDI, diagram-worker), library Rust untuk operasi murni; D4 core 22 tool utuh; D5 cutover wajib parity 100% + dual-run + flip `runtime: "rust"` + rollback `MCP_RUNTIME=python` 1 langkah; D6 fase internal bertahap boleh, flip hanya setelah semua tool modul paritas; D7 gate: cargo fmt/clippy/test/build, parity test modul, contract stdio/http matrix `-k document`, `mcp_servers.py status` 12/12.
- `document` saat ini: runtime Python (`servers.document.main`), 2 tool (`ocr_extract_text`, `ocr_parse_document`), port 8007, expected_tools 2, baseline beku `servers/tests/baselines/document.json`; 6 file `.py` / 1.062 LOC; dependensi fastapi, pydantic, requests, pypdf, pdf2image; delegasi OCR lokal Rust `oar-worker` (`shared/ocr_worker`), legacy docTR `:8090` retired (fallback off), Ollama `:11434` untuk mode `vision`/`handwriting`; env: `OCR_LOCAL_BACKEND`, `DOCTR_OCR_URL`, `DOCTR_OCR_TIMEOUT`, `OLLAMA_URL`, `VISION_VLM_MODEL`, `VISION_VLM_TIMEOUT`, `OCR_LARGE_PDF_PAGES`, `OCR_MAX_FILE_MB`, `MCP_BIND_HOST`.
- Baseline RSS idle Python `document`: 11,60 MiB (PID target bervariasi); target modul Rust ≤ 8 MiB. Latensi `/health` p50 1,4 ms, `/tools` 1,4 ms; tool call read-only tidak diukur (memicu OCR berat).
- Modul Rust di `services/mcp-rust-hub/src/modules/`: bridge, fs, knowledge, memory, orchestrator, skills — **belum ada `document`**.
- `pdf-extract` (kandidat ekstraksi teks PDF digital) **lisensinya belum diverifikasi**; cargo registry cache lokal belum memuat tarball kandidat (`pdf-extract`/`lopdf` dll.) → build pertama butuh jaringan atau vendoring; `rustc 1.100.1`.
- Status layanan: 12/12 healthy, 12/12 ready, 154/154 tool. Rollback Gelombang 1: `MCP_RUNTIME=python .venv/bin/python scripts/ops/mcp_servers.py restart document`.
- `servers/decision` tetap Python; fallback Python `servers/document` TIDAK boleh dihapus sebelum cutover terverifikasi.

TUGAS:
1. **370-A (PoC + skeleton; BERHENTI di GATE 1):**
   - Verifikasi lisensi & kelayakan crate ekstraksi PDF digital: bandingkan `pdf-extract`, `lopdf`, (opsional `xberg`) — license (harus permissive: MIT/Apache/BSD), MSRV vs rustc 1.100.1, jumlah dependency, dukungan teks PDF digital vs scanned, kebutuhan fitur; catat kebutuhan jaringan/offline/vendoring.
   - Buat PoC terpisah (bukan langsung menambah dependency ke crate inti) untuk mengukur: parsing PDF digital (fixture PDF nyata di `storage/`/`tests/`), ukuran binary release delta, RSS, waktu build; catat hasil di `storage/reports/task-370-poc-<tanggal>.md`.
   - Buat skeleton modul `document` di `mcp-rust-hub` **hanya yang tidak butuh dependency baru** (enum `Module::Document`, `list_tools` dari baseline, serverInfo `mcp-document-server`, route HTTP oleh hub) dan pastikan `tools/list` stdio identik baseline document.json (2 tool).
   - **GATE 1 — keputusan owner (jangan tambah dependency ke Cargo.toml inti, jangan port logika OCR, jangan ubah manifest sebelum dijawab):**
     - E1: Crate terpilih untuk ekstraksi teks PDF digital (rekomendasi berdasarkan hasil PoC; jika lisensi tidak jelas → tolak dan pilih alternatif/delegasi).
     - E2: Persetujuan menambah dependency ke `services/mcp-rust-hub/Cargo.toml` + batas binary ≤ 25 MB / RSS ≤ 8 MiB.
     - E3: Mekanisme delegasi OCR ke `oar-worker`: subprocess CLI (paritas `shared/ocr_worker`) vs HTTP service; serta endpoint/format Ollama VLM (`/api/generate`?) untuk mode `vision`/`handwriting`.
     - E4: Cakupan fase pertama: paritas penuh 2 tool termasuk mode `vision`/`handwriting` (rekomendasi) atau subset mode dulu dengan error parity untuk mode belum ada.
2. **370-B (setelah GATE 1 disetujui):** Implementasi modul `document` Rust: dispatch `ocr_extract_text` & `ocr_parse_document` dengan parsing argumen/default persis baseline; path guard (paritas `path_guard.py` + `servers/security_primitives.py` untuk path/image_base64/tmp); chunking PDF besar (`OCR_LARGE_PDF_PAGES`), fallback teks digital, mode VLM Ollama, error parity (`OcrServiceError`, `vlm_unavailable`, `vlm_failed`, `MISSING_PARAMETERS`, `UNSAFE_PATH`, `UNSUPPORTED_FILE_TYPE`, `FILE_NOT_FOUND`), catatan untrusted/tag bila ada di Python; hormati `--read-only`? (baca/tulis tmp saja sesuai Python).
3. **370-C:** Tambah `servers/tests/test_rust_document_parity.py` (pola `test_rust_fs_parity.py`): stdio `tools/list` identik baseline; payload kedua tool vs golden Python untuk fixture PDF digital + image (jika tersedia) termasuk error path; HTTP `/health`, `/tools`, `/tools/call`, `/messages/`; jalankan gate Rust (`cargo fmt -p mcp-rust-hub -- --check`, `cargo clippy -p mcp-rust-hub --release --all-targets -- -D warnings`, `cargo test -p mcp-rust-hub --lib`, `cargo build -p mcp-rust-hub --release`) dan gate kontrak (`pytest servers/tests/test_contract_stdio_matrix.py -k document -q`, `pytest servers/tests/test_contract_http_matrix.py -k document -q`, `mcp_servers.py status` 12/12).
4. **370-D (setelah parity hijau; minta konfirmasi owner sebelum flip+restart+commit):** Dual-run Python vs Rust pada input sama; catat perbandingan output/latensi; flip `runtime: "rust"` pada entri `document` di `config/modular-servers.json`; tes rollback `MCP_RUNTIME=python .venv/bin/python scripts/ops/mcp_servers.py restart document` lalu restore Rust; ukur RSS idle modul `document` (target ≤ 8 MiB) dan latensi `/health`/`/tools`/tool call vs baseline; pastikan 12/12 healthy; perbarui `docs/generated/mcp-stack.md` bila perlu, TASK-370 (AC, log, status), status report `tasks/05_status_reports/TASK-370-status.md`.

BATASAN / GUARDRAIL:
- Jangan menyentuh `servers/decision` atau modul/hub lain di luar `document`; jangan mengubah baseline/ kontrak `servers/tests/baselines/document.json` tanpa persetujuan (baseline adalah kontrak beku).
- Jangan menghapus/mengubah fallback Python `servers/document`; rollback wajib 1 langkah.
- Jangan menambah crate dengan lisensi tidak jelas; jangan lintas-lisensi tanpa verifikasi tertulis di laporan PoC; jangan menambah dependency global/massal.
- Jangan restart/stop layanan selain `document` (dan hanya setelah parity hijau + konfirmasi owner); jangan pernah `--no-verify`, force-push, atau commit/push tanpa persetujuan owner; jangan menampilkan/menulis credential/`.env`.
- Jangan memakai `sudo`; venv `/home/aseps/MCP/.venv`; laporan mentah di `storage/reports/` (gitignored); tanpa residu di root.
- Semua klaim paritas/lisensi/ukuran harus bukti (output PoC, tes, path+baris); jangan mengandalkan asumsi.

PERINTAH TERSEDIA:
- Baseline & kontrak: `.venv/bin/python -c "import json;d=json.load(open('servers/tests/baselines/document.json'));print(d['tool_count'],[t['name'] for t in d['tools']])"`
- Fixture/uji: `.venv/bin/python -m pytest servers/tests/test_contract_stdio_matrix.py -k document -q`; `.venv/bin/python scripts/ops/mcp_servers.py status`
- Rust gates: `cargo test -p mcp-rust-hub --lib`, `cargo fmt -p mcp-rust-hub -- --check`, `cargo clippy -p mcp-rust-hub --release --all-targets -- -D warnings`, `cargo build -p mcp-rust-hub --release`
- RSS/latensi: `ps -eo pid,rss,args | grep -E "uvicorn servers\.document|mcp-rust-hub --module document"`; probe `/health`/`/tools` via `curl`/urllib
- Rollback/restart: `MCP_RUNTIME=python .venv/bin/python scripts/ops/mcp_servers.py restart document` (setelah disetujui)
- Sinkron task: `.venv/bin/python scripts/maintenance/sync_tasks_manifest.py`; verifikasi `.venv/bin/python -m pytest tests/test_tasks_manifest.py tests/test_docs_manifest_drift.py -q`

DELIVERABLE:
(a) Laporan PoC `storage/reports/task-370-poc-<tanggal>.md` + ringkasan GATE 1 E1–E4 dengan rekomendasi agent;
(b) Setelah disetujui: modul `document` Rust (`services/mcp-rust-hub/src/modules/document/`), baseline tetap, `servers/tests/test_rust_document_parity.py`, hasil gate Rust/Python/contract, dual-run + cutover flip + rollback teruji, RSS/latensi vs baseline;
(c) Update TASK-370 (AC dicentang yang lulus, log) + `TASK-370-status.md` + `docs/generated/mcp-stack.md` bila perlu; manifest task tersinkron.

DEFINISI SELESAI:
- `tools/list` stdio Rust identik `servers/tests/baselines/document.json` dan `serverInfo.name = mcp-document-server`; kedua tool lulus parity payload/error vs golden Python.
- PoC lisensi crate terbukti permissive & ukuran/RSS memenuhi batas (binary ≤ 25 MB; RSS idle modul `document` ≤ 8 MiB) — atau keputusan owner E1/E4 menyesuaikan.
- Gate Rust hijau, parity test baru hijau, contract matrix `-k document` hijau, `mcp_servers.py status` 12/12 healthy setelah cutover, rollback 1 langkah terbukti.
- Tidak ada perubahan pada `servers/decision`, kontrak document, atau modul lain; tidak ada credential bocor.

MULAI DENGAN:
Langkah 1 — 370-A: periksa lisensi & PoC crate ekstraksi PDF digital (`pdf-extract`/`lopdf`/alternatif) di workspace PoC terpisah (tanpa menambah dependency ke `mcp-rust-hub`), lalu buat skeleton modul `document` yang hanya membaca baseline dan tampilkan tabel keputusan E1–E4 — JANGAN menambah dependency inti, memport OCR, mengubah manifest, atau me-restart layanan sebelum jawaban GATE 1 dari owner.
```
