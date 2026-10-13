# TASK-171: Tool `edit_file_patch` (apply-diff/search-replace non-destruktif)

**Dibuat:** 2026-10-12
**Status:** COMPLETED ✅
**Priority:** MEDIUM
**Assignee:** TBD
**Parent Epic:** [TASK-164](./TASK-164-fullstack-agentic-coding-readiness-epic.md)

---

## Deskripsi

Saat ini satu-satunya cara mengubah berkas adalah `write_file` (tulis ulang penuh), yang berisiko menghapus konten secara tak sengaja dan memboroskan token untuk perubahan kecil. Loop fullstack yang rapi butuh tool edit bedah: **apply unified-diff** dan **search-replace** yang aman, atomik, dan menolak bila pencocokan ambigu.

## Dampak

- ❌ Edit kecil memerlukan penulisan ulang seluruh berkas → rawan kesalahan & mahal.
- ❌ Tidak ada cara menerapkan patch hasil review/diff.

## Acceptance Criteria

- [x] Tool `edit_file_patch` terdaftar (`@registry.register(category="code")`), ter-expose ke MCP.
- [x] Mendukung dua mode:
  - **`diff`**: menerapkan unified diff (via `git apply`).
  - **`search_replace`**: mengganti `old_string` → `new_string`, **wajib unik** (tolak bila >1 kecocokan kecuali `replace_all=true`).
- [x] Penulisan **atomik** (temp file + rename); line-ending (LF/CRLF) dipertahankan (baca/tulis dengan `newline=""`).
- [x] Tolak bila berkas berubah di disk setelah dibaca (deteksi via hash) — via parameter `expected_sha256`.
- [x] Path divalidasi di dalam `WORKSPACE_ROOT` + tolak root-spill (deviasi: lebih luas dari `ALLOWED_DIRECTORIES` write-list).
- [x] Mengembalikan ringkasan + jumlah penggantian (`replacements`).
- [x] Unit test: mode diff, search-replace, ambigu, replace_all, no-match, tolak luar workspace, tolak root, guard hash (9/9).

## Catatan Implementasi (deviasi jujur)

- Deteksi perubahan eksternal (hash) **sudah ada** via `expected_sha256` (mengembalikan status `conflict` bila SHA-256 berkas di disk tak cocok).
- BOM dibaca apa adanya (utf-8); belum ada penanganan BOM khusus.
- `diff` mengandalkan `git apply` (butuh target di dalam repo git workspace).

## Subtasks

- [x] 171-A: Rancang kontrak (input: `path`, `mode`, `diff`|`old_string`/`new_string`, `replace_all`).
- [x] 171-B: Implementasi apply-diff & search-replace (atomik, preservasi line-ending).
- [x] 171-C: Guard perubahan eksternal (hash) via `expected_sha256`; validasi allowlist selesai.
- [x] 171-D: Registrasi (auto-discovery) + dokumentasi (docstring).
- [x] 171-E: Test unit & integrasi.

## Dependensi

- Depends on: None
- Related: TASK-139 (sandbox tool path arbitrer), TASK-149
- Blocks: None (peningkatan ergonomi; bukan blocker kritis)

## Risiko & Mitigasi

| Risiko | Mitigasi |
|--------|----------|
| Patch diterapkan ke konteks salah | Tolak bila konteks diff tidak cocok persis; tidak ada fuzzing agresif |
| Mengganti lebih dari yang dimau | Mode `search_replace` default unik; `replace_all` wajib eksplisit |

## Catatan untuk Agent

- Referensi pola tool: `core/mcp-unified/execution/tools/file_tools.py`, `tools/file/ops.py`.
- Jaga konsistensi dengan kapabilitas edit berkas Command Code (tulis wajib atomik & baca-dulu).

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---------|--------|------|---------|
| 2026-10-12 | BACKLOG | Command Code Agent | Task dibuat dari audit Epic TASK-164 (temuan G6) |
| 2026-10-12 | COMPLETED | Command Code Agent | Implementasi `execution/tools/edit_tools.py` (`edit_file_patch`): search_replace (unik/replace_all) + diff (git apply), tulis atomik. 7/7 test pass, ruff clean, tool terdaftar. Item tertunda (hash anti-race) dicatat. Bukti: `tasks/05_status_reports/TASK-171-status.md` |
| 2026-10-13 | COMPLETED | Command Code Agent | Guard anti-race hash via `expected_sha256` (status `conflict` bila tak cocok); 9/9 test pass. |
