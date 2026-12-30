# Prompt Sesi Baru — #6 PRD 41 Gelombang 2: Asesmen & Rencana Migrasi `core`/`document`/`legal`/`office`/`ula` ke Rust (Tahap Read-Only)

> Berkas ini berisi prompt siap-paste untuk sesi baru. Tempel **hanya blok terfence di bawah** sebagai pesan pertama.
> Status per 2026-12-30: **belum ada implementasi Gelombang 2**; Fase 0 ✅ (TASK-364), Fase 1/Gelombang 1 ✅ (TASK-365: 52 tool), modul `fs` ✅ (TASK-367), Hindsight ✅ (TASK-369). Gelombang 2 = `core`, `document`, `legal`, `office`, `ula` (94 tool) masih Python; `decision` tetap Python. Sesi ini **read-only assessment sampai Gate 0 dijawab**.

```text
BACA DULU (urut):
1. docs/09-proposals/41-prd-migrasi-komponen-berat-ram-ke-rust.md (Fase 1 kondisi sekarang, Fase 2 deliverable, Non-Tujuan §2.2, metrik §9, risiko §10)
2. docs/09-proposals/40-penelitian-migrasi-komponen-berat-ke-rust.md (evaluasi awal crate: xberg, docx-rs, calamine, rust_xlsxwriter, krilla, pdf-extract)
3. config/modular-servers.json (manifest 12 server: runtime + expected_tools + port) dan config/port-registry.json
4. services/mcp-rust-hub/Cargo.toml + services/mcp-rust-hub/src/modules/mod.rs (modul Rust yang ada: bridge, fs, knowledge, memory, orchestrator, skills)
5. servers/tests/baselines/*.json (kontrak beku 12 server; target Gelombang 2: core.json, document.json, legal.json, office.json, ula.json; decision.json tidak dimigrasi)
6. servers/tests/test_rust_bridge_parity.py + servers/tests/test_rust_fs_parity.py (pola parity test Rust↔Python) + servers/tests/test_contract_stdio_matrix.py + servers/tests/test_contract_http_matrix.py
7. tasks/02_completed/TASK-365-eksekusi-fase-1-gelombang-1-server-mcp-rust.md (pola eksekusi Gelombang 1: baseline, parity, dual-run, cutover, rollback)
8. tasks/template.md + tasks/tasks_manifest.json (konvensi task; nomor berikutnya yang tersedia, saat ini TASK-370)

KONTEKS TERVERIFIKASI (2026-12-30, read-only):
- Manifest 12 server modular: RUST -> memory (12, :8004), knowledge (5, :8005), skills (7, :8006), bridge (17, :8008), orchestrator (11, :8010), fs (8, :8020) = 60 tool Rust (52 Gelombang 1 + 8 fs). PYTHON -> core (22, :8002), document (2, :8007), decision (6, :8009), office (34, :8017), ula (18, :8018), legal (12, :8019) = 94 tool Python.
- Target Gelombang 2 PRD 41: modul `core`, `document`, `legal`, `office`, `ula`; `servers/decision` TETAP Python (Non-Tujuan).
- Modul Rust di `services/mcp-rust-hub/src/modules/`: bridge, fs, knowledge, memory, orchestrator, skills — belum ada core/document/legal/office/ula.
- Baseline kontrak tersedia untuk semua target: `servers/tests/baselines/{core,document,legal,office,ula}.json` (nama tool, description, inputSchema) — dipakai juga oleh `test_contract_stdio_matrix.py`.
- Status layanan saat ini: 12/12 healthy & ready via `scripts/ops/mcp_servers.py status` (runtime Rust untuk 6 server di atas; Python untuk core/document/decision/office/ula/legal). Rollback satu langkah Gelombang 1: `MCP_RUNTIME=python .venv/bin/python scripts/ops/mcp_servers.py restart <id>`.
- Kode Rust memakai `rmcp` 3.17.1 + `axum` 0.8 + `rusqlite` + `reqwest`; baseline token skema total 154 tool = 22.820 token (ukur ulang bila perlu via `scripts/ops/measure_mcp_schema_tokens.py`).
- Fase 0 (retire doctr-worker) selesai; Fase 1 selesai; Fase 3–5 (browser/WhatsApp/embedding Rust) di luar cakupan sesi ini.
- Kandidat crate yang harus dievaluasi (PRD Fase 2): `xberg`, `docx-rs`, `calamine`, `rust_xlsxwriter`, `krilla`, `pdf-extract`.

TUGAS:
1. Inventarisasi read-only tiap server target (`servers/core`, `servers/document`, `servers/legal`, `servers/office`, `servers/ula`): daftar tool (cocokkan dengan baseline + `expected_tools` manifest), dependensi Python/library yang dipakai per tool (import analysis), layanan eksternal/CLI/DB yang dipanggil (mis. OCR HTTP `oar-worker`/docTR, LibreOffice/pandoc, PostgreSQL/Supabase, SRIKANDI, GDrive), file/credential/env yang disentuh (tanpa menampilkan nilai rahasia), serta LOC/jumlah file per modul.
2. Ukur baseline operasional read-only: RSS idle per proses Python target (`ps -eo pid,rss,args | grep uvicorn`), health/tool count via `mcp_servers.py status`, dan latensi p50 panggilan tool representatif (mis. /health + beberapa tool read-only) untuk nanti dibandingkan pasca-migrasi.
3. Evaluasi kandidat crate Rust (riset read-only: lisensi, aktivitas, MSRV, kompatibilitas offline build, ukuran, dukungan DOCX/XLSX/PPTX/PDF/OCR): petakan crate → kebutuhan modul; tandai risiko (fitur hilang, lisensi non-MIT/Apache, dependency berat).
4. Susun rencana bertahap bertahap (satu task per modul, urutan + alasan + estimasi risiko), termasuk pemecahan risiko jika modul berat (`office` 34 tool, `ula` 18 dengan DB/PG, `core` 22 dengan GDrive/web/shell/dev_tasks) — tetap mengikuti kontrak baseline beku; usulkan task backlog TASK-370..374 (atau sesuai nomor tersedia) + status report.
5. GATE 0 — keputusan owner (BERHENTI di Gate 0, jangan menulis kode Rust, jangan ubah manifest/port, jangan cutover sebelum dijawab):
   - D1: Urutan modul: rekomendasi pilot `document` (2 tool, client tipis ke OCR HTTP) → `core` (22) → `legal` (12) → `ula` (18) → `office` (34, paling berat). Setujui atau ubah?
   - D2: Strategi crate: PoC terpisah per crate dulu (rekomendasi) atau langsung tambah dependency ke `services/mcp-rust-hub`? Batas dependency/binary size?
   - D3: Boleh tetap mendelegasikan ke layanan eksternal existing (OCR `oar-worker`, LibreOffice/pandoc, PostgreSQL/Supabase) atau wajib pure Rust? Rekomendasi: delegasi layanan existing diizinkan; library Rust hanya untuk operasi murni (parse/tulis/konversi).
   - D4: `core` 22 tool dipindah utuh sebagai modul `core` Rust (rekomendasi; toolset `fs`/octofs tetap modul terpisah) atau dipecah/dirapikan? Jangan hapus/rename tool kontrak.
   - D5: Kebijakan cutover: wajib parity 100% (nama/skema/output sama baseline) + dual-run + flip `runtime: "rust"` di manifest per modul + rollback `MCP_RUNTIME=python` dalam 1 langkah. Setujui?
   - D6: Untuk modul dengan fitur berat (validator naskah/Office, analisis legal, DB ULA), boleh ada fase internal bertahap asal flip/cutover hanya setelah seluruh tool modul paritas? Atau wajib sekali jadi per modul?
   - D7: Target gate per modul: `cargo fmt --check`, `clippy -D warnings`, `cargo test -p mcp-rust-hub --lib`, parity test `servers/tests/test_rust_<modul>_parity.py`, `test_contract_stdio_matrix.py -k <modul>`, `test_contract_http_matrix.py -k <modul>`, `mcp_servers.py status` 12/12; target RSS idle per modul (tentukan dari baseline langkah 2).
6. Setelah Gate 0 dijawab: tulis laporan `storage/reports/prd41-wave2-assessment-<tanggal>.md` (inventaris per modul, dependensi, crate mapping, baseline RSS/latensi, urutan task, risiko/mitigasi, keputusan D1–D7), lalu buat task backlog per modul sesuai `tasks/template.md` + sinkronkan `tasks_manifest.json` via `.venv/bin/python scripts/maintenance/sync_tasks_manifest.py`. Implementasi modul pertama hanya dimulai setelah owner menyetujui rencana; sesi ini berhenti setelah tugas 6 selesai.

BATASAN / GUARDRAIL:
- Tahap 1–6 (sampai Gate 0 dijawab) STRICTLY READ-ONLY: jangan menulis/mengubah kode Rust/Python, jangan ubah `Cargo.toml`/`Cargo.lock`, jangan ubah `config/modular-servers.json`/`config/port-registry.json`, jangan restart/stop layanan, jangan commit/push.
- Jangan menyentuh `servers/decision` (tetap Python) dan jangan mengubah kontrak/tool `servers/core` (22 tool) sebelum rencana disetujui.
- Jangan menghapus fallback Python sebelum cutover terverifikasi; rollback wajib tersedia satu langkah.
- Jangan menampilkan/menulis credential, token, atau isi `.env`; cukup sebut nama variabel/berkas.
- Jangan memakai `sudo`; gunakan venv `/home/aseps/MCP/.venv`; laporan mentah di `storage/reports/` (gitignored); tanpa residu di root; tanpa `--no-verify`.
- Jangan mencampur sesi ini dengan Fase 3–5 (browser/WhatsApp/embedding) atau Proposal 42 (sudah ditutup: Fase A/B selesai, Fase C dihentikan G1 gagal, Fase D/Hindsight selesai TASK-369).
- Setiap klaim dependensi/layanan harus bukti (path file/baris, output perintah); jangan mengandalkan asumsi.

PERINTAH TERSEDIA:
- Status & RSS: `.venv/bin/python scripts/ops/mcp_servers.py status`; `ps -eo pid,rss,args | grep -E "uvicorn servers\.|mcp-rust-hub --module"`
- Inventaris kontrak: `.venv/bin/python -c "import json;d=json.load(open('servers/tests/baselines/office.json'));print(d['tool_count'],[t['name'] for t in d['tools']])"`
- Import/dep analysis: `.venv/bin/python -c "import ast,pathlib; ..."` atau `grep -rn "^import \|^from " servers/<id> --include="*.py"`
- Gate lama (pola): `servers/tests/test_rust_fs_parity.py`, `servers/tests/test_rust_bridge_parity.py`, `servers/tests/test_contract_stdio_matrix.py -k core`
- Gate Rust (setelah implementasi disetujui): `cargo fmt -p mcp-rust-hub -- --check`, `cargo clippy -p mcp-rust-hub --release --all-targets -- -D warnings`, `cargo test -p mcp-rust-hub --lib`, `cargo build -p mcp-rust-hub --release`
- Sinkron tasks: `.venv/bin/python scripts/maintenance/sync_tasks_manifest.py`; verifikasi: `.venv/bin/python -m pytest tests/test_tasks_manifest.py tests/test_docs_manifest_drift.py -q`

DELIVERABLE:
(a) Laporan `storage/reports/prd41-wave2-assessment-<tanggal>.md`: inventaris 5 modul target (tool/dependensi/layanan eksternal/env/LOC), baseline RSS & latensi, evaluasi crate, urutan migrasi + risiko;
(b) Ringkasan Gate 0 D1–D7 dengan rekomendasi agent + jawaban owner;
(c) Task backlog per modul (TASK-370+) tersinkron di manifest + status report;
(d) Setelah disetujui (sesi berikutnya): implementasi satu modul per task dengan baseline beku, parity test, dual-run, cutover, rollback teruji, dan gate hijau.

DEFINISI SELESAI:
- Semua temuan inventaris punya bukti path/perintah; tidak ada perubahan kode/config/layanan selama tahap read-only.
- Gate 0 D1–D7 terjawab sebelum mutasi apa pun; laporan assessment tersedia dan task backlog tersinkron.
- Bila implementasi dimulai (di sesi terpisah): kontrak 100% identik baseline, parity test Rust↔Python hijau, `mcp_servers.py status` tetap 12/12 healthy, rollback 1 langkah terbukti, RSS/latensi dilaporkan vs baseline.

MULAI DENGAN:
Langkah 1 — inventarisasi read-only 5 modul target (`core`, `document`, `legal`, `office`, `ula`): tampilkan tabel tool count vs baseline/manifest dan dependensi/library utama per modul, lalu ukur RSS idle per proses target — JANGAN menulis kode, mengubah manifest/Cargo, atau me-restart layanan sebelum jawaban Gate 0 D1–D7 dari owner.
```
