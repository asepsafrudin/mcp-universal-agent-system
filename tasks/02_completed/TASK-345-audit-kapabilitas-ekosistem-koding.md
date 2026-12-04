# TASK-345: Audit Kapabilitas Ekosistem Koding MCP & Rencana Fase Implementasi

**Dibuat:** 2026-12-03
**Status:** SELESAI — lingkup Fase 0–5 + susulan isolasi `WORKSPACE_ROOT` terverifikasi (3 Des 2026). Ditutup ke `tasks/02_completed/` atas keputusan pemilik; sisa utang dialihkan ke **TASK-346** (uji terkarantina & cakupan) dan **TASK-148** (perluasan typecheck).
**Priority:** HIGH (integritas klaim "MCP bisa koding" + keamanan eksekusi)
**Assignee:** Cline (audit & usulan) + aseps (keputusan go-ahead per fase)
**Terkait:** TASK-314 (pensiun `core/mcp-unified`), TASK-333 (capability guard), `docs/02-architecture/17-lineage-modular-mcp-vs-kimi.md`, `docs/09-proposals/25-rencana-konsolidasi-repo-dan-single-source-of-truth.md`

---

## 1. Latar & tujuan

Permintaan pemilik: *"cek kemampuan ekosistem koding pada arsitektur mcp/"*. Audit dijalankan
read-only pada 3 Desember 2026 terhadap `servers/`, `core/shared/`, `tests/`, `Makefile`,
`.mcp.json`, `config/*.json`, `.commandcode/hooks/`, dan `.github/workflows/`.

Task ini **mendokumentasikan temuan + rekomendasi + rencana fase implementasi** agar tidak
hilang sebagai percakapan. Task ini bukan izin implementasi: sesi baru wajib meminta
go-ahead per fase (norma `AGENTS.md`: rencana → setujui → fase bernomor).

**Pertanyaan yang dijawab:** sejauh mana ekosistem MCP ini benar-benar mampu menopang
siklus kerja koding (baca → ubah → uji → lint → commit), dan di mana batasnya?

---

## 2. Metode & bukti audit (dapat direproduksi)

| Aspek | Perintah | Hasil faktual |
|---|---|---|
| Branch & higiene | `git status -sb` | `main...origin/main [ahead 284]`; **58 M + 69 ??** |
| Inventaris tool riil | introspeksi `tool_registry` per server (subprocess) | **113 tool / 11 server**, identik dengan `expected_tools` manifest |
| Bridge ekstra | `grep -c '@mcp.tool' servers/bridge/{github,supabase}_server.py` | 15 + 10 tool → total **138 tool / 13 server** di `.mcp.json` |
| Skala kode | `find servers core/shared -name '*.py' \| wc -l` | **866 berkas / 45.133 baris** |
| Lint + secret | `make lint` | secret-scan 2.959 berkas, **0 temuan baru** (10 utang baseline); `ruff 0.15.6` → *All checks passed!* |
| Unit test | `pytest shared/tests servers -q` | **716 passed, 1 skipped** (32,25s) |
| Test layanan | `pytest services/satria-mcp/tests -q`, `pytest workspace/satria-bot/scripts/test_*.py` | **32 passed** (31,84s); **71 passed** (5,08s) → total suite **819 passed, 1 skipped** |
| Kontrak MCP | `make contract-check` | **22 passed** (11 server × stdio/HTTP) |
| Hooks agen | `make hooks-check` | **17 lulus, 0 gagal** |
| Gate murah lain | `make tasks-check`, `docs-drift-check`, `agents-rules-check`, `storage-audit` | 3 / 5 / 0 error / hanya INFO |
| Runtime | `python3 scripts/ops/mcp_servers.py status`, `ss -ltnp` | **1/11 healthy** (core:8002); listener: 8002, 5433, 11434 |
| Koleksi test root | `pytest shared/tests servers tests --collect-only -q` | **1.084 terkumpul, 40 error koleksi** |

**Batasan audit (jujur):** `make gate` penuh **tidak** dijalankan (menyentuh DB/daemon:
`test-uu23-parity`, `test-pgvector-retrieval`, `test-bagian-i`, `sikerja-check`,
`dual-audit-check`, `global-rules-check`, `copilot-skills-check`). `make start` sengaja tidak
dijalankan (state-changing). Semua angka di atas adalah hasil eksekusi nyata, bukan estimasi.

