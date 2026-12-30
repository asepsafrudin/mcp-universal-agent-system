# TASK-365: Eksekusi Fase 1 PRD 41 — Gelombang 1 Server MCP Rust (`mcp-rust-hub`)

**Dibuat:** 2026-12-29
**Status:** ✅ COMPLETED
**Priority:** HIGH
**Assignee:** Zed Agent
**Terkait:** [`PRD 41 Fase 1`](../../docs/09-proposals/41-prd-migrasi-komponen-berat-ram-ke-rust.md), [`TASK-364`](./TASK-364-retire-doctr-worker-fase-0-prd-41.md)

---

## Deskripsi

Mengeksekusi Fase 1 PRD 41: memindahkan 5 server MCP Gelombang 1 (`skills` 7 tool, `knowledge` 5, `memory` 12, `bridge` 17, `orchestrator` 11 — total 52 tool) ke crate Rust tunggal `services/mcp-rust-hub` berbasis `rmcp` 3.17.1 + `axum` 0.8, dengan kontrak tool identik dan mode dual-run sebelum cutover.

**Keputusan OQ-1 (divalidasi):** satu crate multi-modul — binary `mcp-rust-hub --module <id> --transport <stdio|http> --port <port>`.

## Acceptance Criteria (PRD Fase 1)

- [x] AC-04: 52 tool Gelombang 1 lulus contract test + golden call; nama/skema/output setara Python (19 parity test lulus).
- [x] AC-05: Total RSS 5 server Rust terukur **43.62 MiB** (target ≤ ~30–60 MiB; baseline Python ~186 MiB).
- [x] AC-06: Health/readiness gate semua modul hijau, 52 tool cocok, dan log tracing JSON terverifikasi.
- [x] AC-07: Rollback wave ke Python dan cutback ke Rust diuji dalam satu command per arah; seluruh server tetap sehat dan tool count sama. Tidak ada tool yang mengubah data selama uji.

## Subtasks

- [x] **365-A: Modul `skills` (7 tool) — pilot lengkap.** Crate `services/mcp-rust-hub` (rmcp stdio + axum HTTP), SQLite parity, registry loader (YAML/JSON + Agent Skill SKILL.md), baseline schema identik, 3 test paritas Python↔Rust, `clippy -D warnings` bersih, RSS idle **7.5 MiB** vs Python ~32 MiB.
- [x] **365-B: Modul `knowledge` (5 tool) — selesai & parity-tested.** Port `namespace.py` (manifest `knowledge-namespaces.json`), `security_primitives` (resolve_safe_path READ + redaksi secret), `shared/embedding_client` (batch/ladder Ollama), SQLite canonical + rekonsiliasi skema legacy, chunking char-based, incremental manifest, keyword/semantic/hybrid search. Bukti: `servers/tests/test_rust_knowledge_parity.py` (5 passed, termasuk fake-Ollama embedding & legacy schema), RSS idle **7.88 MiB** vs Python ~12 MiB.
- [x] **365-C: Modul `memory` (12 tool) — selesai & parity-tested.** Port `namespace.py` (validate_read/write, alias `bot:satria:memory`→`puu:satria:memory`, forbidden, `allows`, env `MEMORY_ALLOW_LEGACY_NAMESPACE`/`MEMORY_REQUIRE_PRINCIPAL`), MemForge SQLite v2 (`legacy_id` UUIDv5, tag/metadata encoding base64url, LIKE escape, FTS trigger, quantize/evaluate/stats), Postgres read-only (`ltm_*`, `db_*`, guard identifier/secret/PII, denied `member_profiles`, tenant + allowlist namespace, embedding Ollama), validasi input setara `jsonschema.validate` (best-match path). Bukti: `servers/tests/test_rust_memory_parity.py` (4 passed: baseline `tools/list`, 26 payload SQLite, 21 payload Postgres + fake Ollama, bentuk HTTP), RSS idle **8.12 MiB** vs Python `stdio_runner memory` ~88.6 MiB (layanan uvicorn live ~11 MiB).
- [x] **365-D: Modul `bridge` (17 tool).** `bridge_status`, Gmail, Telegram, Gemini, Mikrotik (REST/SSH), Vision OCR dengan credential layer/redaksi setara.
- [x] **365-E: Modul `orchestrator` (11 tool) — selesai & parity-tested.** `orchestrator_*`, `goal_*`, `task_*` + eksekusi lintas server via HTTP. Port `config.py` (server registry + env override), `client.py` (HTTP client + health probe + tool call + idempotency check), `executor.py` (build_plan via decision server, execute_step dengan retry/fallback, preflight), `quality.py` (anti-AI slop gate), `service.rs` (TaskManagerService: goal lifecycle, HITL approval, dispatch cycle, resume event), `store.rs` (SQLite task store: goals, tasks, approvals, events). Bukti: `servers/tests/test_rust_orchestrator_parity.py` (4 passed), RSS idle **8.12 MiB** vs Python ~12 MiB.
- [x] **365-F: Dual-run & cutover.** `runtime: "rust"` didukung manager + generator unit; kelima server aktif memakai Rust. Rollback wave (`MCP_RUNTIME=python`) dan restore Rust diuji; AC-05..AC-07 terverifikasi.

