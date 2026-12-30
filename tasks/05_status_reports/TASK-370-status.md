# TASK-370 Status

**Task:** [TASK-370: Modul Rust `document` — Gelombang 2 PRD 41 (Pilot)](../04_backlog/TASK-370-modul-rust-document-gelombang-2-prd-41.md)
**Last Updated:** 2026-12-30
**Updated By:** Zed Agent

---

## Current Status: 📋 BACKLOG (assessment selesai, implementasi belum dimulai)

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
- [ ] Implementasi modul `document` (sesi terpisah, dimulai dari 370-A)

## Verification

| Aspek | Status | Detail |
|-------|--------|--------|
| Read-only | ✅ | Tidak ada kode Rust/Python, Cargo, manifest server, port, atau restart layanan diubah |
| Status layanan | ✅ | `mcp_servers.py status` → 12/12 healthy, 12/12 ready (sebelum & sesudah assessment) |
| Manifest tasks | ✅ | `scripts/maintenance/sync_tasks_manifest.py` + `pytest tests/test_tasks_manifest.py tests/test_docs_manifest_drift.py -q` |
| Laporan | ✅ | `storage/reports/prd41-wave2-assessment-2026-12-30.md` |

## Blockers

None.

## Next Steps

1. Mulai sesi implementasi `TASK-370` (`document`) dari subtask 370-A: PoC crate `pdf-extract` + skeleton modul `document`.
2. Jangan flip `runtime: "rust"` sebelum parity 2/2 tool dan gate Rust/kontrak hijau.