## 3. Peta kapabilitas yang TERBUKTI ada (kekuatan yang harus dijaga)

| Lapis | Bukti kode/berkas | Catatan |
|---|---|---|
| **L1 Primitif FS & shell** | `servers/core/tools/{file_read,file_write,file_ops,file_list,shell,path_security}.py` (12 tool) | `run_shell` tanpa shell, kebijakan per-binary, `run_exec_guarded`, `MAX_COMMAND_LEN=1024`, timeout 10s |
| **L2 Memori & RAG** | `servers/memory/tools/*` (12), `servers/knowledge/tools/*` (5) | pgvector LTM + SQLite, `db_select` read-only, namespace zero-leakage |
| **L3 Procedural memory** | `servers/skills/tools/*` (7); `.agents/skills/**` (**48 skill**); `skills/registry/*.yaml` (3) | termasuk 11 skill koding ECC + `tool-implementer-standards` |
| **L4 Dokumen/Office** | `servers/office/tools/*` (26) | verifikasi deterministik: `docx_inspect`, `docx_diff`, `pdf_geometry`, `verify_slide_numbers`, `validate_slide_density` |
| **L5 Triage & orkestrasi** | `servers/decision/*` (6), `servers/orchestrator/tools/*` (5) | decision = TF-IDF + LogisticRegression deterministik |
| **L6 QA gate berlapis** | `Makefile` (275 baris, ~30 target; `gate` = 13 gate), `servers/tests/test_contract_{stdio,http}_matrix.py`, `.commandcode/hooks/*` (7 hook), `.github/workflows/ci.yml` | umpan balik koding otomatis: `test_on_edit.py` jalankan `ruff check` + test terdekat (exit 2 → feedback model) |
| **L7 Tata kelola** | `servers/identity_rbac.py`, `servers/capability_guard.py` (fail-closed), `servers/security_primitives.py`, `scripts/ops/audit_data_ownership.py` | token MCP kosong ⇒ paksa bind loopback; email kosong/`{{...}}` ⇒ capability kosong |

**Kesimpulan lapis:** ekosistem kuat pada *guard, kontrak, dan dokumentasi mesin*; lemah pada
*eksekusi kode di dalam MCP*.

---

## 4. Temuan (G1–G12) — bukti file:line

| # | Sev | Temuan | Bukti |
|---|:--:|---|---|
| **G1** | 🔴 | **Tidak ada eksekusi koding di dalam MCP.** Suite modular tidak punya `run_tests`, `build_and_lint`, `edit_file_patch`, `git_write`, `dependency_install`. `write_file` = overwrite penuh (tanpa patch). | `servers/core/tools/shell.py:207-217` (`git` read-only, `python3` hanya `--version`) |
| **G2** | 🔴 | **Lane koding orchestrator mengimpor modul yang sudah dihapus.** `from execution.tools.test_runner_tools import run_tests` → `ModuleNotFoundError`. | `servers/orchestrator/workflows/tool_bindings.py:247`; `ls core/mcp-unified` → tidak ada |
| **G3** | 🔴 | **`MAFCodeAgent` tanpa backend tool.** `get_unified_stdio_tool` menunjuk `scripts/run_mcp_unified_stdio.py` (tidak ada) → fallback `core/mcp-unified/mcp_server.py` (tidak ada); yang ada hanya `scripts/ops/run_mcp_unified_stdio.py`. Profil `coding` hanya mengallow `memory_search, memory_save, query_db` (tanpa tool file/shell). | `core/agent-framework/mcp_registry.py:31-38, 98-100`; `code_agent.py:44-58` |
| **G4** | 🟠 | **`tests/` root tidak dijalankan `make test`** dan **40 modul gagal koleksi**; 18 di antaranya menunjuk monolit (`execution.*` / `core/mcp-unified`), termasuk `test_task166…171` (development tools). | `Makefile:test`; `pytest --collect-only` |
| **G5** | 🟠 | **Serena (symbol intelligence) tidak aktif & klaim skill melenceng.** Tidak ada entri di `.mcp.json`/`config/global`, tidak listen di 8200, dan **8200 tidak terdaftar** di `config/port-registry.json` padahal SKILL menyatakan "terdaftar". | `grep 8200 config/*.json` → kosong; `.agents/skills/serena-orchestrator-manager/SKILL.md` |
| **G6** | 🟠 | **Gate tanpa type-check & tanpa ambang coverage.** `mypy 1.19.1` + `pyrightconfig.json` + `pyrefly.toml` ada tetapi tak dipakai; skill `ecc-tdd-workflow` menuntut 80% coverage, Makefile tanpa `--cov/--fail-under`. | `Makefile` (0 kecocokan `cov`), `pyproject`/config tipe |
| **G7** | 🟠 | **Dead code berbahaya:** `run_sandbox_command` memakai `shell=True` dengan blacklist 4 pola (`rm -rf`, `mkfs`, `dd if=`, fork bomb) — guard jauh lebih lemah dari `core/tools/shell.py`. Tidak diekspos sebagai tool, tetapi siap meledak bila dihidupkan. | `servers/orchestrator/workflows/tool_bindings.py:203-230` |
| **G8** | 🟡 | **Drift dokumen pengembangan:** masih memerintahkan `cd /home/aseps/MCP/mcp-unified; python mcp_server.py --port 8080` (monolit pensiun). | `docs/03-development/03-testing-strategy.md:15-20` |
| **G9** | 🟡 | **Cakupan lint terbatas:** hanya `shared/ servers/ MODULAR_SCRIPTS`; tree legacy `scripts/` tidak dilint (diakui di komentar). | `Makefile:16` |
| **G10** | 🟡 | **Runtime idle:** 10/11 server down (by design, runner on-demand) ⇒ 101 tool non-core tidak siap sampai dijalankan. | `mcp_servers.py status` |
| **G11** | 🟡 | **Working tree belum bersih:** ahead 284, 58 M + 69 ?? — melanggar DoD `.clinerules` §5 dan mempersulit audit berikutnya. | `git status -sb` |
| **G12** | 🟡 | **`fullstack_graph.py` masih stub** (diakui dokumentasi). | `docs/02-architecture/17-lineage-modular-mcp-vs-kimi.md:62` |

