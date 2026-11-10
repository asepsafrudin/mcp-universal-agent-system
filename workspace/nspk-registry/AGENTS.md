# AGENTS.md — NSPK Registry & Harvester Engine

> **Aturan Lokal Proyek.** Pelengkap, bukan pengganti, aturan root `/home/aseps/MCP/AGENTS.md` (16 protokol).
> Bila bertentangan, aturan root yang menang.

## Identitas & Ruang Lingkup

- **Nama Modul:** NSPK Living Registry & Harvester Engine · **Slug:** `nspk-registry`
- **Tujuan:** Mengindeks, melacak riwayat keberlakuan, memanen (harvest via Lightpanda), dan menyediakan rujukan norma, standar, prosedur, dan kriteria (NSPK) turunan UU 23/2014 bagi 32 urusan pemerintahan konkuren.
- **Peran Sistem:** Modul mandiri yang bertindak sebagai *enricher provider* untuk `workspace/evaluasi-uu23-2014` dan `workspace/korespondensi-server`.

## Protokol Operasional Wajib

1. **Storage Isolation:** Semua hasil raw scraping, dump markdown, dan snapshot diekspor ke `workspace/nspk-registry/storage/` atau `storage/reports/`. Dilarang menulis data biner/log ke direktori kode (`core/`, `models/`, `connectors/`).
2. **Kredensial & Lingkungan:** Jangan pernah hardcode kredensial database. Muat konfigurasi dari `/home/aseps/MCP/config/env/.env.core` via `dotenv`.
3. **Database Guardrails:** Koneksi ke PostgreSQL `mcp_knowledge` menggunakan user `mcp_user` port 5433. Gunakan transaksi atomik dan hindari modifikasi destruktif tanpa konfirmasi data loss.
4. **Harvester Efficiency (Lightpanda Engine):** Gunakan biner `/home/aseps/MCP/bin/lightpanda` atau `core.browser.adapters.lightpanda_adapter` untuk fetching DOM/Markdown berkecepatan tinggi tanpa membebani browser Playwright penuh.
5. **Interpreter:** Selalu gunakan `/home/aseps/MCP/.venv/bin/python` (tanpa sudo).

