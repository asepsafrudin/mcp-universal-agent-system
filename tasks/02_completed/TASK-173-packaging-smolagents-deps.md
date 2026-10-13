# TASK-173: Packaging `smolagents`/`langgraph`/`langchain` ke Requirements & Manifest

**Dibuat:** 2026-10-12
**Status:** COMPLETED ✅
**Priority:** MEDIUM
**Assignee:** TBD
**Parent Epic:** [TASK-164](./TASK-164-fullstack-agentic-coding-readiness-epic.md)

---

## Deskripsi

`smolagents` (v1.26.0) **terpasang** di `.venv` dan dipakai oleh `servers/orchestrator/workflows/fullstack_agents.py`, tetapi **tidak tercatat** di `core/mcp-unified/requirements.txt`. Hal serupa berlaku untuk `langgraph`/`langchain` yang dipakai `intelligence/ide_router.py` & `services/ai-orchestrator`. Ini adalah **packaging gap**: instalasi dari nol (CI, lingkungan baru, atau kontributor) tidak akan mereproduksi runtime yang diuji.

## Dampak

- ❌ `import` gagal di lingkungan bersih → tool/workflow tidak termuat (degradasi senyap via bootstrap).
- ❌ CI tidak dapat mereproduksi dependensi → hasil tak andal.

## Acceptance Criteria

- [x] `smolagents`, `langgraph`, `langchain` (+ `langchain-core`, `langchain-openai`) tercatat & di-**pin** di `core/mcp-unified/requirements.txt`.
- [x] Versi pin sesuai `.venv` yang terbukti jalan (smolagents 1.26.0, langgraph 1.2.9, langchain 1.3.11, langchain-core 1.5.2, langchain-openai 1.3.4).
- [x] Smoke test in-place: `import smolagents, langgraph, langchain` berhasil.
- [x] **Smoke test venv bersih dari nol** via `scripts/smoke_test_clean_venv.sh` (profil `agentic`): venv baru → install pin → versi cocok → import OK.
- [x] `requirements-ci.txt` ditinjau: **sengaja TIDAK** ditambahi (file itu "deliberately lightweight" untuk CI server modular; tak mengeksekusi workflow) — didokumentasikan.
- [x] Dokumentasi instalasi reproducible (tanpa `sudo`) di komentar berkas.

## Catatan Implementasi (deviasi jujur)

- Smoke test **venv bersih** dijalankan via skrip (`scripts/smoke_test_clean_venv.sh`, profil `agentic`): venv baru + install pin → versi persis & import OK. Profil `full` (torch/doctr) tersedia namun tidak dijalankan (berat/jaringan).
- Resolusi penuh `core/mcp-unified/requirements.txt` via `pip install --dry-run --ignore-installed` **lambat** (pip backtracking, `mcp>=1.0.0` belum di-pin) → tidak diselesaikan dalam uji ini; dicatat sebagai friksi (kandidat: pin `mcp`).
- `diff` mengandalkan `git apply` (butuh target di dalam repo git workspace) — tidak relevan di sini.

## Subtasks

- [x] 173-A: Inventarisasi semua modul pihak ketiga yang diimpor workflow/IDE router.
- [x] 173-B: Pin versi + tambah ke `core/mcp-unified/requirements.txt`.
- [x] 173-C: Smoke test instalasi bersih di venv sementara via `scripts/smoke_test_clean_venv.sh` (profil `agentic` lulus).
- [x] 173-D: Sinkronkan dokumentasi instalasi (komentar requirements).

## Dependensi

- Depends on: None
- Related: TASK-145 (CI/CD), TASK-172
- Blocks: TASK-172 (workflow butuh dependensi terpasang)

## Risiko & Mitigasi

| Risiko | Mitigasi |
|--------|----------|
| Konflik versi dengan dependensi lain | Uji resolusi di venv bersih sebelum commit; pin terkunci |
| Bobot image/CI naik | Pisahkan ke `requirements-fullstack.txt` bila perlu, tetap terdokumentasi |

## Catatan untuk Agent

- **Dilarang** `sudo pip install`; gunakan `/home/aseps/MCP/.venv/bin/pip`.
- Cek dulu apakah venv saat ini menghasilkan `pip freeze` yang bisa dijadikan rujukan pin.

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---------|--------|------|---------|
| 2026-10-12 | BACKLOG | Command Code Agent | Task dibuat dari audit Epic TASK-164 (temuan G8) |
| 2026-10-12 | COMPLETED | Command Code Agent | Pin smolagents/langgraph/langchain (+core/openai) di `core/mcp-unified/requirements.txt`; `requirements-ci.txt` sengaja dikecualikan (didokumentasikan). Bukti: `tasks/05_status_reports/TASK-173-status.md` |
| 2026-10-13 | COMPLETED | Command Code Agent | 173-C: smoke test venv bersih via `scripts/smoke_test_clean_venv.sh` (profil `agentic`) — venv baru + pin → versi persis & import OK. |