---

## 5. Rekomendasi berprioritas

**P0 — tutup lubang eksekusi (agar "MCP bisa koding" bukan ilusi)**
1. Tool dev ber-guard kuat di core (**bukan** `shell=True`): `run_tests`, `run_lint`, `apply_patch`, `git_status/commit`.
2. Repoint/hapus binding `execution.tools.*` di workflow orchestrator (G2).
3. Perbaiki `DynamicMCPRegistry`: path yang benar + profil `coding` diberi tool file/shell (G3).

**P1 — jadikan gate menutup seluruh repo**
4. Karantina 40 modul uji orphan; masukkan `tests/` (atau `make test-legacy`) ke gate.
5. Tambah `make typecheck` (mypy pada `servers/ core/shared/`) + `--cov-fail-under` untuk subset modular.
6. Jalankan `ci.yml` sekali di GitHub dan simpan bukti (status file: "never executed").

**P2 — rapikan drift**
7. Daftarkan Serena pool `8200-8220` ke `config/port-registry.json` **atau** koreksi klaim SKILL.
8. Segarkan `docs/03-development/03-testing-strategy.md`.
9. Hapus/karantina `run_sandbox_command` (G7).
10. Bereskan working tree dengan commit atomik (G11).

---

## 6. Rencana fase implementasi (TDD, chunk < 300 baris diff per fase)

> Aturan main tiap fase: (a) tulis test RED dulu, (b) implementasi GREEN, (c) jalankan
> verifikasi yang tercantum, (d) baru lanjut fase berikutnya **setelah pemilik menyetujui**.

### Fase 0 — Dokumentasi & baseline ✅ SELESAI
- Deliverable: berkas task ini (temuan, bukti, rekomendasi, rencana fase).
- Exit criteria: seluruh angka dibuktikan perintah nyata; tidak ada perubahan kode.

### Fase 1 — Kontrak tool dev (dokumen + test RED, tanpa kode produksi) ✅ SELESAI
- **Berkas:** `docs/02-architecture/26-kontrak-tool-dev-mcp.md` (baru), `servers/tests/test_dev_tools_contract.py` (baru, RED).
- **Isi kontrak:** nama tool, skema parameter, kode error (`TESTS_NOT_CONFIGURED`, `SANDBOX_TIMEOUT`, `PATCH_CONTEXT_MISMATCH`, `PATH_NOT_ALLOWED`, `SECRET_PATH`), batas output, audit log, matriks kapabilitas RBAC.
- **Exit criteria:** `pytest servers/tests/test_dev_tools_contract.py` **gagal** karena tool belum ada (bukti RED); dokumen kontrak ditautkan dari `docs/README.md`.
- **Est.:** 2 berkas, ±220 baris.

