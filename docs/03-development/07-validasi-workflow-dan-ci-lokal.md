# 07 — Validasi Workflow GitHub Actions & Simulasi CI Lokal

> **Status:** Kanonik (TASK-153) · **Berlaku:** semua perubahan `.github/workflows/**`
> **Rujukan kode:** `scripts/validate_workflows.py`, `.github/workflows/ci.yml`, `.pre-commit-config.yaml`

---

## 1. Mengapa gate ini ada

Pada 2026-09-29 sebuah workflow gagal **di-parse** GitHub karena `": "` berada di dalam
*plain scalar* pada `run:`; YAML membacanya sebagai mapping, sehingga workflow ditolak
mentah-mentah. Akibatnya pipeline merah tanpa pesan yang berguna, dan "CI" tidak pernah
benar-benar berjalan.

Prinsipnya: **CI yang tidak pernah dieksekusi bukan CI**, dan **workflow yang tidak
divalidasi bukan workflow**. Karena itu validasi berlapis:

| Lapis | Alat | Kapan |
|---|---|---|
| 1 | hook pre-commit `validate-workflows` | setiap commit yang menyentuh workflow |
| 2 | `make ci-lint` (bagian `make gate`) | sebelum menyatakan pekerjaan selesai |
| 3 | job CI `workflow-validate` (validator lokal) | setiap push/PR |
| 4 | job CI `actionlint` (image resmi `rhysd/actionlint:1.7.12`) | setiap push/PR |

## 2. Perintah lokal

```bash
make ci-lint                                  # validator + actionlint (bila terpasang)

# hanya validator (deterministik, tanpa jaringan):
.venv/bin/python scripts/validate_workflows.py

# validasi satu berkas saja:
.venv/bin/python scripts/validate_workflows.py .github/workflows/ci.yml

# actionlint lokal via Docker (tag sama dengan CI):
docker run --rm -v "$PWD:/repo" -w /repo rhysd/actionlint:1.7.12 -color -shellcheck=

# hook pre-commit dijalankan manual:
pre-commit run validate-workflows --all-files
```

## 3. Yang diperiksa validator

| # | Pemeriksaan | Pesan khas |
|---|---|---|
| 1 | YAML dapat diparse | `YAML tidak valid -> …` |
| 2 | `on:` dan `jobs:` ada & tidak kosong | `trigger \`on:\` tidak ada` |
| 3 | Setiap job punya `runs-on` | `\`runs-on\` wajib ada` |
| 4 | Step = tepat satu `run`/`uses`; `run` **string** | `` `run` harus string`` (bug `": "`) |
| 5 | `uses:` berbentuk `owner/repo@ref`, `./path`, `docker://…` | `bukan referensi action yang sah` |
| 6 | `needs:` merujuk job yang ada | `` `needs: x` merujuk job yang tidak ada`` |
| 7 | `${{ matrix.k }}` dideklarasikan di `strategy.matrix` | `memakai \`matrix.k\` yang tidak dideklarasikan` |

Tes perilakunya: `tests/test_validate_workflows.py` (11 tes), termasuk reproduksi
insiden `": "` dan kasus `run:` yang berubah menjadi mapping.

## 4. Menyimulasikan CI di lokal

```bash
make lint       # secret-scan fail-closed + ruff (cakupan sama dengan job Lint)
make test-ci    # lingkup uji yang aman di runner tanpa data lokal/biner OCR
make ci-lint    # validasi workflow
```

> **Catatan lingkup:** `make test` (lokal) menjalankan seluruh suite termasuk tes yang
> bergantung data `storage/`, biner OCR, atau submodule privat. Di runner hanya `make
> test-ci` yang dijalankan — lihat TASK-347 §3c untuk daftar utang yang belum portabel.

## 5. Troubleshooting

| Gejala | Arti | Tindakan |
|---|---|---|
| `YAML tidak valid` | sintaks rusak (sering karena `": "` di plain scalar) | kutip nilai atau pakai blok `run: \|` |
| `` `run` harus string`` | `run:` berubah menjadi mapping | sama seperti di atas |
| `runs-on wajib ada` | job tanpa runner | tambahkan `runs-on: ubuntu-latest` |
| `needs … tidak ada` | typo/urutan job | samakan dengan `jobs.<id>` |
| `uses … tidak sah` | lupa `@ref` (mis. `actions/checkout`) | tulis `actions/checkout@v4` |
| `matrix … tidak dideklarasikan` | `${{ matrix.py }}` vs `matrix.python-version` | samakan nama kunci |
| `actionlint` gagal, validator lulus | aturan semantik actionlint (mis. `if:`/`env` salah) | baca keluaran actionlint; shellcheck sudah dimatikan |

## 6. Catatan keputusan

- **Tag image dipin** (`1.7.12`) agar hasil deterministik dan tidak berubah diam-diam.
- **`-shellcheck=` dimatikan**: fokus pada semantik workflow, bukan gaya shell; menghindari
  merah karena saran gaya (SC2086 dll.) yang tidak relevan dengan validitas pipeline.
- **Actionlint tetap non-blocking di lokal** (hanya jalan bila binary tersedia); di CI ia
  job terpisah yang wajib hijau.
