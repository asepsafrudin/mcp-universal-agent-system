# 02-quickstart — Menjalankan Suite MCP Modular

Panduan ini menggunakan stack MCP kanonik di `servers/`. Monolit lama
`core/mcp-unified` dan port `:8000` telah dipensiunkan; jangan mengikuti
perintah legacy yang menjalankan `mcp-unified/` atau `run.sh`.

## 1. Siapkan lingkungan

```bash
cd /home/aseps/MCP
test -x .venv/bin/python || python3 -m venv .venv
.venv/bin/pip install -r requirements-ci.txt
```

Jalankan semua perintah sebagai pengguna workspace, tanpa `sudo`. Rincian
persiapan dan smoke check ada di [alur developer satu jalur](../02-architecture/26-alur-developer-satu-jalur.md).

## 2. Periksa server yang terdaftar

```bash
python3 scripts/ops/dev_smoke.py --plan
python3 scripts/ops/dev_smoke.py --server core
```

Daftar domain, port, dependensi, dan mode operasi bersumber dari
[`config/modular-servers.json`](../../config/modular-servers.json).
Jangan menganggap semua server harus berjalan terus-menerus.

## 3. Jalankan server melalui stdio

Untuk menguji runner atau menghubungkan klien MCP secara langsung:

```bash
.venv/bin/python -m servers.stdio_runner memory
```

Runner stdio umumnya dijalankan oleh klien IDE sesuai konfigurasi
[`.mcp.json`](../../.mcp.json); jangan menjalankan server manual bersamaan
dengan klien yang sama tanpa kebutuhan khusus.

## 4. Pemeriksaan operasional

```bash
bash scripts/ops/mcp_health_check.sh
python3 scripts/ops/mcp_servers.py status
```

Server berstatus on-demand dapat tidak aktif saat tidak digunakan. Untuk
menjalankan atau menguji HTTP, ikuti alur developer dan gunakan bind/port
yang tercatat di manifest dan registry. HTTP persisten hanya untuk konsumen
service-to-service terdaftar; Office, ULA, dan Legal juga menyediakan SSE.

## Referensi

- [Ikhtisar arsitektur aktif](../02-architecture/01-system-overview.md)
- [Alur developer satu jalur](../02-architecture/26-alur-developer-satu-jalur.md)
- [Inventaris MCP aktif](../generated/mcp-stack.md)
- [Aturan kanonik workspace](../../.agents/AGENTS.md)