### Fase 2 — `run_tests` + `run_lint` (P0 inti) ✅ SELESAI
- **Berkas:** `servers/core/tools/dev_tasks.py` (baru), `servers/core/main.py` (`TOOL_MODULES`), `config/modular-servers.json` (`core.expected_tools` 12 → 14), `servers/tests/test_dev_tools.py` (baru).
- **Guard wajib:** argv list (tanpa shell), allowlist runner (`pytest`, `ruff`, `npm test`), `cwd` di dalam `WORKSPACE_ROOT`, env minimal (`PATH`, `PYTHONPATH`, tanpa secret), timeout ≤ 300s + `killpg`, cap output 1 MB, tolak `config/env/**` & `.env*`, tulis ringkasan ke `logs/devtools-audit.log`.
- **Exit criteria:** `pytest servers/tests/test_dev_tools.py` hijau; `make contract-check` hijau (tetap 22 test — jumlah tool divalidasi lewat `tools/list` = `expected_tools`); `test_modular_manifest.py` hijau; `make dev-smoke` melaporkan `core 14/14`.
- **Est.:** 4 berkas, ±280 baris.

### Fase 3 — `apply_patch` + `git_status`/`git_commit` ✅ SELESAI
- **Berkas:** `servers/core/tools/dev_tasks.py` (lanjut), `servers/core/main.py`, `config/modular-servers.json` (→ 17), `servers/tests/test_dev_tools.py` (lanjut).
- **Aturan `apply_patch`:** unified diff, **dry-run default**, fail-closed bila konteks tidak cocok/hunk ambigu, tolak path di luar scope WRITE, tolak berkas secret, laporkan `files_changed`.
- **Aturan `git_commit`:** hanya `add` + `commit` (tanpa `push`), path whitelist di dalam workspace, tolak `config/env`, wajib format `tipe(area): ringkasan`, `--no-verify` **dilarang**.
- **Exit criteria:** test patch konflik → ditolak tanpa menulis; commit uji di repo tmp (fixture) → `git log -1` sesuai format.
- **Est.:** 4 berkas, ±300 baris (dipecah 3a patch / 3b git bila melebihi).

### Fase 4 — Reparasi jalur agen (G2, G3, G7) ✅ SELESAI
- **Berkas:** `core/agent-framework/mcp_registry.py`, `servers/orchestrator/workflows/tool_bindings.py`, `tests/test_agent_framework_registry.py` (baru).
- **Aksi:** arahkan registry ke `servers.stdio_runner <domain>` (atau `scripts/ops/run_mcp_unified_stdio.py` bila memang dipilih), lengkapi profil `coding` (`read_file, write_file, grep_files, list_dir, run_shell, run_tests`), hapus binding `execution.*`, hapus/quarantine `run_sandbox_command`.
- **Gate anti-regresi:** `grep -rn 'execution\.tools\|core/mcp-unified' servers/ core/agent-framework/` → **0 hasil**.
- **Exit criteria:** test baru hijau (mock `MCPStdioTool`, tanpa meluncurkan proses); grep gate bersih.
- **Est.:** 3 berkas, ±180 baris.

### Fase 5 — Higiene gate & dokumen (P1/P2) ✅ SELESAI (dengan penyimpangan tercatat)
- **Berkas:** `tests/legacy_monolith/` (pindah 18 berkas + `pytest.importorskip`), `Makefile` (target `test-legacy` non-blokir, `typecheck`, `coverage`), `docs/03-development/03-testing-strategy.md`, `config/port-registry.json` **atau** `.agents/skills/serena-orchestrator-manager/SKILL.md`.
- **Exit criteria:** `pytest --collect-only` → **0 error** (18 berkas di-skip eksplisit); `make gate` tetap exit 0; `make typecheck` tersedia dan hijau pada `servers/ core/shared/`.
- **Est.:** 5+ berkas, dipecah 5a (karantina), 5b (gate baru), 5c (dokumen/port).

---

## 7. Acceptance Criteria

