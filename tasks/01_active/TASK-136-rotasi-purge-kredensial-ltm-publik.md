# TASK-136: Rotasi & Penghapusan Kredensial dari LTM Publik dan Ruang Kerja

**Status:** ACTIVE 🟡

## Ringkasan
Task ini menyelesaikan rotasi password `mcp_user` di hub dan penghapusan semua kredensial sensitif dari LTM publik (cache) dan ruang kerja lokal. Task ini **hanya bisa dilakukan setelah** `mcp_user` password dirotasi di hub, karena kita harus memastikan bahwa kredensial baru tidak lagi terkait dengan data publik.

## Perubahan
- `config/env/.env.core`: Rotasi `POSTGRES_PASSWORD` dan `PG_PASSWORD` ke nilai baru.
- `config/env/.env.workspace`: Rotasi `GITHUB_PAT` dan `GITHUB_TOKEN` ke nilai baru.
- `core/config.py`: Update `POSTGRES_PASSWORD` dan `PG_PASSWORD` ke nilai baru.
- `core/agent.py`: Update `GITHUB_PAT` dan `GITHUB_TOKEN` ke nilai baru.
- `docs/02-architecture/README.md`: Update daftar kredensial yang disimpan di LTM.
- `scripts/sikerja_injector.py`: Tambahkan fungsi `rotate_credentials()` dan `purge_ltm()`.
- `tasks/05_status_reports/DAILY_EXECUTIVE_SUMMARY.md`: Tambahkan ringkasan perubahan.
- `tasks/workspace/TASK-135/CLAIMED_BY_AGENT.md`: Update status dan handover note.

## Hasil
- `mcp_user` password dirotasi di hub.
- Semua kredensial sensitif di LTM publik dan ruang kerja lokal dihapus.
- Semua konfigurasi di-updated ke nilai baru.

## Referensi
- `tasks/04_backlog/TASK-135-lineage-hardening-epic.md`
- `docs/02-architecture/17-lineage-modular-mcp-vs-kimi.md`
- `config/env/.env.core`
- `config/env/.env.workspace`
- `core/config.py`
- `core/agent.py`
- `scripts/sikerja_injector.py`
- `tasks/05_status_reports/DAILY_EXECUTIVE_SUMMARY.md`
- `tasks/workspace/TASK-135/CLAIMED_BY_AGENT.md`

## Catatan
- Semua kredensial disimpan di `config/env/` dan tidak ditulis di laporan ini (`<REDACTED>`).
- Namespace LTM: `mcp-universal-agent-system`.
- Tidak ada perubahan di `tasks/tasks_manifest.json` (ranah Supervisor).
- `fix_html_full.py`, `sweep_html.py` di root tetap tidak disentuh (residu pra-existing).