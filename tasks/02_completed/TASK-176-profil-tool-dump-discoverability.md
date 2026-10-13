# TASK-176: Perluas Profil `tool_dump` (Discoverability Tool Coding via MCP)

**Dibuat:** 2026-10-12
**Status:** COMPLETED ✅
**Priority:** MEDIUM
**Assignee:** TBD
**Parent Epic:** [TASK-164](./TASK-164-fullstack-agentic-coding-readiness-epic.md)

---

## Deskripsi

`core/mcp-unified/execution/tool_dump.py` meng-advertise hanya **29 tool** pada profil default `ide-core`; ratusan tool lain (termasuk tool coding seperti `code_agent_execute`, `run_ide_agent`, symbol tools) hanya muncul bila `MCP_TOOL_DUMP_PROFILE=full`. Bagi klien MCP yang mengandalkan daftar tool untuk perencanaan, kapabilitas coding terlihat **tidak ada** — bertentangan dengan realita. Task ini memperbaiki profil agar tool coding ter-discover.

## Dampak

- ❌ Agent/klien MCP menyimpulkan hub tak punya tool coding padahal ada.
- ❌ Workflow fullstack (TASK-172) sulit dipakai bila toolnya tak ter-advertise.

## Acceptance Criteria

- [x] Profil baru `coding` (diakses via `MCP_TOOL_DUMP_PROFILE=fullstack|coding`) berisi tool inti fullstack (filesystem, `code_agent_execute`, `run_tests`, `dependency_install`, `build_and_lint`, `edit_file_patch`, `fullstack_run`, `run_ide_agent`, analysis/symbol, `registry_health`).
- [x] Profil `ide-core` **tidak diubah** (tetap ringkas, opt-in) — perilaku default terjaga.
- [x] Dokumentasi pemilihan profil ada di komentar `tool_dump.py` + docstring modul.
- [x] Verifikasi: `should_dump_tool`/`filter_dumped_tools` untuk profil coding (test).
- [x] Default tetap opt-in (tidak membanjiri klien yang belum siap).

## Catatan Implementasi (deviasi jujur)

- `git_write` (TASK-170) belum ada → tidak dimasukkan ke profil coding (akan ditambah saat TASK-170 selesai).
- `CODING_DUMP_TOOLS` masih daftar eksplisit (belum otomatis dari `registry_health`).

## Subtasks

- [x] 176-A: Inventarisasi `IDE_CORE_DUMP_TOOLS` & tool coding tersembunyi.
- [x] 176-B: Definisikan himpunan profil `coding`.
- [x] 176-C: Implementasi pemilihan profil + dokumentasi.
- [x] 176-D: Uji discoverability (`should_dump_tool`/`filter_dumped_tools`).

## Dependensi

- Depends on: TASK-174 (agar jumlah tool dapat diverifikasi terhadap registry nyata)
- Related: TASK-111 (meta-tool discovery SSE), TASK-172
- Blocks: Kebergunaan praktis TASK-172 bagi klien MCP

## Risiko & Mitigasi

| Risiko | Mitigasi |
|--------|----------|
| Dump besar membanjiri konteks LLM klien | Profil terpisah & opt-in; `ide-core` tetap ringkas |
| Tool dijanjikan tapi gagal dimuat | Gantungkan pada `registry_health` (TASK-174) — hanya advertise yang benar-benar ada |

## Catatan untuk Agent

- File target: `core/mcp-unified/execution/tool_dump.py`, `core/mcp-unified/mcp_server.py`, `mcp_server_sse.py`.
- Koordinasikan dengan TASK-174 agar profil = himpunan tool yang benar-benar terdaftar (bukan hardcode yang bisa drift).

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---------|--------|------|---------|
| 2026-10-12 | BACKLOG | Command Code Agent | Task dibuat dari audit Epic TASK-164 (temuan G11) |
| 2026-10-12 | COMPLETED | Command Code Agent | Tambah profil `coding` (`CODING_DUMP_TOOLS`) + pemilihan `fullstack`/`coding`; ide-core tetap. 7 test gabungan. Bukti: `tasks/05_status_reports/TASK-176-status.md` |