- [x] (Wajib) Setiap fase memakai siklus RED → GREEN dengan bukti output pytest asli.
- [x] (Wajib) Setiap fase < 300 baris diff dan ≤ 5 berkas; bila melebihi, dipecah ke sub-fase (3a/3b).
- [x] (Wajib) Tidak ada `shell=True` pada tool baru; eksekusi via argv + `run_exec_guarded`.
- [x] (Wajib) `expected_tools` manifest + `test_modular_manifest.py` + `contract-check` + `dev-smoke` diperbarui serentak saat menambah tool.
- [x] (Wajib) Setelah perubahan: `make lint`, `make test`, `make contract-check`, `make tasks-check` hijau (bukti ditempel di Log Perubahan).
- [x] (Wajib) Tidak ada berkas keluaran/biner baru di `servers/`/`scripts/`; laporan ke `storage/reports/`, log ke `logs/`.
- [x] (Wajib) Commit atomik `tipe(area): ringkasan` per fase (Bahasa Indonesia), tanpa `sudo`, tanpa operasi Git destruktif.

## 8. Subtasks

- [x] 345-A: Audit read-only + kumpulkan bukti perintah (Fase 0)
- [x] 345-B: Tulis kontrak tool dev + test RED (Fase 1)
- [x] 345-C: Implementasi `run_tests` & `run_lint` ber-guard (Fase 2)
- [x] 345-D: Implementasi `apply_patch` (dry-run default) (Fase 3a)
- [x] 345-E: Implementasi `git_status`/`git_commit` terkendali (Fase 3b)
- [x] 345-F: Reparasi `mcp_registry` + workflow orchestrator + buang `run_sandbox_command` (Fase 4)
- [x] 345-G: Karantina 40 modul uji legacy + target `typecheck`/`coverage` + segarkan dokumen & port registry (Fase 5)

## 8b. Penyimpangan Fase 5 dari rencana & sisa utang

**Penyimpangan (disengaja, dengan alasan):**
- Karantina memakai `tests/legacy_quarantine.json` + `tests/conftest.py` (`collect_ignore`), **bukan** memindahkan 18 berkas ke `tests/legacy_monolith/`. Angka riil 40 berkas (31 monolit, 8 bentrok namespace `core`, 1 dependensi opsional), bukan 18. Berkas tetap bisa dijalankan eksplisit; entri dijaga `servers/tests/test_legacy_quarantine.py`.
- `make typecheck` **hanya** mencakup 6 modul inti (`TYPECHECK_FILES`), bukan seluruh `servers/` + `core/shared/`: saat diukur seluruhnya ada ±231 temuan mypy di 53 berkas (utang lama). Exit criteria awal "hijau pada servers/ core/shared/" **tidak tercapai**.
- G5 Serena: klaim di SKILL dikoreksi (port `8200–8220` belum terdaftar); `config/port-registry.json` **tidak diubah** karena berkas itu memuat modifikasi sesi lain yang belum di-commit.

**Sisa utang (usulan task lanjutan, belum dikerjakan):**
- Migrasi/hapus 31 tes `monolith_retired`; pasang `paddleocr` bila dibutuhkan.
- Perluas `TYPECHECK_FILES` bertahap sampai ±231 temuan nol.
- Daftarkan pool Serena `8200–8220` ke `port-registry.json` bila Serena akan dihidupkan (G5).
- G9 (cakupan lint `scripts/`), G10 (runtime 10/11 server idle), G11 (working tree 127 entri), G12 (`fullstack_graph.py` stub) tidak ditangani di TASK ini.
- `make gate` penuh (DB/daemon) dan `ci.yml` GitHub belum pernah dijalankan pada sesi ini.

## 8c. Susulan pasca-verifikasi: isolasi `WORKSPACE_ROOT` (3 Des 2026)

Temuan verifikasi independen: `servers/core/tools/shell.py` menyalin `WORKSPACE_ROOT`
*by value* saat import, sehingga modul yang pertama kali diimpor **di dalam jendela patch**
fixture `test_dev_tools.dev_env` mengunci root `/tmp/pytest-*` secara permanen. Akibatnya
`servers/tests/test_agent_framework_registry.py` gagal bila berkas tes dieksekusi berurutan
(`test_dev_tools` → `registry`); `make test` hanya hijau karena urutan alfabetis kebetulan aman.
Ini kelas *test pollution* yang membuat gate rapuh terhadap reorder/paralelisasi.

