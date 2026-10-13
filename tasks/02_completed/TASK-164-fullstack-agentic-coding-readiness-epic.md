# TASK-164: Kesiap-siagaan Fullstack Agentic Coding di MCP Unified (Epic)

**Dibuat:** 2026-10-12
**Status:** COMPLETED ✅
**Priority:** HIGH
**Assignee:** TBD
**Parent Epic:** -

---

## Deskripsi

Epic ini merangkum hasil audit kesiapan **fullstack agentic coding** pada hub `core/mcp-unified` (`/home/aseps/MCP`). Kesimpulan audit: **lapis kognitif sudah siap, lapis eksekusi belum**. Artinya, hub mampu membaca kode, menulis berkas, menganalisis, menjalankan skrip aman, dan menjawab via orchestrator — tetapi **belum mampu menutup siklus penuh** fullstack (scaffold → install deps → build → test → commit → deploy).

Tujuan epic: membuat hub **mumpuni** menjalankan loop *fullstack agentic coding* end-to-end dengan **kejujuran status** (fail-fast, bukan silent success) dan **discoverability** tool yang benar. Setiap temuan di bawah dapat direproduksi dengan bukti berkas yang tercantum.

> Prinsip kerja (AGENTS.md): rencana → setujui → fase bernomor. Epic ini adalah *rencana*; implementasi dimulai hanya setelah go-ahead eksplisit per gelombang.

---

## Temuan Utama (Ringkas)

| Kode | Temuan | Severity | Bukti |
|---|---|---|---|
| G1 | `deploy_app()` hanya mengembalikan string `'🚀 ... deployed ...'`; tidak ada deployment nyata | **HIGH** | `core/mcp-unified/integrations/development/tools.py:28` |
| G2 | Fallback OpenHands "Local Autonomous Runner" menambah 2 langkah sintetis lalu set `status="SUCCESS"` tanpa mengeksekusi apa pun | **CRITICAL** | `core/mcp-unified/integrations/openhands/bridge.py:197-218` |
| G3 | Tidak ada tool test-runner (`pytest`/`npm test`); whitelist shell tidak memuatnya | **HIGH** | `core/mcp-unified/execution/tools/shell_tools.py:11-54` |
| G4 | Tidak ada tool package-manager / build frontend (`npm install/build`, `vite`, `tsc`) | **HIGH** | `core/mcp-unified/execution/tools/shell_tools.py:11-54` |
| G5 | Git hanya read-only (`status/log/diff/branch`); tidak ada commit/push/PR | **HIGH** | `core/mcp-unified/execution/tools/shell_tools.py:31-39` |
| G6 | Tidak ada tool edit/patch; edit = tulis ulang full-file (`write_file`) | **MEDIUM** | `core/mcp-unified/execution/tools/file_tools.py` |
| G7 | `FullstackAgenticWorkflow` (ARCHITECT→BACKEND→FRONTEND→QA) tidak tersambung ke registry/MCP & tanpa e2e test | **HIGH** | `servers/orchestrator/workflows/fullstack_graph.py`, `fullstack_agents.py` |
| G8 | `smolagents` terpasang di venv, tetapi tidak tercatat di `requirements.txt` (packaging gap) | **MEDIUM** | `core/mcp-unified/requirements.txt` |
| G9 | `core/bootstrap.py` menelan error per grup tool (`try/except → warning`); `ORCH_REQUIRE_DEPS` default off → degradasi senyap | **HIGH** | `core/mcp-unified/core/bootstrap.py`, `servers/orchestrator/config.py` |
| G10 | Ketidakcocokan nama tool: `cod_agent.py` memakai nama (`semantic_analyze`, `semantic_find_references`) yang tidak sama dengan hasil registrasi (`semantic_analyze_file`, `find_references`) | **MEDIUM** | `core/mcp-unified/tools/code/semantic_tools.py`, `core/mcp-unified/agents/profiles/code_agent.py` |
| G11 | Profil default `tool_dump` hanya meng-advertise **29 tool**; tool coding tersembunyi kecuali `MCP_TOOL_DUMP_PROFILE=full` | **MEDIUM** | `core/mcp-unified/execution/tool_dump.py` |
| G12 | Formatter menstempel banner "dieksekusi … oleh OpenHands Sandbox … telah diverifikasi" untuk **setiap** `SUCCESS` — decepsi tersembunyi yang tetap berbohong walau status sudah diperbaiki | **HIGH** | `core/mcp-unified/integrations/openhands/formatter.py:61-63` |
| G13 | Drift dokumen pasca-TASK-132: `02-agent-operational-rules.md:65` masih menyebut OpenHands "Primary Execution Engine" (kontradiksi dgn baris 15 & TASK-132); `03-workflows/openhands-antigravity-bridge.md` & `docs/README.md:13,129` masih mengkanonkan OpenHands | **MEDIUM** | `docs/00-meta/02-agent-operational-rules.md:65`, `docs/03-workflows/openhands-antigravity-bridge.md`, `docs/README.md` |

