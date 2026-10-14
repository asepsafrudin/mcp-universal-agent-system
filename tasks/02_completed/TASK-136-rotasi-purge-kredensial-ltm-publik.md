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

## Catatan Residual (2026-10-14) — token `cfat_*` belum dirotasi

**Temuan:** saat commit pra-rilis, dua **nilai token Cloudflare asli** tertangkap di dalam entri `Shell(...)` pada working tree `.commandcode/settings.json` (rekaman otomatis sesi kerja, bukan disengaja):
- `cfat_umcw…93ffcb3` (lama) — 3 kemunculan
- `cfat_q2GEB…6c1d` (baru) — 2 kemunculan

**Status penanganan:**
- ✅ **Belum masuk git history** — terverifikasi 0 match di `HEAD:.commandcode/settings.json` dan `git log -S <token>` kosong.
- ✅ **Diredaksi** menjadi `<REDACTED>` sebelum commit `de61994` (entri allow-list dipertahankan, JSON tetap valid); token penuh di working tree = **0**.
- ⚠️ **BELUM DIROTASI** — redaksi hanya mencegah masuk history. Nilai asli sempat berada di working tree (dan mungkin shell history) sehingga tetap harus dianggap **pernah terekspos**.

**Tindak lanjut (pemilik repo, manual — masih PENDING):** revoke/rotasi kedua token `cfat_*` di Cloudflare Dashboard, lalu perbarui sumber tunggal `config/env/.env.cloud` (mode 600). Verifikasi setelah rotasi: `grep -rEo 'cfat_[A-Za-z0-9]{20,}' .commandcode/ config/ | wc -l` = **0**.

> Task tetap `COMPLETED`; residual dicatat jujur di sini alih-alih membuka ulang task (pola penutupan task + catatan).

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---------|--------|------|---------|
| 2026-09-28 | COMPLETED | Cline IDE Agent | Rotasi password & verifikasi koneksi (purge LTM masih stub). |
| 2026-10-13 | COMPLETED | Command Code Agent | `purge_ltm()` diimplementasikan (riil) + dijalankan: 6 baris LTM di-redaksi; submodule core diverifikasi bersih. Drift ditutup. |
| 2026-10-14 | COMPLETED | Command Code Agent | **Catatan residual:** 2 token `cfat_*` tertangkap di working tree `.commandcode/settings.json`, diredaksi sebelum commit `de61994` (belum masuk history); **rotasi masih PENDING** (tindak lanjut pemilik repo). |
