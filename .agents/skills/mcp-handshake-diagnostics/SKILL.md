---
name: mcp-handshake-diagnostics
description: Mendiagnosis dan memperbaiki status handshake MCP Unified Hub (stdio/CLI & SSE) di /home/aseps/MCP — health check, verifikasi protokol initialize/tools-list, dan perbaikan mode gagal umum (import discovery, noise ASGI double-send, service duplikat, drift versi serverInfo & port DB). Gunakan saat pengguna minta "cek/verify status handshake MCP", "mcp server tidak jalan", "plugin discovery error", "noise ASGI", atau "perbaiki koneksi MCP".
argument-hint: "[stdio|sse|semua]"
---

# MCP Handshake Diagnostics — MCP Unified Hub

Playbook untuk memeriksa **dan** memperbaiki handshake MCP Unified Hub. Jalankan bertahap:
cek status → uji handshake → klasifikasi gejala → perbaiki → verifikasi.

## Ruang lingkup

- Workspace: `/home/aseps/MCP`. Kode server: `core/mcp-unified/` (ada di dalam submodule git `core`, jadi `git status` di root hanya menampilkan `m core`).
- Interpreter WAJIB: `/home/aseps/MCP/.venv/bin/python`. **Dilarang `sudo`** untuk operasi di workspace.
- Dua transport:
  - **stdio / command line**: `scripts/run_mcp_unified_stdio.py` → memuat env dari `config/env/` lalu exec `core/mcp-unified/mcp_server.py`.
  - **SSE daemon**: `http://127.0.0.1:8000/sse`, systemd unit `mcp-unified.service` (system scope), `core/mcp-unified/mcp_server_sse.py`.
- Konfigurasi klien stdio untuk Command Code: `.mcp.json` (`"enabled": true`).

## Kapan dipakai

- Pengguna minta "cek status handshake / MCP server".
- `initialize` gagal / `tools/list` tidak balas / tool hilang.
- Gejala: `Error loading python plugin`, noise `Expected ASGI message ... 'http.response.start'`, header `RuntimeError ... after response already completed`, service tidak mau bind port 8000.
- Ingin memastikan versi serverInfo konsisten dengan `/health`.

## Langkah 1 — Health check cepat

```bash
# Status SSE daemon (harus "healthy / ready", tools_available ~256-267)
curl -s --max-time 5 http://127.0.0.1:8000/health

# Service systemd — bandingkan scope system vs user (duplikat = gejala)
systemctl is-active mcp-unified.service; systemctl --user is-active mcp-unified.service
systemctl show -p MainPID --value mcp-unified.service
fuser 8000/tcp

# Port sesuai registry (config/port-registry.json): 8000 sse, 5433 pg, 6379 redis, 11434 ollama
ss -tuln | grep -E ':8000|:5433|:6379|:11434'
```

Baca `config/port-registry.json` sebelum menyimpulkan soal port. DB MCP yang benar: **5433 / `mcp_knowledge` / user `mcp_user`** (port 5432 = container Docker `mcp-postgres`, db `mcp`, BUKAN DB mcp-unified).

## Langkah 2 — Uji handshake protokol

**stdio (paling penting untuk sesi kerja):**

```bash
/home/aseps/MCP/.venv/bin/python "${COMMANDCODE_SKILL_DIR}/scripts/stdio_handshake.py"
```

Harus mencetak `initialize OK` (serverInfo `mcp-unified`), `tools/list` (jumlah tool), dan `resources`/`prompts`. Cold start ±10-15s (menunggu bootstrap) — wajar.

**SSE:**

```bash
/home/aseps/MCP/.venv/bin/python "${COMMANDCODE_SKILL_DIR}/scripts/sse_handshake.py"
```

Langkah manual setara: `GET /sse` → dapat `event: endpoint` + `session_id` → `POST /messages/?session_id=...` body JSON-RPC `initialize` → baca balasan dari stream.

## Langkah 3 — Klasifikasi gejala & perbaikan

| Gejala | Akar masalah khas | Tindakan |
|---|---|---|
| `Error loading python plugin ... relative import with no known parent package` | file di paket diimpor discovery sebagai modul top-level | ubah ke impor absolut (`from execution.middleware import ...`) |
| `ImportError: cannot import name 'X' from 'graph.<mod>'` | siklus via `__init__.py` paket yang diimpor eager | jadikan `__init__.py` lazy (PEP 562 `__getattr__`) |
| `Expected ASGI message 'http.response.body', but got 'http.response.start'` / `after response already completed` | route handler mengembalikan `Response()` setelah SDK sudah mengirim via `request._send` | kembalikan **no-op Response** (`__call__` pass) |
| Service tidak mau bind 8000 (`address already in use`) | service user duplikat | `systemctl --user disable --now mcp-unified.service` |
| `serverInfo.version` ≠ `/health version` | `Server()` tanpa `version` (default = versi SDK mcp) | `Server("mcp-unified", version=settings.VERSION)` di kedua entrypoint |
| Tool hilang / default menunjuk DB salah | fallback default port 5432 sementara DB di 5433 | selaraskan default `POSTGRES_PORT=5433`, `DB=mcp_knowledge`, `USER=mcp_user` |

Detail lengkap tiap mode gagal (berikut jalur file & potongan kode): lihat [references/failure-modes.md](references/failure-modes.md).

## Langkah 4 — Verifikasi (wajib sebelum menyatakan selesai)

```bash
# a) Bootstrap langsung — harus "TOTAL tools" (~267) & 0 "Error loading python plugin"
cd /home/aseps/MCP && PYTHONPATH="/home/aseps/MCP/core/mcp-unified:/home/aseps/MCP" \
  .venv/bin/python -c "import asyncio; from core.bootstrap import initialize_all_components as i; \
  from execution import registry; \
  asyncio.run(i()); print('tools:', len({t['name'] for t in registry.list_tools()}))"

# b) py_compile semua file yang diubah
.venv/bin/python -m py_compile <file...>

# c) Journal service (system scope) sejak restart
journalctl -u mcp-unified.service --since "-5 min" --no-pager | grep -iE "error|traceback|expected asgi"
```

Untuk menguji perubahan SSE di service live tanpa sudo: jalankan instance lokal di port transien
(mis. `MCP_TEST_PORT=8123 .venv/bin/python core/mcp-unified/mcp_server_sse.py`), lakukan
connect → POST → disconnect, cek tidak ada `Error loading`/`Exception in ASGI`, lalu matikan.

## Guardrails

- **Tanpa `sudo`** di workspace. Restart service system (`sudo systemctl restart mcp-unified.service`) TIDAK bisa dijalankan agen (harness memblokir `sudo:*`) — minta pengguna menjalankannya, lalu verifikasi ulang.
- Restart hanya perlu bila mengubah kode server; perubahan **default fallback** tidak mengubah perilaku live (env sudah menetapkan nilainya).
- Konsultasi `config/port-registry.json` & `config/cron-registry.json` sebelum membuka port/jadwal.
- Storage isolation: artefak/laporan ke `storage/` atau `logs/`, bukan ke `core/`/`scripts/`.
- Laporkan hasil dalam **Bahasa Indonesia**, sertakan bukti eksekusi (bukan klaim).
