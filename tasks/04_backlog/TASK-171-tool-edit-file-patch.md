# TASK-171: Tool `edit_file_patch` (apply-diff/search-replace non-destruktif)

**Dibuat:** 2026-10-12
**Status:** BACKLOG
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

- [ ] Tool `edit_file_patch` terdaftar (kategori `code`/`filesystem`), ter-expose ke MCP.
- [ ] Mendukung dua mode:
  - **`diff`**: menerapkan unified diff.
  - **`search_replace`**: mengganti `old_string` → `new_string`, **wajib unik** (tolak bila >1 kecocokan kecuali `replace_all=true`).
- [ ] Penulisan **atomik** (temp file + rename); mempertahankan BOM/encoding & line-ending (LF/CRLF) seperti berkas asal.
- [ ] Menolak bila berkas berubah di disk setelah dibaca (cegah timpa perubahan eksternal).
- [ ] Patuh `ALLOWED_DIRECTORIES` (tolak path di luar allowlist).
- [ ] Mengembalikan cuplikan hasil edit + jumlah baris berubah untuk verifikasi.
- [ ] Unit test: mode diff, mode search-replace, penolakan ambigu, preservasi encoding.

## Subtasks

- [ ] 171-A: Rancang kontrak (input: `path`, `mode`, `diff`|`old_string`/`new_string`, `replace_all`).
- [ ] 171-B: Implementasi apply-diff & search-replace (atomik, preservasi encoding).
- [ ] 171-C: Guard perubahan eksternal + validasi allowlist.
- [ ] 171-D: Registrasi bootstrap + dokumentasi.
- [ ] 171-E: Test unit & integrasi.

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
