# TASK-370 Status

**Task:** [TASK-370: Modul Rust `document` — Gelombang 2 PRD 41 (Pilot)](../02_completed/TASK-370-modul-rust-document-gelombang-2-prd-41.md)
**Last Updated:** 2026-12-30
**Updated By:** Zed Agent

---

## Current Status: ✅ COMPLETED — cutover Rust live, rollback 1 langkah teruji, seluruh gate hijau

## Ringkasan Assessment Gelombang 2 (PRD 41 Fase 2)

- **Inventaris read-only 5 modul target selesai:**
  - `core`: 22 tool / 15 file / 3.182 LOC; deps fastapi, pydantic, aiohttp; externals `git`/`ruff`/`npm`, `apps/gdrive-index/*.py`, `rust-crawler :8110`; RSS idle 12,29 MiB.
  - `document`: 2 tool / 6 file / 1.062 LOC; OCR `oar-worker` + Ollama VLM; RSS idle 11,60 MiB.
  - `legal`: 12 tool / 7 file / 1.754 LOC (+ `core/shared/legal` 6.862 LOC); Vane/SearxNG/Groq/Exa/RunPod; RSS idle 11,73 MiB.
  - `office`: 34 tool / 19 file / 7.044 LOC (+ `shared/office` 900 LOC); python-docx/docxtpl/openpyxl/PyMuPDF, LibreOffice `soffice`, `pdftotext`, `diagram-worker`, SQLite, PostgreSQL; RSS idle 11,88 MiB.
  - `ula`: 18 tool / 22 file / 6.146 LOC; SQLite/PG/Supabase REST+Realtime, tesseract, Playwright SRIKANDI; RSS idle 14,45 MiB.
- **Total RSS idle 5 server Python target: 61,95 MiB** (jauh di bawah estimasi dokumen 40 ~300–350 MiB → benefit RAM Gelombang 2 realistis kecil).
- **Latensi p50 read-only:** `/health` 1,4–2,3 ms; `/tools` 1,4–2,9 ms; tool call read-only 2,0–3,2 ms.
- **Status layanan:** 12/12 healthy, 12/12 ready, 154/154 tool; tidak ada perubahan selama assessment.
- **Evaluasi crate:** `calamine` 0.41.0 (MIT, pure Rust, matang) risiko rendah; `docx-rs` 0.4.22 (MIT) writer-focused → baca DOCX perlu `zip`+`quick-xml`; `xberg` 1.5.5 (MIT, MSRV 1.99) perlu PoC; `krilla` terbatas untuk generasi PDF; `pdf-extract` lisensi belum terverifikasi; `oar-worker`/`diagram-worker` existing di-reuse. Cache cargo lokal belum memuat tarball kandidat (butuh jaringan/vendoring).

## Gate 0 — Keputusan Owner (2026-12-30)

- **D1:** Urutan `document → core → legal → ula → office` ✅
- **D2:** PoC crate terpisah dulu; binary release ≤ 25 MB; RSS idle per modul ≤ 10–12 MiB ✅
- **D3:** Delegasi layanan eksternal existing diizinkan; library Rust untuk operasi murni ✅
- **D4:** `core` 22 tool dipindah utuh sebagai modul `core`; `fs` tetap terpisah; jangan hapus/rename tool ✅
- **D5:** Cutover wajib parity 100% + dual-run + flip `runtime: "rust"` + rollback `MCP_RUNTIME=python` 1 langkah ✅
- **D6:** Fase internal bertahap boleh; flip/cutover hanya setelah seluruh tool modul paritas ✅
- **D7:** Gate per modul disetujui; target RSS idle: `document` ≤ 8, `core` ≤ 10, `legal` ≤ 10, `ula` ≤ 12, `office` ≤ 12 MiB ✅

## Backlog Tersinkron

