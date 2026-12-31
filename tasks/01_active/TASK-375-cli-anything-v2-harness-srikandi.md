# TASK-375: `cli-anything` v2 — Agent Harness Non-MCP untuk Webapps (SRIKANDI) & Android

**Dibuat:** 2026-12-30
**Status:** 🔄 IN PROGRESS (Fase 0 & Fase 1 Selesai, Menunggu Go-Ahead Fase 2)
**Priority:** HIGH
**Terkait:** [`Proposal 44`](../../docs/09-proposals/44-cli-anything-v2-agent-harness-webapps-android-non-mcp.md) · [`Proposal 42`](../../docs/09-proposals/42-adopsi-selektif-repo-kimi-fs-mcp-cli-anything.md)

---

## Deskripsi

Mengimplementasikan **Proposal 44 (`cli-anything` v2)** sebagai jalur CLI harness terstruktur di luar MCP server agar agent dapat mengoperasikan webapps eksternal (**SRIKANDI** sebagai target PoC Fase 1) dan aplikasi Android (Fase 2) dengan kontrol whitelist, `--dry-run` default, gerbang HITL untuk mutasi, serta audit log JSONL.

## Rencana Fase

- [x] **Fase 0 — Desain & Policy:**
  - Whitelist aplikasi & aksi *fail-closed* di `config/cli_anything_apps.json` (app `srikandi`, origin `https://srikandi.arsip.go.id`, pemisahan `read_only` vs `mutating`, aturan redaksi & audit log).
  - Registrasi task di `tasks/tasks_manifest.json`.
- [x] **Fase 1 — PoC Track W (SRIKANDI):**
  - CLI harness router `scripts/ops/cli_anything.py` (`list --json`, `describe --json`, `status --json`, `inspect_*`, `--dry-run` default vs `--apply`).
  - Adapter SRIKANDI memanfaatkan `core/shared/browser/srikandi/auth_manager.py` & `scraper.py`.
  - Audit log JSONL ke `logs/cli_anything_audit.jsonl`.
  - Unit/contract test di `tests/test_cli_anything_harness.py` (7 passed) + `make lint`.
  - Cek prasyarat `adb` / `android` CLI untuk persiapan Fase 2 (`adb`/`android` belum terpasang di `PATH` host).
- [ ] **Fase 2 — PoC Track A (Android Apps):**
  - Driver Android (`adb` + `uiautomator`) dengan whitelist `package_name` dan `--dry-run` default.
- [ ] **Fase 3 — Skill & Uji Keandalan:**
  - Pembuatan `.agents/skills/cli-anything-harness/SKILL.md`, uji *prompt injection* UI, dan uji *rollback*.

## Acceptance Criteria

- [x] **AC-0:** `config/cli_anything_apps.json` valid JSON, menerapkan `fail_closed: true`, `default_dry_run: true`, `require_hitl_for_mutating: true`, dan memisahkan aksi `read_only` vs `mutating` untuk `srikandi`.
- [x] **AC-1:** `cli-anything` CLI berjalan deterministik dengan output `--json`, menolak app/origin di luar whitelist, tidak pernah menjalankan mutasi tanpa `--apply`, dan mencatat audit log tanpa membocorkan kredensial.
- [ ] **AC-2:** Unit/contract test dan `make gate` lulus hijau.

---

## Log Perubahan

| Tanggal | Status | Catatan |
|---|---|---|
| 2026-12-30 | 🔄 IN PROGRESS | Fase 0 selesai: `config/cli_anything_apps.json` dan `TASK-375` dibuat sesuai Proposal 44 |
| 2026-12-30 | 🔄 IN PROGRESS | Fase 1 selesai: `scripts/ops/cli_anything.py` + `tests/test_cli_anything_harness.py` (7 passed) |
