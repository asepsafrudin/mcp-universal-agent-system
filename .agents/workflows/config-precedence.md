---
description: CONFIG_PRECEDENCE_MAP — Multi-Agent Config Baseline & Hierarki Otoritas
---

# CONFIG_PRECEDENCE_MAP — Multi-Agent Config Baseline

Dokumen ini menetapkan urutan prioritas konfigurasi saat bekerja di workspace, agar perilaku agent konsisten lintas tool (Codex, Cursor, Gemini, Serena, Antigravity).

## Tujuan

1. Mencegah konflik konfigurasi antar-agent.
2. Menjamin path, env, dan endpoint MCP yang dipakai konsisten.
3. Memudahkan debugging saat ada perbedaan perilaku antar IDE/agent.

## Urutan Prioritas (Highest -> Lowest)

1. Instruksi runtime sesi aktif (system/developer/user instruction).
2. Dokumen operasional & manifest mesin wajib di repo (Tier 1 & Tier 2):
   - `AGENTS.md` / `.agents/AGENTS.md` (Aturan Kanonik Agent v4.4)
   - `config/modular-servers.json` (Manifest Otoritatif Modular MCP)
   - `tasks/tasks_manifest.json` (Manifest Otoritatif Task & Siklus Rekayasa)
   - `docs/README.md` (Peta Hierarki Otoritas Tri-Tier)
3. Workspace config utama:
   - `.vscode/settings.json`
   - `.vscode/mcp.json`
4. Config agent lain sebagai enrichment/fallback:
   - `.cursor/mcp.json`
   - `.gemini/settings.json`
5. Runtime Python environment:
   - `.venv/pyvenv.cfg`
   - executable pada `.venv/bin/*`
6. Konfigurasi internal Serena (referensi implementasi):
   - `serena/` (symlink ke `services/serena/src/serena`)

## Baseline yang Harus Dipatuhi

1. Root workspace: `/home/aseps/MCP`
2. Python environment default: `.venv`
3. MCP server baseline:
   - Modular MCP Servers via `servers.stdio_runner` berdasarkan `config/modular-servers.json`
   - `serena` MCP aktif
   - Backend `core/mcp-unified` melayani background SSE daemon (port 8000)
4. Untuk scope `korespondensi-server`, referensi tambahan boleh memakai entry di `.cursor/mcp.json`.

## Aturan Sinkronisasi

1. Jika `.vscode/mcp.json` dan `.cursor/mcp.json` berbeda:
   - Jadikan `.vscode/mcp.json` sebagai source of truth utama.
   - Ambil entry tambahan dari `.cursor/mcp.json` hanya jika belum ada di `.vscode`.
2. Jika `.gemini/settings.json` berbeda:
   - Perlakukan sebagai compatibility profile, bukan sumber utama.
3. Jika ada perubahan endpoint/credential penting:
   - Update minimal di `.vscode/*` dan satu config fallback (`.cursor` atau `.gemini`) agar tidak drift jauh.

## Checklist Opsional (Hanya untuk Task Kompleks / Troubleshooting)

1. Jalankan health check:
   - `bash scripts/ops/mcp_health_check.sh`
2. Pastikan env Python:
   - `.venv/bin/python3 --version`
3. Validasi config MCP utama:
   - `.vscode/mcp.json`