- `TASK-370` modul `document` (pilot) — `tasks/04_backlog/TASK-370-modul-rust-document-gelombang-2-prd-41.md`
- `TASK-371` modul `core` — `tasks/04_backlog/TASK-371-modul-rust-core-gelombang-2-prd-41.md`
- `TASK-372` modul `legal` — `tasks/04_backlog/TASK-372-modul-rust-legal-gelombang-2-prd-41.md`
- `TASK-373` modul `ula` — `tasks/04_backlog/TASK-373-modul-rust-ula-gelombang-2-prd-41.md`
- `TASK-374` modul `office` — `tasks/04_backlog/TASK-374-modul-rust-office-gelombang-2-prd-41.md`
- Laporan assessment: `storage/reports/prd41-wave2-assessment-2026-12-30.md` (gitignored).

## Progress Checklist

- [x] Inventaris 5 modul target (tool/baseline/manifest/dependensi/layanan/env/LOC)
- [x] Baseline operasional (RSS idle, health, latensi p50, skema token)
- [x] Evaluasi kandidat crate (lisensi/status/risiko/offline)
- [x] Rencana bertahap + risiko (TASK-370..374)
- [x] Gate 0 D1–D7 disetujui owner (2026-12-30)
- [x] Laporan `storage/reports/prd41-wave2-assessment-2026-12-30.md`
- [x] Task backlog TASK-370..374 dibuat & `tasks_manifest.json` disinkronkan
- [x] 370-A PoC crate PDF + skeleton modul `document` (tools/list baseline identik, `serverInfo.name=mcp-document-server`, HTTP route hub)
- [x] GATE 1 — owner menjawab: (1) tanpa berkas LICENSE `pdf-extract` diterima; (2) delegasi PDF-render via `shared.ocr_worker` Python diterima (E1 pdf-extract+lopdf 0.42, E3 subprocess, E2/E4 rekomendasi)
- [x] 370-B Implementasi modul `document` Rust (`config`, `pathguard`, `pdftext`, `ocr_worker`, `ocr_client`, `doctr`, `tempfile`, `pyutil`, `tools`)
- [x] 370-C Parity test `servers/tests/test_rust_document_parity.py` (7 passed) + gate Rust & kontrak hijau
- [x] 370-D Flip `runtime: "rust"`, restart/rollback 1 langkah, RSS/latensi live, commit — dikonfirmasi owner & dieksekusi 2026-12-30

## Verification