**Yang sudah siap (bukan sasaran, jadi baseline):** `run_ide_agent` + `call_ai_orchestrator_sync`, `code_agent_execute`/`script_pipeline_run` (AST + sandbox), `self_review`/`analyze_*`/`symbol_*`, filesystem read/write/list/grep, browser automation, 8 agent profile, OpenHands mode Docker.

---

## Temuan Dokumentasi (Hambatan Implementasi)

Audit silang roadmap ini terhadap `docs/` menunjukkan hambatan bersifat **dokumentasi drift**, bukan larangan teknis. Karena `docs/00-meta/` adalah **Tier 2** pada Tiered Source of Truth, kontradiksi berikut **wajib direkonsiliasi** (aturan: "jika ada kontradiksi dalam 1 file … gunakan versi lebih baru dan koreksi file tsb.").

| Kode | Dokumen | Lokasi | Dampak |
|---|---|---|---|
| D1 | `docs/00-meta/02-agent-operational-rules.md` | `:65` "OpenHands … **Primary Execution Engine**" | Kontradiksi dengan baris 15 file yang sama & TASK-132 (MAF). Menghambat keputusan opsi (A) |
| D2 | `docs/03-workflows/openhands-antigravity-bridge.md` | `:9,:29,:72,:85` | Masih menjual "Docker sandbox **atau local runner**"; daftar badge tak memuat `SKIPPED` |
| D3 | `docs/README.md` | `:13,:129` | Mengkanonkan "OpenHands SOP" (basi pasca-TASK-132) |
| D4 | `core/mcp-unified/integrations/openhands/formatter.py` | `:61-63` | Banner `SUCCESS` mengklaim verifikasi sandbox yang mungkin tak terjadi (lihat G12) — **celah scope TASK-165** |
| D5 | `docs/00-meta/03-openhands-work-standard.md` vs bridge | `:34` | Dokumen mewajibkan `run_coding_task` (subsistem `plugins/oh_integration`), sedangkan bridge mengekspos `openhands_run_task` — **jebakan nama** bagi implementer |
| D6 | `tasks/02_completed/TASK-132...` vs kode | 132-D/132-H | Mengklaim OpenHands→MAF "selesai", tetapi `bridge.py` **tanpa import MAF** → opsi (A) didokumentasikan layak namun belum terbukti |

**Ketegangan fail-fast vs graceful degradation (keputusan):** `docs/02-architecture/10-satria-mcp-adapter-and-resilience.md` mengkanonisasi *static fallback snapshot* (melayani fallback, bukan gagal), sementara TASK-143/TASK-174 mensyaratkan fail-fast **opt-in** dengan default permisif. Kesimpulan: lakukan fail-fast di **batas return-value (`FAILED`/`SKIPPED` + error) plus health reporting**, bukan abort proses global.

**Konsistensi yang menguntungkan (bukan hambatan):** standar resmi mendukung fail-fast — `docs/04-operations/deployment/production-readiness.md` §"Fail Fast, Fail Loud" dan `docs/09-proposals/proposal_modular_mcp.md:163` (fail-fast TASK-143, tanpa mock/silent fallback). Tidak ada aturan dependensi yang memblokir `bridge.py` → `MAFCodeAgent` (`docs/02-architecture/03-dependency-rules.md` hanya mengatur 4-lapis di dalam `mcp-unified`).

---

## Peta Task

| Task | Judul | Priority | Wave | Depends on |
|------|-------|----------|------|------------|
| TASK-165 | Hapus Silent-Success Fallback pada OpenHands Local Runner | CRITICAL | 0 | - |
| TASK-166 | Implementasi Nyata atau Deklarasi Eksplisit Stub `generate_app`/`deploy_app` | HIGH | 0 | - |
| TASK-167 | Tool `run_tests` (pytest/jest/npm test) untuk Runner MCP | HIGH | 1 | - |
| TASK-168 | Tool `dependency_install` (pip/npm/pnpm) dengan Sandbox & No-Sudo | HIGH | 1 | - |
| TASK-169 | Tool `build_and_lint` (ruff/black/eslint/prettier/tsc/vite build) | HIGH | 1 | - |
| TASK-170 | Tool `git_write` (commit/branch/push/PR) dengan Guardrails | HIGH | 1 | 137 |
| TASK-171 | Tool `edit_file_patch` (apply-diff/search-replace non-destruktif) | MEDIUM | 1 | - |
| TASK-172 | Wiring `FullstackAgenticWorkflow` ke Registry MCP + E2E Test | HIGH | 2 | 165, 173 |
| TASK-173 | Packaging `smolagents`/`langgraph`/`langchain` ke Requirements & Manifest | MEDIUM | 2 | - |
| TASK-174 | Bootstrap Fail-Fast + Registry Health (Anti Silent Degradation) | HIGH | 3 | - |
| TASK-175 | Konsistensi Nama Tool & Bridge Coverage Registry | MEDIUM | 3 | - |
| TASK-176 | Perluas Profil `tool_dump` (Discoverability Tool Coding via MCP) | MEDIUM | 3 | - |