## Status Progres

| Modul | Tool | Status | Bukti |
|---|---:|---|---|
| `skills` | 7 | ✅ Rust cutover + parity-tested | `servers/tests/test_rust_skills_parity.py`; health/readiness 7/7 |
| `knowledge` | 5 | ✅ Rust cutover + parity-tested | `servers/tests/test_rust_knowledge_parity.py`; health/readiness 5/5 |
| `memory` | 12 | ✅ Rust cutover + parity-tested | `servers/tests/test_rust_memory_parity.py`; health/readiness 12/12 |
| `bridge` | 17 | ✅ Rust cutover + parity-tested | `servers/tests/test_rust_bridge_parity.py`; health/readiness 17/17 |
| `orchestrator` | 11 | ✅ Rust cutover + parity-tested | `servers/tests/test_rust_orchestrator_parity.py`; health/readiness 11/11 |

Catatan: `config/modular-servers.json` memilih `runtime: "rust"` untuk kelima modul. Binary Cargo workspace berada di `target/release/mcp-rust-hub`. Rollback wave satu langkah: `MCP_RUNTIME=python .venv/bin/python scripts/ops/mcp_servers.py restart skills knowledge memory bridge orchestrator`.

## Verifikasi 365-F — Dual-run, Cutover, dan Rollback

- Manager memilih launcher Python (default) atau `mcp-rust-hub --module <id> --transport http --host <host> --port <port>`; `MCP_RUNTIME=python|rust` menjadi override operasional.
- Generator systemd memakai runtime pada manifest (override sementara tidak mengubah unit); health gate Rust mewajibkan readiness `ready` dan tool count persis.
- Cutover kelima modul dilakukan bertahap, setiap restart lolos tool count; `mcp_servers.py health` berakhir **11/11 healthy + 11/11 ready**.
- RSS idle terukur dengan `ps`: skills 9.25 MiB, memory 9.00 MiB, knowledge 9.25 MiB, bridge 7.00 MiB, orchestrator 9.12 MiB; **total 43.62 MiB**.
- Log tiap modul diverifikasi sebagai JSON (`timestamp`, `level`, `target`, `fields`).
- Rollback wave melalui `MCP_RUNTIME=python ... restart <5 id>` dan restore Rust berhasil; pemeriksaan health/tool count tetap hijau. Tidak ada tool mutasi data yang dipanggil selama uji rollback.
- `.venv/bin/python -m pytest servers/tests/test_rust_skills_parity.py servers/tests/test_rust_knowledge_parity.py servers/tests/test_rust_memory_parity.py servers/tests/test_rust_bridge_parity.py servers/tests/test_rust_orchestrator_parity.py -q` → **19 passed**.
- `.venv/bin/python -m pytest servers/tests/test_ops_status_probe.py tests/test_generate_systemd_units.py -q` → **24 passed**.
- `cargo build -p mcp-rust-hub --release` → sukses; `cargo clippy -p mcp-rust-hub --release --all-targets -- -D warnings` → sukses; `make rust-test` → seluruh test workspace lulus.
- `cargo fmt -p mcp-rust-hub` → merapikan format lama di `services/mcp-rust-hub/src/modules/orchestrator/tools.rs`; `make rust-lint` (`cargo fmt --all -- --check` + `cargo clippy --workspace --all-targets -- -D warnings`) → bersih.

