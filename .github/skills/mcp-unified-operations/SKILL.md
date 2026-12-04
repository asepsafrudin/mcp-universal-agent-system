---
name: mcp-unified-operations
description: Operasional, health check, dan konfigurasi suite MCP modular di servers/.
---

# Operasional Suite MCP Modular

Suite MCP kanonik berada di `servers/`. Manifest domain, port, jumlah tools, dan urutan layanan: `config/modular-servers.json`. Monolit `core/mcp-unified` telah dipensiunkan.

## Transport dan server

Semua domain dapat dijalankan melalui stdio:

```bash
/home/aseps/MCP/.venv/bin/python -m servers.stdio_runner <domain>
```

Domain manifest: `core`, `memory`, `knowledge`, `skills`, `document`, `bridge`, `decision`, `orchestrator`, `office`, `ula`, `legal`.

Office (`8017`), ULA (`8018`), dan Legal (`8019`) juga menyediakan SSE pada layanan modular masing-masing. Tidak ada daemon MCP monolit aktif pada port `8000`.

## Pemeriksaan status

```bash
python3 scripts/ops/mcp_servers.py status
```

Perintah ini membandingkan `/health`, port, dan jumlah tools dengan manifest. Untuk membuktikan protokol MCP stdio, jalankan:

```bash
/home/aseps/MCP/.venv/bin/python \
  .agents/skills/mcp-handshake-diagnostics/scripts/stdio_handshake.py <domain>
```

Untuk Copilot workspace, definisi server berada di root `.mcp.json`. `.vscode/mcp.json` hanya kompatibilitas klien Local/legacy; `.agents/` berisi instruksi dan runbook, bukan konektor runtime.

Jangan menyimpulkan handshake berhasil hanya dari port yang listening atau respons `/health`; uji `initialize` dan `tools/list` pada transport yang dipakai klien.
