# TASK-145: Setup CI/CD Pipeline (pytest + ruff + mypy + secret-scan)

**Dibuat:** 2026-09-29  
**Status:** BACKLOG  
**Priority:** CRITICAL  
**Assignee:** TBD (claimed Cline IDE)  
**Parent Epic:** [TASK-142](./TASK-142-audit-kimi-action-plan.md)

---

## Deskripsi

**Finding #3 (CRITICAL):** Repositori publik **TIDAK memiliki CI/CD pipeline** untuk test, lint, typecheck, atau build verification. `.github/workflows/` hanya berisi:
- `secret-scan.yml` (gitleaks)
- `record_mikrotik_traffic.yml` (manual trigger, bukan CI)

Padahal repo sudah punya `Makefile`, `pyproject.toml`, `.pre-commit-config.yaml` — **infra siap tapi CI tidak aktif**. Ini menyebabkan **broken main branch**, regressions tidak terdeteksi, dan **adoption blocker** (no quality signal).

## Dampak

- ❌ No automated testing → regressions masuk ke main
- ❌ No lint enforcement → code quality drift
- ❌ No type safety net → runtime errors dari type mismatch
- ❌ No PR review automation → manual burden tinggi
- ❌ GitHub Actions badge tidak ada → no trust signal

## Acceptance Criteria

- [ ] **WAJIB** setup 3 workflows minimum:
  1. **`ci.yml`** — pytest + ruff + mypy pada push ke main + setiap PR
  2. **`lint.yml`** — ruff check + ruff format --check (fast lane)
  3. **`typecheck.yml`** — mypy --strict (slow lane, 1x sehari cron)
- [ ] **WAJIB** semua workflows exit non-zero jika ada failure
- [ ] **WAJIB** tambahkan GitHub Actions badges di `README.md`
- [ ] **WAJIB** `.github/dependabot.yml` untuk automated dependency updates
- [ ] Verify: `gh workflow list` (via `mcp-github-bridge__github_get_repo`) → 3+ workflows aktif
- [ ] Push commit: `ci: add GitHub Actions CI/CD pipeline (TASK-145)`

## Subtasks

- [ ] **145-A:** Baca `.pre-commit-config.yaml`, `Makefile`, `pyproject.toml` untuk reference commands
- [ ] **145-B:** Buat `.github/workflows/ci.yml` (pytest + ruff + mypy pada PR/push main)
- [ ] **145-C:** Buat `.github/workflows/lint.yml` (fast lane — hanya ruff, trigger setiap push)
- [ ] **145-D:** Buat `.github/workflows/typecheck.yml` (slow lane — mypy --strict, nightly)
- [ ] **145-E:** Buat `.github/dependabot.yml` (weekly dependency updates)
- [ ] **145-F:** Update `README.md` dengan badges
- [ ] **145-G:** Push + verify workflows running di GitHub Actions tab

## Template `.github/workflows/ci.yml`

```yaml
name: CI

on:
  push:
    branches: [main]
  pull_request:
    branches: [main]

jobs:
  test:
    runs-on: ubuntu-latest
    strategy:
      matrix:
        python-version: ["3.11", "3.12"]
    steps:
      - uses: actions/checkout@v4
      - name: Setup Python
        uses: actions/setup-python@v5
        with:
          python-version: ${{ matrix.python-version }}
      - name: Install dependencies
        run: |
          python -m pip install --upgrade pip
          pip install -e ".[dev]"
      - name: Run pytest
        run: pytest tests/ -v --cov=shared --cov=servers
      - name: Run ruff
        run: |
          ruff check shared/ servers/ tests/
          ruff format --check shared/ servers/ tests/
      - name: Run mypy
        run: mypy shared/ servers/ --ignore-missing-imports
```

## Dependensi

- **Depends on:** None
- **Blocks:** TASK-148 (ruff strict mode butuh CI enforcement untuk credibility)
- **Related:** `.github/workflows/secret-scan.yml` (existing, jangan duplikat)

## Risiko & Mitigasi

| Risiko | Mitigasi |
|--------|----------|
| CI terlalu lama karena dependency berat (torch, transformers) | Split: lint.yml fast lane (no torch), ci.yml full lane (with torch) |
| mypy --strict breaking | Gunakan `--ignore-missing-imports` first, naik gradual ke `--strict` |
| GitHub Actions minutes habis | Self-host runner? Untuk sekarang public repo = unlimited minutes |
| Secrets di CI | Pakai GitHub Secrets untuk API keys, jangan hardcode |

## Catatan untuk Agent

- File target: `.github/workflows/ci.yml`, `lint.yml`, `typecheck.yml`, `dependabot.yml`, `README.md`
- Push ke publik repo (setelah dapat approval user)
- Pattern: ikutili existing `secret-scan.yml` style untuk consistency
- **PENTING:** jangan enable GitHub Pages / deployments otomatis tanpa diskusi user

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---------|--------|------|---------|
| 2026-09-29 | BACKLOG | Cline IDE | Task dibuat dari audit Top 10 finding #3 |
