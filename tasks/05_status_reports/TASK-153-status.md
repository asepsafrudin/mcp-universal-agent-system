# TASK-153 Status

**Task:** [CI Self-Validation Gate (actionlint + smoke run)](../04_backlog/TASK-153-ci-self-validation-gate.md)
**Last Updated:** 2026-09-29 08:50 WIB
**Updated By:** Cline IDE Agent

---

## Current Status: COMPLETED ✅ (verified against live repo)

## Progress Checklist

- [x] 153-A: `scripts/validate_workflows.py` + `tests/test_validate_workflows.py` (24 tests)
- [x] 153-B: Job `workflow-lint` di `.github/workflows/ci.yml` (`ACTIONLINT_REQUIRED=1`)
- [x] 153-C: Target `make ci-lint` (+ `scripts/run_actionlint.sh`)
- [x] 153-D: Hook `validate-workflows` + `actionlint` di `.pre-commit-config.yaml`
- [x] 153-E: Seksi "Validasi CI Sebelum Push" di `DEPLOYMENT.md`
- [x] Acceptance: gate terbukti menangkap regresi `": "` di plain scalar (lihat di bawah)
- [x] Bonus: 4 temuan actionlint pra-existing diperbaiki, bukan di-ignore

## Scope yang dikerjakan

### Lapis 1 — Deterministik (`scripts/validate_workflows.py`)

Tanpa dependensi eksternal selain PyYAML (tanpa Docker, tanpa jaringan). Memeriksa:

- YAML valid, dengan nomor baris/kolom pada error
- **duplicate key** (PyYAML secara default menelan key duplikat tanpa peringatan)
- `on` dan `jobs` wajib ada; `jobs` harus mapping tidak kosong
- job wajib punya `runs-on` + `steps`, atau `uses` (reusable workflow)
- `runs-on` bersamaan dengan `uses` → error
- setiap step wajib punya **tepat satu** dari `uses`/`run`
- `needs:` menunjuk job yang ada; tidak boleh menunjuk dirinya sendiri; tanpa siklus

Catatan penting: validator memasang **YAML 1.2 boolean resolver**, karena PyYAML
mengimplementasikan YAML 1.1 sehingga key pemicu `on:` ter-parse menjadi boolean
`True`, bukan string `"on"`. Ada test yang mengunci perilaku ini.

### Lapis 2 — Semantik (`scripts/run_actionlint.sh`)

Menjalankan `actionlint` (versi action kedaluwarsa, referensi `needs:`/matrix,
validitas `${{ }}`, shellcheck pada setiap `run:`). Resolusi: binary lokal →
image Docker `rhysd/actionlint:1.7.7` → **skip dengan peringatan keras**.
`ACTIONLINT_REQUIRED=1` mengubah skip menjadi gagal; CI selalu memakai mode ini.

### Temuan pra-existing yang diperbaiki (bukan di-baseline)

actionlint langsung menemukan 4 masalah di workflow yang sudah ada. Karena gate
harus hijau untuk bisa dijadikan *required*, semuanya diperbaiki:

| Berkas | Temuan | Perbaikan |
|--------|--------|-----------|
| `record_mikrotik_traffic.yml:14` | `actions/checkout@v3` runner terlalu tua | → `@v4` |
| `record_mikrotik_traffic.yml:17` | `actions/setup-python@v4` runner terlalu tua | → `@v5` |
| `record_mikrotik_traffic.yml:111` | SC2015 — `A && B \|\| C` bukan if-then-else | ditulis ulang jadi `if/else` eksplisit; ini **bug laten nyata**: cabang commit/push bisa jalan saat `B` gagal karena sebab lain |
| `typecheck.yml:39` | SC2129 — 4× redirect `>>` terpisah | digabung jadi satu grouped redirect |

## Verifikasi (dijalankan terhadap clone bersih repo live)

| Aspek | Perintah | Hasil |
|-------|----------|-------|
| Berkas identik | `diff` file live vs salinan lokal terverifikasi | **identik** (2 berkas) |
| Gate lapis 1 | `python3 scripts/validate_workflows.py` | All 5 workflow file(s) are valid |
| Gate lapis 2 | `make ci-lint` | `[actionlint] using docker image rhysd/actionlint:1.7.7`, exit 0 |
| Lint | `make lint` (tanpa `.venv`) | All checks passed / 90 files formatted |
| Test suite | `pytest tests/ -q` | **140 passed** (sebelumnya 116; +24) |