**Perbaikan (sumber, bukan test):**
- `servers/core/tools/shell.py`: `WORKSPACE_ROOT` tidak lagi diimpor *by value*; kini dipakai
  `_workspace_root()` yang membaca `security_primitives.WORKSPACE_ROOT` saat pemanggilan,
  plus `__getattr__` PEP 562 agar atribut kompatibilitas `shell.WORKSPACE_ROOT` tetap hidup
  dan selalu mutakhir.
- `servers/tests/test_workspace_root_binding.py` (baru, 3 tes): anti-snapshot
  (`"WORKSPACE_ROOT" not in vars(shell)`), binding dinamis, dan `pwd` mengikuti root lalu
  pulih setelah patch dilepas.

**Bukti:**
```
RED    pytest servers/tests/test_workspace_root_binding.py            → 3 failed
GREEN  pytest servers/tests/test_workspace_root_binding.py            → 3 passed
Urutan yang dulu gagal:                                               → 58 passed
       pytest servers/tests/test_dev_tools.py servers/tests/test_agent_framework_registry.py
Kompatibilitas security suite (memakai shell.WORKSPACE_ROOT)          → 113 passed
Gate: make lint OK · make typecheck OK (6 file) · make contract-check 22 passed
      pytest shared/tests servers                                     → 787 passed, 1 skipped
```

## 9. Dependensi

- Depends on: **TASK-314** (pensiun `core/mcp-unified` — sumber G2/G3/G4).
- Blocks: setiap klaim baru bahwa "MCP dapat menjalankan siklus koding mandiri" (dokumentasi/penawaran ke pengguna).
- Terkait: **TASK-333** (capability guard — tool baru wajib masuk `TOOL_REQUIRED_CAPABILITY` bila menyentuh aset internal), **TASK-153** (CI self-validation gate), **TASK-148** (type hints/ruff strict), **TASK-149** (sandbox path hardening).

## 10. Risiko & mitigasi

