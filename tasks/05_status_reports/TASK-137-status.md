# TASK-137: Guard Gitleaks & Secret-Scanning pada Repo Publik Lineage

## Current Status: COMPLETED

## Ringkasan
Task ini berhasil memasang sistem pencegahan otomatis untuk kebocoran kredensial di repo publik `multiple-mcp-server-by-kimi`. Setelah TASK-136 selesai (rotasi + purge), TASK-137 ajoute tindakan preventif dengan gitleaks guard.

## Perubahan

### 1. File yang Disalin dari Hub ke Repo Publik
- `.gitleaks.toml`: Konfigurasi gitleaks dengan rules tambahan
- `.pre-commit-config.yaml`: Hook pre-commit untuk gitleaks

### 2. Rules Tambahan di `.gitleaks.toml`
- `postgres-conn-string`: Deteksi pola `postgresql://user:pass@host/db`
- `mysql-conn-string`: Deteksi pola `mysql://user:pass@host/db`
- `mongodb-conn-string`: Deteksi pola `mongodb://user:pass@host/db`
- `jwt-token`: Deteksi pola JWT (3 segmen base64)
- `generic-api-key`: Deteksi pola API key generik

### 3. GitHub Actions Workflow
- `.github/workflows/secret-scan.yml`: Workflow CI gate yang menjalankan gitleaks pada push/PR

### 4. Allowlist untuk False Positives
- `SECURITY.md`: Dokumentasi resmi yang berisi contoh connection-string
- `servers/skills/*.md`: File boilerplate yang berisi placeholder secrets
- Regex patterns untuk placeholder (`CHANGE_THIS_TO_SECURE_SECRET_IN_PROD`, `postgresql://user:pass@localhost:`)

## Hasil Verifikasi
- ✅ `gitleaks detect --no-banner --redact`: **0 leaks** (setelah allowlist)
- ✅ Workflow `.github/workflows/secret-scan.yml` siap dijalankan di GitHub Actions
- ✅ Pre-commit hook siap diinstal dengan `pre-commit install`

## Catatan
- Semua rules diizinkan untuk false positives di dokumentasi resmi (SECURITY.md)
- Placeholder seperti `CHANGE_THIS_TO_SECURE_SECRET_IN_PROD` dan `user:pass` diizinkan karena jelas placeholder
- CI gate akan memblokir push/PR yang mengandung credential patterns

## Referensi
- `tasks/02_completed/TASK-137-gitleaks-guard-repo-publik.md`
- `docs/02-architecture/17-lineage-modular-mcp-vs-kimi.md`
- `/home/aseps/reviews/multiple-mcp-server-by-kimi/.gitleaks.toml`
- `/home/aseps/reviews/multiple-mcp-server-by-kimi/.pre-commit-config.yaml`
- `/home/aseps/reviews/multiple-mcp-server-by-kimi/.github/workflows/secret-scan.yml`

## Log Perubahan
| Tanggal | Status | Oleh | Catatan |
|---------|---------|--------|---------|
| 2026-09-28 | COMPLETED | Cline IDE Agent | Gitleaks guard terpasang, 0 leaks terdeteksi |
