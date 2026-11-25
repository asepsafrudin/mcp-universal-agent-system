# Alur Developer Satu Jalur: Mengembangkan Satu Server MCP

> **Fase:** Roadmap penguatan arsitektur suite MCP — Fase 5 (F5.2)
> **Tanggal:** 26 November 2026
> **Tujuan:** developer baru dapat menyiapkan lingkungan, menjalankan **satu** server, memeriksa
> handshake, menjalankan tes representatif, dan memeriksa health — **tanpa** mengubah konfigurasi
> global dan **tanpa** kredensial.

## 0. Prinsip yang tidak boleh dilanggar

| Aturan | Konsekuensi praktis |
|---|---|
| Tanpa `sudo` | Semua perintah dijalankan sebagai `aseps`; dependensi ke `.venv` proyek |
| Manifest = sumber tunggal | Jangan hardcode daftar server/port; baca `config/modular-servers.json` |
| Storage isolation | Basis data/artefak di `storage/`; jangan menulis ke `servers/` |
| Namespace zero-leakage | `puu:{domain}:{agent}`, `shared_*`, atau `ghs:*`; `default` dilarang |
| Tanpa kredensial di gate lokal | Tes kontrak/smoke tidak boleh bergantung layanan eksternal |
| Tanpa commit data | `data/*.sqlite`, `data/decision/`, `storage/` tidak di-track |

## 1. Persiapan (sekali per mesin)

```bash
cd /home/aseps/MCP
test -x .venv/bin/python || python3 -m venv .venv            # bila belum ada
.venv/bin/pip install -r requirements-ci.txt                  # tanpa sudo
python3 scripts/ops/dev_smoke.py --plan                       # daftar server dari manifest
```

`--plan` membaca manifest dan menampilkan `id`, `module`, `port`, `expected_tools` — bukti bahwa
daftar server tidak disalin manual.

## 2. Smoke check cepat (tanpa menyalakan layanan)

```bash
# dua server tercepat: core + memory (±10 detik)
python3 scripts/ops/dev_smoke.py --quick

# satu server yang sedang dikerjakan
python3 scripts/ops/dev_smoke.py --server skills

# ringkasan mesin untuk CI/log
python3 scripts/ops/dev_smoke.py --json
```

Yang diperiksa per server: `initialize` + jumlah `tools/list` == `expected_tools` pada **stdio**,
lalu `/health` dan `/tools` == manifest pada **HTTP/ASGI in-process**. Exit code 0 hanya bila semua
lulus.

## 3. Menjalankan satu server

**Stdio (jalur IDE/on-demand):**

```bash
.venv/bin/python -m servers.stdio_runner memory    # Ctrl+C untuk berhenti
```

Runner menulis log ke stderr dan hanya mengirim protokol MCP ke stdout — jangan menambahkan
`print()` ke modul server; gunakan `logger`.

**HTTP (lokal, port dari manifest):**

```bash
.venv/bin/python -m uvicorn servers.core.main:app --host 127.0.0.1 --port 8002
curl -s http://127.0.0.1:8002/health
curl -s http://127.0.0.1:8002/tools | head -c 300
```

> Port harus sesuai `config/port-registry.json`; jangan membuka port baru tanpa mendaftarkannya.

## 4. Tes representatif

```bash
# kontrak satu server (stdio)
.venv/bin/python -m pytest servers/tests/test_contract_stdio_matrix.py -q -k core
# kontrak satu server (HTTP)
.venv/bin/python -m pytest servers/tests/test_contract_http_matrix.py -q -k core
# tes unit domain yang dikerjakan
.venv/bin/python -m pytest servers/tests -q -k memory
```

Matriks penuh (11 server × 2 transport) memakan ±25 detik dan dijalankan oleh `make test`.

## 5. Pemeriksaan operasional

```bash
bash scripts/ops/mcp_health_check.sh              # loader env resmi, tandai port deprecated
python3 scripts/ops/mcp_servers.py status         # kolom READY: n/a = endpoint belum ada
python3 scripts/ops/audit_data_ownership.py --strict   # pemilik/backup/namespace storage
```

## 6. Gate sebelum commit

```bash
make lint && make test && make tasks-check
make gate        # seluruh pemeriksaan (kontrak, hooks, manifest, dual-audit, dll.)
git status -sb   # pastikan tidak ada data/artefak yang ikut ter-stage
```

## 7. Troubleshooting yang sudah terverifikasi

| Gejala | Penyebab | Solusi |
|---|---|---|
| `400 Invalid host header` saat TesClient/ASGI | guard host menolak `testserver` | set `MCP_ALLOWED_HOSTS` memuat `testserver` (sudah otomatis di `dev_smoke.py` dan `conftest.py`) |
| `GET /tools` mengembalikan 0 tool | lifespan tidak dijalankan | gunakan `with TestClient(app) as client:` agar startup registrasi berjalan |
| `tools N != expected_tools` | manifest usang atau tool tidak terdaftar | perbarui `config/modular-servers.json` **atau** perbaiki registrasi tool; jangan melonggarkan tes |
| Proses stdio tidak menjawab | ada `print()` ke stdout | pindahkan log ke `logging` (stderr) |
| Port sudah dipakai | layanan lain aktif | gunakan port lain dari registry; jangan mematikan layanan tanpa persetujuan |