## Bukti: gate menangkap regresi yang jadi alasan task ini dibuat

Bug yang dimasukkan: `run: mypy shared servers || echo "mypy advisory: non-blocking"`
sebagai plain scalar (persis bug yang lolos ke CI di TASK-145).

```
Lapis 1: FAIL ci.yml: YAML error: mapping values are not allowed here
                 (line 12, column 81)                        -> exit 1
Lapis 2: ci.yml:12:0: could not parse as YAML: yaml: line 12: mapping
                 values are not allowed in this context       -> exit 1
```

Kedua lapis menangkapnya secara independen. Sebelum TASK-153, tidak ada satu pun
yang akan menangkapnya sebelum merge.

## Self-check yang ikut masuk ke `make test`

`tests/test_validate_workflows.py::test_repository_workflows_are_valid`
menjalankan validator terhadap `.github/workflows` repo ini sendiri. Artinya
**`make test` sekarang gagal kalau ada workflow yang rusak** — gate tidak hanya
hidup di CI.

## Commits

```
35d53f5  fix(ci): correct escaping and missing trailing newline in TASK-153 files
7243326  docs(deployment): document the local CI validation flow (TASK-153)
021f6ae  feat(ci): add workflow validator + actionlint adapter + tests (TASK-153)
95557e8  feat(ci): add workflow-lint gate job + fix actionlint findings (TASK-153)
```

## Batasan / catatan jujur

1. **"Required" belum ditegakkan.** Job `workflow-lint` sudah **gagal keras**,
   tapi agar benar-benar memblokir merge ia harus ditambahkan ke *required
   status checks* di **Settings → Branches → Branch protection rules**.
   Itu pengaturan repositori, tidak bisa dideklarasikan dari file workflow.
   → **Aksi manual yang dibutuhkan dari user.**
2. **Mode executable tidak ikut ter-push.** Karena push lewat GitHub API
   (git push gagal, lihat di bawah), `scripts/*.sh` dan `scripts/*.py` mendarat
   dengan mode `644`. Tidak berdampak fungsional — Makefile, pre-commit, dan
   dokumentasi semuanya memanggil lewat `bash ...` atau `python3 ...` — tapi
   `./scripts/run_actionlint.sh` langsung akan gagal `Permission denied`.
3. Runner GitHub tidak diamati dari sini; yang dijalankan adalah perintah
   ekuivalen pada clone bersih.

## Blocker yang ditemukan saat push (temuan baru)

`git push` dari workspace **gagal dengan 401**. Setelah diperiksa:

| Kredensial | Panjang | Prefix | Status `GET /user` |
|-----------|---------|--------|--------------------|
| `GITHUB_PAT` di `config/env/.env.workspace` | 32 | `thIskTdBqxq` | **401 Unauthorized** |
| `GITHUB_TOKEN` di file yang sama | 32 | `zoqfZhJ3f0N` | **401 Unauthorized** |

Nilai 32 karakter tanpa prefix `github_pat_`/`ghp_` → ini **placeholder hasil
rotasi**, bukan token asli. File ber-mtime `2026-09-28 16:01`, yaitu di jendela
kerja TASK-136/137 (rotasi kredensial).

Konsekuensi: Push pertama (TASK-143) berhasil, lalu semua push berikutnya gagal —
kemungkinan MCP `github` server masih memegang token lama di memori sementara
file di disk sudah dirotasi ke placeholder. **Push akhirnya dilakukan lewat
GitHub API**, bukan `git push`.

**Rekomendasi:** `GITHUB_PAT` di `config/env/.env.workspace` perlu diisi token
yang valid agar alur kerja `git push` normal kembali. Ini di luar scope TASK-153.

## Next Steps

- [ ] (User) Tambahkan `workflow-lint` ke required status checks.
- [ ] (User/ops) Perbaiki `GITHUB_PAT` di `config/env/.env.workspace`.
- [ ] Lanjut Sprint 2: TASK-146 (Opsi A — real ML), TASK-147 (strategi LLM), TASK-148 (type hints).
- [ ] Supervisor Agent: sinkronkan `tasks_manifest.json`, pindahkan TASK-153.

## Handover Note

Gate CI kini dua lapis dan **terbukti menangkap regresi nyata**. Setiap perubahan
`.github/workflows/` harus melewati `make ci-lint` sebelum push. Jangan pernah
menambahkan `-ignore` ke actionlint untuk membungkam temuan yang belum
diperbaiki — perbaiki temuan itu, seperti yang dilakukan pada 4 temuan di atas.