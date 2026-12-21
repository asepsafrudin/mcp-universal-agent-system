# TASK-361: Implementasi Custom Interactive Form untuk LibreChat v0.8.9

**Dibuat:** 2026-12-21  
**Status:** BACKLOG (Disetujui Implementasi, Ditunda Eksekusinya)  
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
- [ ] 361-A: Tahap 1 — Core Form Module (`client/src/components/InteractiveForm/`): `types.ts`, `schema.ts`, `adapter.ts`, `store.ts`, `FormProvider.tsx`, `FormValidator.ts`, `FormSubmission.ts`, `FormRenderer.tsx`, `InteractiveFormChip.tsx`, dan 8 komponen `fields/*` + unit/component tests.
- [ ] 361-B: Tahap 2 — Host–Slot Integration & Custom Dist Build (`services/librechat`): integrasi tipis pada `ContentParts.tsx`, `register.tsx`, `Part.tsx`, pinning image `v0.8.9`, dan multi-stage `Dockerfile.satria-librechat`.
- [ ] 361-C: Tahap 3 — Helper Pydantic MCP (`shared/interactive_form.py`) & uji coba pilot pada 1 alur nyata (`mcp-office` atau `mcp-ula`).
- [ ] 361-D: Tahap 4 — End-to-End QA di `:3080`, `make gate`, dan dokumentasi developer.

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
