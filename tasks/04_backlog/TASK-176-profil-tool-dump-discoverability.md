# TASK-176: Perluas Profil `tool_dump` (Discoverability Tool Coding via MCP)

**Dibuat:** 2026-10-12
**Status:** BACKLOG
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

- [ ] Tambah profil khusus, mis. `fullstack`/`coding`, berisi tool inti loop fullstack (filesystem, `code_agent_execute`, `run_tests`, `dependency_install`, `build_and_lint`, `git_write`, `edit_file_patch`, `run_ide_agent`, symbol/analysis).
- [ ] Profil `ide-core` ditinjau: tambahkan tool coding esensial minimal (tanpa membanjiri konteks).
- [ ] Dokumentasi pemilihan profil (`ide-core` vs `full` vs `fullstack`) + cara set `MCP_TOOL_DUMP_PROFILE`.
- [ ] Verifikasi: dengan profil terpilih, klien MCP benar-benar melihat tool yang dijanjikan (bukti dari `list_tools`).
- [ ] Tidak mengubah perilaku default klien yang belum siap menerima dump besar (tetap opt-in).

## Subtasks

- [ ] 176-A: Inventarisasi `IDE_CORE_DUMP_TOOLS` dan tool coding yang saat ini tersembunyi.
- [ ] 176-B: Definisikan daftar profil `fullstack`/`coding`.
- [ ] 176-C: Implementasi pemilihan profil + dokumentasi.
- [ ] 176-D: Uji discoverability via MCP `list_tools` untuk tiap profil.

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