---

## Gelombang Eksekusi

- **Wave 0 — Integritas (anti-deception, wajib lebih dulu):** TASK-165 → TASK-166. Tidak ada klaim "SUCCESS"/"deployed" yang boleh tetap palsu sebelum kedua task ini selesai.
- **Wave 1 — Perkakas Eksekusi (dapat paralel):** TASK-167, TASK-168, TASK-169, TASK-171 secara independen; TASK-170 menunggu TASK-137 (guard gitleaks) selesai lebih dulu.
- **Wave 2 — Wiring & Packaging:** TASK-173 lebih dulu, lalu TASK-172 (bergantung pada 165 & 173).
- **Wave 3 — Governansi & Discoverability:** TASK-174, TASK-175, TASK-176 (paralel).

Setiap task **wajib** menyertakan bukti eksekusi (perintah + keluaran ringkas) di `tasks/05_status_reports/TASK-{NNN}-status.md`.

---

## Definition of Done (Epic)

- [x] Tidak ada jalur kode yang melaporkan `SUCCESS`/`deployed` tanpa eksekusi nyata (G1, G2, G12 tertutup, termasuk banner formatter).
- [x] Terdapat tool terdaftar & teruji untuk: `run_tests`, `dependency_install`, `build_and_lint`, `git_write`, `edit_file_patch`.
- [x] `fullstack_run` (atau nama final) terdaftar sebagai MCP tool dan lolos e2e test dengan mock LLM deterministik.
- [x] `smolagents` (+ `langgraph`, `langchain`) tercatat & ter-pin di `requirements.txt`; instalasi dari nol reproducible (smoke venv bersih, profil `agentic`).
- [x] Bootstrap menyediakan jalur fail-fast + laporan degradasi yang dapat dilihat klien (registry health, disertakan pada `/health`).
- [x] Tidak ada ketidakcocokan nama tool antara whitelist agent dan hasil registrasi (+ bridge semantic).
- [x] Tool coding ter-advertise pada profil MCP yang relevan (bukan hanya 29 tool default).
- [x] Status setiap task anak tercatat di `tasks/05_status_reports/`; manifest disinkronkan oleh Supervisor.
- [x] Tidak ada `sudo`, `.venv` baru, atau residu berkas di root (patuh AGENTS.md §4, §7).
- [x] Drift dokumen G13 tertutup: `02-agent-operational-rules.md`, `03-workflows/openhands-antigravity-bridge.md`, dan `docs/README.md` selaras dengan realitas (MAF sebagai eksekutor; status `SKIPPED` terdokumentasi).

---

## Guardrails

| Aturan | Detail |
|---|---|
| Bahasa | Dokumen, komentar, dan pesan commit dalam Bahasa Indonesia |
| Tanpa `sudo` | Semua operasi di `/home/aseps/MCP` sebagai `aseps`; satu-satunya `sudo` = `chown` perbaikan kepemilikan |
| Tidak membuat `.venv` baru | Gunakan `/home/aseps/MCP/.venv/`; instalasi paket tanpa `sudo` |
| Manifest read-only | `tasks/tasks_manifest.json` adalah ranah Supervisor — agent tidak menulisnya |
| Tidak memindahkan folder task | Pindah `01_active`/`02_completed`/`03_archive` = scope Supervisor |
| Jangan simpan kredensial | Di dokumen/laporan/LTM tulis `<REDACTED>`; nilai asli hanya di `config/env/` (gitignored) |
| Namespace wajib | Operasi `memory_*`/`knowledge_*` memakai namespace resmi (`puu:*` atau `shared_*`), dilarang `default` |
| Hygiene | Berkas eksperimen ke `scratch/` (gitignored); tidak ada residu di root |
| Fail-fast | Wajib konsisten dengan pola TASK-143 (dilarang silent fallback) |

---

## Sinkronisasi Manifest (untuk Supervisor)

Agent tidak menulis manifest. Entri berikut disiapkan agar Supervisor dapat menyinkronkan `tasks/tasks_manifest.json` ke blok `backlog_tasks`:

