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

Perintah ini membandingkan `/health`, readiness, port, dan jumlah tools dengan manifest. `status` bersifat read-only, memiliki timeout health per-server dari manifest, dan tidak membersihkan PID file stale. Untuk Orchestrator, manifest membatasi probe `/health` menjadi 8 detik. Untuk membuktikan protokol MCP stdio, jalankan:

```bash
/home/aseps/MCP/.venv/bin/python \
  .agents/skills/mcp-handshake-diagnostics/scripts/stdio_handshake.py <domain>
```

Untuk Copilot workspace, definisi server berada di root `.mcp.json`. `.vscode/mcp.json` hanya kompatibilitas klien Local/legacy; `.agents/` berisi instruksi dan runbook, bukan konektor runtime.

### Zed IDE

Zed Agent tidak membaca `.mcp.json`; ia hanya memakai `context_servers` di settings Zed sendiri (bentuk flat `command`/`args`/`env`, tanpa pembungkus `settings`, tanpa `type`). Jangan tulis manual — generate dari `.mcp.json` agar selalu sinkron.

Untuk Zed di **Windows yang membuka proyek via WSL** (kasus umum di workspace ini), settings aktif berada di `C:\Users\<user>\AppData\Roaming\Zed\settings.json`, bukan `~/.config/zed/settings.json`, dan command dijembatani lewat `wsl.exe` (mode `--wsl`). Ini penting: kalau `context_servers` hanya ditulis di settings WSL, panel MCP Servers tetap kosong.

```bash
make zed-mcp-check ZED_ONLY=core,memory   # exit 1 bila settings Windows drift
make zed-mcp ZED_ONLY=core,memory         # tulis/merge ke settings Windows + backup otomatis
make zed-mcp ZED_PATCH=--prune            # sekaligus buang entri asing (mis. monolit lama)
make zed-mcp ZED_WSL=                     # (opsional) target Zed native Linux tanpa wsl.exe
```

Tanpa `ZED_ONLY`, seluruh isi `.mcp.json` (11 domain stdio + bridge + execution engine) ditulis ke Zed. Setelah apply, buka **Settings → AI → MCP Servers**; titik indikator harus hijau ("Server is active"). Bila belum, jalankan `zed: reload settings` atau restart Zed.

Jangan menyimpulkan handshake berhasil hanya dari port yang listening atau respons `/health`; uji `initialize` dan `tools/list` pada transport yang dipakai klien.

### Orchestrator: liveness, readiness, dan preflight

- `GET /health/live` memeriksa liveness tanpa dependency.
- `GET /health/ready` dan `GET /health` memeriksa dependency keras Decision (`:8009`) saja. `200` dengan `status: "degraded"` berarti proses menjawab tetapi dependency planning belum siap.
- `GET /dependencies` dan tool `orchestrator_preflight` menjalankan pemeriksaan lengkap downstream; daftar tersebut mengecualikan Orchestrator sendiri. Gunakan hanya untuk diagnosis, bukan polling cepat.
- Bila proses Orchestrator masih hidup tetapi status menyatakan `no-health`, jangan menjalankan `start` berulang kali. Perintah `start` tidak me-restart PID yang masih hidup; ia melakukan probe lagi dan melaporkan kegagalan jika `/health` tetap tidak menjawab. Restart memerlukan persetujuan operasional.
