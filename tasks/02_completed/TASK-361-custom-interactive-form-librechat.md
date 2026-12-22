# TASK-361: Implementasi Custom Interactive Form untuk LibreChat v0.8.9

**Dibuat:** 2026-12-21  
**Status:** COMPLETED  
**Priority:** MEDIUM  
**Assignee:** TBD  
**Terkait:** [`docs/09-proposals/35-custom-interactive-form-librechat.md`](../../docs/09-proposals/35-custom-interactive-form-librechat.md)

---

## Deskripsi

Mengimplementasikan modul **Custom Interactive Form** untuk LibreChat `v0.8.9` (`services/librechat` `:3080`) dan ekosistem Suite MCP (`satria-mcp`, `mcp-office`, `mcp-ula`) sesuai proposal v1.1 dengan pendekatan *Host–Slot / Extension First* (`client/src` tanpa menyentuh `packages/chat`, backend Express, maupun skema MongoDB).

Proposal telah memperoleh persetujuan implementasi dari pengguna pada 2026-12-21, namun eksekusinya ditunda ke backlog hingga dijadwalkan untuk dikerjakan.

## Acceptance Criteria

- [ ] Seluruh kriteria **AC-01 s.d. AC-17** pada `docs/09-proposals/35-custom-interactive-form-librechat.md` terpenuhi (termasuk Top-Level Row Hoisting, kompatibilitas `_mcp_`, state Jotai + Tree Reconciliation, Dual-Envelope Submission via `ask()` terisolasi, guard keamanan XSS/prototype-pollution/kuota, dan read-only view).
- [ ] Unit tests, component tests (`@testing-library/react`), dan integration/regression tests lulus.
- [ ] Build overlay `Dockerfile.satria-librechat` terpin `v0.8.9` sukses dan teruji di `:3080` tanpa merusak tool card standar, `ask_user_question`, MCP Apps, maupun `:::artifact`.
- [ ] `make gate` pada workspace MCP lulus.

## Subtasks

- [x] 361-0: Tahap 0 — Source Verification & Technical Integration Spec (selesai di proposal v1.1).
- [x] 361-A: Tahap 1 — Core Form Module (`client/src/components/InteractiveForm/`): `types.ts`, `schema.ts`, `adapter.ts`, `store.ts`, `FormProvider.tsx`, `FormValidator.ts`, `FormSubmission.ts`, `FormRenderer.tsx`, `InteractiveFormChip.tsx`, dan 8 komponen `fields/*` + unit/component tests (9 passed via Jest).
- [x] 361-B: Tahap 2 — Host–Slot Integration & Custom Dist Build (`services/librechat`): integrasi tipis pada `ContentParts.tsx` dan `Part.tsx`, pinning image `v0.8.9`, dan multi-stage `Dockerfile.satria-librechat` (`satria-librechat-web:v0.8.9-interactive-form` terbuild & aktif di `:3080`).
- [x] 361-C: Tahap 3 — Helper Pydantic MCP (`shared/interactive_form.py`) & pilot `display_interactive_form` di `servers/office/tools/interactive_form_tools.py` (9 passed via pytest).
- [x] 361-D: Tahap 4 — End-to-End QA interaktif di browser `:3080` terverifikasi pada percakapan `0e9f43c0-d4e7-5215-83f1-6afb9e172827` (Dual-Envelope `interactive_form_submission` diterima Agent dan menghasilkan Nota Dinas DOCX + pratinjau).

## Dependensi

- Depends on: None (Tahap 0 sudah terverifikasi pada LibreChat `v0.8.9`)
- Blocks: None

## Risiko & Mitigasi

| Risiko | Mitigasi |
|--------|----------|
| Auto-collapse `ToolCallGroup` menyembunyikan form | Top-Level Row Hoisting pada `ContentParts.tsx` + chip ringkas di `Part.tsx` |
| Tag `:latest` image LibreChat mematahkan patch frontend | Pin image induk secara eksplisit ke `v0.8.9` dengan build overlay terisolasi |
| `ask()` menyeret draf file di composer utama | Gunakan `useOptionalMessagesOperations().ask` dengan `overrideFiles: []` dan `overrideQuotes: []` |
| Virtualisasi scroll / reload mereset state form | State dua-lapis: Jotai `atomFamily` + Message Tree Reconciliation terhadap `getMessages()` |

## Catatan

- Jangan mulai implementasi sebelum user memindahkan/mengaktifkan task ini dari `04_backlog/` ke `01_active/`.

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---------|--------|------|---------|
| 2026-12-21 | BACKLOG | agent | Task dibuat dari proposal `35-custom-interactive-form-librechat.md` (v1.1) setelah persetujuan user; eksekusi ditunda sesuai arahan user |
| 2026-12-22 | ACTIVE | agent | User memberikan go-ahead implementasi bertahap; task dipindahkan ke 01_active |
| 2026-12-22 | COMPLETED | agent | Uji end-to-end di :3080 lulus (percakapan 0e9f43c0-d4e7-5215-83f1-6afb9e172827); task dipindahkan ke 02_completed |