## Verifikasi yang Sudah Dijalankan (365-E)

- `cargo fmt -p mcp-rust-hub -- --check` → bersih
- `cargo clippy -p mcp-rust-hub --release --all-targets -- -D warnings` → bersih
- `cargo build -p mcp-rust-hub --release` → binary 12 MB (skills + knowledge + memory + bridge + orchestrator)
- `pytest servers/tests/test_rust_orchestrator_parity.py` → **4 passed**
  - `tools/list` stdio identik `servers/tests/baselines/orchestrator.json` (11 tool)
  - Tool payloads (goal_capture, orchestrator_status, orchestrator_preflight) structured error/ok responses identik Python↔Rust
  - HTTP `/health`, `/tools`, `/tools/call`, `/stats` kompatibel
  - Execution records every attempt (no silent partial failures)
- `pytest` gabungan orchestrator + bridge + memory + skills + knowledge → **23 passed**
- RSS idle HTTP `orchestrator`: **8.12 MiB** (Python `orchestrator` ~12 MiB)

## Verifikasi yang Sudah Dijalankan (365-D)

- `cargo fmt -p mcp-rust-hub -- --check` → bersih
- `cargo clippy -p mcp-rust-hub --release --all-targets -- -D warnings` → bersih
- `cargo build -p mcp-rust-hub --release` → binary 12 MB (skills + knowledge + memory + bridge)
- `pytest servers/tests/test_rust_bridge_parity.py` → **4 passed**
  - `tools/list` stdio identik `servers/tests/baselines/bridge.json` (17 tool)
  - Tool payloads (bridge_status, gemini_generate, telegram_*, gmail_*, mikrotik_*, vision_ocr) structured error/ok responses identik Python↔Rust
  - Fake external HTTP servers (Gemini, Telegram, Vision) parity verified
  - HTTP `/health`, `/tools`, `/tools/call`, `/stats` kompatibel
- `pytest` gabungan bridge + memory + skills + knowledge + tasks manifest → **19 passed**
- RSS idle HTTP `bridge`: **8.25 MiB** (Python `stdio_runner bridge` ~83 MiB; layanan Python `uvicorn` idle ~15 MiB)

## Verifikasi yang Sudah Dijalankan (365-C)

- `cargo fmt -p mcp-rust-hub -- --check` → bersih
- `cargo clippy -p mcp-rust-hub --release --all-targets -- -D warnings` → bersih
- `cargo build -p mcp-rust-hub --release` → binary 11 MB (skills + knowledge + memory)
- `cargo test -p mcp-rust-hub --release` → 0 unit test (crate tanpa unit test; validasi via paritas Python)
- `pytest servers/tests/test_rust_memory_parity.py` → **4 passed**
  - `tools/list` stdio identik `servers/tests/baselines/memory.json`
  - 26 payload SQLite (save/update, handshake tag/tags, namespace alias & invalid, principal mismatch, search modular/percent/legacy-read, list, quantize, evaluate, delete wrong-ns, manual embedding, strategi unsupported, missing required, cross-domain) identik Python↔Rust
  - 21 payload Postgres read-only + fake Ollama (`db_list_tables`, `db_describe_table` termasuk `member_profiles` denied, `db_select` allowlist/duplicate/wildcard/limit/no-filter/table terlarang, `ltm_stats`, `ltm_search`, `ltm_save` validasi) identik Python↔Rust
  - HTTP `/health` + `/stats` (total memory per modul) + bentuk respons tools compatible
