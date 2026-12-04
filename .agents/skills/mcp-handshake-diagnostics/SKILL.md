---
name: mcp-handshake-diagnostics
description: Memeriksa handshake initialize/tools/list pada server MCP modular melalui stdio atau SSE.
argument-hint: "[domain|stdio|sse]"
---

# Diagnostik Handshake MCP Modular

Gunakan `config/modular-servers.json` sebagai manifest domain dan port. Suite aktif berada di `servers/`; monolit `core/mcp-unified` dan daemon SSE `:8000` telah dipensiunkan.

## Handshake stdio

Uji domain yang dituju:

```bash
.venv/bin/python .agents/skills/mcp-handshake-diagnostics/scripts/stdio_handshake.py core
```

Domain: `core`, `memory`, `knowledge`, `skills`, `document`, `bridge`, `decision`, `orchestrator`, `office`, `ula`, `legal`.

Probe menjalankan command yang sama dengan konfigurasi workspace Copilot: `.venv/bin/python -m servers.stdio_runner <domain>`. Handshake dianggap berhasil bila `initialize` dan `tools/list` berhasil.

## Handshake SSE

Server modular yang menyediakan SSE: Office (`8017`), ULA (`8018`), dan Legal (`8019`). Berikan endpoint eksplisit; jangan memakai endpoint monolit lama di `:8000`.

```bash
MCP_SSE_URL=http://127.0.0.1:8019 .venv/bin/python \
  .agents/skills/mcp-handshake-diagnostics/scripts/sse_handshake.py
```

Server target harus sudah berjalan. Skrip sengaja tidak memiliki endpoint default.

## Health dan diagnosis

```bash
python3 scripts/ops/mcp_servers.py status
```

Perintah tersebut memeriksa port dan endpoint `/health` HTTP pada suite modular. Health HTTP bukan bukti handshake stdio Copilot; uji juga `initialize` dan `tools/list` pada harness klien.

Jika probe gagal, catat domain, command, exit code, dan stderr server. Untuk Copilot workspace, periksa root `.mcp.json` dan pastikan `chat.mcp.workspaceRootConfig.enabled` aktif di `.vscode/settings.json`; `.agents/` adalah instruksi agent, bukan konfigurasi koneksi MCP. Jangan mencoba memulai daemon monolit.
