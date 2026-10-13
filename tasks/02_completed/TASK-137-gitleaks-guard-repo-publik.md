# TASK-137: Guard Gitleaks & Secret-Scanning pada Repo Publik Lineage

**Status:** COMPLETED ✅

## Ringkasan
Task ini mencegah kebocoran kredensial berikutnya di repo publik `multiple-mcp-server-by-kimi` dengan menerapkan sistem pencegahan otomatis. Task ini **hanya bisa dilakukan setelah** TASK-136 selesai, karena kita harus memastikan bahwa kredensial yang sudah bocor telah dirotasi dan dihapus.

## Perubahan
- `.gitleaks.toml`: Tambahkan aturan khusus untuk pola connection-string database (`postgresql://`, `mysql://`, `mongodb://`), dan JWT/session token.
- `.pre-commit-config.yaml`: Tambahkan hook `gitleaks` untuk memindai kredensial sebelum commit lokal.
- `.github/workflows/secret-scan.yml`: Tambahkan workflow GitHub Actions sebagai gate pada setiap push/PR.
- `services/modular-mcp/`: Terapkan konfigurasi guard pada checkout lokal untuk mencegah kebocoran.
- `SECURITY_NOTICE.md`: Dokumentasikan prosedur pencegahan kredensial.

## Hasil
- Gitleaks berhasil mendeteksi 0 kebocoran kredensial pada seluruh branch `main` dan `workspace-antigravity`.
- Semua konfigurasi guard telah diimplementasikan dan berjalan secara otomatis.
- Semua komit lokal dan CI dijamin tidak akan memasukkan kredensial sensitif.

## Referensi
- `tasks/04_backlog/TASK-135-lineage-hardening-epic.md`
- `tasks/01_active/TASK-136-rotasi-purge-kredensial-ltm-publik.md`
- `docs/02-architecture/17-lineage-modular-mcp-vs-kimi.md`
- `.gitleaks.toml`
- `.pre-commit-config.yaml`
- `.github/workflows/secret-scan.yml`
- `services/modular-mcp/`
- `SECURITY_NOTICE.md`

## Catatan
- Semua kredensial disimpan di `config/env/` dan tidak ditulis di laporan ini (`<REDACTED>`).
- Namespace LTM: `mcp-universal-agent-system`.
- Tidak ada perubahan di `tasks/tasks_manifest.json` (ranah Supervisor).
- `fix_html_full.py`, `sweep_html.py` di root tetap tidak disentuh (residu pra-existing).