| Aspek | Status | Detail |
|-------|--------|--------|
| Lisensi crate | ✅ | crates.io API + `Cargo.toml`: `pdf-extract 0.12.1` MIT (tanpa berkas LICENSE di paket/repo), `lopdf 0.48.0` MIT (+LICENSE), `xberg 1.5.5` MIT (ditolak: 156 paket, build RSS 1,83 GiB) |
| PoC terpisah | ✅ | `storage/poc/task-370-{pdf-extract,lopdf,xberg}`; 17 fixture PDF: pdf-extract 16 ok/1 panic, lopdf 17 ok; RSS 4,0–4,8 MiB idle; build 29 s; vendor 46 MB |
| Skeleton modul | ✅ | `services/mcp-rust-hub/src/modules/document/{mod,tools}.rs` + registrasi `Module::Document`, hub/http/main |
| Implementasi 370-B | ✅ | Modul lengkap: `config`, `pathguard`, `pdftext` (pdf-extract+lopdf 0.42), `ocr_worker` (image CLI + PDF delegate `shared.ocr_worker`), `ocr_client` (OAR/VLM/fallback/markdown), `doctr` legacy, `tempfile`, `pyutil`, `tools`; dependency `pdf-extract 0.12.1` + `lopdf 0.42` (GATE 1 E1/E2) |
| Gate Rust | ✅ | `cargo fmt --check` bersih; `clippy -D warnings` bersih; `test --lib` 65 passed; `build --release` 17.669.112 B (16,85 MiB ≤ 25 MB) |
| Parity stdio | ✅ | `test_rust_document_parity.py` 7 passed: `tools/list` identik baseline (2 tool), `serverInfo.name=mcp-document-server`, 11 error path identik, OCR gambar/base64/PDF/parse+geometry identik, VLM vision/handwriting mock, vlm_failed/unavailable |
| Fallback teks PDF | ✅ | Struktur payload & `degraded_reason` identik; token fixtur sintetis identik; `permenkum-no-5-tahun-2026.pdf` recall/precision ≥ 0,99 (pdf-extract vs pdfplumber) |
| HTTP shape | ✅ | `/health`, `/health/ready`, `/tools`, `/tools/call` (termasuk `context`), `/messages/`; idle RSS ephemeral **7,75 MiB** ≤ 8 MiB; `/health` 1,05 ms, `/tools` 0,73 ms |
| Kontrak | ✅ | `pytest ...test_contract_stdio_matrix.py -k document` 1 passed; `...test_contract_http_matrix.py -k document` 1 passed; `test_rust_fs_parity.py` 5 passed |
| Dual-run ephemeral | ✅ | Output tool setara (manual & parity test); latensi setara; Python live 10,73 MiB / 1,79 ms / 1,30 ms |
| Cutover 370-D | ✅ | `runtime: "rust"` di-flip; restart → Rust live `:8007` (pid 211530→212344, exe `mcp-rust-hub`); `/health`/`/tools`/tool call live sukses; 12/12 healthy sepanjang proses |
| Rollback 1 langkah | ✅ | `MCP_RUNTIME=python .venv/bin/python scripts/ops/mcp_servers.py restart document` → Python uvicorn kembali (pid 211645), 12/12 healthy; restore Rust (pid 212344) terbukti |
| RSS/latensi live Rust | ✅* | Idle startup 7.552–8.064 KB (7,37–7,87 MiB); **steady-state pasca tool call OCR 9.424–9.664 KB (9,20–9,44 MiB) — diterima owner opsi (a) 2026-12-30** (retensi ~1,4 MiB sekali, stabil, bukan leak; Python steady-state 10,73–11,60 MiB; batas umum D2 ≤ 10–12 MiB terpenuhi); `/health` p50 0,63 ms; `/tools` p50 0,68 ms; tool call `ocr_extract_text` fast 940 ms sukses |
| Gate ulang pasca-cutover | ✅ | contract stdio/http `-k document` 1+1 passed; `test_rust_document_parity.py` 7 passed; `mcp_servers.py status` 12/12 |
| Dokumentasi | ✅ | `docs/generated/mcp-stack.md` baris `mcp-document-server` diperbarui (Rust + fallback + rollback); laporan `storage/reports/task-370-dualrun-2026-12-30.md` §5 |
| Read-only guardrail | ✅ | `servers/document`, `servers/decision`, `config/modular-servers.json`, baseline `document.json` utuh; tidak ada restart layanan; `outcome.rs`/`http.rs` + literal `context: None` di bridge/orchestrator hanya menambah field opsional perilaku-nol |
| Status layanan | ✅ | `mcp_servers.py status` → 12/12 healthy, 12/12 ready (belum ada restart) |
| Manifest tasks | ✅ | `scripts/maintenance/sync_tasks_manifest.py` + `pytest tests/test_tasks_manifest.py tests/test_docs_manifest_drift.py -q` |
| Laporan | ✅ | `storage/reports/task-370-poc-2026-12-30.md` + `storage/reports/task-370-dualrun-2026-12-30.md` |

## Blockers

None.

## Keputusan Owner Pasca-Cutover (2026-12-30)

- **Opsi (a) diterima**: steady-state RSS modul `document` Rust 9,20–9,44 MiB (setelah tool call OCR pertama) diterima; target aspiratif ≤ 8 MiB berlaku pada kondisi idle startup (7,37–7,87 MiB terpenuhi). Mitigasi `malloc_trim(0)` telah diuji, tidak efektif, dan di-revert — kode/binary identik dengan commit `8b3eb282`.
- Rincian pengukuran: `storage/reports/task-370-dualrun-2026-12-30.md` §5.6 (gitignored).

## Next Steps

1. TASK-370 selesai; task dipindah ke `tasks/02_completed/`.
2. Opsional tindak lanjut (di luar TASK-370): pembaruan entri stdio klien IDE (`.mcp.json` masih memakai `servers.stdio_runner document` Python untuk stdio klien) bila ingin klien IDE memakai binary Rust seperti `mcp-fs-server`.
3. Pola modul Gelombang 2 siap dipakai TASK-371 (`core`) dst.; temuan penting: fallback teks PDF Rust (`pdf-extract`) token-set identik dengan `pdfplumber` tetapi tidak identik per spasi/baris.