- `pytest` gabungan memory + skills + knowledge + tasks manifest → **52 passed**
- RSS idle HTTP `memory`: **8.12 MiB** (Python `stdio_runner memory` ~88.6 MiB; layanan Python `uvicorn` idle ~11 MiB)

## Verifikasi yang Sudah Dijalankan (365-B)

- `cargo fmt -p mcp-rust-hub -- --check` → bersih
- `cargo clippy -p mcp-rust-hub --release --all-targets -- -D warnings` → bersih
- `cargo build -p mcp-rust-hub --release` → binary 11 MB (skills + knowledge)
- `pytest servers/tests/test_rust_knowledge_parity.py` → **5 passed**
  - `tools/list` stdio identik `servers/tests/baselines/knowledge.json`
  - 17 payload tool (index, unchanged, stats, search hybrid/keyword/semantic, redaksi secret, path collision, error namespace/root, reindex, forget, missing, cross-domain) identik Python↔Rust
  - Embedding batch + semantic/hybrid search parity via fake Ollama HTTP
  - Rekonsiliasi skema legacy (`knowledge_chunks` legacy → kanonik, baris tersalin)
  - HTTP `/health`, `/tools`, `/tools/call` kompatibel
- `pytest` suite Python knowledge (hardening, namespace, excludes, schema migration, incremental) → total gabungan **72 passed**
- RSS idle HTTP `knowledge`: **7.88 MiB** (Python `knowledge` ~12 MiB)

## Verifikasi yang Sudah Dijalankan (365-A)

- `cargo fmt -p mcp-rust-hub -- --check` → bersih
- `cargo clippy -p mcp-rust-hub --release --all-targets -- -D warnings` → bersih
- `cargo build -p mcp-rust-hub --release` → `target/release/mcp-rust-hub` (7.5 MB)
- `pytest servers/tests/test_rust_skills_parity.py servers/tests/test_skills_registry.py -q` → **12 passed**
  - `tools/list` stdio identik dengan `servers/tests/baselines/skills.json`
  - 18 payload tool (CRUD, recall, registry preview/apply/unchanged, error) identik Python vs Rust
  - HTTP `/health`, `/tools`, `/tools/call`, `/messages/`, `/registry`, `/stats` kompatibel + menolak tool lintas domain
- RSS idle HTTP Rust: **7.5 MiB** (Python `skills` ~32 MiB)

## Dependensi

- Depends on: TASK-364 (Fase 0 selesai)
- Blocks: cutover Gelombang 1 (365-F), lalu Fase 2 Gelombang 2

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---------|--------|------|---------|
| 2026-12-29 | ACTIVE | Zed Agent | Task dibuat; 365-A (`skills`) selesai & terverifikasi |
| 2026-12-29 | ACTIVE | Zed Agent | 365-B (`knowledge`) selesai & parity-tested (5 test Rust + 72 test gabungan lulus) |
| 2026-12-29 | ACTIVE | Zed Agent | 365-C (`memory`) selesai & parity-tested (4 test Rust + 52 test gabungan lulus); 24/52 tool selesai |
| 2026-12-30 | ACTIVE | Zed Agent | 365-D (`bridge`) selesai & parity-tested (4 test Rust + 19 test gabungan lulus); 41/52 tool selesai; RSS idle 8.25 MiB |
| 2026-12-30 | ACTIVE | Zed Agent | 365-E (`orchestrator`) selesai & parity-tested (52/52 tool); 365-F cutover lima modul Rust, RSS 43.62 MiB, health 11/11, parity 19/19, rollback wave tervalidasi |
| 2026-12-30 | ✅ COMPLETED | Zed Agent | `make rust-lint` + `make rust-test` hijau; task dipindahkan ke `tasks/02_completed/` dan sinkronisasi PRD 41 + `tasks_manifest.json` |