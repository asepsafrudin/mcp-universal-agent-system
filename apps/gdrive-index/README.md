# Aplikasi `gdrive-index` (`apps/gdrive-index/`)

Generator dan runner sinkronisasi indeks peraturan/kebijakan Google Drive untuk
`workspace/Gdrive-sync/dokumentasi-produk-hukum-kebijakan/README.md` (dipisahkan ke
`apps/gdrive-index/` pada PRD v3.1 Fase 4.1 / `TASK-358`).

## Komponen

- `build_index_readme.py` — Generator idempoten blok `<!-- BEGIN:INDEX -->` … `<!-- END:INDEX -->`.
- `run_gdrive_index.py` — Runner kanonik yang dipanggil oleh tool MCP `gdrive_index_refresh` (`servers/core/tools/gdrive_index.py`).
- `scripts/run_gdrive_index.py` — Wrapper kompatibilitas transisi yang meneruskan eksekusi ke `apps/gdrive-index/run_gdrive_index.py`.
- Data, cache, & laporan tetap terisolasi di `storage/admin_data/gdrive_index/` dan `storage/reports/gdrive-index-validation-{tahun}.md`.

## Eksekusi

```bash
/home/aseps/MCP/.venv/bin/python apps/gdrive-index/run_gdrive_index.py --year 2026 --dry-run
/home/aseps/MCP/.venv/bin/python apps/gdrive-index/run_gdrive_index.py --year 2026
```

## Rollback

Apabila diperlukan rollback PR Fase 4.1: kembalikan commit PR ini atau arahkan kembali
`APP_RUNNER_REL` pada `servers/core/tools/gdrive_index.py` ke `scripts/run_gdrive_index.py`
serta pindahkan `build_index_readme.py` kembali ke direktori proyek `workspace/Gdrive-sync/dokumentasi-produk-hukum-kebijakan/`.