```json
{"id": "TASK-164", "title": "Kesiap-siagaan Fullstack Agentic Coding di MCP Unified (Epic)", "file": "tasks/04_backlog/TASK-164-fullstack-agentic-coding-readiness-epic.md", "progress": "Epic dibuat; menunggu go-ahead Wave 0"},
{"id": "TASK-165", "title": "Hapus Silent-Success Fallback pada OpenHands Local Runner", "file": "tasks/04_backlog/TASK-165-hapus-silent-success-openhands-fallback.md", "progress": "BACKLOG (CRITICAL, Wave 0)"},
{"id": "TASK-166", "title": "Implementasi Nyata atau Deklarasi Eksplisit Stub generate_app/deploy_app", "file": "tasks/04_backlog/TASK-166-deploy-generate-app-nyata-atau-stub.md", "progress": "BACKLOG (HIGH, Wave 0)"},
{"id": "TASK-167", "title": "Tool run_tests (pytest/jest/npm test) untuk Runner MCP", "file": "tasks/04_backlog/TASK-167-tool-run-tests.md", "progress": "BACKLOG (HIGH, Wave 1)"},
{"id": "TASK-168", "title": "Tool dependency_install (pip/npm/pnpm) dengan Sandbox & No-Sudo", "file": "tasks/04_backlog/TASK-168-tool-dependency-install.md", "progress": "BACKLOG (HIGH, Wave 1)"},
{"id": "TASK-169", "title": "Tool build_and_lint (ruff/black/eslint/prettier/tsc/vite build)", "file": "tasks/04_backlog/TASK-169-tool-build-lint-format.md", "progress": "BACKLOG (HIGH, Wave 1)"},
{"id": "TASK-170", "title": "Tool git_write (commit/branch/push/PR) dengan Guardrails", "file": "tasks/04_backlog/TASK-170-tool-git-write-guardrails.md", "progress": "BACKLOG (HIGH, Wave 1; menunggu TASK-137)"},
{"id": "TASK-171", "title": "Tool edit_file_patch (apply-diff/search-replace non-destruktif)", "file": "tasks/04_backlog/TASK-171-tool-edit-file-patch.md", "progress": "BACKLOG (MEDIUM, Wave 1)"},
{"id": "TASK-172", "title": "Wiring FullstackAgenticWorkflow ke Registry MCP + E2E Test", "file": "tasks/04_backlog/TASK-172-wiring-fullstack-workflow-mcp.md", "progress": "BACKLOG (HIGH, Wave 2; depends 165,173)"},
{"id": "TASK-173", "title": "Packaging smolagents/langgraph/langchain ke Requirements & Manifest", "file": "tasks/04_backlog/TASK-173-packaging-smolagents-deps.md", "progress": "BACKLOG (MEDIUM, Wave 2)"},
{"id": "TASK-174", "title": "Bootstrap Fail-Fast + Registry Health (Anti Silent Degradation)", "file": "tasks/04_backlog/TASK-174-bootstrap-fail-fast-registry-health.md", "progress": "BACKLOG (HIGH, Wave 3)"},
{"id": "TASK-175", "title": "Konsistensi Nama Tool & Bridge Coverage Registry", "file": "tasks/04_backlog/TASK-175-konsistensi-nama-bridge-registry.md", "progress": "BACKLOG (MEDIUM, Wave 3)"},
{"id": "TASK-176", "title": "Perluas Profil tool_dump (Discoverability Tool Coding via MCP)", "file": "tasks/04_backlog/TASK-176-profil-tool-dump-discoverability.md", "progress": "BACKLOG (MEDIUM, Wave 3)"}
```

---

## Catatan

Audit ini memverifikasi temuan langsung pada berkas sumber (bukan hanya dokumentasi). Perhatikan **drift dokumentasi**: `tasks/04_backlog/TASK-147` dan `tasks/05_status_reports/AUDIT-REPORT-multiple-mcp-server-by-kimi-2026-09-29.md` menyebut `fullstack_graph.py` berisi 9 TODO & placeholder `not_implemented` — teks itu warisan lineage eksternal; berkas saat ini **tidak** mengandung TODO tersebut dan sudah berisi logika fase nyata. TASK-172 menangani gap *wiring + test*, bukan menulis ulang node.

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---------|--------|------|---------|
| 2026-10-12 | BACKLOG | Command Code Agent | Epic + 12 task anak dibuat dari audit kesiapan fullstack agentic coding |
| 2026-10-13 | COMPLETED | Command Code Agent | Seluruh 12 task anak (165–176) COMPLETED; DoD epic terpenuhi (G1/G2/G12/G13 tertutup; tool perkakas terdaftar & teruji; registry health; packaging; discoverability). Epic ditutup → `02_completed`. |
