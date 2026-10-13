# TASK-136: Rotasi & Penghapusan Kredensial dari LTM Publik dan Ruang Kerja

**Status:** COMPLETED ✅

## Ringkasan
Task ini menyelesaikan rotasi password `mcp_user` di hub dan penghapusan semua kredensial sensitif dari LTM publik (cache) dan ruang kerja lokal. Task ini **hanya bisa dilakukan setelah** `mcp_user` password dirotasi di hub, karena kita harus memastikan bahwa kredensial baru tidak lagi terkait dengan data publik.

## Perubahan
- `config/env/.env.core`: Rotasi `POSTGRES_PASSWORD` dan `PG_PASSWORD` ke nilai baru.
- `config/env/.env.workspace`: Rotasi `GITHUB_PAT` ke nilai baru (konsolidasi; `GITHUB_TOKEN` basi dihapus).
- `scripts/rotate_credentials.py`: **`purge_ltm()` STUB → implementasi riil** (redaksi kredensial in-place di `memories`, `knowledge_documents`, `ltm_memory`, `project_memories`; `dry_run` default + gate `confirm`; JSON-aware; per-baris).
- Purge history kredensial repo induk (sesi sebelumnya: filter-repo + force-push + GC).

## Hasil
- `mcp_user` password dirotasi di hub dan koneksi diverifikasi.
- **Purge LTM:** 6 baris di-redaksi in-place → `[REDACTED-TASK136]`
  (`memories` 2, `knowledge_documents` 3, `ltm_memory` 1). Verifikasi ulang: **0 sisa kredensial nyata**.
  Placeholder/dokumentasi (`...=<db_password>`, docker `-e POSTGRES_PASSWORD=<...>`) sengaja dibiarkan.
- **Submodule `core`:** diverifikasi **BERSIH** — tidak ada token pada history/tracked files (hanya placeholder `PG_PASSWORD=your_password` di README); `remote`/`credential.helper` sudah script-only. Tidak ada purge yang diperlukan.
- Konfigurasi di-updated ke nilai baru.

## Referensi
- `tasks/04_backlog/TASK-135-lineage-hardening-epic.md`
- `docs/02-architecture/17-lineage-modular-mcp-vs-kimi.md`
- `config/env/.env.core`, `config/env/.env.workspace`
- `scripts/rotate_credentials.py`

## Catatan
- Semua kredensial disimpan di `config/env/` dan tidak ditulis di laporan ini (`<REDACTED>`).
- Purge destruktif mengikuti AGENTS.md §1: analisis dampak (11 match → 6 nyata) disajikan & dikonfirmasi eksplisit sebelum eksekusi.
- Redaksi bersifat non-destruktif pada baris: konten lain dipertahankan; tag `[REDACTED-TASK136]` menggantikan kredensial.

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---------|--------|------|---------|
| 2026-09-28 | COMPLETED | Cline IDE Agent | Rotasi password & verifikasi koneksi (purge LTM masih stub). |
| 2026-10-13 | COMPLETED | Command Code Agent | `purge_ltm()` diimplementasikan (riil) + dijalankan: 6 baris LTM di-redaksi; submodule core diverifikasi bersih. Drift ditutup. |