| Risiko | Mitigasi |
|---|---|
| Tool `run_tests`/`apply_patch` menjadi jalan eksekusi kode arbitrer (RCE) | argv tanpa shell, allowlist runner, `cwd` terkunci, env minimal, tolak secret path, timeout + killpg, audit log, capability RBAC |
| Perubahan `expected_tools` memecah kontrak & `dev-smoke` | perbarui manifest + test + kontrak dalam satu commit; jalankan `make contract-check` & `make dev-smoke` |
| Karantina 40 test menyembunyikan bug nyata | karantina **eksplisit** via `pytest.importorskip` + daftar di task; bukan `--ignore` global; review tiap berkas sebelum pindah |
| `make gate` penuh menyentuh DB/daemon saat verifikasi | verifikasi fase memakai subset deterministik; `make gate` penuh dijalankan pemilik di jendela pemeliharaan |
| Diff melebihi 300 baris → context exhaustion | chunking 3a/3b, satu fase per sesi, commit per fase |

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---------|--------|------|---------|
| 2026-12-03 | BACKLOG | Cline | Task dibuat dari audit read-only; Fase 0 SELESAI; Fase 1–5 menunggu go-ahead |
| 2026-12-03 | FASE 1 | Antigravity | Kontrak `docs/02-architecture/26-kontrak-tool-dev-mcp.md` + tautan `docs/README.md` & `docs/02-architecture/README.md` + `servers/tests/test_dev_tools_contract.py` selesai. Bukti RED: `pytest servers/tests/test_dev_tools_contract.py --runxfail` → `4 failed, 3 passed`; suite hijau: `make lint` (0 temuan baru, ruff OK), `make test` (`719 passed, 1 skipped, 4 xfailed` + `32 passed` + `71 passed`), `make contract-check` (`22 passed`), `make tasks-check` (`3 passed`), `make docs-drift-check` (`5 passed`). |
| 2026-12-03 | FASE 2 | Antigravity | Implementasi `run_tests` & `run_lint` tanpa shell (`run_exec_guarded`) di `servers/core/tools/dev_tasks.py`, RBAC `TOOL_REQUIRED_CAPABILITY` (`admin_system`) di `servers/core/main.py`, `core.expected_tools` `12 → 14` di `config/modular-servers.json` & `docs/generated/mcp-stack.md` (commit `bf2366b`, 2a), serta 27 tes keamanan/audit/RBAC di `servers/tests/test_dev_tools.py` + sinkronisasi `test_stdio_runner.py` (2b). Bukti GREEN: `make lint` (0 temuan baru, ruff OK), `make test` (`748 passed, 1 skipped, 2 xfailed` + `32 passed` + `71 passed`), `make contract-check` (`22 passed`), `make dev-smoke` (`core OK 14/14`, `memory OK 12/12`), `make docs-drift-check` (`5 passed`), `make storage-audit` (`0 error`). |
| 2026-12-03 | FASE 4 | Antigravity | Reparasi G2/G3/G7 (`core` commit `ef1e9c0`, root commit `b60d8e2`): `DynamicMCPRegistry` diarahkan ke `servers.stdio_runner <domain>` + profil `coding` dilengkapi tool file/shell/`run_tests`/`run_lint`; `tool_bindings.py` bebas `shell=True` (`run_sandbox_command` didelegasikan ke `_run_shell_impl`, `run_tests` ke `RunTestsTool`, guard path ke `resolve_safe_path`); rujukan monolit dibersihkan di `servers/README.md` & test MAF. Bukti RED: `pytest servers/tests/test_agent_framework_registry.py` → `7 failed`; bukti GREEN: `make lint` OK, `make test` (`755 passed, 1 skipped, 2 xfailed` + `32 passed` + `71 passed`), `make contract-check` (`22 passed`), `test_maf_core.py` & `test_maf_advanced.py` lulus, `grep -rn 'execution\.tools\|core/mcp-unified' servers/ core/agent-framework/` → `0 hasil`. |
| 2026-12-03 | FASE 3 | Antigravity | Fase 3a (`683c37b`): `apply_patch` (`dry_run=True` default, parser hunk anti quoted-escape/symlink/mode `120000`/binary, `git apply --git-dir=/dev/null` atomik) + `core` `14 → 15`. Fase 3b (`4adf98c9`): `git_status` & `git_commit` (`paths` eksplisit `1..50`, tolak wildcard/`--no-verify`/`SECRET_PATH`, pre-commit hook terbukti tetap dieksekusi) + `core` `15 → 17` + seluruh `xfail` kontrak dibuka. Bukti GREEN: `make lint` OK, `make test` (`781 passed, 1 skipped, 0 xfailed` + `32 passed` + `71 passed` = total `884 passed`), `make contract-check` (`22 passed`), `make dev-smoke` (`core OK 17/17`, `memory OK 12/12`), `make docs-drift-check` (`5 passed`), `make storage-audit` (`0 error`). |
| 2026-12-03 | FASE 5 | Antigravity | 5a `090d2f7b` karantina 40 tes (JSON + conftest + penjaga); 5b `799ecce1` target `typecheck`/`coverage`/`test-legacy` (+ `typecheck` masuk `gate`); 5c `470f7b85` dokumen testing + koreksi klaim Serena. Bukti: `pytest shared/tests servers tests --collect-only` → `1152 collected, 0 error` (sebelumnya 40 error); `make typecheck` → `no issues found in 6 source files`; `make coverage` → `80,32%` (min 75%); `make test-legacy` → monolit `0/31`, bentrok namespace `8/8`, opsional `0/1` (informatif); `make lint`, `make test`, `make contract-check`, `make dev-smoke` (`core 17/17`), `make tasks-check`, `make docs-drift-check`, `make agents-rules-check`, `make copilot-skills-check` hijau. |
| 2026-12-03 | SELESAI | Cline | Ditutup ke `tasks/02_completed/` atas keputusan pemilik setelah verifikasi independen (12 commit Fase 1–5 + 1 commit susulan `2eab6a49`). Sisa utang dialihkan: uji terkarantina & cakupan → **TASK-346**, perluasan typecheck → **TASK-148**, CI belum pernah jalan → **TASK-153**, pool Serena `8200–8220` tetap tercatat sebagai utang terbuka di §8b. |
| 2026-12-03 | SUSULAN | Cline | Verifikasi independen menemukan 1 defek laten: `shell.WORKSPACE_ROOT` snapshot membuat `test_agent_framework_registry.py` gagal bila `test_dev_tools.py` dieksekusi lebih dulu. Diperbaiki di sumber (`_workspace_root()` + `__getattr__` PEP 562) dan dijaga `servers/tests/test_workspace_root_binding.py` (3 tes). Bukti: RED 3 failed → GREEN 3 passed; urutan yang dulu gagal 58 passed; security suite 113 passed; `make lint`/`make typecheck` OK; `make contract-check` 22 passed; suite penuh **787 passed, 1 skipped**. Detail: §8c. |



