# Strategi Pengujian — MCP Unified Hub (suite modular)

**Status:** Aktif — disegarkan 2026-12-03 (TASK-345 Fase 5). Menggantikan rencana lama berbasis monolit
`mcp-unified` (port 8080/`mcp_server.py`) yang sudah dipensiunkan (TASK-314).
**Sumber kebenaran perintah:** `Makefile`. Dokumen ini hanya menjelaskan *apa* dan *mengapa*.

---

## 1. Lapisan gate

| Target | Fungsi | Sifat |
|---|---|---|
| `make lint` | pemindai secret fail-closed + `ruff` (`shared/`, `servers/`, skrip modular) | blokir |
| `make typecheck` | `mypy` pada modul inti di `TYPECHECK_FILES` (Makefile) | blokir |
| `make test` | `pytest shared/tests servers` + `services/satria-mcp/tests` + `workspace/satria-bot/scripts` | blokir |
| `make coverage` | cakupan modul keamanan inti, gagal di bawah `COVERAGE_MIN` (75%) | on-demand |
| `make contract-check` | 11 server × transport stdio + HTTP (jumlah tool = `expected_tools` manifest) | blokir |
| `make dev-smoke` | smoke satu jalur (`core`, `memory`) tanpa kredensial | on-demand |
| `make gate` | lint + typecheck + test + gate konfigurasi/dokumen (sebagian butuh DB/daemon) | blokir |
| `make test-legacy` | menjalankan tes terkarantina satu per satu | informatif, non-blokir |

## 2. Menjalankan server untuk uji manual

Jangan memakai monolit lama. Gunakan runner modular:

```bash
.venv/bin/python -m servers.stdio_runner core      # stdio (klien IDE)
make start && make status                           # HTTP, semua server
.venv/bin/python scripts/ops/dev_smoke.py --quick   # smoke core + memory
```

Konfigurasi klien: `.mcp.json` memakai `python -m servers.stdio_runner <domain>`.

## 3. Aturan menambah tool baru

1. Tulis tes **RED** dahulu (`servers/tests/`), lalu implementasi.
2. Perbarui serentak: `expected_tools` di `config/modular-servers.json`, jumlah di
   `docs/generated/mcp-stack.md`, dan tes yang membaca manifest.
3. Tool yang mengeksekusi proses wajib via `run_exec_guarded` (tanpa `shell=True`) dan
   path divalidasi `resolve_safe_path`. Kontrak tool dev: `docs/02-architecture/26-kontrak-tool-dev-mcp.md`.
4. Tool yang menyentuh aset internal didaftarkan di `TOOL_REQUIRED_CAPABILITY` server terkait.

## 4. Karantina tes legacy (`tests/`)

`tests/` di root tidak dijalankan `make test`. Sebanyak 40 berkas gagal koleksi dan kini
**dikarantina secara eksplisit** di `tests/legacy_quarantine.json` (dibaca `tests/conftest.py`):

| Kelompok | Jumlah | Penyebab | Tindak lanjut |
|---|:--:|---|---|
| `monolith_retired` | 31 | mengimpor paket monolit yang sudah tidak ada (`execution`, `integrations`, `intelligence`, `agents`, `utils`) | migrasi ke suite modular atau hapus lewat task terpisah |
| `namespace_collision` | 8 | lulus sendiri (`make sikerja-check`), bentrok paket `core` saat dikoleksi bersama | tetap dijalankan eksplisit oleh `sikerja-check` |
| `optional_dependency` | 1 | membutuhkan `paddleocr` | pasang dependensi bila OCR Paddle dipakai |

Berkas yang dikarantina tetap bisa dijalankan eksplisit: `pytest tests/<berkas>`.
`servers/tests/test_legacy_quarantine.py` menjaga agar entri tidak basi, kelompok monolit masih
benar-benar rusak impornya (bila pulih, harus dikeluarkan dari karantina), dan koleksi
`shared/tests servers tests` bebas error.

## 5. Batasan yang diketahui

- `make gate` penuh membutuhkan PostgreSQL/daemon aktif (`test-uu23-parity`,
  `test-pgvector-retrieval`, `sikerja-check`); jalankan di jendela pemeliharaan.
- `mypy` baru mencakup modul di `TYPECHECK_FILES`; seluruh `servers/` + `core/shared/` masih
  memiliki utang tipe (±230 temuan saat diukur 2026-12-03) dan diperluas bertahap.
- `coverage` mengukur subset modul keamanan inti, bukan seluruh repo.
- `ci.yml` GitHub belum pernah dijalankan (lihat TASK-153).
