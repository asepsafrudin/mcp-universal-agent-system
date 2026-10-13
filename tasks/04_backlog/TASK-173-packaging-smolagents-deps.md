# TASK-173: Packaging `smolagents`/`langgraph`/`langchain` ke Requirements & Manifest

**Dibuat:** 2026-10-12
**Status:** BACKLOG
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

- [ ] `smolagents`, `langgraph`, `langchain` (+ paket pendukung yang benar-benar diimpor) tercatat & di-**pin** di `core/mcp-unified/requirements.txt` (atau `requirements-ci.txt` bila memang dipisah).
- [ ] Versi pin sesuai yang terbukti jalan di `.venv` saat ini.
- [ ] Smoke test: buat venv sementara → instal dari requirements → `import smolagents, langgraph, langchain` berhasil.
- [ ] Selaraskan dengan `requirements-ci.txt` & manifest paket bila ada (mis. `pyproject.toml`/`setup`).
- [ ] Dokumentasikan cara instalasi reproducible (tanpa `sudo`).

## Subtasks

- [ ] 173-A: Inventarisasi semua modul pihak ketiga yang diimpor workflow/IDE router.
- [ ] 173-B: Pin versi + tambah ke berkas requirements yang tepat.
- [ ] 173-C: Jalankan smoke test instalasi bersih di venv sementara.
- [ ] 173-D: Sinkronkan dokumentasi instalasi.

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
